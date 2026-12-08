"""Application settings REST endpoints (`/api/settings`)."""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DEFAULT_GEMINI_MODEL, DEFAULT_WATCH_DIR, settings as app_config
from app.db.database import get_db
from app.db.models import Setting, Source, utcnow
from app.scheduler import scan_scheduler

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _upsert_setting(db: Session, key: str, value: Any) -> None:
    row = db.get(Setting, key)
    if row is None:
        row = Setting(key=key, value_json=json.dumps(value, ensure_ascii=False))
        db.add(row)
    else:
        row.set_value(value)
        row.updated_at = utcnow()


def _mask_key(raw_key: str) -> str:
    clean = (raw_key or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "••••••••"
    return f"{clean[:4]}••••••••{clean[-3:]}"


def build_settings_response(db: Session) -> dict[str, Any]:
    rows = {r.key: r.get_value() for r in db.scalars(select(Setting)).all()}
    raw_key = str(rows.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()
    key_set = bool(raw_key)

    schedule_enabled = bool(rows.get("schedule_enabled", False))
    schedule_frequency = str(rows.get("schedule_frequency") or "daily").lower()
    auto_scan_schedule = str(
        rows.get("auto_scan_schedule")
        or (schedule_frequency if schedule_enabled else "off")
    ).lower()
    if auto_scan_schedule not in ("off", "daily", "weekly"):
        auto_scan_schedule = schedule_frequency if schedule_enabled else "off"

    schedule_time = str(rows.get("schedule_time") or rows.get("auto_scan_time") or "08:00")

    return {
        "gemini_api_key": _mask_key(raw_key),
        "gemini_api_key_set": key_set,
        "gemini_model": str(rows.get("gemini_model") or DEFAULT_GEMINI_MODEL),
        "ai_provider": str(rows.get("ai_provider") or "gemini"),
        "pdf_watch_folder": str(rows.get("pdf_watch_folder") or DEFAULT_WATCH_DIR),
        "schedule_enabled": schedule_enabled,
        "schedule_frequency": schedule_frequency,
        "schedule_time": schedule_time,
        "auto_scan_schedule": auto_scan_schedule,
        "auto_scan_time": schedule_time,
        "auto_scan_day": str(rows.get("auto_scan_day") or "mon"),
        "auto_scan_lookback_days": int(rows.get("auto_scan_lookback_days") or 7),
        "active_profile_id": rows.get("active_profile_id"),
    }


@router.get("")
def get_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    return build_settings_response(db)


@router.put("")
def update_settings(
    payload: dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    # Handle Gemini API key (ignore masked placeholder echoes)
    if "gemini_api_key" in payload and payload["gemini_api_key"] is not None:
        incoming_key = str(payload["gemini_api_key"]).strip()
        if "•" not in incoming_key:
            _upsert_setting(db, "gemini_api_key", incoming_key)
            app_config.gemini_api_key = incoming_key

    if "gemini_model" in payload and payload["gemini_model"]:
        model_val = str(payload["gemini_model"]).strip()
        _upsert_setting(db, "gemini_model", model_val)
        app_config.gemini_model = model_val

    if "ai_provider" in payload and payload["ai_provider"]:
        _upsert_setting(db, "ai_provider", str(payload["ai_provider"]).strip())

    if "pdf_watch_folder" in payload and payload["pdf_watch_folder"] is not None:
        folder = str(payload["pdf_watch_folder"]).strip() or DEFAULT_WATCH_DIR
        _upsert_setting(db, "pdf_watch_folder", folder)
        # Keep seeded pdf_watch source in sync
        pdf_src = db.scalars(select(Source).where(Source.key == "pdf_watch").limit(1)).first()
        if pdf_src is not None:
            pdf_src.base_url = folder
            cfg = pdf_src.get_config()
            cfg["watch_dir"] = folder
            pdf_src.set_config(cfg)

    # Synchronize both schedule representations (`auto_scan_schedule` <-> `schedule_enabled`/`schedule_frequency`)
    if "auto_scan_schedule" in payload and payload["auto_scan_schedule"] is not None:
        sched = str(payload["auto_scan_schedule"]).strip().lower()
        _upsert_setting(db, "auto_scan_schedule", sched)
        if sched == "off":
            _upsert_setting(db, "schedule_enabled", False)
        elif sched in ("daily", "weekly"):
            _upsert_setting(db, "schedule_enabled", True)
            _upsert_setting(db, "schedule_frequency", sched)
    else:
        if "schedule_enabled" in payload and payload["schedule_enabled"] is not None:
            enabled_bool = bool(payload["schedule_enabled"])
            _upsert_setting(db, "schedule_enabled", enabled_bool)
            freq_val = str(payload.get("schedule_frequency") or "daily").strip().lower()
            _upsert_setting(db, "auto_scan_schedule", freq_val if enabled_bool else "off")
        if "schedule_frequency" in payload and payload["schedule_frequency"]:
            _upsert_setting(db, "schedule_frequency", str(payload["schedule_frequency"]).strip().lower())

    time_val = payload.get("schedule_time") or payload.get("auto_scan_time")
    if time_val:
        clean_time = str(time_val).strip()
        _upsert_setting(db, "schedule_time", clean_time)
        _upsert_setting(db, "auto_scan_time", clean_time)

    if "auto_scan_day" in payload and payload["auto_scan_day"]:
        _upsert_setting(db, "auto_scan_day", str(payload["auto_scan_day"]).strip().lower())

    if "auto_scan_lookback_days" in payload and payload["auto_scan_lookback_days"] is not None:
        _upsert_setting(db, "auto_scan_lookback_days", int(payload["auto_scan_lookback_days"]))

    if "active_profile_id" in payload:
        _upsert_setting(db, "active_profile_id", payload["active_profile_id"])

    # Allow arbitrary extra verified domains or custom settings keys cleanly
    if "verified_official_domains" in payload and isinstance(payload["verified_official_domains"], list):
        _upsert_setting(db, "verified_official_domains", payload["verified_official_domains"])

    db.commit()
    scan_scheduler.reconfigure_from_db(db)
    return build_settings_response(db)
