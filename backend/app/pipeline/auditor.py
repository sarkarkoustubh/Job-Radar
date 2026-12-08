"""Mathematical completeness and scraper-health auditor for Job Radar runs.

Enforces per-website and overall scan completeness:
1. Boundary proof reached (`boundary_proof.reached == True`) and zero pagination gaps (`len(page_gaps) == 0`).
2. Strict advertisement accounting (`discovered_count == evaluated_count + failed_count`, 0 unaccounted).
3. Zero unresolved `FAILED` ads and zero enumeration errors required for `COMPLETE` status
   (`FAILED` ads mark coverage < 100% and `INCOMPLETE` until retried/resolved).
4. Scraper-health drop-to-zero alert when a source returns 0 listings vs positive historical baseline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AdSighting, Advertisement, Evaluation, Post, Run, Source, SourceRun, utcnow
from app.schemas import AdState, BoundaryProof, RunStatus, Verdict


@dataclass
class SourceAuditReport:
    """Computed completeness audit report for a single SourceRun."""

    source_run_id: int
    source_key: str
    status: RunStatus
    boundary_reached: bool
    page_gaps: list[int]
    discovered_count: int
    evaluated_count: int
    failed_count: int
    unprocessed_count: int
    coverage_percent: float
    health_alert: str | None = None
    reasons: list[str] = field(default_factory=list)


class CompletenessAuditor:
    """Audits SourceRun and Run completeness and updates historical scraper health baselines."""

    def audit_source_run(
        self,
        db: Session,
        source_run: SourceRun,
        source: Source | None = None,
    ) -> SourceAuditReport:
        """Verify boundary proof, page gaps, ad state accounting, coverage %, and scraper health."""
        bp: BoundaryProof = source_run.get_boundary_proof()
        enum_errors: list[str] = source_run.get_errors()
        reasons: list[str] = []

        # Collect distinct advertisements sighted during this SourceRun
        sightings = list(
            db.scalars(
                select(AdSighting).where(AdSighting.source_run_id == source_run.id)
            ).all()
        )
        ad_ids = sorted({s.advertisement_id for s in sightings})
        ads = [db.get(Advertisement, aid) for aid in ad_ids]
        valid_ads = [a for a in ads if a is not None]

        discovered_count = len(valid_ads)
        evaluated_count = sum(1 for a in valid_ads if a.state == AdState.EVALUATED.value)
        failed_count = sum(1 for a in valid_ads if a.state == AdState.FAILED.value)
        unprocessed_count = discovered_count - (evaluated_count + failed_count)

        # Check pagination & boundary conditions
        if enum_errors:
            reasons.append(f"Connector reported {len(enum_errors)} enumeration error(s): {enum_errors[0]}")
        if bp.page_gaps:
            reasons.append(f"Pagination gap(s) on page(s): {bp.page_gaps}")
        if not bp.reached:
            reasons.append(
                f"Date-range lower boundary not proven ({bp.stop_reason or 'boundary_proof.reached=False'})"
            )

        # Check strict ad state accounting
        if unprocessed_count != 0:
            reasons.append(
                f"{unprocessed_count} advertisement(s) did not reach a terminal state (EVALUATED or FAILED)"
            )
        if failed_count > 0:
            reasons.append(f"{failed_count} advertisement(s) in FAILED state require retry/attention")

        # Coverage math: evaluated / discovered (100% if 0 discovered AND boundary cleanly proven)
        if discovered_count > 0:
            coverage_pct = round(100.0 * evaluated_count / discovered_count, 2)
        else:
            coverage_pct = 100.0 if (bp.reached and not bp.page_gaps and not enum_errors) else 0.0

        is_complete = (
            bp.reached
            and len(bp.page_gaps) == 0
            and len(enum_errors) == 0
            and unprocessed_count == 0
            and failed_count == 0
            and discovered_count == evaluated_count + failed_count
        )
        final_status = RunStatus.COMPLETE if is_complete else RunStatus.INCOMPLETE

        # Scraper-health drop-to-zero detection vs historical baseline
        src = source or db.get(Source, source_run.source_id)
        health_alert: str | None = None
        if src is not None:
            prior_counts = list(
                db.scalars(
                    select(SourceRun.discovered_count)
                    .where(
                        SourceRun.source_id == src.id,
                        SourceRun.id != source_run.id,
                        SourceRun.discovered_count > 0,
                    )
                    .order_by(SourceRun.id.desc())
                    .limit(5)
                ).all()
            )
            historical_baseline = src.baseline_count or (
                int(round(sum(prior_counts) / len(prior_counts))) if prior_counts else 0
            )

            if discovered_count == 0 and historical_baseline > 0:
                health_alert = (
                    f"Health alert: {src.name} returned 0 listings (historical baseline: ~{historical_baseline}). "
                    "Site layout or availability may have changed."
                )
            elif enum_errors:
                health_alert = f"Health alert: {src.name} encountered crawl error: {enum_errors[0]}"

            # Update Source rolling baseline & health columns
            if discovered_count > 0:
                if src.baseline_count and src.baseline_count > 0:
                    src.baseline_count = max(1, int(round(0.7 * src.baseline_count + 0.3 * discovered_count)))
                else:
                    src.baseline_count = discovered_count
            src.last_run_at = utcnow()
            src.last_status = final_status.value
            src.health_alert = health_alert

        # Persist audited metrics onto SourceRun
        source_run.discovered_count = discovered_count
        source_run.evaluated_count = evaluated_count
        source_run.failed_count = failed_count
        source_run.coverage_percent = coverage_pct
        source_run.status = final_status.value
        source_run.health_alert = health_alert
        if reasons and set(reasons) - set(enum_errors):
            merged_errors = list(enum_errors)
            for r in reasons:
                if r not in merged_errors:
                    merged_errors.append(r)
            source_run.errors_json = json.dumps(merged_errors, ensure_ascii=False)
        source_run.finished_at = utcnow()
        db.flush()

        return SourceAuditReport(
            source_run_id=source_run.id,
            source_key=source_run.source_key,
            status=final_status,
            boundary_reached=bp.reached,
            page_gaps=list(bp.page_gaps),
            discovered_count=discovered_count,
            evaluated_count=evaluated_count,
            failed_count=failed_count,
            unprocessed_count=unprocessed_count,
            coverage_percent=coverage_pct,
            health_alert=health_alert,
            reasons=reasons,
        )

    def audit_run(self, db: Session, run: Run) -> Run:
        """Aggregate all SourceRuns and unique Advertisements for a Run and set COMPLETE/INCOMPLETE."""
        source_runs = list(
            db.scalars(
                select(SourceRun).where(SourceRun.run_id == run.id).order_by(SourceRun.id.asc())
            ).all()
        )

        # Unique advertisements sighted in this run (or directly attached via run_id for uploaded PDFs)
        sighted_ad_ids = set(
            db.scalars(select(AdSighting.advertisement_id).where(AdSighting.run_id == run.id)).all()
        )
        direct_ad_ids = set(
            db.scalars(select(Advertisement.id).where(Advertisement.run_id == run.id)).all()
        )
        all_ad_ids = sorted(sighted_ad_ids | direct_ad_ids)
        ads = [a for aid in all_ad_ids if (a := db.get(Advertisement, aid)) is not None]

        discovered_total = len(ads)
        evaluated_total = sum(1 for a in ads if a.state == AdState.EVALUATED.value)
        failed_total = sum(1 for a in ads if a.state == AdState.FAILED.value)
        unprocessed_total = discovered_total - (evaluated_total + failed_total)

        # Count eligible & needs_check posts evaluated for the run's profile
        eligible_count = 0
        needs_check_count = 0
        if all_ad_ids:
            post_ids = list(
                db.scalars(select(Post.id).where(Post.advertisement_id.in_(all_ad_ids))).all()
            )
            if post_ids:
                eval_stmt = select(Evaluation).where(Evaluation.post_id.in_(post_ids))
                if run.profile_id is not None:
                    eval_stmt = eval_stmt.where(Evaluation.profile_id == run.profile_id)
                seen_post_verdict: dict[int, str] = {}
                for ev in db.scalars(eval_stmt).all():
                    seen_post_verdict[ev.post_id] = ev.verdict
                eligible_count = sum(
                    1 for v in seen_post_verdict.values() if v == Verdict.ELIGIBLE.value
                )
                needs_check_count = sum(
                    1 for v in seen_post_verdict.values() if v == Verdict.NEEDS_CHECK.value
                )

        if discovered_total > 0:
            coverage_pct = round(100.0 * evaluated_total / discovered_total, 2)
        else:
            all_sr_complete = bool(source_runs) and all(
                sr.status == RunStatus.COMPLETE.value for sr in source_runs
            )
            coverage_pct = 100.0 if all_sr_complete else 0.0

        sources_completed = sum(
            1 for sr in source_runs if sr.status == RunStatus.COMPLETE.value
        )
        all_sources_ok = (len(source_runs) == 0 and run.trigger == "pdf_upload") or (
            len(source_runs) > 0
            and all(sr.status == RunStatus.COMPLETE.value for sr in source_runs)
        )

        run_complete = (
            all_sources_ok
            and unprocessed_total == 0
            and failed_total == 0
            and discovered_total == evaluated_total + failed_total
        )

        run.sources_total = len(source_runs)
        run.sources_completed = sources_completed
        run.discovered_count = discovered_total
        run.evaluated_count = evaluated_total
        run.failed_count = failed_total
        run.eligible_count = eligible_count
        run.needs_check_count = needs_check_count
        run.coverage_percent = coverage_pct
        run.status = RunStatus.COMPLETE.value if run_complete else RunStatus.INCOMPLETE.value

        if not run_complete:
            summary_parts: list[str] = []
            incomplete_srs = [sr.source_key for sr in source_runs if sr.status != RunStatus.COMPLETE.value]
            if incomplete_srs:
                summary_parts.append(f"Incomplete sources: {', '.join(incomplete_srs)}")
            if failed_total > 0:
                summary_parts.append(f"{failed_total} failed advertisement(s)")
            if unprocessed_total > 0:
                summary_parts.append(f"{unprocessed_total} unprocessed advertisement(s)")
            run.error_summary = "; ".join(summary_parts) if summary_parts else "Run incomplete"
        else:
            run.error_summary = None

        run.finished_at = utcnow()
        db.flush()
        return run
