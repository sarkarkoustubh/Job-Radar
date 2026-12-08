"""Shared Pydantic v2 schemas: the candidate profile facts and preferences."""

from __future__ import annotations


from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MatchMode(str, Enum):
    """How a profile was filled: from a CV, manually, or both."""

    cv_only = "cv_only"
    manual_only = "manual_only"
    hybrid = "hybrid"

    # Uppercase aliases so both MatchMode.cv_only and MatchMode.CV_ONLY work
    CV_ONLY = "cv_only"
    MANUAL_ONLY = "manual_only"
    HYBRID = "hybrid"


class ProfileWhoIAm(BaseModel):
    """Candidate facts ("Who I am") derived from the profile form."""

    model_config = ConfigDict(from_attributes=True)

    highest_degree: str = ""
    degrees: list[str] = Field(default_factory=list)
    subjects: list[str] = Field(default_factory=list)
    marks_percent: float | None = None
    exams: list[str] = Field(default_factory=list)
    has_phd: bool = False
    experience_years: float = 0.0
    dob: str | None = None
    age_years: int | None = None
    category: str = "UR"
    is_pwbd: bool = False
    skills: list[str] = Field(default_factory=list)
    details: dict[str, Any] | None = Field(
        default=None, description="The full profile form (camelCase, docs/PROFILE_FIELDS_SPEC.md) when filled"
    )
    manual_details: dict[str, Any] | None = Field(
        default=None, description="The step-by-step manual entry form (frontend/src/types/manualProfile.ts) when filled"
    )


class ProfileWhatIWant(BaseModel):
    """Candidate preferences ("What I want")."""

    model_config = ConfigDict(from_attributes=True)

    job_types: list[str] = Field(default_factory=list)
    preferred_states: list[str] = Field(default_factory=list)
    min_pay_level: int | None = None
    keywords: list[str] = Field(default_factory=list)
