"""Resume parsing and profile form endpoints (`/api/resume`).

``POST /api/resume/parse`` reads an uploaded resume and returns the pre-filled profile form. It
stores nothing: the user reviews and edits the form, then saves it with
``PUT /api/resume/profiles/{id}/form``, which also stores the derived facts ("Who I am").
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.auth import require_profile
from app.api.profiles import serialize_profile
from app.db.database import get_db
from app.ai.provider import get_configured_api_key
from app.db.models import Profile, utcnow
from app.resume import ResumeParseResult, UnsupportedResumeFormat, parse_resume
from app.resume.derive import form_to_who_i_am
from app.resume.form import (
    DEGREE_OPTIONS,
    EMPLOYMENT_TYPE_OPTIONS,
    INSTITUTE_CATEGORY_OPTIONS,
    PROFICIENCY_OPTIONS,
    SECTOR_OPTIONS,
    STREAM_OPTIONS,
    ProfileForm,
)
from app.resume.parser import MAX_RESUME_BYTES

router = APIRouter(prefix="/api/resume", tags=["resume"])

_ALLOWED_SUFFIXES = (".pdf", ".docx", ".txt", ".md", ".rtf", ".png", ".jpg", ".jpeg", ".webp")


@router.post("/parse", response_model=ResumeParseResult)
async def parse_resume_upload(file: UploadFile = File(...), db: Session = Depends(get_db)) -> ResumeParseResult:
    """Read a resume (PDF, DOCX, TXT or an image) and return the pre-filled, editable form."""
    content = await file.read(MAX_RESUME_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="The resume file is larger than 10 MB.")
    filename = file.filename or "resume"
    api_key = get_configured_api_key(db)
    try:
        # PDF parsing and the Gemini call are blocking: keep them off the event loop.
        return await run_in_threadpool(parse_resume, filename, content, api_key)
    except UnsupportedResumeFormat as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/options")
def form_options() -> dict[str, Any]:
    """Dropdown values used by the profile form (shared with the parser's mapping)."""
    return {
        "degrees": list(DEGREE_OPTIONS),
        "streams": list(STREAM_OPTIONS),
        "instituteCategories": list(INSTITUTE_CATEGORY_OPTIONS),
        "sectors": list(SECTOR_OPTIONS),
        "employmentTypes": list(EMPLOYMENT_TYPE_OPTIONS),
        "proficiency": list(PROFICIENCY_OPTIONS),
        "categories": ["UR", "EWS", "OBC", "SC", "ST"],
        "acceptedFileTypes": list(_ALLOWED_SUFFIXES),
    }


@router.put("/profiles/{profile_id}/form")
def save_profile_form(profile_id: int, form: ProfileForm, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Save the reviewed form to a profile and refresh its derived facts ("Who I am")."""
    require_profile(profile_id)
    profile = db.get(Profile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    who = form_to_who_i_am(form)
    # Keep the separate manual-entry form (saved through /api/profiles) when this form is saved.
    who.manual_details = profile.get_who_i_am().manual_details
    profile.set_who_i_am(who)
    if form.personal_info.full_name and form.personal_info.full_name.strip():
        profile.name = form.personal_info.full_name.strip()
    profile.mode = "hybrid" if profile.get_who_i_am().details else profile.mode
    profile.updated_at = utcnow()
    db.commit()
    db.refresh(profile)
    return serialize_profile(profile)


@router.get("/profiles/{profile_id}/form", response_model=ProfileForm | None)
def get_profile_form(profile_id: int, db: Session = Depends(get_db)) -> ProfileForm | None:
    """The form last saved for a profile, or null if it was never filled."""
    require_profile(profile_id)
    profile = db.get(Profile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    details = profile.get_who_i_am().details
    return ProfileForm.model_validate(details) if details else None
