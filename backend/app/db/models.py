"""SQLAlchemy 2.0 ORM models: the candidate profile, settings, and the job search tables.

Columns are kept as they are in existing databases (there are no migrations).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base
from app.schemas import MatchMode, ProfileWhatIWant, ProfileWhoIAm


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def _loads_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


class Profile(Base):
    """Candidate profile. ``who_i_am_json`` holds the facts and, under ``details``, the full profile form."""

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default=MatchMode.hybrid.value, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # the Supabase Auth user this profile belongs to (sign-in on); empty for the local single-user profile
    auth_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # details asked once after the first sign-in (api/account.py); the rest of the app opens when completed
    account_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    who_i_am_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    what_i_want_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    cv_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cv_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cv_raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    cv_who_i_am_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    def get_account(self) -> dict[str, Any] | None:
        return json.loads(self.account_json) if self.account_json else None

    def set_account(self, data: dict[str, Any]) -> None:
        self.account_json = json.dumps(data, ensure_ascii=False)

    def get_who_i_am(self) -> ProfileWhoIAm:
        return ProfileWhoIAm.model_validate(_loads_dict(self.who_i_am_json))

    def set_who_i_am(self, value: ProfileWhoIAm | dict[str, Any]) -> None:
        payload = value.model_dump() if isinstance(value, ProfileWhoIAm) else value
        self.who_i_am_json = json.dumps(payload, ensure_ascii=False)

    def get_what_i_want(self) -> ProfileWhatIWant:
        return ProfileWhatIWant.model_validate(_loads_dict(self.what_i_want_json))

    def set_what_i_want(self, value: ProfileWhatIWant | dict[str, Any]) -> None:
        payload = value.model_dump() if isinstance(value, ProfileWhatIWant) else value
        self.what_i_want_json = json.dumps(payload, ensure_ascii=False)


class Setting(Base):
    """Key-value application settings table."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    def get_value(self) -> Any:
        try:
            return json.loads(self.value_json)
        except Exception:
            return self.value_json

    def set_value(self, value: Any) -> None:
        self.value_json = json.dumps(value, ensure_ascii=False)


class Company(Base):
    """A company whose jobs can be searched: from the built-in directory or added by the user (a careers URL)."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    source_key: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)  # platform + board ids
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    params_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    careers_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(200), nullable=True)  # company website, for its logo
    industry: Mapped[str | None] = mapped_column(String(80), nullable=True)
    hq: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="new", nullable=False)  # new | ok | error
    status_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    job_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetch_state_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # when each search was last run
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    @property
    def params(self) -> dict[str, str]:
        return {str(k): str(v) for k, v in _loads_dict(self.params_json).items()}

    @property
    def fetch_state(self) -> dict[str, Any]:
        return _loads_dict(self.fetch_state_json)

    def set_fetch_state(self, value: dict[str, Any]) -> None:
        self.fetch_state_json = json.dumps(value)


class ProfileCompany(Base):
    """A company the user picked for their job search."""

    __tablename__ = "profile_companies"

    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class JobPosting(Base):
    """One job opening found on a company's careers site or a job board."""

    __tablename__ = "job_postings"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_job_source_external"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(300), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    is_remote: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    employment_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    department: Mapped[str | None] = mapped_column(String(200), nullable=True)
    experience_level: Mapped[str | None] = mapped_column(String(80), nullable=True)
    salary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail_ref: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    features_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # skills, years, degree... for matching
    posted_at: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    apply_by: Mapped[str | None] = mapped_column(String(10), nullable=True)  # last date to apply
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # where a job board says to apply
    # Verification against the organisation's own advertisement (jobs/verify.py):
    # official = the job came from the organisation's own site; verified = a third-party listing whose
    # official advertisement was found and read; not_found / mismatch / not_a_job = see verify_note.
    verify_status: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    verify_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    official_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)  # the advertisement itself
    official_site: Mapped[str | None] = mapped_column(String(300), nullable=True)  # host of the organisation's site
    official_text: Mapped[str | None] = mapped_column(Text, nullable=True)  # the advertisement's text (trimmed)
    criteria_json: Mapped[str | None] = mapped_column(Text, nullable=True)  # eligibility rules read from it
    fingerprint: Mapped[str | None] = mapped_column(String(300), nullable=True, index=True)  # duplicate detection


class JobInsight(Base):
    """Cached key points and advice for one job and one profile (recomputed when either changes)."""

    __tablename__ = "job_insights"

    job_id: Mapped[int] = mapped_column(ForeignKey("job_postings.id", ondelete="CASCADE"), primary_key=True)
    profile_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(64), nullable=False)
    data_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SavedSearch(Base):
    """A search the user saved as an alert: new jobs matching it are counted and shown."""

    __tablename__ = "saved_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    search_json: Mapped[str] = mapped_column(Text, nullable=False)  # the search request (camelCase)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def search(self) -> dict[str, Any]:
        return _loads_dict(self.search_json)


__all__ = ["Company", "JobInsight", "JobPosting", "Profile", "ProfileCompany", "SavedSearch", "Setting", "utcnow"]
