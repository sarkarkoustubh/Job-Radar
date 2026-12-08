"""Shared Pydantic v2 schemas and enums used across all Job Radar backend modules."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AdState(str, Enum):
    """Strict per-advertisement processing state machine states."""

    DISCOVERED = "DISCOVERED"
    LISTING_PAGE_READ = "LISTING_PAGE_READ"
    OFFICIAL_LINK_FOUND = "OFFICIAL_LINK_FOUND"
    OFFICIAL_DOC_DOWNLOADED = "OFFICIAL_DOC_DOWNLOADED"
    TEXT_EXTRACTED = "TEXT_EXTRACTED"
    POSTS_EXTRACTED = "POSTS_EXTRACTED"
    EVALUATED = "EVALUATED"
    FAILED = "FAILED"


class MatchMode(str, Enum):
    """Three supported candidate eligibility evaluation modes."""

    cv_only = "cv_only"
    manual_only = "manual_only"
    hybrid = "hybrid"

    # Uppercase aliases so both MatchMode.cv_only and MatchMode.CV_ONLY work
    CV_ONLY = "cv_only"
    MANUAL_ONLY = "manual_only"
    HYBRID = "hybrid"


class Verdict(str, Enum):
    """Per-post eligibility evaluation verdict."""

    ELIGIBLE = "ELIGIBLE"
    NEEDS_CHECK = "NEEDS_CHECK"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"


class RunStatus(str, Enum):
    """Completeness audit status for a scan run or source run."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"
    INCOMPLETE = "INCOMPLETE"
    FAILED = "FAILED"


class TrackerStatus(str, Enum):
    """User tracking state for an individual job post."""

    none = "none"
    saved = "saved"
    applied = "applied"
    dismissed = "dismissed"

    NONE = "none"
    SAVED = "saved"
    APPLIED = "applied"
    DISMISSED = "dismissed"


class Sighting(BaseModel):
    """A single listing sighting discovered on a source website or PDF watch folder."""

    model_config = ConfigDict(from_attributes=True)

    source_key: str
    source_name: str
    listing_url: str
    title: str
    listed_date: date | None = None
    page_number: int = 1
    raw_snippet: str = ""
    direct_official_url: str | None = None


class BoundaryProof(BaseModel):
    """Mathematical completeness proof for date-range pagination on a source."""

    model_config = ConfigDict(from_attributes=True)

    reached: bool = False
    stop_reason: str = ""
    last_page: int = 0
    oldest_item_date: date | None = None
    newest_item_date: date | None = None
    cross_checked_source: str | None = None
    page_gaps: list[int] = Field(default_factory=list)


class ConnectorEnumerationResult(BaseModel):
    """Complete result returned by a connector's date-range enumeration."""

    model_config = ConfigDict(from_attributes=True)

    source_key: str
    pages_walked: int = 0
    sightings: list[Sighting] = Field(default_factory=list)
    boundary_proof: BoundaryProof = Field(default_factory=BoundaryProof)
    errors: list[str] = Field(default_factory=list)


class ExtractedPost(BaseModel):
    """Structured recruitment post extracted from an official notification PDF/page."""

    model_config = ConfigDict(from_attributes=True)

    post_title: str
    organization: str = ""
    advt_no: str | None = None
    vacancies_total: int | None = None
    vacancies_breakdown: dict[str, Any] = Field(default_factory=dict)
    pay_level: str | None = None
    start_date: str | None = None
    last_date: str | None = None
    age_limit: str | None = None
    fee: str | None = None
    selection_process: str | None = None
    location: str | None = None
    raw_eligibility_text: str = ""
    required_degrees: list[str] = Field(default_factory=list)
    required_subjects: list[str] = Field(default_factory=list)
    any_discipline: bool = False
    min_marks_percent: float | None = None
    required_exams: list[str] = Field(default_factory=list)
    phd_required: bool = False
    phd_exempted_by_net: bool = False
    min_experience_years: float = 0.0
    max_age_years: int | None = None
    evidence_quotes: dict[str, str] = Field(default_factory=dict)
    apply_url: str | None = None


class ProfileWhoIAm(BaseModel):
    """Candidate factual qualifications ('Who I am') used for hard eligibility checks."""

    model_config = ConfigDict(from_attributes=True)

    highest_degree: str = "M.Sc."
    degrees: list[str] = Field(default_factory=lambda: ["B.Sc.", "M.Sc."])
    subjects: list[str] = Field(default_factory=lambda: ["Mathematics"])
    marks_percent: float | None = 65.0
    exams: list[str] = Field(default_factory=lambda: ["NET", "GATE"])
    has_phd: bool = False
    experience_years: float = 0.0
    dob: str | None = None
    age_years: int | None = 25
    category: str = "UR"
    is_pwbd: bool = False
    skills: list[str] = Field(default_factory=list)


class ProfileWhatIWant(BaseModel):
    """Candidate preference filters ('What I want') used to narrow/filter jobs."""

    model_config = ConfigDict(from_attributes=True)

    job_types: list[str] = Field(default_factory=list)
    preferred_states: list[str] = Field(default_factory=list)
    min_pay_level: int | None = None
    keywords: list[str] = Field(default_factory=list)


class CriterionCheck(BaseModel):
    """Single rule evaluation line item with verbatim quoted evidence from official ad."""

    model_config = ConfigDict(from_attributes=True)

    criterion: str
    label: str
    status: Literal["pass", "fail", "check"]
    requirement: str = ""
    candidate_value: str = ""
    evidence_quote: str = ""


class EvaluationResult(BaseModel):
    """Overall eligibility verdict and per-criterion checklist for a post."""

    model_config = ConfigDict(from_attributes=True)

    verdict: Verdict
    summary: str = ""
    checklist: list[CriterionCheck] = Field(default_factory=list)


class RoleOverview(BaseModel):
    """Plain-English AI role guide explaining duties and career path."""

    model_config = ConfigDict(from_attributes=True)

    summary: str
    day_to_day: list[str] = Field(default_factory=list)
    career_path: str = ""
    is_ai_generated: bool = True
