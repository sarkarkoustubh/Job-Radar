"""APScheduler background auto-scan scheduler for Job Radar."""

from __future__ import annotations

from datetime import date, timedelta
import json
import logging
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import database
from app.db.models import Run, Setting, Source
from app.pipeline.runner import PipelineRunner, get_active_or_default_profile

logger = logging.getLogger(__name__)

_VALID_DOW = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}


def _parse_hhmm(raw: str | None) -> tuple[int, int]:
    text = (raw or "08:00").strip()
    try:
        parts = text.split(":")
        h = max(0, min(23, int(parts[0])))
        m = max(0, min(59, int(parts[1]) if len(parts) > 1 else 0))
        return h, m
    except Exception:
        return 8, 0


def run_scheduled_scan() -> None:
    """Execute an automated background scan run across all enabled sources."""
    with database.SessionLocal() as db:
        lookback_row = db.get(Setting, "auto_scan_lookback_days")
        freq_row = db.get(Setting, "schedule_frequency")
        freq = str(freq_row.get_value() if freq_row else "daily").lower()
        default_lookback = 7 if freq == "weekly" else 2
        lookback_days = (
            int(lookback_row.get_value())
            if (lookback_row is not None and str(lookback_row.get_value()).isdigit())
            else default_lookback
        )

        today = date.today()
        date_from = today - timedelta(days=max(1, lookback_days))
        enabled_sources = list(
            db.scalars(select(Source).where(Source.enabled.is_(True)).order_by(Source.id.asc())).all()
        )
        if not enabled_sources:
            logger.info("Scheduled scan skipped: 0 enabled sources.")
            return

        profile = get_active_or_default_profile(db)
        run = Run(
            profile_id=profile.id if profile else None,
            date_from=date_from,
            date_to=today,
            status="PENDING",
            trigger="scheduled",
            source_ids_json=json.dumps([s.id for s in enabled_sources]),
            sources_total=len(enabled_sources),
        )
        db.add(run)
        db.commit()
        run_id = run.id

    with database.SessionLocal() as exec_db:
        try:
            PipelineRunner().execute_run(exec_db, run_id)
        except Exception:
            logger.exception("Scheduled scan run %s encountered an unexpected error", run_id)


class ScanScheduler:
    """Manages daily/weekly recurring scan jobs configured via `/api/settings`."""

    JOB_ID = "job_radar_auto_scan"

    def __init__(self) -> None:
        self._scheduler = BackgroundScheduler(daemon=True)
        self._started = False

    @property
    def is_running(self) -> bool:
        return self._started and self._scheduler.running

    def start(self) -> None:
        if not self._started:
            try:
                self._scheduler.start()
                self._started = True
            except Exception as exc:
                logger.warning("Could not start APScheduler: %s", exc)
                return
        self.reconfigure_from_db()

    def shutdown(self) -> None:
        if self._started:
            try:
                self._scheduler.shutdown(wait=False)
            except Exception:
                pass
            self._started = False

    def reconfigure_from_db(self, db: Session | None = None) -> dict[str, Any]:
        """Synchronize scheduled cron job from DB `settings` rows."""
        owns = db is None
        session = database.SessionLocal() if owns else db
        assert session is not None
        try:
            settings_map = {
                row.key: row.get_value() for row in session.scalars(select(Setting)).all()
            }
        finally:
            if owns:
                session.close()

        enabled = bool(settings_map.get("schedule_enabled", False))
        frequency = str(settings_map.get("schedule_frequency") or "daily").lower()
        auto_sched = str(settings_map.get("auto_scan_schedule") or "").lower()
        if auto_sched in ("daily", "weekly"):
            enabled = True
            frequency = auto_sched
        elif auto_sched == "off" and "schedule_enabled" not in settings_map:
            enabled = False

        time_str = str(
            settings_map.get("schedule_time")
            or settings_map.get("auto_scan_time")
            or "08:00"
        )
        hour, minute = _parse_hhmm(time_str)
        dow = str(settings_map.get("auto_scan_day") or "mon").strip().lower()[:3]
        if dow not in _VALID_DOW:
            dow = "mon"

        if self._started:
            existing = self._scheduler.get_job(self.JOB_ID)
            if existing is not None:
                self._scheduler.remove_job(self.JOB_ID)

            if enabled:
                if frequency == "weekly":
                    trigger = CronTrigger(day_of_week=dow, hour=hour, minute=minute)
                else:
                    trigger = CronTrigger(hour=hour, minute=minute)

                self._scheduler.add_job(
                    run_scheduled_scan,
                    trigger=trigger,
                    id=self.JOB_ID,
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

        return {
            "enabled": enabled,
            "frequency": frequency,
            "time": f"{hour:02d}:{minute:02d}",
            "day_of_week": dow,
        }


scan_scheduler = ScanScheduler()
