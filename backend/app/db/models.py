"""SQLAlchemy 2.0 ORM models for Job Radar."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base, SessionLocal, engine, get_db, init_db
from app.schemas import (
    AdState,
    BoundaryProof,
    CriterionCheck,
    EvaluationResult,
    ExtractedPost,
    MatchMode,
    ProfileWhatIWant,
    ProfileWhoIAm,
    RoleOverview,
    Verdict,
)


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


def _loads_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


class Profile(Base):
    """Candidate eligibility & preference profile ('Who I am' + 'What I want')."""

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

    runs: Mapped[list["Run"]] = relationship("Run", back_populates="profile")
    evaluations: Mapped[list["Evaluation"]] = relationship(
        "Evaluation", back_populates="profile", cascade="all, delete-orphan"
    )

    def get_who_i_am(self) -> ProfileWhoIAm:
        return ProfileWhoIAm.model_validate(_loads_dict(self.who_i_am_json))

    def set_who_i_am(self, value: ProfileWhoIAm | dict[str, Any]) -> None:
        payload = value.model_dump() if isinstance(value, ProfileWhoIAm) else value
        self.who_i_am_json = json.dumps(payload, ensure_ascii=False)

    def get_cv_who_i_am(self) -> ProfileWhoIAm | None:
        if not self.cv_who_i_am_json:
            return None
        return ProfileWhoIAm.model_validate(_loads_dict(self.cv_who_i_am_json))

    def set_cv_who_i_am(self, value: ProfileWhoIAm | dict[str, Any] | None) -> None:
        if value is None:
            self.cv_who_i_am_json = None
            return
        payload = value.model_dump() if isinstance(value, ProfileWhoIAm) else value
        self.cv_who_i_am_json = json.dumps(payload, ensure_ascii=False)

    def get_what_i_want(self) -> ProfileWhatIWant:
        return ProfileWhatIWant.model_validate(_loads_dict(self.what_i_want_json))

    def set_what_i_want(self, value: ProfileWhatIWant | dict[str, Any]) -> None:
        payload = value.model_dump() if isinstance(value, ProfileWhatIWant) else value
        self.what_i_want_json = json.dumps(payload, ensure_ascii=False)


class Source(Base):
    """Configured recruitment website connector or local PDF watch folder."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), default="plugin", nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="aggregator", nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    allowed_domains_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    baseline_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    health_alert: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    source_runs: Mapped[list["SourceRun"]] = relationship(
        "SourceRun", back_populates="source", cascade="all, delete-orphan"
    )
    sightings: Mapped[list["AdSighting"]] = relationship("AdSighting", back_populates="source")

    def get_config(self) -> dict[str, Any]:
        return _loads_dict(self.config_json)

    def set_config(self, config: dict[str, Any]) -> None:
        self.config_json = json.dumps(config, ensure_ascii=False)

    def get_allowed_domains(self) -> list[str]:
        return [str(x) for x in _loads_list(self.allowed_domains_json)]


