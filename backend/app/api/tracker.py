"""Saved / Applied / Notes tracker REST endpoints (`/api/tracker`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Post, Tracker, utcnow

router = APIRouter(prefix="/api/tracker", tags=["tracker"])

_ALLOWED_TRACKER_STATUSES = {"none", "saved", "applied", "dismissed"}


class TrackerUpdatePayload(BaseModel):
    status: str | None = None
    notes: str | None = None


def serialize_tracker(row: Tracker | None, post_id: int) -> dict[str, Any]:
    if row is None:
        return {
            "post_id": post_id,
            "status": "none",
            "notes": "",
            "updated_at": None,
        }
    return {
        "post_id": row.post_id,
        "status": row.status or "none",
        "notes": row.notes or "",
        "applied_at": row.applied_at.isoformat() if row.applied_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("")
def list_tracked_posts(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = list(db.scalars(select(Tracker).order_by(Tracker.updated_at.desc())).all())
    return [serialize_tracker(r, r.post_id) for r in rows]


@router.get("/{post_id}")
def get_post_tracker(post_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail=f"Post {post_id} not found")
    row = db.scalars(
        select(Tracker).where(Tracker.post_id == post_id).order_by(Tracker.id.desc()).limit(1)
    ).first()
    return serialize_tracker(row, post_id)


@router.put("/{post_id}")
def upsert_post_tracker(
    post_id: int,
    payload: TrackerUpdatePayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail=f"Post {post_id} not found")

    row = db.scalars(
        select(Tracker).where(Tracker.post_id == post_id).order_by(Tracker.id.desc()).limit(1)
    ).first()

    norm_status: str | None = None
    if payload.status is not None:
        raw_s = payload.status.strip().lower()
        norm_status = raw_s if raw_s in _ALLOWED_TRACKER_STATUSES else ("none" if not raw_s else raw_s)

    if row is None:
        row = Tracker(
            post_id=post_id,
            status=norm_status or "none",
            notes=payload.notes if payload.notes is not None else "",
            applied_at=utcnow() if norm_status == "applied" else None,
        )
        db.add(row)
    else:
        if norm_status is not None:
            row.status = norm_status
            if norm_status == "applied" and row.applied_at is None:
                row.applied_at = utcnow()
        if payload.notes is not None:
            row.notes = payload.notes
        row.updated_at = utcnow()

    db.commit()
    db.refresh(row)
    return serialize_tracker(row, post_id)
