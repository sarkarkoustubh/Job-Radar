"""Candidate profile REST endpoints (`/api/profiles`).

The profile form itself is read and saved through `/api/resume/profiles/{id}/form`.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_profile
from app.db.database import get_db
from app.db.models import Profile, Setting, utcnow
from app.schemas import MatchMode, ProfileWhatIWant, ProfileWhoIAm

router = APIRouter(prefix="/api/profiles", tags=["profiles"])

DEFAULT_PROFILE_NAME = "My Profile"


class ProfileCreatePayload(BaseModel):
    name: str
    mode: str = MatchMode.hybrid.value
    who_i_am: ProfileWhoIAm = Field(default_factory=ProfileWhoIAm)
    what_i_want: ProfileWhatIWant = Field(default_factory=ProfileWhatIWant)
    is_default: bool = False


class ProfileUpdatePayload(BaseModel):
    name: str | None = None
    mode: str | None = None
    # Plain dicts (not the models): Pydantic would otherwise coerce a partial dict into the model, so a
    # partial update would reset every other field to its default instead of merging with stored values.
    who_i_am: dict[str, Any] | None = None
    what_i_want: dict[str, Any] | None = None
    is_default: bool | None = None


def _normalize_mode(raw: str | None) -> str:
    val = (raw or MatchMode.hybrid.value).strip().lower()
    return val if val in ("cv_only", "manual_only", "hybrid") else MatchMode.hybrid.value


def serialize_profile(profile: Profile) -> dict[str, Any]:
    return {
        "id": profile.id,
        "name": profile.name,
        "mode": profile.mode,
        "is_active": profile.is_active,
        "is_default": profile.is_default,
        "has_form": profile.get_who_i_am().details is not None,
        "who_i_am": profile.get_who_i_am().model_dump(),
        "what_i_want": profile.get_what_i_want().model_dump(),
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def ensure_default_profile(db: Session) -> Profile:
    """Return the default profile, creating an empty one on first use."""
    prof = db.scalars(select(Profile).order_by(Profile.is_default.desc(), Profile.id.asc()).limit(1)).first()
    if prof is None:
        prof = Profile(name=DEFAULT_PROFILE_NAME, mode=MatchMode.hybrid.value, is_active=True, is_default=True)
        prof.set_who_i_am(ProfileWhoIAm())
        prof.set_what_i_want(ProfileWhatIWant())
        db.add(prof)
        db.commit()
        db.refresh(prof)
    return prof


@router.get("")
def list_profiles(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    own = require_profile()
    if own is not None:  # signed in: only the user's own profile
        prof = db.get(Profile, own)
        return [serialize_profile(prof)] if prof else []
    ensure_default_profile(db)
    profiles = db.scalars(select(Profile).order_by(Profile.is_default.desc(), Profile.id.asc())).all()
    return [serialize_profile(p) for p in profiles]


@router.get("/{profile_id}")
def get_profile(profile_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    require_profile(profile_id)
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    return serialize_profile(prof)


@router.post("")
def create_profile(payload: ProfileCreatePayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    if require_profile() is not None:
        raise HTTPException(status_code=403, detail="Each account has one profile.")
    if payload.is_default:
        for existing in db.scalars(select(Profile).where(Profile.is_default.is_(True))).all():
            existing.is_default = False
    prof = Profile(
        name=payload.name.strip() or "Candidate Profile",
        mode=_normalize_mode(payload.mode),
        is_active=True,
        is_default=payload.is_default,
    )
    prof.set_who_i_am(payload.who_i_am)
    prof.set_what_i_want(payload.what_i_want)
    db.add(prof)
    db.commit()
    db.refresh(prof)
    return serialize_profile(prof)


@router.put("/{profile_id}")
def update_profile(profile_id: int, payload: ProfileUpdatePayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    signed_in = require_profile(profile_id) is not None
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    if payload.name is not None and payload.name.strip():
        prof.name = payload.name.strip()
    if payload.mode is not None:
        prof.mode = _normalize_mode(payload.mode)
    if payload.who_i_am is not None:
        prof.set_who_i_am(ProfileWhoIAm.model_validate({**prof.get_who_i_am().model_dump(), **payload.who_i_am}))
    if payload.what_i_want is not None:
        prof.set_what_i_want(ProfileWhatIWant.model_validate({**prof.get_what_i_want().model_dump(), **payload.what_i_want}))
    if payload.is_default is True and not signed_in:  # "default" only means something without accounts
        for other in db.scalars(select(Profile).where(Profile.id != prof.id)).all():
            other.is_default = False
        prof.is_default = True
        active_setting = db.get(Setting, "active_profile_id")
        if active_setting is not None:
            active_setting.set_value(prof.id)
    prof.updated_at = utcnow()
    db.commit()
    db.refresh(prof)
    return serialize_profile(prof)


@router.delete("/{profile_id}")
def delete_profile(profile_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    if require_profile(profile_id) is not None:
        raise HTTPException(status_code=403, detail="Each account has one profile.")
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    if len(db.scalars(select(Profile.id)).all()) <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete the only remaining profile")
    db.delete(prof)
    try:
        db.commit()
    except IntegrityError as exc:  # an older database may still link scan results to this profile
        db.rollback()
        raise HTTPException(status_code=409, detail="This profile is still referenced by old scan data.") from exc
    return {"deleted": True, "id": profile_id}
