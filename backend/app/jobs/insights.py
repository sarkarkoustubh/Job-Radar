"""Job insights for the job panel: the key points of a description, and personal advice
(strengths, gaps, resume tips, keywords) for one profile.

Rules always produce a result. When a Gemini key is configured, Gemini writes a better summary and
advice; its output is checked (keywords must appear in the job text, lists are capped) and any part
it leaves out keeps the rule-based value. Results are cached per job and profile.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from typing import Any

from app.jobs.skills import SOFT_SKILLS
from app.jobs.text import strip_boilerplate

logger = logging.getLogger(__name__)

INSIGHTS_VERSION = 2
AI_COOLDOWN_SECONDS = 120  # after a failed Gemini call (often "busy, try later"), use rules only for a while
AI_RETRY_DELAY = 2.0
MAX_AI_DESCRIPTION = 12000
_ai_failed_at: float = 0.0

SECTION_TITLES = {
    "responsibilities": "What you will do",
    "requirements": "What they are looking for",
    "niceToHave": "Nice to have",
    "perks": "Benefits and perks",
}
_SECTION_ORDER = ["responsibilities", "requirements", "niceToHave", "perks"]

# Checked in this order: "preferred qualifications" is nice-to-have, not a requirement.
_HEADING_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("niceToHave", re.compile(r"nice[- ]to[- ]have|good[- ]to[- ]have|preferred|bonus|desired|plus points?|added advantage", re.I)),
    ("perks", re.compile(r"benefit|perks|what we offer|why (join|work)|we offer|compensation|what'?s in it for you", re.I)),
    ("about", re.compile(r"^about\b|who we are|our (company|story|mission)|company overview|life at", re.I)),
    ("requirements", re.compile(
        r"requirement|qualification|what you('|’)?ll need|what you need|looking for|who you are|about you|must[- ]have|"
        r"you (have|bring|should have)|what you bring|skills|experience( required)?$|eligibility|minimum|basic|to be successful",
        re.I)),
    ("responsibilities", re.compile(
        r"responsibilit|what you('|’)?ll (do|be doing)|what you will do|the role|your role|in this role|duties|"
        r"day[- ]to[- ]day|key (tasks|result)|job description|what the job involves|you will|your impact|the opportunity",
        re.I)),
]
_BULLET_RE = re.compile(r"^\s*(?:[•\-*–·▪●◦]|\d{1,2}[.)])\s+")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


# --------------------------------------------------------------------------- key points (rules)


def _heading_kind(line: str) -> str | None:
    """The section a heading line starts, or None when the line is not a heading."""
    raw = line.strip()
    if not raw or _BULLET_RE.match(raw) or len(raw) > 70:
        return None
    text = raw.rstrip(":").strip()
    if raw.endswith(".") or len(text.split()) > 9:
        return None
    for kind, pat in _HEADING_PATTERNS:
        if pat.search(text):
            return kind
    return None


def _point(text: str) -> str:
    text = _BULLET_RE.sub("", text).strip().rstrip(";")
    if len(text) > 220:
        cut = text[:220].rsplit(" ", 1)[0]
        text = cut.rstrip(",;:") + "…"
    return text


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_RE.split(text) if len(s.strip()) > 20]


def key_points(description: str | None) -> dict[str, Any]:
    """Split a description into its usual sections and keep the main points of each."""
    text = strip_boilerplate(description)
    sections: dict[str, list[str]] = {k: [] for k in _SECTION_ORDER}
    overview_parts: list[str] = []
    current: str | None = None
    seen: set[str] = set()
    first_prose: list[str] = []  # used when there is no intro before the first heading
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        kind = _heading_kind(line)
        if kind:
            current = kind
            continue
        if not first_prose and current != "perks" and not _BULLET_RE.match(line) and len(line) > 60:
            first_prose.append(line)
        if current in (None, "about"):
            if current is None and not _BULLET_RE.match(line) and len(" ".join(overview_parts)) < 400:
                overview_parts.append(line)
            continue
        items = [_point(line)] if _BULLET_RE.match(line) or len(line) < 160 else [_point(s) for s in _sentences(line)]
        for item in items:
            key = item.lower()
            if len(item) < 2 or key in seen:
                continue
            seen.add(key)
            sections[current].append(item)
    limits = {"responsibilities": 6, "requirements": 7, "niceToHave": 4, "perks": 4}
    intro = " ".join(overview_parts) or " ".join(first_prose)
    overview = " ".join(_sentences(intro)[:2]) or intro[:300]
    return {
        "overview": overview[:400],
        "sections": [
            {"key": k, "title": SECTION_TITLES[k], "points": sections[k][: limits[k]]}
            for k in _SECTION_ORDER if sections[k]
        ],
    }


# --------------------------------------------------------------------------- advice (rules)


def rule_advice(fit: dict[str, Any] | None, feat: dict[str, Any]) -> dict[str, Any]:
    """Strengths, gaps, resume tips and keywords from the match result."""
    if not fit:
        return {"strengths": [], "gaps": [], "resumeTips": [], "keywords": []}
    parts = fit.get("parts") or {}
    matched = [s for s in fit.get("matchedSkills") or [] if s not in SOFT_SKILLS]
    missing = [s.replace(" / ", " or ") for s in fit.get("missingSkills") or []]
    nice = [s.replace(" / ", " or ") for s in fit.get("niceToHaveMissing") or []]
    strengths: list[str] = []
    gaps: list[dict[str, str]] = []
    tips: list[str] = []

    if matched:
        strengths.append(f"You already have {_join(matched[:5])}, which this job asks for.")
    if parts.get("role", 0) >= 70:
        strengths.append("Your past roles are close to this job title.")
    if parts.get("experience", 0) >= 80 and feat.get("minYears"):
        strengths.append("Your years of experience meet what the job asks for.")
    if parts.get("education", 0) >= 90 and feat.get("degreeLevel"):
        strengths.append("Your education meets the degree they ask for.")

    for skill in missing[:4]:
        gaps.append({
            "point": f"{skill} is asked for but is not in your profile.",
            "suggestion": f"If you have used {skill}, add it to your skills and mention where you used it.",
        })
    for note in fit.get("notes") or []:
        gaps.append({"point": note, "suggestion": ""})
    if parts.get("experience", 100) < 50 and feat.get("minYears"):
        tips.append("Show projects, internships or freelance work that are close to this job, to make up for fewer years.")

    if matched:
        tips.append(f"Put {_join(matched[:3])} near the top of your resume, in a skills line or summary.")
    if missing:
        tips.append(
            f"Use the job's own words where they are true for you ({_join(missing[:3])}): "
            "screening software looks for the same terms."
        )
    if nice:
        tips.append(f"Learning {_join(nice[:2])} would make you stand out; they are listed as nice to have.")
    tips.append("For each past role, add one line with a measurable result (numbers, users, time saved).")
    return {
        "strengths": strengths,
        "gaps": gaps[:6],
        "resumeTips": tips[:5],
        "keywords": (missing + nice)[:10],
    }


def _join(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


# --------------------------------------------------------------------------- Gemini


_AI_PROMPT = """You help a job seeker understand one job and improve their resume for it.

