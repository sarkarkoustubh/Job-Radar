"""Strict state-machine pipeline runner for Job Radar.

Drives every discovered recruitment advertisement strictly through:
  DISCOVERED -> LISTING_PAGE_READ -> OFFICIAL_LINK_FOUND -> OFFICIAL_DOC_DOWNLOADED
  -> TEXT_EXTRACTED -> POSTS_EXTRACTED -> EVALUATED
or transitions to `FAILED` with an explicit `failure_reason` (retryable on next run
or via `/api/runs/{run_id}/retry-failed`). Zero advertisements are ever silently dropped
or silently marked `NOT_ELIGIBLE` on crawl/link/extraction errors.
"""

from __future__ import annotations

from datetime import date
import json
import logging
from pathlib import Path
from typing import Any, Iterable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.post_extractor import extract_posts
from app.ai.provider import resolve_api_key
from app.ai.summariser import generate_role_overview
from app.config import DATA_DIR
from app.connectors.base import BaseConnector
from app.connectors.parsing import detect_anti_bot
from app.connectors.registry import get_connector
from app.db.models import (
    AISummary,
    AdSighting,
    Advertisement,
    Evaluation,
    Post,
    Profile,
    Run,
    Setting,
    Source,
    SourceRun,
    utcnow,
)
from app.pipeline.auditor import CompletenessAuditor
from app.pipeline.dedupe import (
    attach_sighting_idempotent,
    build_org_advt_dedupe_key,
    find_duplicate_by_org_advt,
    find_duplicate_by_sha256,
    find_existing_by_listing_url,
    is_epaper_multi_segment,
    merge_into_canonical_ad,
)
from app.pipeline.extractor import DocumentExtractor
from app.pipeline.fetcher import Fetcher
from app.pipeline.official_resolver import OfficialLinkResolver
from app.schemas import (
    AdState,
    BoundaryProof,
    ConnectorEnumerationResult,
    CriterionCheck,
    EvaluationResult,
    ExtractedPost,
    MatchMode,
    ProfileWhatIWant,
    ProfileWhoIAm,
    RunStatus,
    Sighting,
)

logger = logging.getLogger(__name__)


def _ensure_connectors_registered() -> None:
    """Import `app.connectors` so all @register_connector plugins populate CONNECTOR_REGISTRY."""
    try:
        import app.connectors  # noqa: F401
    except Exception as exc:
        logger.debug("Connector package import note: %s", exc)


def get_configured_api_key(db: Session, explicit_key: str | None = None) -> str | None:
    """Resolve Gemini API key from explicit override, DB Settings table, or environment."""
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()
    row = db.get(Setting, "gemini_api_key")
    if row is not None:
        val = row.get_value()
        if isinstance(val, str) and val.strip():
            return val.strip()
    resolved = resolve_api_key(None)
    return resolved or None


def get_active_or_default_profile(db: Session, profile_id: int | None = None) -> Profile | None:
    """Resolve requested profile_id, active_profile_id setting, or default Profile."""
    if profile_id is not None:
        prof = db.get(Profile, profile_id)
        if prof is not None:
            return prof

    setting_row = db.get(Setting, "active_profile_id")
    if setting_row is not None:
        val = setting_row.get_value()
        if isinstance(val, int):
            prof = db.get(Profile, val)
            if prof is not None:
                return prof

    return db.scalars(
        select(Profile).order_by(Profile.is_default.desc(), Profile.id.asc()).limit(1)
    ).first()


def evaluate_post_for_profile(
    extracted_post: ExtractedPost,
    mode: MatchMode | str = MatchMode.hybrid,
    cv_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    manual_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    what_i_want: ProfileWhatIWant | dict[str, Any] | None = None,
    reference_date: date | None = None,
) -> EvaluationResult:
    """Invoke `app.eligibility.engine.evaluate_post` cleanly across all 3 modes."""
    from app.eligibility.engine import evaluate_post

    return evaluate_post(
        post=extracted_post,
        mode=mode,
        cv_who_i_am=cv_who_i_am,
        manual_overrides=manual_who_i_am,
        what_i_want=what_i_want,
        reference_date=reference_date,
    )


