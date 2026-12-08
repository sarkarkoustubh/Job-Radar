"""Resume parser entry point: file bytes -> filled, editable profile form."""

from __future__ import annotations

from app.ai.provider import get_provider
from app.resume.ai import read_resume_with_ai
from app.resume.derive import to_who_i_am
from app.resume.form import build_form
from app.resume.merge import merge_profiles
from app.resume.models import ResumeParseResult, ResumeProfile
from app.resume.rules import parse_resume_text_rules
from app.resume.text import extract_resume_text

MAX_RESUME_BYTES = 10 * 1024 * 1024


def parse_resume(filename: str, content: bytes, api_key: str | None = None) -> ResumeParseResult:
    """Parse a resume. Uses Gemini when a key is configured, plus the rule-based parser.

    Raises ``UnsupportedResumeFormat`` (from ``app.resume.text``) for unreadable file types.
    """
    return parse_resume_with_text(filename, content, api_key)[0]


def parse_resume_with_text(
    filename: str, content: bytes, api_key: str | None = None
) -> tuple[ResumeParseResult, str]:
    """Like ``parse_resume``, also returning the extracted plain text."""
    if len(content) > MAX_RESUME_BYTES:
        raise ValueError("The resume file is larger than 10 MB.")
    extracted = extract_resume_text(filename, content)
    warnings = list(extracted.warnings)

    rules_profile = parse_resume_text_rules(extracted.text) if extracted.text else ResumeProfile()

    provider = get_provider(api_key=api_key)
    ai_profile = None
    if provider.is_configured:
        ai_profile = read_resume_with_ai(provider, extracted, content)
        if ai_profile is None:
            warnings.append("Some details may be missing. Please review all fields.")
    elif extracted.is_scanned:
        warnings.append(
            "This resume looks like a scanned image, so its text could not be read. "
            "Please upload a PDF or DOCX with selectable text, or fill the form manually."
        )

    merged, sources = merge_profiles(ai_profile, rules_profile, extracted.text)
    has_rules = bool(extracted.text.strip())
    method = "ai+rules" if ai_profile and has_rules else "ai" if ai_profile else "rules" if has_rules else "none"
    if method == "none":
        sources = {}
    fill = build_form(merged)
    fill.warnings = warnings + fill.warnings
    result = ResumeParseResult(
        fill=fill,
        resume=merged,
        who_i_am=to_who_i_am(merged),
        method=method,
        text_chars=len(extracted.text),
        is_scanned=extracted.is_scanned,
        sources=sources,
        warnings=warnings,
    )
    return result, extracted.text