JOB: {title} at {company}
JOB DESCRIPTION:
{description}

THE CANDIDATE'S PROFILE:
{profile}

A KEYWORD CHECK ALREADY FOUND:
- skills the job asks for that the candidate has: {matched}
- skills the job asks for that the candidate's profile does not show: {missing}

Reply with JSON only:
{{
  "summary": "2-3 plain sentences: what this job is, the team or product, and the level",
  "responsibilities": ["up to 6 short points: the main things the person will do"],
  "requirements": ["up to 7 short points: must-have skills, experience, education"],
  "niceToHave": ["up to 4 short points"],
  "perks": ["up to 4 short points, only if the description lists any"],
  "strengths": ["up to 5 points: where this candidate fits the job, naming the profile fact that shows it"],
  "gaps": [{{"point": "something the job needs that the profile does not show", "suggestion": "a concrete way to close or present it"}}],
  "resumeTips": ["up to 5 specific changes to make to the resume for this job"],
  "keywords": ["up to 10 important terms from the job description that the resume should contain if true"]
}}
Rules: use only facts from the description and the profile; never invent the candidate's experience;
tips must be honest ("if you have done X, say so"); keep each point under 25 words; write in simple English.
"""


def profile_snapshot(details: dict[str, Any] | None, years: float | None) -> str:
    """The profile as plain text for the prompt. Personal details (name, contact, birth date) are left out."""
    form = details or {}
    lines: list[str] = []
    if years is not None:
        lines.append(f"Total work experience: {years:g} years")
    for edu in form.get("education") or []:
        edu = edu or {}
        degree = edu.get("degreeText") or edu.get("degree") or edu.get("level") or ""
        stream = edu.get("streamOther") or edu.get("stream") or ""
        year = edu.get("graduationYear") or ""
        lines.append(f"Education: {degree} {stream} {year}".strip())
    for exp in form.get("experience") or []:
        exp = exp or {}
        head = " at ".join(x for x in (exp.get("jobTitle"), exp.get("organization")) if x)
        span = f" ({exp.get('startDate') or '?'} to {'now' if exp.get('isCurrentJob') else exp.get('endDate') or '?'})"
        resp = (exp.get("responsibilities") or "").strip().replace("\n", " ")[:600]
        lines.append(f"Experience: {head}{span}. {resp}".strip())
    ls = form.get("languagesAndSkills") or {}
    if ls.get("skills"):
        lines.append("Skills: " + ", ".join(str(s) for s in ls["skills"][:60]))
    certs = [str((c or {}).get("name") or "") for c in ls.get("certifications") or []]
    if any(certs):
        lines.append("Certifications: " + ", ".join(c for c in certs if c))
    extra = form.get("additionalQualifications") or {}
    for key, label in (("publications", "Publications"), ("awards", "Awards")):
        if extra.get(key):
            lines.append(f"{label}: " + "; ".join(str(x) for x in extra[key][:5]))
    return "\n".join(lines) or "(the profile is empty)"


def _str_list(value: Any, limit: int, max_len: int = 240) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for v in value:
        s = re.sub(r"\s+", " ", str(v or "")).strip()
        if s and s.lower() not in (o.lower() for o in out):
            out.append(s[:max_len])
        if len(out) >= limit:
            break
    return out


def ai_insights(*, title: str, company: str, description: str, profile: str,
                fit: dict[str, Any] | None) -> dict[str, Any] | None:
    """Gemini's summary and advice, checked. None when no key is configured, during the cooldown, or on failure."""
    global _ai_failed_at
    from app.ai.provider import get_provider

    if time.time() - _ai_failed_at < AI_COOLDOWN_SECONDS:
        return None
    provider = get_provider()
    if not provider.is_configured:
        return None
    prompt = _AI_PROMPT.format(
        title=title, company=company or "the company",
        description=description[:MAX_AI_DESCRIPTION], profile=profile,
        matched=", ".join((fit or {}).get("matchedSkills") or []) or "none found",
        missing=", ".join((fit or {}).get("missingSkills") or []) or "none found",
    )
    data = provider.generate_json(prompt, temperature=0.2)
    if not isinstance(data, dict):  # one quick retry: "model busy" errors often pass in seconds
        time.sleep(AI_RETRY_DELAY)
        data = provider.generate_json(prompt, temperature=0.2)
    if not isinstance(data, dict):
        _ai_failed_at = time.time()
        return None
    low_job = f"{title}\n{description}".lower()
    gaps: list[dict[str, str]] = []
    for g in data.get("gaps") or []:
        if isinstance(g, dict) and str(g.get("point") or "").strip():
            gaps.append({"point": str(g["point"]).strip()[:240], "suggestion": str(g.get("suggestion") or "").strip()[:240]})
        elif isinstance(g, str) and g.strip():
            gaps.append({"point": g.strip()[:240], "suggestion": ""})
    out = {
        "summary": re.sub(r"\s+", " ", str(data.get("summary") or "")).strip()[:600],
        "sections": {k: _str_list(data.get(k), n) for k, n in
                     (("responsibilities", 6), ("requirements", 7), ("niceToHave", 4), ("perks", 4))},
        "strengths": _str_list(data.get("strengths"), 5),
        "gaps": gaps[:6],
        "resumeTips": _str_list(data.get("resumeTips"), 5),
        # grounding: a keyword must be in the job's text
        "keywords": [k for k in _str_list(data.get("keywords"), 10, 60) if k.lower() in low_job],
    }
    return out