def persist_or_update_evaluation(
    db: Session,
    post: Post,
    profile: Profile,
    mode: MatchMode | str | None = None,
) -> Evaluation:
    """Evaluate `post` against `profile` and upsert the cached `Evaluation` row."""
    eff_mode = (
        (mode.value if isinstance(mode, MatchMode) else str(mode).lower())
        if mode is not None
        else (profile.mode or MatchMode.hybrid.value)
    )
    ep = post.to_extracted_post()
    eval_res = evaluate_post_for_profile(
        extracted_post=ep,
        mode=eff_mode,
        cv_who_i_am=profile.get_cv_who_i_am(),
        manual_who_i_am=profile.get_who_i_am(),
        what_i_want=profile.get_what_i_want(),
    )

    existing = db.scalars(
        select(Evaluation)
        .where(
            Evaluation.post_id == post.id,
            Evaluation.profile_id == profile.id,
            Evaluation.mode == eff_mode,
        )
        .limit(1)
    ).first()

    checklist_payload = json.dumps(
        [c.model_dump() if isinstance(c, CriterionCheck) else c for c in eval_res.checklist],
        ensure_ascii=False,
    )
    if existing is not None:
        existing.verdict = eval_res.verdict.value
        existing.summary = eval_res.summary
        existing.checklist_json = checklist_payload
        existing.evaluated_at = utcnow()
        db.flush()
        return existing

    ev = Evaluation(
        post_id=post.id,
        profile_id=profile.id,
        mode=eff_mode,
        verdict=eval_res.verdict.value,
        summary=eval_res.summary,
        checklist_json=checklist_payload,
    )
    db.add(ev)
    db.flush()
    return ev


