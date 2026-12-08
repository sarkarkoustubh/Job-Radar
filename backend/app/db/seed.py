"""Idempotent database seeder for default profile, Tier-1 sources, watch folder, and settings."""

from __future__ import annotations

import json
import os
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DEFAULT_GEMINI_MODEL, DEFAULT_WATCH_DIR
from app.db import database
from app.db.database import init_db
from app.db.models import Profile, Setting, Source
from app.schemas import MatchMode, ProfileWhatIWant, ProfileWhoIAm

DEFAULT_PROFILE_NAME = "M.Sc. Mathematics Fresher (NET/GATE)"

DEFAULT_SOURCES: list[dict[str, Any]] = [
    {
        "key": "employment_news",
        "name": "Employment News",
        "source_type": "plugin",
        "category": "official",
        "base_url": "https://employmentnews.gov.in",
        "allowed_domains": [
            "employmentnews.gov.in",
            "www.employmentnews.gov.in",
            "eneversion.nic.in",
        ],
        "config": {
            "listing_url": "https://employmentnews.gov.in",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": (
            "Primary official Govt of India weekly recruitment source. "
            "Full paid/CAPTCHA e-paper issues are processed via PDF Watch Folder / Upload."
        ),
    },
    {
        "key": "cu_chayan",
        "name": "CU-Chayan",
        "source_type": "plugin",
        "category": "official",
        "base_url": "https://curec.samarth.ac.in",
        "allowed_domains": ["curec.samarth.ac.in"],
        "config": {
            "listing_url": "https://curec.samarth.ac.in",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Official UGC unified faculty recruitment portal for ~46 Central Universities.",
    },
    {
        "key": "freejobalert",
        "name": "FreeJobAlert",
        "source_type": "plugin",
        "category": "aggregator",
        "base_url": "https://www.freejobalert.com",
        "allowed_domains": ["freejobalert.com", "www.freejobalert.com"],
        "config": {
            "listing_url": "https://www.freejobalert.com/latest-notifications/",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Broad central & state government, teaching, PSU, and research notifications (exact .com domain only).",
    },
    {
        "key": "sarkariresult",
        "name": "SarkariResult",
        "source_type": "plugin",
        "category": "aggregator",
        "base_url": "https://www.sarkariresult.com",
        "allowed_domains": ["sarkariresult.com", "www.sarkariresult.com"],
        "config": {
            "listing_url": "https://www.sarkariresult.com/latestjob/",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Major central & state exams and recruitments (strictly exact sarkariresult.com domain only).",
    },
    {
        "key": "indgovtjobs",
        "name": "IndGovtJobs",
        "source_type": "plugin",
        "category": "aggregator",
        "base_url": "https://www.indgovtjobs.in",
        "allowed_domains": ["indgovtjobs.in", "www.indgovtjobs.in"],
        "config": {
            "listing_url": "https://www.indgovtjobs.in",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Central govt, research institutes, NIT/IIT non-teaching & Employment News sourced recruitments.",
    },
    {
        "key": "facultytick",
        "name": "FacultyTick",
        "source_type": "plugin",
        "category": "academic",
        "base_url": "https://www.facultytick.com",
        "allowed_domains": ["facultytick.com", "www.facultytick.com"],
        "config": {
            "listing_url": "https://www.facultytick.com",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Indian academic job board covering Assistant Professor, JRF/SRF, and university non-teaching posts.",
    },
    {
        "key": "scifellow",
        "name": "SciFellow",
        "source_type": "plugin",
        "category": "research",
        "base_url": "https://scifellow.com",
        "allowed_domains": ["scifellow.com", "www.scifellow.com"],
        "config": {
            "listing_url": "https://scifellow.com",
        },
        "enabled": True,
        "is_builtin": True,
        "notes": "Focused on JRF/SRF/Project Associate/faculty across IITs, IISERs, IISc, CSIR, TIFR, DST/ANRF.",
    },
    {
        "key": "pdf_watch",
        "name": "PDF Watch Folder",
        "source_type": "pdf_watch",
        "category": "local_pdf",
        "base_url": DEFAULT_WATCH_DIR,
        "allowed_domains": [],
        "config": {
            "watch_dir": DEFAULT_WATCH_DIR,
            "patterns": ["eneversion.nic.in_epaper_*.pdf"],
        },
        "enabled": True,
        "is_builtin": True,
        "notes": f"Local watch folder ({DEFAULT_WATCH_DIR}) for Employment News e-paper PDFs & manually downloaded official notifications.",
    },
]


def seed_db(db: Session | None = None) -> dict[str, Any]:
    """Idempotently seed default profile, 7 Tier-1 sources + pdf_watch, and default settings.

    Safe to call multiple times: never overwrites user-customized profiles, sources, or settings.
    """
    owns_session = db is None
    if owns_session:
        init_db()
        session = database.SessionLocal()
    else:
        session = db

    assert session is not None

    try:
        # 1. Default Profile: "M.Sc. Mathematics Fresher (NET/GATE)"
        existing_profiles = list(session.scalars(select(Profile)).all())
        default_profile = next(
            (p for p in existing_profiles if p.name == DEFAULT_PROFILE_NAME or p.is_default),
            None,
        )

        created_profile = False
        if default_profile is None:
            who = ProfileWhoIAm(
                highest_degree="M.Sc.",
                degrees=["B.Sc.", "M.Sc."],
                subjects=["Mathematics"],
                marks_percent=65.0,
                exams=["NET", "GATE"],
                has_phd=False,
                experience_years=0.0,
                dob=None,
                age_years=25,
                category="UR",
                is_pwbd=False,
                skills=["Mathematics", "LaTeX", "Python", "Teaching", "Research"],
            )
            want = ProfileWhatIWant(
                job_types=[],
                preferred_states=[],
                min_pay_level=None,
                keywords=[],
            )
            default_profile = Profile(
                name=DEFAULT_PROFILE_NAME,
                mode=MatchMode.hybrid.value,
                is_active=True,
                is_default=True,
                who_i_am_json=json.dumps(who.model_dump(), ensure_ascii=False),
                cv_who_i_am_json=json.dumps(who.model_dump(), ensure_ascii=False),
                what_i_want_json=json.dumps(want.model_dump(), ensure_ascii=False),
            )
            session.add(default_profile)
            session.flush()
            created_profile = True

        # 2. Seed 7 Tier-1 sources + pdf_watch idempotently
        existing_sources = {
            s.key: s for s in session.scalars(select(Source)).all()
        }
        sources_created = 0
        for src_def in DEFAULT_SOURCES:
            if src_def["key"] not in existing_sources:
                src = Source(
                    key=src_def["key"],
                    name=src_def["name"],
                    source_type=src_def["source_type"],
                    category=src_def["category"],
                    base_url=src_def["base_url"],
                    allowed_domains_json=json.dumps(src_def["allowed_domains"], ensure_ascii=False),
                    config_json=json.dumps(src_def["config"], ensure_ascii=False),
                    enabled=src_def["enabled"],
                    is_builtin=src_def["is_builtin"],
                    notes=src_def["notes"],
                )
                session.add(src)
                sources_created += 1

        # 3. Seed default Settings idempotently
        default_settings: dict[str, Any] = {
            "gemini_api_key": os.environ.get("GEMINI_API_KEY", ""),
            "gemini_model": DEFAULT_GEMINI_MODEL,
            "ai_provider": "gemini",
            "pdf_watch_folder": DEFAULT_WATCH_DIR,
            "schedule_enabled": False,
            "schedule_frequency": "daily",
            "schedule_time": "08:00",
            "active_profile_id": default_profile.id,
        }
        existing_settings = {
            st.key: st for st in session.scalars(select(Setting)).all()
        }
        settings_created = 0
        for k, v in default_settings.items():
            if k not in existing_settings:
                session.add(Setting(key=k, value_json=json.dumps(v, ensure_ascii=False)))
                settings_created += 1

        session.commit()
        return {
            "default_profile_id": default_profile.id,
            "profile_created": created_profile,
            "sources_created": sources_created,
            "total_sources": len(existing_sources) + sources_created,
            "settings_created": settings_created,
        }
    finally:
        if owns_session:
            session.close()


# Alias for convenience
seed_defaults = seed_db


if __name__ == "__main__":
    summary = seed_db()
    print("Seeded Job Radar database:", summary)
