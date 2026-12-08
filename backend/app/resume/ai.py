"""Read a resume with Gemini (vision for PDFs/images, text for DOCX/TXT)."""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import ValidationError

from app.ai.provider import AIProvider
from app.resume.models import ResumeProfile
from app.resume.text import ExtractedText

logger = logging.getLogger(__name__)

_MAX_TEXT_CHARS = 40_000
_MAX_FILE_BYTES = 15 * 1024 * 1024

SYSTEM_INSTRUCTION = """You extract structured data from a job candidate's resume (CV). The candidate can be from
any field: engineering, science, arts, commerce, law, medicine, nursing, teaching, design, trades, and so on.

Rules:
- Copy values exactly as they appear in the resume. Never guess or invent. Use null when something is not stated.
- personal.full_name: the candidate's own name (not a parent's name).
- personal.phone: digits with country code if shown, e.g. "+919876543210".
- personal.dob: YYYY-MM-DD. personal.gender: Male, Female or Other, only if stated.
- personal.category: only if the resume states a reservation category: UR (General/Unreserved), EWS, OBC, SC or ST.
- personal.is_pwbd: true/false only if the resume states disability status; otherwise null.
- personal.state / personal.city: from the candidate's address or location.
- education: one entry per qualification, including Class 10 and Class 12, in the order they appear.
  level is one of: "10th", "12th", "Diploma", "Bachelor's", "Master's", "PhD", "Other".
  degree: the degree name only, e.g. "B.Sc.", "B.Tech", "MBA", "LL.B.", "MBBS", "Class 12".
  field: subject or stream, e.g. "Computer Science", "Mathematics", "Nursing", "Science".
  specialization: a narrower focus only if stated, e.g. "Artificial Intelligence" for "B.Tech CSE (AI)".
  institution: college / school / institute. university_or_board: affiliating university or school board.
  start_year / end_year: integers. status: "pursuing" if ongoing or expected, otherwise "completed".
  score: the number as written; score_type "percent" or "cgpa"; score_scale: the CGPA/GPA maximum (10, 4, ...).
- experience: one entry per job, internship, fellowship or position. start_date / end_date as YYYY-MM
  (just YYYY if the month is not given). If the job is current ("Present", "Till date"), end_date is null and
  is_current is true. description: the responsibilities, copied briefly.
  employment_type: only if stated or obvious from the title: Full-time, Part-time, Contractual, Deputation,
  Temporary, Internship, Freelance or Project-based.
- exams: competitive / qualifying / entrance / licensing exams the candidate has passed or scored in
  (e.g. UGC NET, CSIR NET, GATE, SET, CTET, NEET PG, GPAT, AIBE, CAT, GRE, IELTS). Not school or university exams.
  Do not include exams the candidate is only preparing for.
- certifications: certificates, courses and trainings, with issuer, year and expiry year when stated.
- skills: each skill as a separate short item, as written. languages: spoken language names only
  (not programming languages). language_skills: each spoken language with proficiency only if stated:
  Native, Fluent, Proficient, Intermediate or Basic.
- publications, awards (awards, honours, scholarships, fellowships), affiliations (professional
  memberships, council registrations), patents: one short line per item, copied from the resume.
- total_experience_years: null (it is calculated separately)."""

_JSON_SHAPE_HINT = json.dumps(ResumeProfile().model_dump(), indent=0)


def read_resume_with_ai(provider: AIProvider, extracted: ExtractedText, content: bytes) -> ResumeProfile | None:
    """Return the AI's reading of the resume, or None if AI is unavailable or failed."""
    if not provider.is_configured:
        return None

    attachments: list[tuple[bytes, str]] | None = None
    if extracted.kind in ("pdf", "image") and len(content) <= _MAX_FILE_BYTES:
        attachments = [(content, extracted.mime_type)]
        prompt = "Extract the candidate's details from the attached resume."
        if extracted.text and not extracted.is_scanned:
            # The text layer helps the model copy names, numbers and dates exactly.
            prompt += "\n\nText layer of the same resume (for exact spelling):\n" + extracted.text[:_MAX_TEXT_CHARS]
    elif extracted.text:
        prompt = "Extract the candidate's details from this resume:\n\n" + extracted.text[:_MAX_TEXT_CHARS]
    else:
        return None

    raw = provider.generate_json(
        prompt=prompt,
        response_schema=ResumeProfile,
        system_instruction=SYSTEM_INSTRUCTION,
        temperature=0.0,
        attachments=attachments,
    )
    if raw is None:
        # Some model versions reject complex schemas: retry with the shape described in the prompt.
        raw = provider.generate_json(
            prompt=prompt + "\n\nReturn only JSON with exactly this shape:\n" + _JSON_SHAPE_HINT,
            response_schema=None,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.0,
            attachments=attachments,
        )
    return _to_profile(raw)


def _to_profile(raw: Any) -> ResumeProfile | None:
    if raw is None:
        return None
    if isinstance(raw, ResumeProfile):
        return raw
    if isinstance(raw, dict):
        try:
            return ResumeProfile.model_validate(_clean_ai_dict(raw))
        except ValidationError as exc:
            logger.warning("AI resume output did not match the schema: %s", exc)
    return None


def _clean_ai_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Coerce common AI output quirks (string numbers, unknown levels) before validation."""
    levels = {"10th", "12th", "Diploma", "Bachelor's", "Master's", "PhD", "Other"}
    for edu in data.get("education") or []:
        if not isinstance(edu, dict):
            continue
        if edu.get("level") not in levels:
            edu["level"] = "Other"
        for key in ("start_year", "end_year"):
            val = edu.get(key)
            if isinstance(val, str):
                digits = "".join(ch for ch in val if ch.isdigit())[:4]
                edu[key] = int(digits) if len(digits) == 4 else None
        for key in ("score", "score_scale"):
            val = edu.get(key)
            if isinstance(val, str):
                try:
                    edu[key] = float(val.replace("%", "").strip())
                except ValueError:
                    edu[key] = None
        if edu.get("status") not in ("completed", "pursuing", None):
            edu["status"] = None
        if edu.get("score_type") not in ("percent", "cgpa", None):
            edu["score_type"] = None
    for key in ("exams", "certifications"):
        data[key] = [x for x in (data.get(key) or []) if isinstance(x, dict) and x.get("name")]
    for key in ("skills", "languages"):
        data[key] = [str(x) for x in (data.get(key) or []) if x]
    data["experience"] = [x for x in (data.get("experience") or []) if isinstance(x, dict)]
    data["language_skills"] = [x for x in (data.get("language_skills") or []) if isinstance(x, dict) and x.get("name")]
    for key in ("publications", "awards", "affiliations", "patents"):
        data[key] = [str(x) for x in (data.get(key) or []) if x]
    return data
