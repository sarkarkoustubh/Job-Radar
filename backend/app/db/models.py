"""SQLAlchemy 2.0 ORM models: the candidate profile and key-value settings.

Columns are kept as they are in existing databases (there are no migrations).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text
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


__all__ = ["Profile", "Setting", "utcnow"]
