"""Scan runs, PDF upload runs, retry-failed, and coverage ledger REST endpoints (`/api/runs`)."""

from __future__ import annotations

from datetime import date
import json
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import AdSighting, Advertisement, Post, Run, Source, SourceRun
from app.db.seed import seed_db
from app.pipeline.runner import PipelineRunner, get_active_or_default_profile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/runs", tags=["runs"])


class RunStartPayload(BaseModel):
    date_from: date
    date_to: date
    source_ids: list[int] = Field(default_factory=list)
    profile_id: int | None = None
    sync: bool = False


def format_state_history(raw_history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Format state history entries with both `timestamp`/`note` and frontend `at`/`detail`/`evidence` keys."""
    formatted: list[dict[str, Any]] = []
    for entry in raw_history:
        ts = entry.get("timestamp") or entry.get("at")
        note = entry.get("note") or entry.get("detail") or ""
        evidence = {
            k: v
            for k, v in entry.items()
            if k not in ("state", "timestamp", "at", "note", "detail", "evidence")
        }
        if "evidence" in entry and isinstance(entry["evidence"], dict):
            evidence.update(entry["evidence"])
        formatted.append(
            {
                "state": entry.get("state", ""),
                "timestamp": ts,
                "at": ts,
                "note": note,
                "detail": note,
                "evidence": evidence,
            }
        )
    return formatted


def serialize_source_run(db: Session, sr: SourceRun) -> dict[str, Any]:
    src = db.get(Source, sr.source_id)
    bp = sr.get_boundary_proof()
    return {
        "id": sr.id,
        "run_id": sr.run_id,
        "source_id": sr.source_id,
        "source_key": sr.source_key,
        "source_name": src.name if src is not None else sr.source_key,
        "status": sr.status,
        "pages_walked": sr.pages_walked,
        "boundary_reached": sr.boundary_reached,
        "boundary_proof": bp.model_dump(mode="json"),
        "discovered_count": sr.discovered_count,
        "evaluated_count": sr.evaluated_count,
        "failed_count": sr.failed_count,
        "deduped_count": sr.deduped_count,
        "relist_diff_count": sr.relist_diff_count,
        "coverage_percent": sr.coverage_percent,
        "health_alert": sr.health_alert,
        "errors": sr.get_errors(),
        "started_at": sr.started_at.isoformat() if sr.started_at else None,
        "finished_at": sr.finished_at.isoformat() if sr.finished_at else None,
    }


def serialize_run(db: Session, run: Run, include_source_runs: bool = True) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": run.id,
        "profile_id": run.profile_id,
        "date_from": run.date_from.isoformat(),
        "date_to": run.date_to.isoformat(),
        "status": run.status,
        "trigger": run.trigger,
        "sources_total": run.sources_total,
        "sources_completed": run.sources_completed,
        "discovered_count": run.discovered_count,
        "evaluated_count": run.evaluated_count,
        "failed_count": run.failed_count,
        # Aliases expected by frontend RunSummary interface
        "total_discovered": run.discovered_count,
        "total_evaluated": run.evaluated_count,
        "total_failed": run.failed_count,
        "eligible_count": run.eligible_count,
        "needs_check_count": run.needs_check_count,
        "coverage_percent": run.coverage_percent,
        "error_summary": run.error_summary,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }
    if include_source_runs:
        srs = list(
            db.scalars(
                select(SourceRun).where(SourceRun.run_id == run.id).order_by(SourceRun.id.asc())
            ).all()
        )
        payload["source_runs"] = [serialize_source_run(db, sr) for sr in srs]
    return payload


def serialize_ad_ledger_item(db: Session, ad: Advertisement) -> dict[str, Any]:
    sightings = list(
        db.scalars(
            select(AdSighting)
            .where(AdSighting.advertisement_id == ad.id)
            .order_by(AdSighting.id.asc())
        ).all()
    )
    sources_seen: list[str] = []
    for s in sightings:
        label = s.source_name or s.source_key
        if label and label not in sources_seen:
            sources_seen.append(label)

    posts = list(
        db.scalars(select(Post).where(Post.advertisement_id == ad.id).order_by(Post.id.asc())).all()
    )
    return {
        "id": ad.id,
        "title": ad.title,
        "organization": ad.organization,
        "advt_no": ad.advt_no,
        "state": ad.state,
        "failure_reason": ad.failure_reason,
        "primary_listing_url": ad.primary_listing_url,
        "official_pdf_url": ad.official_pdf_url,
        "official_page_url": ad.official_page_url,
        "apply_url": ad.apply_url,
        "local_pdf_url": f"/api/artifacts/{ad.doc_sha256}" if ad.doc_sha256 else None,
        "doc_sha256": ad.doc_sha256,
        "http_status": ad.http_status,
        "page_count": ad.page_count,
        "chars_extracted": ad.chars_extracted,
        "ocr_used": ad.ocr_used,
        "retry_count": ad.retry_count,
        "sources_seen": sources_seen,
        "posts_count": len(posts),
        "post_ids": [p.id for p in posts],
        "state_history": format_state_history(ad.get_state_history()),
    }


def _execute_run_in_background(run_id: int, bind: Any) -> None:
    with Session(bind=bind, expire_on_commit=False) as task_db:
        try:
            PipelineRunner().execute_run(task_db, run_id)
        except Exception as exc:
            logger.exception("Background run %s failed unexpectedly", run_id)
            run = task_db.get(Run, run_id)
            if run is not None:
                run.status = "FAILED"
                run.error_summary = f"{type(exc).__name__}: {exc}"
                task_db.commit()


@router.get("")
def list_runs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    runs = list(db.scalars(select(Run).order_by(Run.id.desc()).limit(50)).all())
    return [serialize_run(db, r, include_source_runs=True) for r in runs]


@router.get("/{run_id}")
def get_run_detail(run_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    srs = list(
        db.scalars(
            select(SourceRun).where(SourceRun.run_id == run.id).order_by(SourceRun.id.asc())
        ).all()
    )

    sighted_ad_ids = set(
        db.scalars(select(AdSighting.advertisement_id).where(AdSighting.run_id == run.id)).all()
    )
    direct_ad_ids = set(
        db.scalars(select(Advertisement.id).where(Advertisement.run_id == run.id)).all()
    )
    all_ad_ids = sorted(sighted_ad_ids | direct_ad_ids)
    ads = [a for aid in all_ad_ids if (a := db.get(Advertisement, aid)) is not None]

    serialized_srs = [serialize_source_run(db, sr) for sr in srs]
    run_dict = serialize_run(db, run, include_source_runs=False)
    run_dict["source_runs"] = serialized_srs

    return {
        "run": run_dict,
        "source_runs": serialized_srs,
        "ads_ledger": [serialize_ad_ledger_item(db, a) for a in ads],
    }


@router.post("")
def start_run(
    payload: RunStartPayload,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if payload.date_from > payload.date_to:
        raise HTTPException(
            status_code=400,
            detail=f"date_from ({payload.date_from}) cannot be after date_to ({payload.date_to})",
        )

    # Ensure seeded sources/profile exist if starting on a fresh DB
    if db.scalars(select(Source.id).limit(1)).first() is None:
        seed_db(db)

    if payload.source_ids:
        selected_sources = [
            s
            for sid in payload.source_ids
            if (s := db.get(Source, sid)) is not None
        ]
        if not selected_sources:
            raise HTTPException(status_code=400, detail="None of the requested source_ids exist")
    else:
        selected_sources = list(
            db.scalars(select(Source).where(Source.enabled.is_(True)).order_by(Source.id.asc())).all()
        )

    profile = get_active_or_default_profile(db, payload.profile_id)
    run = Run(
        profile_id=profile.id if profile is not None else payload.profile_id,
        date_from=payload.date_from,
        date_to=payload.date_to,
        status="PENDING",
        trigger="manual",
        source_ids_json=json.dumps([s.id for s in selected_sources]),
        sources_total=len(selected_sources),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    bind = db.get_bind()
    if payload.sync:
        PipelineRunner().execute_run(db, run.id)
        db.refresh(run)
    else:
        background_tasks.add_task(_execute_run_in_background, run.id, bind)

    return serialize_run(db, run, include_source_runs=True)


@router.post("/upload-pdf")
async def upload_pdf_run(
    file: UploadFile = File(...),
    date_from: date | None = Form(default=None),
    date_to: date | None = Form(default=None),
    profile_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pdf_bytes = await file.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty")

    if db.scalars(select(Source.id).limit(1)).first() is None:
        seed_db(db)

    today = date.today()
    eff_to = date_to or today
    eff_from = date_from or eff_to
    if eff_from > eff_to:
        eff_from, eff_to = eff_to, eff_from

    profile = get_active_or_default_profile(db, profile_id)
    run = Run(
        profile_id=profile.id if profile is not None else profile_id,
        date_from=eff_from,
        date_to=eff_to,
        status="PENDING",
        trigger="pdf_upload",
        source_ids_json="[]",
        sources_total=1,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    PipelineRunner().execute_uploaded_pdf_run(
        db=db,
        run_id=run.id,
        filename=file.filename or "uploaded_notification.pdf",
        pdf_bytes=pdf_bytes,
    )
    db.refresh(run)
    return serialize_run(db, run, include_source_runs=True)


@router.post("/{run_id}/retry-failed")
def retry_failed_ads(run_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    PipelineRunner().retry_failed_for_run(db, run.id)
    db.refresh(run)
    return serialize_run(db, run, include_source_runs=True)