class Run(Base):
    """A date-range scan execution across selected sources."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    date_from: Mapped[date] = mapped_column(Date, nullable=False)
    date_to: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True, nullable=False)
    trigger: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    source_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    sources_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sources_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    discovered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evaluated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    needs_check_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    coverage_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    profile: Mapped["Profile | None"] = relationship("Profile", back_populates="runs")
    source_runs: Mapped[list["SourceRun"]] = relationship(
        "SourceRun", back_populates="run", cascade="all, delete-orphan"
    )
    advertisements: Mapped[list["Advertisement"]] = relationship("Advertisement", back_populates="run")


class SourceRun(Base):
    """Per-source completeness audit and enumeration ledger for a Run."""

    __tablename__ = "source_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sources.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_key: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)

    pages_walked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    boundary_reached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    boundary_proof_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    page_gaps_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    discovered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evaluated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deduped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    coverage_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    relist_diff_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    health_alert: Mapped[str | None] = mapped_column(Text, nullable=True)
    errors_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    run: Mapped["Run"] = relationship("Run", back_populates="source_runs")
    source: Mapped["Source"] = relationship("Source", back_populates="source_runs")
    sightings: Mapped[list["AdSighting"]] = relationship("AdSighting", back_populates="source_run")

    def get_boundary_proof(self) -> BoundaryProof:
        return BoundaryProof.model_validate(_loads_dict(self.boundary_proof_json))

    def set_boundary_proof(self, bp: BoundaryProof | dict[str, Any]) -> None:
        data = bp.model_dump(mode="json") if isinstance(bp, BoundaryProof) else bp
        self.boundary_proof_json = json.dumps(data, ensure_ascii=False)
        self.boundary_reached = bool(data.get("reached", False))
        self.page_gaps_json = json.dumps(data.get("page_gaps", []), ensure_ascii=False)

    def get_errors(self) -> list[str]:
        return [str(x) for x in _loads_list(self.errors_json)]


class Advertisement(Base):
    """Canonical official advertisement tracked through the strict state machine."""

    __tablename__ = "advertisements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="SET NULL"), index=True, nullable=True
    )

    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    organization: Mapped[str | None] = mapped_column(String(300), index=True, nullable=True)
    advt_no: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(300), index=True, nullable=True)

    state: Mapped[str] = mapped_column(
        String(40), default=AdState.DISCOVERED.value, index=True, nullable=False
    )
    state_history_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    primary_listing_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    official_page_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    official_pdf_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    doc_sha256: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    doc_ext: Mapped[str | None] = mapped_column(String(16), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chars_extracted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    run: Mapped["Run | None"] = relationship("Run", back_populates="advertisements")
    sightings: Mapped[list["AdSighting"]] = relationship(
        "AdSighting", back_populates="advertisement", cascade="all, delete-orphan"
    )
    posts: Mapped[list["Post"]] = relationship(
        "Post", back_populates="advertisement", cascade="all, delete-orphan"
    )

    def get_state_history(self) -> list[dict[str, Any]]:
        return [item for item in _loads_list(self.state_history_json) if isinstance(item, dict)]

    def record_transition(
        self, new_state: AdState | str, note: str = "", **evidence: Any
    ) -> None:
        """Transition advertisement state and append timestamped audit trail entry."""
        state_val = new_state.value if isinstance(new_state, AdState) else str(new_state)
        history = self.get_state_history()
        entry: dict[str, Any] = {
            "state": state_val,
            "timestamp": utcnow().isoformat(),
        }
        if note:
            entry["note"] = note
        for k, v in evidence.items():
            if v is not None:
                entry[k] = v
        history.append(entry)
        self.state = state_val
        self.state_history_json = json.dumps(history, ensure_ascii=False)
        if state_val == AdState.FAILED.value and note:
            self.failure_reason = note
        elif state_val == AdState.EVALUATED.value:
            self.failure_reason = None
        self.updated_at = utcnow()


class AdSighting(Base):
    """Record of an Advertisement being discovered on a specific source website/PDF."""

    __tablename__ = "ad_sightings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertisement_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("advertisements.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sources.id", ondelete="SET NULL"), index=True, nullable=True
    )
    source_run_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("source_runs.id", ondelete="SET NULL"), index=True, nullable=True
    )
    run_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="SET NULL"), index=True, nullable=True
    )

    source_key: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    listing_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    listed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    page_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    raw_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    direct_official_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    advertisement: Mapped["Advertisement"] = relationship("Advertisement", back_populates="sightings")
    source: Mapped["Source | None"] = relationship("Source", back_populates="sightings")
    source_run: Mapped["SourceRun | None"] = relationship("SourceRun", back_populates="sightings")


class Post(Base):
    """An individual recruitment post extracted from an official Advertisement."""

    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertisement_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("advertisements.id", ondelete="CASCADE"), index=True, nullable=False
    )

    post_title: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    organization: Mapped[str] = mapped_column(String(300), default="", index=True, nullable=False)
    advt_no: Mapped[str | None] = mapped_column(String(200), nullable=True)

    vacancies_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vacancies_breakdown_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    pay_level: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_date: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_date: Mapped[str | None] = mapped_column(String(100), nullable=True)
    age_limit: Mapped[str | None] = mapped_column(String(200), nullable=True)
    fee: Mapped[str | None] = mapped_column(String(300), nullable=True)
    selection_process: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(300), nullable=True)
    apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    raw_eligibility_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    required_degrees_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    required_subjects_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    any_discipline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_marks_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    required_exams_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    phd_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phd_exempted_by_net: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    max_age_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_quotes_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    advertisement: Mapped["Advertisement"] = relationship("Advertisement", back_populates="posts")
    evaluations: Mapped[list["Evaluation"]] = relationship(
        "Evaluation", back_populates="post", cascade="all, delete-orphan"
    )
    ai_summary: Mapped["AISummary | None"] = relationship(
        "AISummary", back_populates="post", uselist=False, cascade="all, delete-orphan"
    )
    tracker_entries: Mapped[list["Tracker"]] = relationship(
        "Tracker", back_populates="post", cascade="all, delete-orphan"
    )

    def to_extracted_post(self) -> ExtractedPost:
        """Reconstruct ExtractedPost Pydantic model from ORM row."""
        return ExtractedPost(
            post_title=self.post_title,
            organization=self.organization,
            advt_no=self.advt_no,
            vacancies_total=self.vacancies_total,
            vacancies_breakdown=_loads_dict(self.vacancies_breakdown_json),
            pay_level=self.pay_level,
            start_date=self.start_date,
            last_date=self.last_date,
            age_limit=self.age_limit,
            fee=self.fee,
            selection_process=self.selection_process,
            location=self.location,
            raw_eligibility_text=self.raw_eligibility_text,
            required_degrees=[str(x) for x in _loads_list(self.required_degrees_json)],
            required_subjects=[str(x) for x in _loads_list(self.required_subjects_json)],
            any_discipline=self.any_discipline,
            min_marks_percent=self.min_marks_percent,
            required_exams=[str(x) for x in _loads_list(self.required_exams_json)],
            phd_required=self.phd_required,
            phd_exempted_by_net=self.phd_exempted_by_net,
            min_experience_years=self.min_experience_years,
            max_age_years=self.max_age_years,
            evidence_quotes={str(k): str(v) for k, v in _loads_dict(self.evidence_quotes_json).items()},
            apply_url=self.apply_url,
        )

    @classmethod
    def from_extracted_post(cls, advertisement_id: int, ep: ExtractedPost) -> "Post":
        """Build a Post ORM instance from an ExtractedPost Pydantic model."""
        return cls(
            advertisement_id=advertisement_id,
            post_title=ep.post_title,
            organization=ep.organization,
            advt_no=ep.advt_no,
            vacancies_total=ep.vacancies_total,
            vacancies_breakdown_json=json.dumps(ep.vacancies_breakdown, ensure_ascii=False),
            pay_level=ep.pay_level,
            start_date=ep.start_date,
            last_date=ep.last_date,
            age_limit=ep.age_limit,
            fee=ep.fee,
            selection_process=ep.selection_process,
            location=ep.location,
            apply_url=ep.apply_url,
            raw_eligibility_text=ep.raw_eligibility_text,
            required_degrees_json=json.dumps(ep.required_degrees, ensure_ascii=False),
            required_subjects_json=json.dumps(ep.required_subjects, ensure_ascii=False),
            any_discipline=ep.any_discipline,
            min_marks_percent=ep.min_marks_percent,
            required_exams_json=json.dumps(ep.required_exams, ensure_ascii=False),
            phd_required=ep.phd_required,
            phd_exempted_by_net=ep.phd_exempted_by_net,
            min_experience_years=ep.min_experience_years,
            max_age_years=ep.max_age_years,
            evidence_quotes_json=json.dumps(ep.evidence_quotes, ensure_ascii=False),
        )


class Evaluation(Base):
    """Cached eligibility evaluation verdict & checklist for (Post, Profile, MatchMode)."""

    __tablename__ = "evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    profile_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    mode: Mapped[str] = mapped_column(String(32), default=MatchMode.hybrid.value, nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checklist_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    post: Mapped["Post"] = relationship("Post", back_populates="evaluations")
    profile: Mapped["Profile"] = relationship("Profile", back_populates="evaluations")

    def get_checklist(self) -> list[dict[str, Any]]:
        return [item for item in _loads_list(self.checklist_json) if isinstance(item, dict)]

    def to_evaluation_result(self) -> EvaluationResult:
        return EvaluationResult(
            verdict=Verdict(self.verdict),
            summary=self.summary,
            checklist=[CriterionCheck.model_validate(c) for c in self.get_checklist()],
        )


class AISummary(Base):
    """Plain-English AI Role Overview for a Post."""

    __tablename__ = "ai_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    day_to_day_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    career_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    post: Mapped["Post"] = relationship("Post", back_populates="ai_summary")

    def to_role_overview(self) -> RoleOverview:
        return RoleOverview(
            summary=self.summary,
            day_to_day=[str(x) for x in _loads_list(self.day_to_day_json)],
            career_path=self.career_path,
            is_ai_generated=self.is_ai_generated,
        )


class Tracker(Base):
    """Saved / Applied / Notes tracker state per Post."""

    __tablename__ = "tracker"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("posts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    profile_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("profiles.id", ondelete="SET NULL"), index=True, nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="none", index=True, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    post: Mapped["Post"] = relationship("Post", back_populates="tracker_entries")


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


__all__ = [
    "AISummary",
    "AdSighting",
    "Advertisement",
    "Base",
    "Evaluation",
    "Post",
    "Profile",
    "Run",
    "SessionLocal",
    "Setting",
    "Source",
    "SourceRun",
    "Tracker",
    "engine",
    "get_db",
    "init_db",
    "utcnow",
]
