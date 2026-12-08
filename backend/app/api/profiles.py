"""Candidate profile & CV upload REST endpoints (`/api/profiles`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.cv_parser import extract_text_from_cv_bytes, parse_cv_bytes
from app.db.database import get_db
from app.db.models import Evaluation, Profile, Setting, utcnow
from app.db.seed import seed_db
from app.pipeline.runner import get_active_or_default_profile, get_configured_api_key
from app.schemas import MatchMode, ProfileWhatIWant, ProfileWhoIAm
from app.storage.files import save_artifact

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


class ProfileCreatePayload(BaseModel):
    name: str
    mode: str = MatchMode.hybrid.value
    who_i_am: ProfileWhoIAm = Field(default_factory=ProfileWhoIAm)
    what_i_want: ProfileWhatIWant = Field(default_factory=ProfileWhatIWant)
    is_default: bool = False


class ProfileUpdatePayload(BaseModel):
    name: str | None = None
    mode: str | None = None
    who_i_am: ProfileWhoIAm | dict[str, Any] | None = None
    what_i_want: ProfileWhatIWant | dict[str, Any] | None = None
    is_default: bool | None = None


def _normalize_mode(raw: str | None) -> str:
    val = (raw or MatchMode.hybrid.value).strip().lower()
    if val in ("cv_only", "manual_only", "hybrid"):
        return val
    return MatchMode.hybrid.value


def serialize_profile(profile: Profile) -> dict[str, Any]:
    cv_who = profile.get_cv_who_i_am()
    return {
        "id": profile.id,
        "name": profile.name,
        "mode": profile.mode,
        "is_active": profile.is_active,
        "is_default": profile.is_default,
        "cv_filename": profile.cv_filename,
        "cv_sha256": profile.cv_sha256,
        "who_i_am": profile.get_who_i_am().model_dump(),
        "cv_who_i_am": cv_who.model_dump() if cv_who is not None else None,
        "what_i_want": profile.get_what_i_want().model_dump(),
        "created_at": profile.created_at.isoformat() if profile.created_at else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


@router.get("")
def list_profiles(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    profiles = list(
        db.scalars(select(Profile).order_by(Profile.is_default.desc(), Profile.id.asc())).all()
    )
    if not profiles:
        seed_db(db)
        profiles = list(
            db.scalars(select(Profile).order_by(Profile.is_default.desc(), Profile.id.asc())).all()
        )
    return [serialize_profile(p) for p in profiles]


@router.get("/{profile_id}")
def get_profile(profile_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    return serialize_profile(prof)


@router.post("")
def create_profile(
    payload: ProfileCreatePayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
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
def update_profile(
    profile_id: int,
    payload: ProfileUpdatePayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")

    invalidate_cache = False
    if payload.name is not None and payload.name.strip():
        prof.name = payload.name.strip()
    if payload.mode is not None:
        prof.mode = _normalize_mode(payload.mode)
    if payload.who_i_am is not None:
        validated_who = (
            payload.who_i_am
            if isinstance(payload.who_i_am, ProfileWhoIAm)
            else ProfileWhoIAm.model_validate({**prof.get_who_i_am().model_dump(), **payload.who_i_am})
        )
        prof.set_who_i_am(validated_who)
        invalidate_cache = True
    if payload.what_i_want is not None:
        validated_want = (
            payload.what_i_want
            if isinstance(payload.what_i_want, ProfileWhatIWant)
            else ProfileWhatIWant.model_validate(
                {**prof.get_what_i_want().model_dump(), **payload.what_i_want}
            )
        )
        prof.set_what_i_want(validated_want)
        invalidate_cache = True
    if payload.is_default is True:
        for other in db.scalars(select(Profile).where(Profile.id != prof.id)).all():
            other.is_default = False
        prof.is_default = True
        active_setting = db.get(Setting, "active_profile_id")
        if active_setting is not None:
            active_setting.set_value(prof.id)

    prof.updated_at = utcnow()
    if invalidate_cache:
        db.execute(delete(Evaluation).where(Evaluation.profile_id == prof.id))

    db.commit()
    db.refresh(prof)
    return serialize_profile(prof)


@router.delete("/{profile_id}")
def delete_profile(profile_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    prof = db.get(Profile, profile_id)
    if prof is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    total = len(list(db.scalars(select(Profile.id)).all()))
    if total <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete the only remaining profile")
    db.delete(prof)
    db.commit()
    return {"deleted": True, "id": profile_id}


@router.post("/upload-cv")
async def upload_cv(
    file: UploadFile = File(...),
    profile_id: int | None = Form(default=None),
    name: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded CV file is empty")

    filename = file.filename or "candidate_cv.txt"
    api_key = get_configured_api_key(db)

    sha256, _ = save_artifact(
        data=content,
        content_type=file.content_type,
        url=filename,
    )
    raw_text = extract_text_from_cv_bytes(filename=filename, content=content)
    parsed_who: ProfileWhoIAm = parse_cv_bytes(
        filename=filename,
        content=content,
        api_key=api_key,
    )

    target_profile: Profile | None = None
    if profile_id is not None:
        target_profile = db.get(Profile, profile_id)
        if target_profile is None:
            raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    elif name and name.strip():
        target_profile = Profile(
            name=name.strip(),
            mode=MatchMode.hybrid.value,
            is_active=True,
            is_default=False,
        )
        target_profile.set_what_i_want(ProfileWhatIWant())
        db.add(target_profile)
        db.flush()
    else:
        target_profile = get_active_or_default_profile(db)
        if target_profile is None:
            seed_db(db)
            target_profile = get_active_or_default_profile(db)

    assert target_profile is not None
    target_profile.cv_filename = filename
    target_profile.cv_sha256 = sha256
    target_profile.cv_raw_text = raw_text
    target_profile.set_cv_who_i_am(parsed_who)
    target_profile.set_who_i_am(parsed_who)
    target_profile.updated_at = utcnow()

    db.execute(delete(Evaluation).where(Evaluation.profile_id == target_profile.id))
    db.commit()
    db.refresh(target_profile)

    serialized = serialize_profile(target_profile)
    return {
        **serialized,
        "profile": serialized,
        "who_i_am": parsed_who.model_dump(),
        "filename": filename,
        "cv_filename": filename,
    }
