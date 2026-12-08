"""Convert a generic ResumeProfile into the eligibility engine's ProfileWhoIAm."""

from __future__ import annotations

from datetime import date
import re
from typing import TYPE_CHECKING

from app.resume.taxonomy import canonicalize_exam, choose_highest_degree
from app.resume.models import EducationEntry, ResumeProfile
from app.schemas import ProfileWhoIAm

if TYPE_CHECKING:
    from app.resume.form import ProfileForm

_I = re.IGNORECASE
# Degree text -> canonical tag used by the eligibility rules (see eligibility/taxonomy.py).
_CANONICAL: list[tuple[str, re.Pattern[str]]] = [
    ("B.E./B.Tech.", re.compile(r"\bb\.?\s?tech|\bb\.?\s?e\b\.?|bachelor\s+of\s+(?:technology|engineering)", _I)),
    ("M.E./M.Tech.", re.compile(r"\bm\.?\s?tech|\bm\.?\s?e\b\.?|master\s+of\s+(?:technology|engineering)", _I)),
    ("B.Sc.", re.compile(r"\bb\.?\s?sc\b|bachelor\s+of\s+science|\bb\.?\s?s\b\.?", _I)),
    ("M.Sc.", re.compile(r"\bm\.?\s?sc\b|master\s+of\s+science|\bm\.?\s?s\b\.?(?!\s*office)", _I)),
    ("B.Com.", re.compile(r"\bb\.?\s?com\b|bachelor\s+of\s+commerce", _I)),
    ("M.Com.", re.compile(r"\bm\.?\s?com\b|master\s+of\s+commerce", _I)),
    ("BBA", re.compile(r"\bbba\b|\bbbm\b|\bbms\b|bachelor\s+of\s+business", _I)),
    ("MBA", re.compile(r"\bmba\b|\bpgdm\b|master\s+of\s+business", _I)),
    ("BCA", re.compile(r"\bbca\b|bachelor\s+of\s+computer\s+application", _I)),
    ("MCA", re.compile(r"\bmca\b|master\s+of\s+computer\s+application", _I)),
    ("LL.B.", re.compile(r"\bll\.?\s?b\b|bachelor\s+of\s+laws?", _I)),
    ("B.A.", re.compile(r"\bb\.?\s?a\b\.?|bachelor\s+of\s+arts", _I)),
    ("M.A.", re.compile(r"\bm\.?\s?a\b\.?|master\s+of\s+arts", _I)),
]
_LEVEL_FALLBACK = {
    "PhD": "Ph.D.", "Master's": "Master's", "Bachelor's": "Bachelor's", "Diploma": "Diploma",
    "12th": "12th", "10th": "10th",
}


def canonical_degree(entry: EducationEntry) -> str | None:
    if entry.level in ("10th", "12th", "PhD"):
        return _LEVEL_FALLBACK[entry.level]
    if entry.level == "Other":
        return "ITI" if re.search(r"\bI\.?T\.?I\b|industrial\s+training", entry.degree or "", _I) else None
    text = entry.degree or ""
    for tag, pat in _CANONICAL:
        if pat.search(text):
            # keep the level consistent (a "Master's" entry never maps to a bachelor tag, and vice versa)
            if entry.level in ("Master's", "Bachelor's") and (entry.level == "Master's") == tag.startswith("M"):
                return tag
    return _LEVEL_FALLBACK.get(entry.level)


def _to_percent(e: EducationEntry) -> float | None:
    if e.score is None:
        return None
    if e.score_type == "cgpa":
        scale = e.score_scale or 10.0
        # The common Indian conversion for a 10-point CGPA is x 9.5.
        return round(min(e.score * 9.5, 100.0), 1) if scale == 10 else round(e.score / scale * 100.0, 1)
    return e.score


def _age(dob: str | None, today: date | None = None) -> int | None:
    if not dob:
        return None
    try:
        d = date.fromisoformat(dob)
    except ValueError:
        return None
    ref = today or date.today()
    years = ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))
    return years if 14 <= years <= 85 else None


