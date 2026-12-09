"""Account details asked once, right after the first sign-in (`/api/account`).

Whether the user signed up with an email and password or with Google, they must give these details before
anything else in the app works: every other route answers 403 until then (``app.auth.require_profile``).
With sign-in off (local use) there is no account step.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.auth import auth_enabled, current_claims, require_account
from app.db.database import get_db
from app.db.models import Profile, utcnow

router = APIRouter(prefix="/api/account", tags=["account"])

STATES_AND_UTS = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry", "Outside India",
]
GENDERS = ["Male", "Female", "Other", "PreferNotToSay"]
QUALIFICATIONS = ["10th", "12th", "ITI", "Diploma", "Graduate", "Post Graduate", "PhD", "Other"]
MIN_AGE, MAX_AGE = 14, 80


class AccountDetails(BaseModel):
    full_name: str = Field(alias="fullName", min_length=2, max_length=100)
    phone_number: str = Field(alias="phoneNumber")
    date_of_birth: date = Field(alias="dateOfBirth")
    gender: Literal["Male", "Female", "Other", "PreferNotToSay"]
    state: str
    city: str | None = Field(default=None, max_length=100)
    highest_qualification: str = Field(alias="highestQualification")
    accepted_terms: bool = Field(alias="acceptedTerms")

    model_config = {"populate_by_name": True}

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = re.sub(r"\s+", " ", v).strip()
        if len(v) < 2 or not re.fullmatch(r"[^\W\d_][^\d_]*", v):
            raise ValueError("Enter your full name (letters only).")
        return v

    @field_validator("phone_number")
    @classmethod
    def _phone(cls, v: str) -> str:
        digits = re.sub(r"\D", "", v)
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if not re.fullmatch(r"[6-9]\d{9}", digits):
            raise ValueError("Enter a 10-digit Indian mobile number.")
        return digits

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date) -> date:
        today = date.today()
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if not MIN_AGE <= age <= MAX_AGE:
            raise ValueError(f"Check your date of birth (age must be between {MIN_AGE} and {MAX_AGE}).")
        return v

    @field_validator("state")
    @classmethod
    def _state(cls, v: str) -> str:
        if v not in STATES_AND_UTS:
            raise ValueError("Choose your state or union territory.")
        return v

    @field_validator("city")
    @classmethod
    def _city(cls, v: str | None) -> str | None:
        v = re.sub(r"\s+", " ", v or "").strip()
        return v or None

    @field_validator("highest_qualification")
    @classmethod
    def _qual(cls, v: str) -> str:
        if v not in QUALIFICATIONS:
            raise ValueError("Choose your highest qualification.")
        return v

    @field_validator("accepted_terms")
    @classmethod
    def _terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Please accept the terms to create your account.")
        return v

    def public(self) -> dict[str, Any]:
        return {
            "fullName": self.full_name, "phoneNumber": self.phone_number, "dateOfBirth": self.date_of_birth.isoformat(),
            "gender": self.gender, "state": self.state, "city": self.city,
            "highestQualification": self.highest_qualification,
        }


def _status(prof: Profile | None) -> dict[str, Any]:
    claims = current_claims() or {}
    meta = claims.get("user_metadata") or {}
    return {
        "enabled": auth_enabled(),
        "complete": (not auth_enabled()) or bool(prof and prof.account_completed_at),
        "email": claims.get("email") or "",
        "suggestedName": meta.get("full_name") or meta.get("name") or "",
        "account": prof.get_account() if prof else None,
        "options": {"states": STATES_AND_UTS, "genders": GENDERS, "qualifications": QUALIFICATIONS},
    }


@router.get("")
def get_account(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Whether the signed-in user has finished creating their account, and the choices for the form."""
    if not auth_enabled():
        return _status(None)
    return _status(db.get(Profile, require_account()))


@router.put("")
def save_account(details: AccountDetails, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Save the account details; from then on the rest of the app is open to this user."""
    if not auth_enabled():
        raise HTTPException(status_code=400, detail="Accounts are not in use on this server.")
    prof = db.get(Profile, require_account())
    if prof is None:
        raise HTTPException(status_code=404, detail="Your profile could not be found. Please sign in again.")
    prof.set_account(details.public())
    prof.name = details.full_name
    if prof.account_completed_at is None:
        prof.account_completed_at = utcnow()
    prof.updated_at = utcnow()
    db.commit()
    db.refresh(prof)
    return _status(prof)