# --------------------------------------------------------------------------- combine + cache key


def build_insights(*, title: str, company: str, description: str | None, feat: dict[str, Any],
                   fit: dict[str, Any] | None, details: dict[str, Any] | None,
                   years: float | None) -> dict[str, Any]:
    """Key points and advice for one job and profile: Gemini when available, rules for anything missing."""
    kp = key_points(description)
    advice = rule_advice(fit, feat)
    result: dict[str, Any] = {
        "summary": kp["overview"],
        "sections": kp["sections"],
        **advice,
        "hasDescription": bool(description and description.strip()),
        "enhanced": False,
    }
    if not description or len(description.strip()) < 200:
        return result
    ai = ai_insights(title=title, company=company, description=description,
                     profile=profile_snapshot(details, years), fit=fit)
    if not ai:
        return result
    result["enhanced"] = True
    if ai["summary"]:
        result["summary"] = ai["summary"]
    ai_sections = [{"key": k, "title": SECTION_TITLES[k], "points": ai["sections"][k]}
                   for k in _SECTION_ORDER if ai["sections"].get(k)]
    if ai_sections:
        result["sections"] = ai_sections
    if fit:  # personal advice only makes sense with a filled profile
        for key in ("strengths", "gaps", "resumeTips"):
            if ai[key]:
                result[key] = ai[key]
        if ai["keywords"]:
            result["keywords"] = ai["keywords"]
    return result


def cache_key(description: str | None, details: dict[str, Any] | None, enhanced_possible: bool) -> str:
    """Changes when the description, the profile, the rules version or the Gemini availability changes."""
    blob = json.dumps(
        [INSIGHTS_VERSION, description or "", details or {}, enhanced_possible],
        sort_keys=True, default=str,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def ai_available() -> bool:
    from app.ai.provider import get_provider

    return get_provider().is_configured and time.time() - _ai_failed_at >= AI_COOLDOWN_SECONDS
