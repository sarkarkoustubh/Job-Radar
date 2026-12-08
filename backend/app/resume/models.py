"""Generic resume data model shared by the resume parser and the profile form.

Field names match the shared form spec (see docs/RESUME_PARSER.md). Every field is optional:
a resume fills what it states, and the user completes or corrects the rest in the form.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import ProfileWhoIAm

EducationLevel = Literal["10th", "12th", "Diploma", "Bachelor's", "Master's", "PhD", "Other"]
EDUCATION_LEVELS: tuple[str, ...] = ("10th", "12th", "Diploma", "Bachelor's", "Master's", "PhD", "Other")


class PersonalInfo(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    dob: str | None = Field(default=None, description="Date of birth, YYYY-MM-DD")
    gender: str | None = Field(default=None, description="Male, Female or Other")
    state: str | None = None
    city: str | None = None
    category: str | None = Field(default=None, description="UR, EWS, OBC, SC or ST")
    is_pwbd: bool | None = None


class EducationEntry(BaseModel):
    level: EducationLevel = "Other"
    degree: str | None = Field(default=None, description='Degree as written, e.g. "B.Sc. Nursing", "B.Tech"')
    field: str | None = Field(default=None, description='Subject or stream, e.g. "Computer Science"')
    specialization: str | None = Field(default=None, description='Narrower focus, e.g. "Machine Learning"')
    institution: str | None = None
    university_or_board: str | None = None
    start_year: int | None = None
    end_year: int | None = None
    status: Literal["completed", "pursuing"] | None = None
    score: float | None = None
    score_type: Literal["percent", "cgpa"] | None = None
    score_scale: float | None = Field(default=None, description="Maximum of the CGPA scale, e.g. 10 or 4")


class ExperienceEntry(BaseModel):
    title: str | None = None
    organization: str | None = None
    start_date: str | None = Field(default=None, description="YYYY-MM")
    end_date: str | None = Field(default=None, description="YYYY-MM; empty when this is the current job")
    is_current: bool = False
    employment_type: str | None = Field(
        default=None, description="Full-time, Part-time, Contractual, Internship, Freelance, ... only if stated"
    )
    description: str | None = None


class ExamEntry(BaseModel):
    name: str
    year: int | None = None
    score_or_rank: str | None = None


class CertificationEntry(BaseModel):
    name: str
    issuer: str | None = None
    year: int | None = None
    expiry_year: int | None = None


class LanguageSkill(BaseModel):
    name: str
    proficiency: str | None = Field(
        default=None, description="Native, Fluent, Proficient, Intermediate or Basic, only if stated"
    )


class ResumeProfile(BaseModel):
    """Everything the parser can read from a resume, in a field-neutral shape."""

    personal: PersonalInfo = Field(default_factory=PersonalInfo)
    education: list[EducationEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    exams: list[ExamEntry] = Field(default_factory=list)
    certifications: list[CertificationEntry] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    language_skills: list[LanguageSkill] = Field(
        default_factory=list, description="Languages with their stated proficiency"
    )
    publications: list[str] = Field(default_factory=list)
    awards: list[str] = Field(default_factory=list, description="Awards, honours, scholarships, fellowships")
    affiliations: list[str] = Field(default_factory=list, description="Professional memberships, registrations")
    patents: list[str] = Field(default_factory=list)
    total_experience_years: float | None = Field(
        default=None, description="Calculated from experience dates (internships excluded)"
    )


class ResumeParseResult(BaseModel):
    """Response of the parser: the filled form plus how each part was obtained."""

    fill: "FormFill" = Field(description="The profile form, pre-filled, with confidence and checks")
    resume: ResumeProfile
    who_i_am: ProfileWhoIAm = Field(description="Facts derived for the eligibility engine")
    method: Literal["ai", "rules", "ai+rules", "none"]
    text_chars: int = 0
    is_scanned: bool = False
    sources: dict[str, str] = Field(
        default_factory=dict, description='Section -> "ai" or "rules", so the UI can ask the user to review'
    )
    warnings: list[str] = Field(default_factory=list)


from app.resume.form import FormFill  # noqa: E402  (form.py imports the models above)

ResumeParseResult.model_rebuild()