class PipelineRunner:
    """Executes date-range scans, strict per-ad state transitions, retries, and completeness audits."""

    def __init__(
        self,
        fetcher: Fetcher | None = None,
        resolver: OfficialLinkResolver | None = None,
        extractor: DocumentExtractor | None = None,
        auditor: CompletenessAuditor | None = None,
        http_client: httpx.Client | None = None,
        extra_verified_domains: Iterable[str] | None = None,
        enable_relist_verification: bool = True,
        artifacts_dir: Path | None = None,
    ) -> None:
        self.http_client = http_client
        self.fetcher = fetcher or Fetcher(client=http_client)
        self.resolver = resolver or OfficialLinkResolver(
            fetcher=self.fetcher,
            extra_verified_domains=extra_verified_domains,
        )
        self.extractor = extractor or DocumentExtractor(artifacts_dir=artifacts_dir)
        self.auditor = auditor or CompletenessAuditor()
        self.enable_relist_verification = enable_relist_verification

    def execute_run(
        self,
        db: Session,
        run_id: int,
        connectors_override: dict[str, BaseConnector] | None = None,
        max_pages: int | None = None,
    ) -> Run:
        """Execute a full date-range scan Run across all selected Sources and audit completeness."""
        _ensure_connectors_registered()
        run = db.get(Run, run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")

        run.status = RunStatus.RUNNING.value
        db.commit()

        profile = get_active_or_default_profile(db, run.profile_id)
        if profile is not None and run.profile_id is None:
            run.profile_id = profile.id
        api_key = get_configured_api_key(db)

        # Load extra verified domains from DB Setting if present
        extra_dom_setting = db.get(Setting, "verified_official_domains")
        if extra_dom_setting is not None:
            extra_vals = extra_dom_setting.get_value()
            if isinstance(extra_vals, list):
                self.resolver.extra_verified_domains.update(str(d) for d in extra_vals if d)

        raw_source_ids = json.loads(run.source_ids_json or "[]")
        if raw_source_ids:
            sources = [
                s
                for sid in raw_source_ids
                if (s := db.get(Source, int(sid))) is not None
            ]
        else:
            sources = list(
                db.scalars(select(Source).where(Source.enabled.is_(True)).order_by(Source.id.asc())).all()
            )

        run.sources_total = len(sources)
        db.commit()

        for source in sources:
            self._run_single_source(
                db=db,
                run=run,
                source=source,
                profile=profile,
                api_key=api_key,
                connector_override=(connectors_override or {}).get(source.key),
                max_pages=max_pages,
            )
            db.commit()

        self.auditor.audit_run(db, run)
        db.commit()
        return run

    def _build_connector_for_source(self, db: Session, source: Source) -> BaseConnector:
        from urllib.parse import urlparse

        cfg = dict(source.get_config())
        cfg.setdefault("source_key", source.key)
        cfg.setdefault("source_name", source.name)
        cfg.setdefault("base_url", source.base_url)
        allowed = list(source.get_allowed_domains())

        # For custom/generic sources, ensure listing_url / ajax_url / json_api_url hosts are in allowed_domains
        if not source.is_builtin or source.source_type in ("generic", "generic_config", "config", "custom"):
            for url_field in ("listing_url", "ajax_url", "json_api_url", "api_url", "rss_url", "page_url_template"):
                raw_u = str(cfg.get(url_field) or "").strip()
                if not raw_u:
                    continue
                host = (urlparse(raw_u).hostname or "").lower().strip(".")
                if host and host not in allowed:
                    allowed.append(host)
                bare = host[4:] if host.startswith("www.") else host
                if bare and bare not in allowed:
                    allowed.append(bare)
                if bare and bare not in ("localhost", "127.0.0.1") and f"www.{bare}" not in allowed:
                    allowed.append(f"www.{bare}")

        if allowed and "allowed_domains" not in cfg:
            cfg["allowed_domains"] = allowed

        if source.key == "pdf_watch" or source.source_type == "pdf_watch":
            watch_setting = db.get(Setting, "pdf_watch_folder")
            if watch_setting is not None:
                val = watch_setting.get_value()
                if isinstance(val, str) and val.strip():
                    cfg["watch_dir"] = val.strip()

        key_to_lookup = (
            "generic_config"
            if source.source_type in ("generic", "generic_config", "config", "custom")
            else source.key
        )
        return get_connector(key_to_lookup, config_dict=cfg, http_client=self.http_client)

    def _run_single_source(
        self,
        db: Session,
        run: Run,
        source: Source,
        profile: Profile | None,
        api_key: str | None,
        connector_override: BaseConnector | None = None,
        max_pages: int | None = None,
    ) -> SourceRun:
        cfg_max_raw = source.get_config().get("max_pages")
        try:
            cfg_max = int(cfg_max_raw) if cfg_max_raw is not None else 100
        except (TypeError, ValueError):
            cfg_max = 100
        effective_max_pages = max_pages if max_pages is not None else max(100, cfg_max)
        source_run = SourceRun(
            run_id=run.id,
            source_id=source.id,
            source_key=source.key,
            status=RunStatus.RUNNING.value,
        )
        db.add(source_run)
        db.commit()

        connector: BaseConnector | None = None
        owns_connector = False
        try:
            if connector_override is not None:
                connector = connector_override
            else:
                connector = self._build_connector_for_source(db, source)
                owns_connector = True

            enum_result: ConnectorEnumerationResult = connector.enumerate(
                date_from=run.date_from,
                date_to=run.date_to,
                max_pages=effective_max_pages,
            )
            source_run.pages_walked = enum_result.pages_walked
            source_run.set_boundary_proof(enum_result.boundary_proof)
            source_run.errors_json = json.dumps(list(enum_result.errors), ensure_ascii=False)
            db.flush()

            seen_listing_urls: set[str] = set()
            for sighting in enum_result.sightings:
                seen_listing_urls.add(sighting.listing_url)
                self.process_sighting(
                    db=db,
                    sighting=sighting,
                    run_id=run.id,
                    source_id=source.id,
                    source_run=source_run,
                    profile=profile,
                    api_key=api_key,
                    connector=connector,
                )
                db.commit()

            # Post-run re-list verification diff if live/mock web crawl succeeded without initial errors
            if (
                self.enable_relist_verification
                and source.source_type != "pdf_watch"
                and source.key != "pdf_watch"
                and not enum_result.errors
                and enum_result.boundary_proof.reached
            ):
                try:
                    relist_res = connector.enumerate(
                        date_from=run.date_from,
                        date_to=run.date_to,
                        max_pages=effective_max_pages,
                    )
                    new_sightings = [
                        s for s in relist_res.sightings if s.listing_url not in seen_listing_urls
                    ]
                    source_run.relist_diff_count = len(new_sightings)
                    for delta_s in new_sightings:
                        seen_listing_urls.add(delta_s.listing_url)
                        self.process_sighting(
                            db=db,
                            sighting=delta_s,
                            run_id=run.id,
                            source_id=source.id,
                            source_run=source_run,
                            profile=profile,
                            api_key=api_key,
                            connector=connector,
                        )
                    if relist_res.boundary_proof.page_gaps and not enum_result.boundary_proof.page_gaps:
                        merged_bp = enum_result.boundary_proof.model_copy(
                            update={
                                "reached": False,
                                "page_gaps": relist_res.boundary_proof.page_gaps,
                            }
                        )
                        source_run.set_boundary_proof(merged_bp)
                    db.flush()
                except Exception as relist_exc:
                    logger.warning("Post-run re-list verification error on %s: %s", source.key, relist_exc)

        except Exception as exc:
            logger.exception("Connector execution failed for source %s", source.key)
            errs = source_run.get_errors()
            errs.append(f"Connector crash: {type(exc).__name__}: {exc}")
            source_run.errors_json = json.dumps(errs, ensure_ascii=False)
            source_run.set_boundary_proof(
                BoundaryProof(
                    reached=False,
                    stop_reason=f"connector_exception: {exc}",
                    last_page=source_run.pages_walked,
                )
            )
            db.flush()
        finally:
            if owns_connector and connector is not None:
                try:
                    connector.close()
                except Exception:
                    pass

        self.auditor.audit_source_run(db, source_run, source=source)
        db.flush()
        return source_run

    def process_sighting(
        self,
        db: Session,
        sighting: Sighting,
        run_id: int | None = None,
        source_id: int | None = None,
        source_run: SourceRun | None = None,
        profile: Profile | None = None,
        api_key: str | None = None,
        connector: BaseConnector | None = None,
        force_retry: bool = False,
    ) -> Advertisement:
        """Process a single discovered Sighting strictly through the 7-stage state machine."""
        existing_ad = find_existing_by_listing_url(db, sighting.listing_url)
        source_run_id = source_run.id if source_run is not None else None

        if existing_ad is not None:
            attach_sighting_idempotent(
                db=db,
                advertisement=existing_ad,
                sighting=sighting,
                source_id=source_id,
                source_run_id=source_run_id,
                run_id=run_id,
            )
            if existing_ad.state == AdState.EVALUATED.value and not force_retry:
                if profile is not None:
                    for p_row in existing_ad.posts:
                        persist_or_update_evaluation(db, p_row, profile)
                return existing_ad

            # Retry previously FAILED or interrupted advertisement
            existing_ad.retry_count = (existing_ad.retry_count or 0) + 1
            existing_ad.failure_reason = None
            if run_id is not None:
                existing_ad.run_id = run_id
            existing_ad.record_transition(
                AdState.DISCOVERED,
                note=f"Retrying advertisement (attempt #{existing_ad.retry_count + 1})",
                listing_url=sighting.listing_url,
                source_key=sighting.source_key,
            )
            ad = existing_ad
        else:
            initial_dedupe_key = (
                f"epaper_seg:{sighting.listing_url}" if is_epaper_multi_segment(sighting) else None
            )
            ad = Advertisement(
                run_id=run_id,
                title=sighting.title or sighting.listing_url,
                primary_listing_url=sighting.listing_url,
                dedupe_key=initial_dedupe_key,
                state=AdState.DISCOVERED.value,
            )
            db.add(ad)
            db.flush()
            ad.record_transition(
                AdState.DISCOVERED,
                note=f"Discovered on {sighting.source_name}",
                listing_url=sighting.listing_url,
                source_key=sighting.source_key,
                page_number=sighting.page_number,
                listed_date=sighting.listed_date.isoformat() if sighting.listed_date else None,
            )
            attach_sighting_idempotent(
                db=db,
                advertisement=ad,
                sighting=sighting,
                source_id=source_id,
                source_run_id=source_run_id,
                run_id=run_id,
            )

        return self._advance_ad_from_discovered(
            db=db,
            ad=ad,
            sighting=sighting,
            source_run=source_run,
            profile=profile,
            api_key=api_key,
            connector=connector,
        )

    def _advance_ad_from_discovered(
        self,
        db: Session,
        ad: Advertisement,
        sighting: Sighting,
        source_run: SourceRun | None = None,
        profile: Profile | None = None,
        api_key: str | None = None,
        connector: BaseConnector | None = None,
    ) -> Advertisement:
        try:
            # 1. DISCOVERED -> LISTING_PAGE_READ
            listing_resp = self.fetcher.fetch(sighting.listing_url)
            ad.http_status = listing_resp.status_code
            if not listing_resp.ok:
                ad.record_transition(
                    AdState.FAILED,
                    note=(
                        "FAILED: Could not fetch listing page "
                        f"({listing_resp.error or f'HTTP {listing_resp.status_code}'})"
                    ),
                    url=sighting.listing_url,
                    http_status=listing_resp.status_code,
                )
                db.flush()
                return ad

            if not listing_resp.is_pdf and not listing_resp.is_local:
                anti_bot = detect_anti_bot(
                    listing_resp.status_code, listing_resp.headers, listing_resp.text
                )
                if anti_bot:
                    ad.record_transition(
                        AdState.FAILED,
                        note=f"FAILED: {anti_bot}",
                        url=listing_resp.final_url,
                        http_status=listing_resp.status_code,
                    )
                    db.flush()
                    return ad

            ad.record_transition(
                AdState.LISTING_PAGE_READ,
                note="Listing page read cleanly",
                url=listing_resp.final_url,
                http_status=listing_resp.status_code,
                bytes=len(listing_resp.content),
            )

            # 2. LISTING_PAGE_READ -> OFFICIAL_LINK_FOUND -> OFFICIAL_DOC_DOWNLOADED
            connector_candidates: list[str] = []
            if connector is not None and not listing_resp.is_pdf and listing_resp.text:
                try:
                    connector_candidates = connector.extract_candidate_official_links(
                        listing_resp.text, listing_resp.final_url
                    )
                except Exception:
                    connector_candidates = []

            resolution = self.resolver.resolve(
                listing_url=sighting.listing_url,
                listing_fetch=listing_resp,
                direct_official_url=sighting.direct_official_url,
                connector_candidates=connector_candidates,
                source_key=sighting.source_key,
            )

            if not resolution.link_found:
                ad.record_transition(
                    AdState.FAILED,
                    note=resolution.failure_reason or OfficialLinkResolver.FAILURE_PREFIX,
                    listing_url=sighting.listing_url,
                )
                db.flush()
                return ad

            ad.official_page_url = resolution.official_page_url
            ad.official_pdf_url = resolution.official_pdf_url
            if resolution.apply_url:
                ad.apply_url = resolution.apply_url

            ad.record_transition(
                AdState.OFFICIAL_LINK_FOUND,
                note="Verified official recruitment link resolved",
                candidate_url=resolution.candidate_official_url,
                official_page_url=resolution.official_page_url,
                official_pdf_url=resolution.official_pdf_url,
            )

            if not resolution.doc_downloaded or resolution.doc_response is None:
                ad.record_transition(
                    AdState.FAILED,
                    note=resolution.failure_reason or OfficialLinkResolver.FAILURE_PREFIX,
                    attempted_urls=resolution.attempted_urls,
                )
                db.flush()
                return ad

            doc_resp = resolution.doc_response
            if not doc_resp.is_pdf and not doc_resp.is_local:
                anti_bot_doc = detect_anti_bot(
                    doc_resp.status_code, doc_resp.headers, doc_resp.text
                )
                if anti_bot_doc:
                    ad.record_transition(
                        AdState.FAILED,
                        note=f"FAILED: Official source blocked by anti-bot challenge ({anti_bot_doc})",
                        url=doc_resp.final_url,
                        http_status=doc_resp.status_code,
                    )
                    db.flush()
                    return ad

            ad.http_status = doc_resp.status_code
            ad.content_type = doc_resp.content_type
            ad.record_transition(
                AdState.OFFICIAL_DOC_DOWNLOADED,
                note="Official notification document downloaded",
                url=doc_resp.final_url,
                http_status=doc_resp.status_code,
                content_type=doc_resp.content_type,
                bytes=len(doc_resp.content),
                hop_count=resolution.hop_count,
            )

            # 3. OFFICIAL_DOC_DOWNLOADED -> TEXT_EXTRACTED (with SHA-256 deduplication)
            epaper_seg = is_epaper_multi_segment(sighting) and doc_resp.is_local
            seg_override = sighting.raw_snippet if epaper_seg else None

            extraction = self.extractor.extract(
                content=doc_resp.content,
                content_type=doc_resp.content_type,
                url=sighting.listing_url if doc_resp.is_local else doc_resp.final_url,
                is_pdf=doc_resp.is_pdf,
                api_key=api_key,
                segment_text_override=seg_override,
            )

            ad.doc_sha256 = extraction.doc_sha256
            ad.doc_ext = extraction.doc_ext
            ad.page_count = extraction.page_count
            ad.chars_extracted = extraction.chars_extracted
            ad.ocr_used = extraction.ocr_used

            if not epaper_seg:
                dup_sha = find_duplicate_by_sha256(
                    db=db,
                    doc_sha256=extraction.doc_sha256,
                    exclude_ad_id=ad.id,
                    allow_evaluated_only=True,
                )
                if dup_sha is not None:
                    canonical = merge_into_canonical_ad(db, duplicate_ad=ad, canonical_ad=dup_sha)
                    if source_run is not None:
                        source_run.deduped_count = (source_run.deduped_count or 0) + 1
                    if profile is not None:
                        for p_row in canonical.posts:
                            persist_or_update_evaluation(db, p_row, profile)
                    db.flush()
                    return canonical

            if not extraction.ok:
                ad.record_transition(
                    AdState.FAILED,
                    note=extraction.failure_reason or "FAILED: Text extraction failed",
                    doc_sha256=extraction.doc_sha256,
                    page_count=extraction.page_count,
                    chars_extracted=extraction.chars_extracted,
                    ocr_used=extraction.ocr_used,
                )
                db.flush()
                return ad

            ad.extracted_text = extraction.text
            ad.record_transition(
                AdState.TEXT_EXTRACTED,
                note="Official document text extracted",
                doc_sha256=extraction.doc_sha256,
                page_count=extraction.page_count,
                chars_extracted=extraction.chars_extracted,
                ocr_used=extraction.ocr_used,
            )

            # 4. TEXT_EXTRACTED -> POSTS_EXTRACTED (with normalized (organization, advt_no) deduplication)
            official_ref_url = (
                ad.official_pdf_url or ad.official_page_url or sighting.listing_url
            )
            extracted_posts = extract_posts(
                text=extraction.text,
                source_title=ad.title,
                url=official_ref_url,
                api_key=api_key,
            )
            if not extracted_posts:
                ad.record_transition(
                    AdState.FAILED,
                    note="FAILED: 0 recruitment posts could be extracted from official document",
                    doc_sha256=extraction.doc_sha256,
                )
                db.flush()
                return ad

            primary_org = next((p.organization for p in extracted_posts if p.organization), None)
            primary_advt = next((p.advt_no for p in extracted_posts if p.advt_no), None)
            if primary_org:
                ad.organization = primary_org
            if primary_advt:
                ad.advt_no = primary_advt

            dup_org_advt = find_duplicate_by_org_advt(
                db=db,
                organization=ad.organization,
                advt_no=ad.advt_no,
                exclude_ad_id=ad.id,
            )
            if dup_org_advt is not None and dup_org_advt.state in (
                AdState.POSTS_EXTRACTED.value,
                AdState.EVALUATED.value,
            ):
                canonical = merge_into_canonical_ad(db, duplicate_ad=ad, canonical_ad=dup_org_advt)
                if source_run is not None:
                    source_run.deduped_count = (source_run.deduped_count or 0) + 1
                if profile is not None:
                    for p_row in canonical.posts:
                        persist_or_update_evaluation(db, p_row, profile)
                db.flush()
                return canonical

            org_advt_key = build_org_advt_dedupe_key(ad.organization, ad.advt_no)
            if org_advt_key:
                ad.dedupe_key = org_advt_key

            # Clear any stale posts on retry before inserting fresh posts
            for stale_p in list(db.scalars(select(Post).where(Post.advertisement_id == ad.id)).all()):
                db.delete(stale_p)
            db.flush()

            created_posts: list[Post] = []
            for ep in extracted_posts:
                if not ep.apply_url and ad.apply_url:
                    ep.apply_url = ad.apply_url
                if not ep.organization and ad.organization:
                    ep.organization = ad.organization
                if not ep.advt_no and ad.advt_no:
                    ep.advt_no = ad.advt_no

                post_row = Post.from_extracted_post(ad.id, ep)
                db.add(post_row)
                db.flush()

                overview = generate_role_overview(ep, api_key=api_key)
                summary_row = AISummary(
                    post_id=post_row.id,
                    summary=overview.summary,
                    day_to_day_json=json.dumps(overview.day_to_day, ensure_ascii=False),
                    career_path=overview.career_path,
                    is_ai_generated=True,
                )
                db.add(summary_row)
                created_posts.append(post_row)

            db.flush()
            ad.record_transition(
                AdState.POSTS_EXTRACTED,
                note=f"Extracted {len(created_posts)} post(s)",
                posts_count=len(created_posts),
                organization=ad.organization,
                advt_no=ad.advt_no,
            )

            # 5. POSTS_EXTRACTED -> EVALUATED
            eval_profile = profile or get_active_or_default_profile(db)
            verdict_counts: dict[str, int] = {}
            if eval_profile is not None:
                for p_row in created_posts:
                    ev = persist_or_update_evaluation(db, p_row, eval_profile)
                    verdict_counts[ev.verdict] = verdict_counts.get(ev.verdict, 0) + 1

            ad.record_transition(
                AdState.EVALUATED,
                note=f"Evaluated {len(created_posts)} post(s)",
                posts_evaluated=len(created_posts),
                verdicts=verdict_counts,
            )
            db.flush()
            return ad

        except Exception as exc:
            logger.exception("Unexpected pipeline error processing advertisement %s", ad.id)
            ad.record_transition(
                AdState.FAILED,
                note=f"FAILED: Unexpected pipeline exception ({type(exc).__name__}: {exc})",
            )
            db.flush()
            return ad

    def execute_uploaded_pdf_run(
        self,
        db: Session,
        run_id: int,
        filename: str,
        pdf_bytes: bytes,
    ) -> Run:
        """Process a user-uploaded Employment News or official notification PDF as a Run."""
        _ensure_connectors_registered()
        run = db.get(Run, run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")

        run.status = RunStatus.RUNNING.value
        db.commit()

        profile = get_active_or_default_profile(db, run.profile_id)
        if profile is not None and run.profile_id is None:
            run.profile_id = profile.id
        api_key = get_configured_api_key(db)

        uploads_dir = DATA_DIR / "uploads" / f"run_{run.id}"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(filename or "uploaded_notification.pdf").name
        if not safe_name.lower().endswith(".pdf"):
            safe_name = f"{safe_name}.pdf"
        upload_path = uploads_dir / safe_name
        upload_path.write_bytes(pdf_bytes)

        # Locate pdf_watch Source row if seeded so SourceRun attaches cleanly for Coverage Proof UI
        pdf_source = db.scalars(
            select(Source).where(Source.key == "pdf_watch").limit(1)
        ).first()

        source_run: SourceRun | None = None
        if pdf_source is not None:
            source_run = SourceRun(
                run_id=run.id,
                source_id=pdf_source.id,
                source_key="pdf_watch",
                status=RunStatus.RUNNING.value,
                pages_walked=1,
            )
            source_run.set_boundary_proof(
                BoundaryProof(
                    reached=True,
                    stop_reason=f"Uploaded PDF processed ({safe_name})",
                    last_page=1,
                    oldest_item_date=run.date_from,
                    newest_item_date=run.date_to,
                )
            )
            db.add(source_run)
            db.flush()

        # Try splitting multi-ad Employment News PDF via pdf_watch connector if registered
        sightings: list[Sighting] = []
        try:
            pdf_conn = get_connector(
                "pdf_watch",
                config_dict={
                    "source_key": "pdf_watch",
                    "source_name": f"Uploaded PDF ({safe_name})",
                    "pdf_paths": [str(upload_path)],
                },
            )
            try:
                enum_res = pdf_conn.enumerate(
                    date_from=run.date_from,
                    date_to=run.date_to,
                )
                if enum_res.sightings:
                    sightings = enum_res.sightings
            finally:
                pdf_conn.close()
        except Exception:
            sightings = []

        if not sightings:
            sightings = [
                Sighting(
                    source_key="pdf_upload",
                    source_name=f"Uploaded PDF ({safe_name})",
                    listing_url=upload_path.resolve().as_uri(),
                    title=Path(safe_name).stem.replace("_", " ").replace("+", " "),
                    listed_date=run.date_to,
                    page_number=1,
                )
            ]

        for s in sightings:
            self.process_sighting(
                db=db,
                sighting=s,
                run_id=run.id,
                source_id=pdf_source.id if pdf_source is not None else None,
                source_run=source_run,
                profile=profile,
                api_key=api_key,
            )
            db.commit()

        if source_run is not None:
            self.auditor.audit_source_run(db, source_run, source=pdf_source)
        self.auditor.audit_run(db, run)
        db.commit()
        return run

    def retry_failed_for_run(self, db: Session, run_id: int) -> Run:
        """Retry all FAILED advertisements associated with `run_id` and re-audit completeness."""
        _ensure_connectors_registered()
        run = db.get(Run, run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")

        profile = get_active_or_default_profile(db, run.profile_id)
        api_key = get_configured_api_key(db)

        sighted_ad_ids = set(
            db.scalars(select(AdSighting.advertisement_id).where(AdSighting.run_id == run.id)).all()
        )
        direct_ad_ids = set(
            db.scalars(select(Advertisement.id).where(Advertisement.run_id == run.id)).all()
        )
        all_ad_ids = sorted(sighted_ad_ids | direct_ad_ids)

        failed_ads = [
            ad
            for aid in all_ad_ids
            if (ad := db.get(Advertisement, aid)) is not None
            and ad.state == AdState.FAILED.value
        ]

        for ad in failed_ads:
            first_sighting_row = db.scalars(
                select(AdSighting)
                .where(AdSighting.advertisement_id == ad.id)
                .order_by(AdSighting.id.asc())
                .limit(1)
            ).first()

            if first_sighting_row is not None:
                sighting = Sighting(
                    source_key=first_sighting_row.source_key or "retry",
                    source_name=first_sighting_row.source_name or "Retry",
                    listing_url=first_sighting_row.listing_url,
                    title=first_sighting_row.title or ad.title,
                    listed_date=first_sighting_row.listed_date,
                    page_number=first_sighting_row.page_number,
                    raw_snippet=first_sighting_row.raw_snippet,
                    direct_official_url=first_sighting_row.direct_official_url,
                )
                sr = (
                    db.get(SourceRun, first_sighting_row.source_run_id)
                    if first_sighting_row.source_run_id
                    else None
                )
                src_id = first_sighting_row.source_id
            else:
                sighting = Sighting(
                    source_key="retry",
                    source_name="Retry",
                    listing_url=ad.primary_listing_url or ad.official_pdf_url or ad.official_page_url or "",
                    title=ad.title,
                    page_number=1,
                )
                sr = None
                src_id = None

            self.process_sighting(
                db=db,
                sighting=sighting,
                run_id=run.id,
                source_id=src_id,
                source_run=sr,
                profile=profile,
                api_key=api_key,
                force_retry=True,
            )
            db.commit()

        for sr in db.scalars(select(SourceRun).where(SourceRun.run_id == run.id)).all():
            self.auditor.audit_source_run(db, sr)
        self.auditor.audit_run(db, run)
        db.commit()
        return run
