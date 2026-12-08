"""Rule-based (no AI) resume parser: works offline on any text-based resume."""

from __future__ import annotations

from app.resume.education import extract_education
from app.resume.experience import extract_experience, stated_total_years, total_experience_years
from app.resume.lists import (
    extract_certifications,
    extract_exams,
    extract_items,
    extract_language_skills,
    extract_languages,
    extract_skills,
)
from app.resume.models import ResumeProfile
from app.resume.personal import extract_personal
from app.resume.sections import split_sections


def parse_resume_text_rules(text: str) -> ResumeProfile:
    sections = split_sections(text)
    experience = extract_experience(sections)
    total = total_experience_years(experience)
    if total is None:
        total = stated_total_years("\n".join(sections.get("experience") + sections.get("summary") + sections.header))
    return ResumeProfile(
        personal=extract_personal(sections, text),
        education=extract_education(sections),
        experience=experience,
        exams=extract_exams(sections),
        certifications=extract_certifications(sections),
        skills=extract_skills(sections, text),
        languages=extract_languages(sections),
        language_skills=extract_language_skills(sections),
        publications=extract_items(sections, "publications"),
        awards=extract_items(sections, "achievements"),
        affiliations=extract_items(sections, "affiliations"),
        patents=extract_items(sections, "patents"),
        total_experience_years=total,
    )