def to_who_i_am(profile: ResumeProfile) -> ProfileWhoIAm:
    """Summary facts ("Who I am"). Only completed qualifications count as held degrees."""
    completed = [e for e in profile.education if e.status != "pursuing"]
    degrees: list[str] = []
    for e in completed:
        tag = canonical_degree(e)
        if tag and tag not in degrees:
            degrees.append(tag)
    highest = choose_highest_degree(degrees, fallback="") if degrees else ""

    subjects: list[str] = []
    for e in profile.education:
        if e.level in ("Bachelor's", "Master's", "PhD", "Diploma") and e.field and e.field not in subjects:
            subjects.append(e.field)

    # Marks of the highest completed qualification that states a score.
    rank = {"10th": 1, "12th": 2, "Other": 2, "Diploma": 3, "Bachelor's": 4, "Master's": 5, "PhD": 6}
    scored = sorted((e for e in completed if e.score is not None), key=lambda e: rank.get(e.level, 0), reverse=True)
    marks = _to_percent(scored[0]) if scored else None

    exams: list[str] = []
    for ex in profile.exams:
        for tag in sorted(canonicalize_exam(ex.name)):
            if tag not in exams:
                exams.append(tag)

    pi = profile.personal
    return ProfileWhoIAm(
        highest_degree=highest,
        degrees=degrees,
        subjects=subjects,
        marks_percent=marks,
        exams=exams,
        has_phd=any(e.level == "PhD" and e.status != "pursuing" for e in profile.education),
        experience_years=profile.total_experience_years or 0.0,
        dob=pi.dob,
        age_years=_age(pi.dob),
        category=pi.category or "UR",
        is_pwbd=bool(pi.is_pwbd),
        skills=list(profile.skills),
    )


# --- the edited form -> eligibility facts --------------------------------------

_FORM_LEVEL = {
    "10th": "10th", "12th": "12th", "Diploma": "Diploma", "PhD": "PhD", "Post Doc": "PhD",
    "B.A": "Bachelor's", "B.Sc": "Bachelor's", "B.Tech": "Bachelor's", "B.Com": "Bachelor's", "B.Ed": "Bachelor's",
    "BCA": "Bachelor's", "B.Pharm": "Bachelor's", "M.A": "Master's", "M.Sc": "Master's", "M.Tech": "Master's",
    "M.Com": "Master's", "M.Ed": "Master's", "MBA": "Master's", "MCA": "Master's", "M.Pharm": "Master's",
}


def form_to_resume(form: "ProfileForm") -> ResumeProfile:
    """Rebuild a ResumeProfile from the (user-edited) form so the same derivation applies."""
    from app.resume.models import (
        CertificationEntry,
        ExamEntry,
        ExperienceEntry,
        LanguageSkill,
        PersonalInfo,
    )

    pi = form.personal_info
    elig = form.eligibility
    pwd = (elig.pwd_status or {}).get("isPwd") if isinstance(elig.pwd_status, dict) else None
    education: list[EducationEntry] = []
    for ed in form.education:
        level = _FORM_LEVEL.get(ed.degree) or (ed.level if ed.level in _LEVEL_FALLBACK or ed.level == "Other" else "Other")
        degree_text = ed.degree_text if ed.degree == "Other" or not ed.degree else ed.degree
        field = ed.stream_other if ed.stream == "Other" else ed.stream
        marks = ed.marks_or_cgpa
        education.append(EducationEntry(
            level=level,  # type: ignore[arg-type]
            degree=degree_text, field=field, specialization=ed.specialization,
            institution=ed.university, university_or_board=ed.affiliated_to,
            start_year=ed.start_year, end_year=ed.graduation_year,
            status="pursuing" if ed.currently_pursuing else "completed",
            score=marks.value if marks else None,
            score_type=None if not marks else "percent" if marks.scale == "100" else "cgpa",
            score_scale=None if not marks or marks.scale == "100" else float(marks.scale),
        ))
    experience = [
        ExperienceEntry(title=x.job_title, organization=x.organization, start_date=x.start_date,
                        end_date=None if x.is_current_job else x.end_date, is_current=x.is_current_job,
                        employment_type=x.employment_type, description=x.responsibilities)
        for x in form.experience
    ]
    ls = form.languages_and_skills
    extra = form.additional_qualifications
    category = (elig.category or "").strip().upper() or None
    if category == "GENERAL":
        category = "UR"
    return ResumeProfile(
        personal=PersonalInfo(
            full_name=pi.full_name, email=pi.email, phone=pi.phone_number, dob=pi.date_of_birth, gender=pi.gender,
            state=pi.state, city=pi.current_city, category=category, is_pwbd=bool(pwd) if pwd is not None else None,
        ),
        education=education,
        experience=experience,
        exams=[ExamEntry(name=x.name, year=x.year, score_or_rank=x.score_or_rank) for x in extra.competitive_exams],
        certifications=[CertificationEntry(name=c.name, issuer=c.issuing_organization, year=c.issue_year,
                                           expiry_year=c.expiry_year) for c in ls.certifications],
        skills=list(ls.skills),
        languages=[lang.language for lang in ls.languages],
        language_skills=[LanguageSkill(name=lang.language, proficiency=lang.proficiency) for lang in ls.languages],
        publications=list(extra.publications), awards=list(extra.awards), affiliations=list(extra.affiliations),
        patents=list(extra.patents),
    )


def form_to_who_i_am(form: "ProfileForm") -> ProfileWhoIAm:
    from app.resume.experience import total_experience_years

    profile = form_to_resume(form)
    profile.total_experience_years = total_experience_years(profile.experience)
    who = to_who_i_am(profile)
    who.details = form.model_dump(mode="json", by_alias=True)
    return who
