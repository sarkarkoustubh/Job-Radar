"""Combine the AI reading and the rule-based reading into one result, and tidy the values."""

from __future__ import annotations

import re

from app.resume.experience import stated_total_years, total_experience_years
from app.resume.models import EducationEntry, ExperienceEntry, LanguageSkill, PersonalInfo, ResumeProfile
from app.utils.dates import normalize_date_str


_SECTIONS = (
    "personal", "education", "experience", "exams", "certifications", "skills", "languages",
    "language_skills", "publications", "awards", "affiliations", "patents",
)
_PROFICIENCY = {"native": "Native", "fluent": "Fluent", "proficient": "Proficient",
                "intermediate": "Intermediate", "basic": "Basic"}


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _grounded(value: str | None, text_norm: str, text_digits: str) -> bool:
    """True when an AI-provided string can be found in the resume text (so it was not invented)."""
    if not value:
        return False
    if not text_norm:
        return True  # scanned/image resume: nothing to check against
    digits = re.sub(r"\D", "", value)
    if len(digits) >= 8:
        return digits[-10:] in text_digits
    tokens = [t for t in _norm(value).split() if len(t) > 1]
    if not tokens:
        return True
    found = sum(1 for t in tokens if f" {t} " in f" {text_norm} ")
    return found / len(tokens) >= 0.6


