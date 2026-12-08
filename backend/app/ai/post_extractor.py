"""Multi-post recruitment notification extractor (Gemini structured JSON + deterministic fallback)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.ai.deterministic_post_extractor import (
    anchor_quote_to_text,
    extract_advt_no,
    extract_dates,
    extract_organization,
    extract_posts_deterministic,
    find_verbatim_line,
)
from app.ai.provider import get_provider
from app.schemas import ExtractedPost
from app.utils.dates import normalize_date_str


class _GeminiPostListSchema(BaseModel):
    """Wrapper schema for multi-post structured JSON extraction via Gemini."""

    posts: list[ExtractedPost] = Field(default_factory=list)


def _postprocess_gemini_posts(
    raw_result: Any,
    full_text: str,
    source_title: str,
    url: str,
) -> list[ExtractedPost] | None:
    """Validate Gemini output and anchor all dates and evidence quotes to verbatim source text."""
    items: list[Any] = []
    if isinstance(raw_result, _GeminiPostListSchema):
        items = list(raw_result.posts)
    elif isinstance(raw_result, dict) and isinstance(raw_result.get("posts"), list):
        items = raw_result["posts"]
    elif isinstance(raw_result, list):
        items = raw_result

    if not items:
        return None

    validated: list[ExtractedPost] = []
    det_start, det_last, det_dates_quote = extract_dates(full_text)
    det_org = extract_organization(full_text, source_title, url)
    det_advt = extract_advt_no(full_text)

    for item in items:
        post = item if isinstance(item, ExtractedPost) else ExtractedPost.model_validate(item)
        if not post.organization:
            post.organization = det_org
        if not post.advt_no and det_advt:
            post.advt_no = det_advt
        post.start_date = normalize_date_str(post.start_date) or det_start
        post.last_date = normalize_date_str(post.last_date) or det_last
        if not post.apply_url and url:
            post.apply_url = url

        anchored_quotes: dict[str, str] = {}
        sec = post.raw_eligibility_text or full_text
        for k, q in (post.evidence_quotes or {}).items():
            anchored = anchor_quote_to_text(q, sec, full_text)
            if anchored:
                anchored_quotes[k] = anchored
        if "dates" not in anchored_quotes and det_dates_quote:
            anchored_quotes["dates"] = det_dates_quote
        if "degree" not in anchored_quotes:
            fb = find_verbatim_line(sec, full_text, [r"(?:qualification|degree|bachelor|master|b\.?sc|m\.?sc|ph\.?d)"])
            if fb:
                anchored_quotes["degree"] = fb
        post.evidence_quotes = anchored_quotes
        validated.append(post)

    return validated or None


def extract_posts(
    text: str,
    source_title: str = "",
    url: str = "",
    api_key: str | None = None,
) -> list[ExtractedPost]:
    """Extract all individual job posts from an official advertisement text.

    Splits multi-post notifications (e.g., MANIT Bhopal ``Rectt/NT/2026/07``)
    into separate ``ExtractedPost`` items, populates structured eligibility
    fields + application starting and closing dates, and attaches exact verbatim
    evidence quotes from ``text``. Uses Gemini structured JSON when configured,
    falling back seamlessly to the deterministic parser offline.
    """
    provider = get_provider(api_key=api_key)
    if provider.is_configured and text and text.strip():
        system_instruction = (
            "You are an expert Indian government & academic recruitment notification parser. "
            "Split multi-post advertisements into SEPARATE ExtractedPost items (one per post). "
            "Use canonical degree names like '10th', '12th', 'ITI', 'Diploma', \"Bachelor's\", "
            "'B.Sc.', 'B.A.', 'B.Com.', 'B.E./B.Tech.', 'BCA', 'BBA', 'LL.B.', \"Master's\", "
            "'M.Sc.', 'M.A.', 'M.Com.', 'M.E./M.Tech.', 'MCA', 'MBA', 'Ph.D.'. "
            "If the ad says 'relevant subject/discipline' without naming exact subjects, include "
            "'Relevant Subject' in required_subjects and set any_discipline=false. "
            "Only count MANDATORY (Essential) experience in min_experience_years (0.0 if only Desirable). "
            "Normalize start_date and last_date to YYYY-MM-DD when possible. "
            "Every value in evidence_quotes (keys: degree, marks, exams, phd, experience, age, vacancies, dates) "
            "MUST be an EXACT verbatim line copied from the input text."
        )
        prompt = (
            f"Source Title: {source_title}\n"
            f"Official URL: {url}\n\n"
            f"--- OFFICIAL ADVERTISEMENT TEXT ---\n{text[:45000]}"
        )
        raw_ai = provider.generate_json(
            prompt=prompt,
            response_schema=_GeminiPostListSchema,
            system_instruction=system_instruction,
            temperature=0.0,
        )
        parsed_posts = _postprocess_gemini_posts(raw_ai, text, source_title, url)
        if parsed_posts:
            return parsed_posts

    return extract_posts_deterministic(text=text, source_title=source_title, url=url)
