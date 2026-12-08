"""Jobs list, job detail, and live 3-mode eligibility preview REST endpoints (`/api/jobs`).

Pagination & Date Filtering Contract:
- `limit` (optional int >= 1) and `offset` (int >= 0, default 0):
  When `limit` is omitted (`None`), ALL matching jobs are returned with NO hidden
  server-side cap. When `limit` is provided, `items` contains the requested slice while
  `total` always reports the full count of matching jobs for the active `tab` (before
  `limit`/`offset` slicing), alongside `offset`, `limit`, and `has_more`.
- `date_from` / `date_to` (optional ISO `YYYY-MM-DD` dates) + `date_field` (`"listed"` | `"last_date"`):
  By default (`date_field="listed"`), filters jobs by their source listing date
  (`AdSighting.listed_date`, falling back to `Advertisement.discovered_at` first-seen date
  when a source listing had no explicit date). Setting `date_field="last_date"` filters by
  the post's extracted application closing date (`Post.last_date`).
"""

from __future__ import annotations

from datetime import date
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.cv_parser import choose_highest_degree
from app.ai.post_extractor import normalize_date_str
from app.ai.summariser import generate_role_overview
from app.api.runs import format_state_history
from app.connectors.base import parse_date_flexible
from app.db.database import get_db
from app.db.models import (
    AISummary,
    AdSighting,
    Advertisement,
    Evaluation,
    Post,
    Profile,
    Tracker,
)
from app.db.seed import seed_db
from app.eligibility.rules import canonicalize_degree
from app.pipeline.runner import (
    evaluate_post_for_profile,
    get_active_or_default_profile,
    get_configured_api_key,
    persist_or_update_evaluation,
)
from app.schemas import (
    AdState,
    EvaluationResult,
    MatchMode,
    ProfileWhatIWant,
    ProfileWhoIAm,
    Verdict,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class EvaluatePreviewPayload(BaseModel):
    profile_id: int | None = None
    mode: str = MatchMode.hybrid.value
    who_i_am: dict[str, Any] = Field(default_factory=dict)
    what_i_want: dict[str, Any] = Field(default_factory=dict)
    tab: str = "all"
    q: str | None = None
    source_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    date_field: str = "listed"
    limit: int | None = Field(default=None, ge=1)
    offset: int = Field(default=0, ge=0)


def _split_csv_list(values: list[str] | None) -> list[str] | None:
    """Normalize repeated OR comma-separated query params into a clean list."""
    if values is None:
        return None
    items: list[str] = []
    for raw in values:
        for part in str(raw).split(","):
            cleaned = part.strip()
            if cleaned and cleaned not in items:
                items.append(cleaned)
    return items


def _parse_post_date(raw_date_str: str | None) -> date | None:
    if not raw_date_str:
        return None
    iso = normalize_date_str(raw_date_str)
    return parse_date_flexible(iso or raw_date_str)


def _compute_days_left(last_date_str: str | None) -> int | None:
    parsed = _parse_post_date(last_date_str)
    if parsed is None:
        return None
    return (parsed - date.today()).days


def _resolve_listed_date(
    post: Post | None,
    ad: Advertisement | None,
    sightings: list[AdSighting],
) -> date | None:
    """Return latest explicit sighting listed_date, or fallback to first-seen date."""
    explicit_dates = [s.listed_date for s in sightings if s.listed_date is not None]
    if explicit_dates:
        return max(explicit_dates)
    if ad is not None and ad.discovered_at is not None:
        return ad.discovered_at.date()
    if post is not None and post.created_at is not None:
        return post.created_at.date()
    return None


def _ad_matches_listed_range(
    ad: Advertisement | None,
    sightings: list[AdSighting],
    date_from: date | None,
    date_to: date | None,
    fallback_dt: date | None = None,
) -> bool:
    if date_from is None and date_to is None:
        return True
    explicit_dates = [s.listed_date for s in sightings if s.listed_date is not None]
    if explicit_dates:
        return any(
            (date_from is None or d >= date_from) and (date_to is None or d <= date_to)
            for d in explicit_dates
        )
    seen_dt = (
        ad.discovered_at.date()
        if (ad is not None and ad.discovered_at is not None)
        else fallback_dt
    )
    if seen_dt is None:
        return False
    return (date_from is None or seen_dt >= date_from) and (
        date_to is None or seen_dt <= date_to
    )


def _post_matches_date_filter(
    post: Post,
    ad: Advertisement | None,
    sightings: list[AdSighting],
    date_from: date | None,
    date_to: date | None,
    date_field: str = "listed",
) -> bool:
    if date_from is None and date_to is None:
        return True
    norm_field = (date_field or "listed").strip().lower()
    if norm_field in ("last_date", "deadline", "closing_date"):
        closing_dt = _parse_post_date(post.last_date)
        if closing_dt is None:
            return False
        return (date_from is None or closing_dt >= date_from) and (
            date_to is None or closing_dt <= date_to
        )
    fallback_dt = post.created_at.date() if post.created_at is not None else None
    return _ad_matches_listed_range(ad, sightings, date_from, date_to, fallback_dt=fallback_dt)


def _matches_search_query(post: Post, ad: Advertisement | None, q: str | None) -> bool:
    if not q or not q.strip():
        return True
    needle = q.strip().lower()
    haystack = " ".join(
        filter(
            None,
            [
                post.post_title,
                post.organization,
                post.advt_no,
                post.location,
                post.pay_level,
                post.raw_eligibility_text,
                ad.title if ad else "",
            ],
        )
    ).lower()
    return all(tok in haystack for tok in needle.split())


def _build_jobs_list_response(
    db: Session,
    *,
    tab: str,
    profile: Profile | None,
    eff_mode: str,
    use_dynamic_eval: bool,
    cv_who: ProfileWhoIAm | None,
    manual_who: ProfileWhoIAm | dict[str, Any] | None,
    what_want: ProfileWhatIWant | dict[str, Any] | None,
    q: str | None = None,
    source_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    date_field: str = "listed",
    limit: int | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    posts = list(db.scalars(select(Post).order_by(Post.id.desc())).all())

    # Pre-load advertisements, sightings, and tracker statuses in bulk (no hidden row cap)
    ad_ids = sorted({p.advertisement_id for p in posts})
    ads_by_id: dict[int, Advertisement] = {}
    sightings_by_ad: dict[int, list[AdSighting]] = {}
    if ad_ids:
        for a in db.scalars(select(Advertisement).where(Advertisement.id.in_(ad_ids))).all():
            ads_by_id[a.id] = a
        for s in db.scalars(
            select(AdSighting)
            .where(AdSighting.advertisement_id.in_(ad_ids))
            .order_by(AdSighting.id.asc())
        ).all():
            sightings_by_ad.setdefault(s.advertisement_id, []).append(s)

    post_ids = [p.id for p in posts]
    tracker_by_post: dict[int, Tracker] = {}
    if post_ids:
        for tr in db.scalars(select(Tracker).where(Tracker.post_id.in_(post_ids))).all():
            tracker_by_post[tr.post_id] = tr

    cached_evals: dict[int, Evaluation] = {}
    if not use_dynamic_eval and profile is not None and post_ids:
        for ev in db.scalars(
            select(Evaluation).where(
                Evaluation.post_id.in_(post_ids),
                Evaluation.profile_id == profile.id,
                Evaluation.mode == eff_mode,
            )
        ).all():
            cached_evals[ev.post_id] = ev

    # Count failed ads (filtered by source_id and optional date range)
    failed_ads = list(
        db.scalars(
            select(Advertisement).where(Advertisement.state == AdState.FAILED.value)
        ).all()
    )
    if failed_ads:
        failed_ad_ids = [fa.id for fa in failed_ads]
        failed_sightings_map: dict[int, list[AdSighting]] = {}
        for fs in db.scalars(
            select(AdSighting).where(AdSighting.advertisement_id.in_(failed_ad_ids))
        ).all():
            failed_sightings_map.setdefault(fs.advertisement_id, []).append(fs)

        failed_ads_count = 0
        for fa in failed_ads:
            f_sights = failed_sightings_map.get(fa.id, [])
            if source_id is not None and not any(s.source_id == source_id for s in f_sights):
                continue
            if (date_from is not None or date_to is not None) and not _ad_matches_listed_range(
                fa, f_sights, date_from, date_to
            ):
                continue
            failed_ads_count += 1
    else:
        failed_ads_count = 0

    all_evaluated_items: list[dict[str, Any]] = []
    cache_dirty = False

    for post in posts:
        ad = ads_by_id.get(post.advertisement_id)
        ad_sightings = sightings_by_ad.get(post.advertisement_id, [])

        if source_id is not None:
            if not any(s.source_id == source_id for s in ad_sightings):
                continue

        if not _post_matches_date_filter(
            post=post,
            ad=ad,
            sightings=ad_sightings,
            date_from=date_from,
            date_to=date_to,
            date_field=date_field,
        ):
            continue

        if not _matches_search_query(post, ad, q):
            continue

        if not use_dynamic_eval and profile is not None:
            ev_row = cached_evals.get(post.id)
            if ev_row is None:
                ev_row = persist_or_update_evaluation(db, post, profile, mode=eff_mode)
                cached_evals[post.id] = ev_row
                cache_dirty = True
            verdict_val = ev_row.verdict
            verdict_summary = ev_row.summary
        else:
            eval_res: EvaluationResult = evaluate_post_for_profile(
                extracted_post=post.to_extracted_post(),
                mode=eff_mode,
                cv_who_i_am=cv_who,
                manual_who_i_am=manual_who,
                what_i_want=what_want,
            )
            verdict_val = eval_res.verdict.value
            verdict_summary = eval_res.summary

        sources_seen: list[str] = []
        for s in ad_sightings:
            label = s.source_name or s.source_key
            if label and label not in sources_seen:
                sources_seen.append(label)

        tr_row = tracker_by_post.get(post.id)
        tr_status = (tr_row.status if tr_row is not None else "none") or "none"
        listed_dt = _resolve_listed_date(post, ad, ad_sightings)

        all_evaluated_items.append(
            {
                "id": post.id,
                "advertisement_id": post.advertisement_id,
                "post_title": post.post_title,
                "organization": post.organization or (ad.organization if ad else "") or "",
                "advt_no": post.advt_no or (ad.advt_no if ad else None),
                "pay_level": post.pay_level,
                "start_date": post.start_date,
                "last_date": post.last_date,
                "listed_date": listed_dt.isoformat() if listed_dt is not None else None,
                "days_left": _compute_days_left(post.last_date),
                "vacancies_total": post.vacancies_total,
                "verdict": verdict_val,
                "verdict_summary": verdict_summary,
                "official_pdf_url": ad.official_pdf_url if ad else None,
                "official_page_url": ad.official_page_url if ad else None,
                "local_pdf_url": (
                    f"/api/artifacts/{ad.doc_sha256}" if (ad and ad.doc_sha256) else None
                ),
                "apply_url": post.apply_url or (ad.apply_url if ad else None),
                "sources_seen": sources_seen,
                "tracker_status": tr_status,
                "ad_state": ad.state if ad else AdState.EVALUATED.value,
            }
        )

    if cache_dirty:
        db.commit()

    # Sort ELIGIBLE -> NEEDS_CHECK -> NOT_ELIGIBLE, then newest id
    verdict_order = {
        Verdict.ELIGIBLE.value: 0,
        Verdict.NEEDS_CHECK.value: 1,
        Verdict.NOT_ELIGIBLE.value: 2,
    }
    all_evaluated_items.sort(key=lambda it: (verdict_order.get(it["verdict"], 9), -it["id"]))

    counts = {
        "eligible": sum(1 for it in all_evaluated_items if it["verdict"] == Verdict.ELIGIBLE.value),
        "needs_check": sum(
            1 for it in all_evaluated_items if it["verdict"] == Verdict.NEEDS_CHECK.value
        ),
        "all": len(all_evaluated_items),
        "saved": sum(
            1 for it in all_evaluated_items if it["tracker_status"] in ("saved", "applied")
        ),
        "failed_ads": failed_ads_count,
    }

    norm_tab = (tab or "all").strip().lower()
    if norm_tab == "eligible":
        filtered_items = [it for it in all_evaluated_items if it["verdict"] == Verdict.ELIGIBLE.value]
    elif norm_tab == "needs_check":
        filtered_items = [
            it for it in all_evaluated_items if it["verdict"] == Verdict.NEEDS_CHECK.value
        ]
    elif norm_tab == "saved":
        filtered_items = [
            it for it in all_evaluated_items if it["tracker_status"] in ("saved", "applied")
        ]
    elif norm_tab == "not_eligible":
        filtered_items = [
            it for it in all_evaluated_items if it["verdict"] == Verdict.NOT_ELIGIBLE.value
        ]
    else:
        filtered_items = all_evaluated_items

    total_matching = len(filtered_items)
    safe_offset = max(0, int(offset or 0))
    if limit is not None:
        paged_items = filtered_items[safe_offset : safe_offset + int(limit)]
    elif safe_offset > 0:
        paged_items = filtered_items[safe_offset:]
    else:
        paged_items = filtered_items

    has_more = (safe_offset + len(paged_items)) < total_matching

    return {
        "items": paged_items,
        "total": total_matching,
        "offset": safe_offset,
        "limit": limit,
        "has_more": has_more,
        "counts": counts,
    }


@router.get("")
def list_jobs(
    tab: str = Query(default="all"),
    profile_id: int | None = Query(default=None),
    mode: str | None = Query(default=None),
    q: str | None = Query(default=None),
    source_id: int | None = Query(default=None),
    date_from: date | None = Query(
        default=None,
        description="Optional inclusive start date (YYYY-MM-DD) filtered against `date_field` (default: listed/first-seen date).",
    ),
    date_to: date | None = Query(
        default=None,
        description="Optional inclusive end date (YYYY-MM-DD) filtered against `date_field` (default: listed/first-seen date).",
    ),
    date_field: str = Query(
        default="listed",
        description="Which date field `date_from`/`date_to` filter on: 'listed' (sighting listed_date, falling back to first-seen date) or 'last_date' (application closing deadline).",
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        description="Optional page size for infinite scroll. When omitted, all matching jobs are returned with no server-side cap.",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        description="Zero-based item offset into the matching job list.",
    ),
    degrees: list[str] | None = Query(default=None),
    subjects: list[str] | None = Query(default=None),
    marks_percent: float | None = Query(default=None),
    exams: list[str] | None = Query(default=None),
    has_phd: bool | None = Query(default=None),
    experience_years: float | None = Query(default=None),
    age_years: int | None = Query(default=None),
    category: str | None = Query(default=None),
    is_pwbd: bool | None = Query(default=None),
    job_types: list[str] | None = Query(default=None),
    preferred_states: list[str] | None = Query(default=None),
    min_pay_level: int | None = Query(default=None),
    keywords: list[str] | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if db.scalars(select(Profile.id).limit(1)).first() is None:
        seed_db(db)

    profile = get_active_or_default_profile(db, profile_id)
    eff_mode = (mode or (profile.mode if profile is not None else MatchMode.hybrid.value)).strip().lower()
    if eff_mode not in ("cv_only", "manual_only", "hybrid"):
        eff_mode = MatchMode.hybrid.value

    parsed_degrees = _split_csv_list(degrees)
    parsed_subjects = _split_csv_list(subjects)
    parsed_exams = _split_csv_list(exams)
    parsed_job_types = _split_csv_list(job_types)
    parsed_states = _split_csv_list(preferred_states)
    parsed_keywords = _split_csv_list(keywords)

    has_overrides = any(
        val is not None
        for val in (
            parsed_degrees,
            parsed_subjects,
            marks_percent,
            parsed_exams,
            has_phd,
            experience_years,
            age_years,
            category,
            is_pwbd,
            parsed_job_types,
            parsed_states,
            min_pay_level,
            parsed_keywords,
        )
    )

    cv_who = profile.get_cv_who_i_am() if profile is not None else None
    base_manual_dict = (
        profile.get_who_i_am().model_dump() if profile is not None else ProfileWhoIAm().model_dump()
    )
    base_want_dict = (
        profile.get_what_i_want().model_dump()
        if profile is not None
        else ProfileWhatIWant().model_dump()
    )

    if has_overrides:
        override_who: dict[str, Any] = (
            {} if (eff_mode == "manual_only" and profile is None) else dict(base_manual_dict)
        )
        if parsed_degrees is not None:
            override_who["degrees"] = parsed_degrees
            norm_degs = [canonicalize_degree(d) for d in parsed_degrees if canonicalize_degree(d)]
            if norm_degs:
                override_who["highest_degree"] = choose_highest_degree(norm_degs)
        if parsed_subjects is not None:
            override_who["subjects"] = parsed_subjects
        if marks_percent is not None:
            override_who["marks_percent"] = marks_percent
        if parsed_exams is not None:
            override_who["exams"] = parsed_exams
        if has_phd is not None:
            override_who["has_phd"] = has_phd
        if experience_years is not None:
            override_who["experience_years"] = experience_years
        if age_years is not None:
            override_who["age_years"] = age_years
        if category is not None:
            override_who["category"] = category.strip().upper()
        if is_pwbd is not None:
            override_who["is_pwbd"] = is_pwbd

        override_want = dict(base_want_dict)
        if parsed_job_types is not None:
            override_want["job_types"] = parsed_job_types
        if parsed_states is not None:
            override_want["preferred_states"] = parsed_states
        if min_pay_level is not None:
            override_want["min_pay_level"] = min_pay_level
        if parsed_keywords is not None:
            override_want["keywords"] = parsed_keywords

        return _build_jobs_list_response(
            db,
            tab=tab,
            profile=profile,
            eff_mode=eff_mode,
            use_dynamic_eval=True,
            cv_who=cv_who,
            manual_who=override_who,
            what_want=override_want,
            q=q,
            source_id=source_id,
            date_from=date_from,
            date_to=date_to,
            date_field=date_field,
            limit=limit,
            offset=offset,
        )

    return _build_jobs_list_response(
        db,
        tab=tab,
        profile=profile,
        eff_mode=eff_mode,
        use_dynamic_eval=False,
        cv_who=cv_who,
        manual_who=profile.get_who_i_am() if profile else ProfileWhoIAm(),
        what_want=profile.get_what_i_want() if profile else ProfileWhatIWant(),
        q=q,
        source_id=source_id,
        date_from=date_from,
        date_to=date_to,
        date_field=date_field,
        limit=limit,
        offset=offset,
    )


@router.post("/evaluate-preview")
def evaluate_preview(
    payload: EvaluatePreviewPayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = get_active_or_default_profile(db, payload.profile_id)
    eff_mode = (payload.mode or MatchMode.hybrid.value).strip().lower()
    if eff_mode not in ("cv_only", "manual_only", "hybrid"):
        eff_mode = MatchMode.hybrid.value

    cv_who = profile.get_cv_who_i_am() if profile is not None else None

    if eff_mode == "manual_only":
        base_who = (
            profile.get_who_i_am().model_dump()
            if (profile is not None and not payload.who_i_am)
            else {}
        )
        merged_manual: dict[str, Any] = {
            **base_who,
            **{k: v for k, v in (payload.who_i_am or {}).items() if v is not None},
        }
    else:
        base_who = (
            profile.get_who_i_am().model_dump()
            if profile is not None
            else ProfileWhoIAm().model_dump()
        )
        merged_manual = {
            **base_who,
            **{k: v for k, v in (payload.who_i_am or {}).items() if v is not None},
        }

    if "degrees" in (payload.who_i_am or {}) and "highest_degree" not in (payload.who_i_am or {}):
        degs = merged_manual.get("degrees") or []
        norm_degs = [canonicalize_degree(d) for d in degs if canonicalize_degree(d)]
        if norm_degs:
            merged_manual["highest_degree"] = choose_highest_degree(norm_degs)

    base_want = (
        profile.get_what_i_want().model_dump()
        if profile is not None
        else ProfileWhatIWant().model_dump()
    )
    merged_want = {
        **base_want,
        **{k: v for k, v in (payload.what_i_want or {}).items() if v is not None},
    }

    return _build_jobs_list_response(
        db,
        tab=payload.tab,
        profile=profile,
        eff_mode=eff_mode,
        use_dynamic_eval=True,
        cv_who=cv_who,
        manual_who=merged_manual,
        what_want=merged_want,
        q=payload.q,
        source_id=payload.source_id,
        date_from=payload.date_from,
        date_to=payload.date_to,
        date_field=payload.date_field,
        limit=payload.limit,
        offset=payload.offset,
    )


@router.get("/{post_id}")
def get_job_detail(
    post_id: int,
    profile_id: int | None = Query(default=None),
    mode: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail=f"Job post {post_id} not found")

    if db.scalars(select(Profile.id).limit(1)).first() is None:
        seed_db(db)

    ad = db.get(Advertisement, post.advertisement_id)
    profile = get_active_or_default_profile(db, profile_id)
    eff_mode = (mode or (profile.mode if profile is not None else MatchMode.hybrid.value)).strip().lower()
    if eff_mode not in ("cv_only", "manual_only", "hybrid"):
        eff_mode = MatchMode.hybrid.value

    if profile is not None:
        ev_row = db.scalars(
            select(Evaluation)
            .where(
                Evaluation.post_id == post.id,
                Evaluation.profile_id == profile.id,
                Evaluation.mode == eff_mode,
            )
            .limit(1)
        ).first()
        if ev_row is None:
            ev_row = persist_or_update_evaluation(db, post, profile, mode=eff_mode)
            db.commit()
        eval_result = ev_row.to_evaluation_result()
    else:
        eval_result = evaluate_post_for_profile(
            extracted_post=post.to_extracted_post(),
            mode=eff_mode,
        )

    # Ensure AI Role Overview exists (generate and cache on demand if absent)
    ep = post.to_extracted_post()
    ai_summary_row = post.ai_summary
    if ai_summary_row is None:
        overview = generate_role_overview(ep, api_key=get_configured_api_key(db))
        ai_summary_row = AISummary(
            post_id=post.id,
            summary=overview.summary,
            day_to_day_json=json.dumps(overview.day_to_day, ensure_ascii=False),
            career_path=overview.career_path,
            is_ai_generated=True,
        )
        db.add(ai_summary_row)
        db.commit()
        db.refresh(ai_summary_row)
    role_overview = ai_summary_row.to_role_overview()

    sighting_rows = list(
        db.scalars(
            select(AdSighting)
            .where(AdSighting.advertisement_id == post.advertisement_id)
            .order_by(AdSighting.id.asc())
        ).all()
    )
    sources_seen: list[str] = []
    sightings_serialized: list[dict[str, Any]] = []
    for s in sighting_rows:
        label = s.source_name or s.source_key
        if label and label not in sources_seen:
            sources_seen.append(label)
        sightings_serialized.append(
            {
                "source_key": s.source_key,
                "source_name": s.source_name or s.source_key,
                "listing_url": s.listing_url,
                "listed_date": s.listed_date.isoformat() if s.listed_date else None,
            }
        )

    tracker_row = db.scalars(
        select(Tracker).where(Tracker.post_id == post.id).order_by(Tracker.id.desc()).limit(1)
    ).first()
    tr_status = (tracker_row.status if tracker_row is not None else "none") or "none"
    tr_notes = tracker_row.notes if tracker_row is not None else ""
    listed_dt = _resolve_listed_date(post, ad, sighting_rows)

    return {
        "id": post.id,
        "advertisement_id": post.advertisement_id,
        "post_title": post.post_title,
        "organization": post.organization or (ad.organization if ad else "") or "",
        "advt_no": post.advt_no or (ad.advt_no if ad else None),
        "pay_level": post.pay_level,
        "start_date": post.start_date,
        "last_date": post.last_date,
        "listed_date": listed_dt.isoformat() if listed_dt is not None else None,
        "days_left": _compute_days_left(post.last_date),
        "vacancies_total": post.vacancies_total,
        "vacancies_breakdown": ep.vacancies_breakdown,
        "age_limit": post.age_limit,
        "fee": post.fee,
        "selection_process": post.selection_process,
        "location": post.location,
        "raw_eligibility_text": post.raw_eligibility_text,
        "evidence_quotes": ep.evidence_quotes,
        "verdict": eval_result.verdict.value,
        "verdict_summary": eval_result.summary,
        "checklist": [c.model_dump() for c in eval_result.checklist],
        "ai_overview": role_overview.model_dump(),
        "official_pdf_url": ad.official_pdf_url if ad else None,
        "official_page_url": ad.official_page_url if ad else None,
        "local_pdf_url": f"/api/artifacts/{ad.doc_sha256}" if (ad and ad.doc_sha256) else None,
        "apply_url": post.apply_url or (ad.apply_url if ad else None),
        "sources_seen": sources_seen,
        "sightings": sightings_serialized,
        "tracker_status": tr_status,
        "tracker": {
            "status": tr_status,
            "notes": tr_notes,
            "updated_at": (
                tracker_row.updated_at.isoformat()
                if (tracker_row is not None and tracker_row.updated_at)
                else None
            ),
        },
        "ad_state": ad.state if ad else AdState.EVALUATED.value,
        "state_history": format_state_history(ad.get_state_history() if ad else []),
    }