def _similar(a: str | None, b: str | None) -> float:
    ta, tb = set(_norm(a).split()), set(_norm(b).split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _merge_personal(ai: PersonalInfo, rules: PersonalInfo, text_norm: str, text_digits: str) -> PersonalInfo:
    out = PersonalInfo()
    for name in PersonalInfo.model_fields:
        a, r = getattr(ai, name), getattr(rules, name)
        if name in ("full_name", "email", "phone") and a and not _grounded(a, text_norm, text_digits):
            a = None
        setattr(out, name, a if a not in (None, "") else r)
    return out


def _match_education(e: EducationEntry, pool: list[EducationEntry]) -> EducationEntry | None:
    same_level = [p for p in pool if p.level == e.level]
    if len(same_level) == 1:
        return same_level[0]
    best = max(same_level, key=lambda p: (_similar(p.degree, e.degree) + _similar(p.field, e.field)
                                           + (1 if p.end_year and p.end_year == e.end_year else 0)), default=None)
    return best


def _merge_education(ai: list[EducationEntry], rules: list[EducationEntry], text_norm: str, text_digits: str) -> list[EducationEntry]:
    if not ai:
        return rules
    out: list[EducationEntry] = []
    for e in ai:
        if e.institution and not _grounded(e.institution, text_norm, text_digits):
            e.institution = None
        m = _match_education(e, rules)
        if m:
            for name in EducationEntry.model_fields:
                if getattr(e, name) in (None, "") and getattr(m, name) not in (None, ""):
                    setattr(e, name, getattr(m, name))
        out.append(e)
    # qualifications the AI skipped but the rules found
    for r in rules:
        if not any(o.level == r.level and (_similar(o.degree, r.degree) > 0.3 or o.end_year == r.end_year) for o in out):
            out.append(r)
    return out


def _merge_experience(ai: list[ExperienceEntry], rules: list[ExperienceEntry]) -> list[ExperienceEntry]:
    if not ai:
        return rules
    for e in ai:
        best = max(rules, key=lambda r: _similar(r.organization, e.organization) + _similar(r.title, e.title), default=None)
        if best and (_similar(best.organization, e.organization) + _similar(best.title, e.title)) >= 0.5:
            for name in ("start_date", "end_date", "title", "organization", "description", "employment_type"):
                if getattr(e, name) in (None, "") and getattr(best, name) not in (None, ""):
                    setattr(e, name, getattr(best, name))
    return ai


def _union(primary: list[str], extra: list[str]) -> list[str]:
    seen = {s.lower() for s in primary}
    out = list(primary)
    for s in extra:
        if s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def merge_profiles(ai: ResumeProfile | None, rules: ResumeProfile, text: str) -> tuple[ResumeProfile, dict[str, str]]:
    """Return the merged profile and, per section, where the values came from ("ai", "rules", "ai+rules")."""
    sources: dict[str, str] = {}
    if ai is None:
        merged = rules.model_copy(deep=True)
        sources = {k: "rules" for k in _SECTIONS}
    else:
        text_norm = _norm(text)
        text_digits = re.sub(r"\D", "", text)
        merged = ResumeProfile(
            personal=_merge_personal(ai.personal, rules.personal, text_norm, text_digits),
            education=_merge_education(ai.education, rules.education, text_norm, text_digits),
            experience=_merge_experience(ai.experience, rules.experience),
            exams=ai.exams or rules.exams,
            certifications=ai.certifications or rules.certifications,
            skills=_union(ai.skills, rules.skills) if ai.skills else rules.skills,
            languages=_union(ai.languages, rules.languages),
            language_skills=_merge_language_skills(ai, rules),
            publications=ai.publications or rules.publications,
            awards=ai.awards or rules.awards,
            affiliations=ai.affiliations or rules.affiliations,
            patents=ai.patents or rules.patents,
        )
        for name in _SECTIONS:
            a, r = getattr(ai, name), getattr(rules, name)
            a_has = bool(a.model_dump(exclude_none=True)) if name == "personal" else bool(a)
            r_has = bool(r.model_dump(exclude_none=True)) if name == "personal" else bool(r)
            sources[name] = "ai+rules" if a_has and r_has else "ai" if a_has else "rules"
        for ex in rules.exams:
            if not any(_norm(ex.name) in _norm(e.name) or _norm(e.name) in _norm(ex.name) for e in merged.exams):
                merged.exams.append(ex)

    _tidy(merged)
    merged.total_experience_years = total_experience_years(merged.experience)
    if merged.total_experience_years is None:
        merged.total_experience_years = rules.total_experience_years
    if merged.total_experience_years is None:
        merged.total_experience_years = stated_total_years(text)
    return merged, sources


def _merge_language_skills(ai: ResumeProfile, rules: ResumeProfile) -> list[LanguageSkill]:
    out = [ls.model_copy() for ls in ai.language_skills]
    for r in rules.language_skills:
        mine = next((o for o in out if o.name.lower() == r.name.lower()), None)
        if mine is None:
            out.append(r.model_copy())
        elif not mine.proficiency:
            mine.proficiency = r.proficiency
    return out


def _tidy(p: ResumeProfile) -> None:
    pi = p.personal
    if pi.dob:
        iso = normalize_date_str(pi.dob)
        pi.dob = iso if iso and re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso) else None
    if pi.email:
        pi.email = pi.email.strip().lower()
    if pi.category:
        c = pi.category.strip().upper()
        pi.category = "UR" if c in {"GENERAL", "GEN", "UNRESERVED", "OPEN"} else "OBC" if c.startswith("OBC") else c
        if pi.category not in {"UR", "EWS", "OBC", "SC", "ST"}:
            pi.category = None
    if pi.gender:
        g = pi.gender.strip().lower()
        pi.gender = "Female" if g.startswith("f") else "Male" if g.startswith("m") else "Other"
    for e in p.education:
        if e.score is not None and e.score_type is None:
            e.score_type = "percent" if e.score > 10 else "cgpa"
        if e.score_type == "cgpa" and e.score_scale is None and e.score is not None:
            e.score_scale = 4.0 if e.score <= 4.0 else 10.0
        if e.score_type == "percent":
            e.score_scale = None
        if e.status is None and (e.degree or e.end_year):
            e.status = "completed"
    for x in p.experience:
        if x.is_current:
            x.end_date = None
    p.skills = [s.strip() for s in p.skills if s and s.strip()]
    p.languages = [s.strip() for s in p.languages if s and s.strip()]
    for ls in p.language_skills:
        ls.name = ls.name.strip()
        ls.proficiency = _proficiency(ls.proficiency)
        if ls.name and ls.name.lower() not in {x.lower() for x in p.languages}:
            p.languages.append(ls.name)
    for name in ("publications", "awards", "affiliations", "patents"):
        setattr(p, name, [s.strip() for s in getattr(p, name) if s and s.strip()])


def _proficiency(value: str | None) -> str | None:
    """Map free wording ("mother tongue", "C1", "working knowledge") onto the form's levels."""
    if not value:
        return None
    from app.resume.lists import _PROFICIENCY as LEVELS

    low = value.strip().lower()
    if low in _PROFICIENCY:
        return _PROFICIENCY[low]
    return next((lvl for lvl, pat in LEVELS if pat.search(value)), None)
