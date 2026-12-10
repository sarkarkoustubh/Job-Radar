"""Job alerts: saved searches whose new jobs are counted, checked in the background while the app runs.

``/api/alerts``: list (with the number of new jobs), create, rename/delete, mark as seen, and a summary
for the navigation badge. To show an alert's new jobs, the page calls ``/api/jobs/search`` with ``alertId``.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.jobs import SearchPayload, _profile_id, search_kwargs
from app.db import database
from app.db.database import get_db
from app.db.models import SavedSearch, utcnow
from app.jobs.service import search_jobs

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

CHECK_EVERY_SECONDS = 60 * 60  # how often saved searches are re-run while the app is open
FIRST_CHECK_AFTER_SECONDS = 120
MAX_ALERTS = 20
_NOT_SAVED = {"refresh", "limit", "offset", "profile_id", "alert_id", "company_ids"}


def _clean_search(payload: SearchPayload) -> dict[str, Any]:
    """The parts of a search worth keeping in an alert (camelCase, defaults left out)."""
    data = payload.model_dump(by_alias=True, exclude_defaults=True, exclude={*_NOT_SAVED})
    return {k: v for k, v in data.items() if v is not None and v != "" and v != []}


def _default_name(search: dict[str, Any]) -> str:
    what = (search.get("keywords") or "").strip() or "All jobs"
    where = (search.get("location") or "").strip()
    return f"{what} in {where}" if where else what


def new_job_count(db: Session, alert: SavedSearch) -> int:
    """New jobs for this alert, from the saved jobs (no website is contacted)."""
    payload = SearchPayload.model_validate({**alert.search, "limit": 1})
    res = search_jobs(db, alert.profile_id, **search_kwargs(payload) | {"fetch": False}, new_since=alert.last_viewed_at)
    return int(res["total"])


def serialize_alert(db: Session, a: SavedSearch) -> dict[str, Any]:
    return {
        "id": a.id,
        "name": a.name,
        "search": a.search,
        "newCount": new_job_count(db, a),
        "createdAt": a.created_at.isoformat(),
        "lastViewedAt": a.last_viewed_at.isoformat(),
        "lastCheckedAt": a.last_checked_at.isoformat() if a.last_checked_at else None,
    }


def _alerts(db: Session, profile_id: int) -> list[SavedSearch]:
    return list(db.scalars(select(SavedSearch).where(SavedSearch.profile_id == profile_id).order_by(SavedSearch.id)).all())


@router.get("")
def list_alerts(profile_id: int | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [serialize_alert(db, a) for a in _alerts(db, _profile_id(db, profile_id))]


@router.get("/summary")
def alerts_summary(profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Total new jobs across the user's alerts (for the navigation badge and notifications)."""
    alerts = _alerts(db, _profile_id(db, profile_id))
    return {"alerts": len(alerts), "newCount": sum(new_job_count(db, a) for a in alerts)}


class CreateAlert(BaseModel):
    name: str | None = None
    search: SearchPayload = Field(default_factory=SearchPayload)
    profile_id: int | None = Field(default=None, alias="profileId")


@router.post("")
def create_alert(body: CreateAlert, db: Session = Depends(get_db)) -> dict[str, Any]:
    pid = _profile_id(db, body.profile_id)
    search = _clean_search(body.search)
    key = json.dumps(search, sort_keys=True)
    existing = _alerts(db, pid)
    for a in existing:  # the same search saved twice: return the first one
        if json.dumps(a.search, sort_keys=True) == key:
            return serialize_alert(db, a)
    if len(existing) >= MAX_ALERTS:
        raise HTTPException(status_code=400, detail=f"You can keep up to {MAX_ALERTS} alerts. Delete one first.")
    now = utcnow()
    alert = SavedSearch(profile_id=pid, name=((body.name or "").strip() or _default_name(search))[:200],
                        search_json=key, created_at=now, last_viewed_at=now)
    db.add(alert)
    db.commit()
    return serialize_alert(db, alert)


class RenameAlert(BaseModel):
    name: str = Field(min_length=1, max_length=200)


def _get(db: Session, alert_id: int, profile_id: int | None) -> SavedSearch:
    alert = db.get(SavedSearch, alert_id)
    if alert is None or alert.profile_id != _profile_id(db, profile_id):
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


@router.patch("/{alert_id}")
def rename_alert(alert_id: int, body: RenameAlert, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    alert = _get(db, alert_id, profile_id)
    alert.name = body.name.strip()
    db.commit()
    return serialize_alert(db, alert)


@router.post("/{alert_id}/seen")
def mark_seen(alert_id: int, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    """The user has looked at this alert's new jobs: count from now on."""
    alert = _get(db, alert_id, profile_id)
    alert.last_viewed_at = utcnow()
    db.commit()
    return serialize_alert(db, alert)


@router.delete("/{alert_id}")
def delete_alert(alert_id: int, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    db.delete(_get(db, alert_id, profile_id))
    db.commit()
    return {"deleted": alert_id}


# --------------------------------------------------------------------------- background checks


def check_all_alerts() -> int:
    """Re-run every saved search, so new jobs are fetched from the sites (cached sources are not re-read)."""
    checked = 0
    with database.SessionLocal() as db:
        for alert in db.scalars(select(SavedSearch)).all():
            try:
                payload = SearchPayload.model_validate({**alert.search, "limit": 1})
                search_jobs(db, alert.profile_id, **search_kwargs(payload) | {"background": False})  # read now, then count
                alert.last_checked_at = utcnow()
                db.commit()
                checked += 1
            except Exception:
                db.rollback()
                logger.exception("Checking alert %s failed", alert.id)
    return checked


def start_alert_checker(stop: threading.Event) -> threading.Thread:
    def loop() -> None:
        if stop.wait(FIRST_CHECK_AFTER_SECONDS):
            return
        while True:
            try:
                check_all_alerts()
            except Exception:
                logger.exception("Alert check failed")
            if stop.wait(CHECK_EVERY_SECONDS):
                return

    thread = threading.Thread(target=loop, daemon=True, name="alert-checker")
    thread.start()
    return thread
