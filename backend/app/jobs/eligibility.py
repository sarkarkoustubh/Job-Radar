"""Eligibility from the official advertisement: read the rules (age, qualification, experience, exams,
gender, marks) from the notice's own text, then check them against the user's profile.

1. ``extract_criteria(text)`` reads the rules. Rules (regular expressions) always run; when an AI provider is
   configured it also reads the notice post by post, and each value it returns must come with a quote that
   is really in the notice (``_grounded``), else that value is dropped. Nothing is invented.
2. ``evaluate(criteria, candidate)`` compares them with the profile and returns one line per rule:
   met / not met / check (could not be decided, e.g. the notice's subject list or a missing profile field).

Only the notice's own words count. When a rule is not stated, it is not checked.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from app.jobs.connectors.feeds import _DATE_PATTERNS, _parse_date, find_deadline

logger = logging.getLogger(__name__)

CRITERIA_VERSION = 2
MAX_AI_CHARS = 24_000

# --------------------------------------------------------------------------- reading the notice

_LEVELS: list[tuple[int, str, re.Pattern[str]]] = [
    (6, "Ph.D.", re.compile(r"\bph\.?\s?d\b|\bdoctoral degree|\bdoctorate\b", re.I)),
    (5, "Postgraduate degree", re.compile(
        r"post[\s-]?graduat\w*|\bmaster'?s?\b|\bm\.\s?sc\b|\bmsc\b|\bm\.\s?a\.|\bm\.\s?com\b|\bm\.?\s?tech\b|\bm\.\s?e\.|"
        r"\bmba\b|\bmca\b|\bpgdm\b|\bm\.?\s?phil\b|\bll\.?m\b|\bm\.?\s?pharm\b|\bmd\b|\bm\.?\s?d\.|\bms\s*\(|\bdnb\b", re.I)),
    (4, "Bachelor's degree", re.compile(
        r"\bgraduat\w*|\bbachelor'?s?\b|\bb\.\s?sc\b|\bbsc\b|\bb\.\s?a\.|\bb\.\s?com\b|\bb\.?\s?tech\b|(?-i:\bB\.\s?E\b\.?|\bBE(?=\s*[/(]))|"
        r"\bbba\b|\bbca\b|\bmbbs\b|\bbds\b|\bbams\b|\bbhms\b|\bbnys\b|\bb\.?\s?ed\b|\bll\.?b\b|\bb\.?\s?pharm\b|"
        r"\bdegree\b", re.I)),
    # words that name a level only loosely ("degree", "graduate"): used when nothing more specific is named
    (3, "Diploma", re.compile(r"\bdiploma\b|\bpolytechnic\b", re.I)),
    (2, "12th / ITI", re.compile(r"\b12th\b|\bclass\s*xii\b|\b10\s*\+\s*2\b|\bintermediate\b|\bhigher secondary\b|\bhsc\b|\biti\b", re.I)),
    (1, "10th", re.compile(r"\b10th\b|\bclass\s*x\b|\bmatric\w*|\bsslc\b|\bhigh school\b|\bsecondary school\b", re.I)),
]
# Degrees that are a requirement in themselves (a general graduate cannot apply for an MBBS post).
_PROFESSIONAL = {
    "MBBS": r"\bm\.?\s?b\.?\s?b\.?\s?s\b|\bmmbs\b", "BDS": r"\bb\.?\s?d\.?\s?s\b", "BAMS": r"\bbams\b",
    "BHMS": r"\bbhms\b", "BUMS": r"\bbums\b", "BNYS": r"\bbnys\b", "B.Ed": r"\bb\.?\s?ed\b",
    "LLB": r"\bll\.?\s?b\b|\bbachelor of laws?\b|\blaw degree\b", "B.Pharm": r"\bb\.?\s?pharm\b",
    "D.Pharm": r"\bd\.?\s?pharm\b", "Nursing": r"\bgnm\b|\bb\.?\s?sc\.?\s?\(?nursing|\bnursing\b",
    "B.E./B.Tech": r"\bb\.?\s?tech\b|(?-i:\bB\.\s?E\b\.?|\bBE(?=\s*[/(]))|\bbachelor of engineering\b|\bb\.?\s?sc\.?\s?engg?\b",
    "M.E./M.Tech": r"\bm\.?\s?tech\b|\bm\.?\s?e\.(?!\w)", "MCA": r"\bmca\b", "MBA": r"\bmba\b|\bpgdm\b",
    "CA": r"\bchartered accountant\b|\bca\s*(?:final|inter)\b|\bicai\b", "CMA": r"\bcma\b|\bicwa\b|\bcost accountant\b",
    "CS": r"\bcompany secretary\b|\bicsi\b", "MD/MS": r"\bmd\b|\bm\.?\s?d\.|\bms\s*\(|\bdnb\b",
    "MLT": r"\bmlt\b|\bmedical lab\w*\s*tech", "BVSc": r"\bb\.?\s?v\.?\s?sc\b|\bveterinary\b",
}
_PROFESSIONAL_RE = {k: re.compile(v, re.I) for k, v in _PROFESSIONAL.items()}
_ANY_DISCIPLINE_RE = re.compile(r"\bany (?:discipline|stream|subject|branch|field)\b|\bin any\b|\bfrom any recognized\b", re.I)

_QUAL_CUE_RE = re.compile(r"qualification|eligibility criteria|educational|essential|degree in|graduate in|"
                          r"post ?graduate in|passed|pass in", re.I)
_DOC_CUE_RE = re.compile(r"certificates?|documents?|proof of|marks? ?(?:card|sheet)|self[- ]attested|copies of", re.I)
_DESIRABLE_RE = re.compile(r"desirable|preferab|preferred|added advantage|will be an advantage", re.I)

_AGE_WINDOW_RE = re.compile(r"\bage\b|\baged\b|\byears of age\b", re.I)
_AGE_PATTERNS = [
    re.compile(r"(\d{2})\s*(?:-|–|to)\s*(\d{2})\s*(?:years|yrs)", re.I),  # "18-27 years", "21 to 30 years"
    re.compile(r"between\s+(\d{2})\s+(?:and|to|&)\s+(\d{2})\s*(?:years|yrs)", re.I),
]
_AGE_MAX_PATTERNS = [
    re.compile(r"(?:upper age limit|maximum age|max\.? age|age limit)[^0-9\n]{0,30}?(\d{2})\s*(?:years|yrs)?", re.I),
    re.compile(r"(?:not (?:be )?(?:more|older|above|exceed\w*) than|not exceed\w*|below|less than|up\s?to|upto|"
               r"under)\s*(\d{2})\s*(?:years|yrs)", re.I),
    re.compile(r"(\d{2})\s*(?:years|yrs)\s*(?:of age\s*)?(?:and below|or below|or less|maximum|max\b)", re.I),
]
_AGE_MIN_PATTERNS = [
    re.compile(r"(?:minimum age|min\.? age|lower age limit)[^0-9\n]{0,30}?(\d{2})", re.I),
    re.compile(r"(?:not (?:be )?less than|at least|above)\s*(\d{2})\s*(?:years|yrs)", re.I),
]
_AS_ON_RE = re.compile(r"as on\s*:?\s*", re.I)
_RELAX_RE = re.compile(r"relax\w*|age concession", re.I)
_RELAX_CATS = {
    "obc": re.compile(r"\bobc\b", re.I),
    "sc": re.compile(r"\bs\.?\s?c\.?\s*(?:/|&|and|,)\s*s\.?\s?t\b|\bsc\b|\bscheduled caste", re.I),
    "pwbd": re.compile(r"\bpwbd\b|\bpwd\b|\bph\b|persons? with (?:benchmark )?disabilit", re.I),
}
_YEARS_RE = re.compile(r"(\d{1,2})\s*(?:years?|yrs?)", re.I)
_LAST_DATE_RE = re.compile(r"last date|closing date|apply (?:on or )?before|on or before|deadline|closes on|"
                           r"latest by|not later than", re.I)
_EXP_CUE_RE = re.compile(r"experience", re.I)
_EXP_RE = re.compile(
    r"(?:minimum|min\.?|at least|atleast|not less than)?\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:\(\w+\)\s*)?(?:years?|yrs?)['’]?\s*"
    r"(?:of\s+)?(?:\w+\s+){0,4}?experience|experience\s+(?:of\s+)?(?:minimum\s+|at least\s+)?(\d{1,2}(?:\.\d)?)\s*(?:years?|yrs?)",
    re.I,
)
_EXAM_RE = re.compile(r"\b(UGC[-\s]?NET|CSIR[-\s]?(?:UGC[-\s]?)?NET|NET|GATE|SLET|SET|CTET|TET|JEST|ICMR[-\s]?JRF|DBT[-\s]?JRF)\b"
                      r"(?=[^.\n]{0,60}(?:qualif|score|valid|cleared|passed|with|required|mandatory|candidates))")
_GENDER_RE = re.compile(r"\b(?:only\s+)?(female|women|male)\s+candidates?\s+(?:only|are eligible|can apply|may apply)\b|"
                        r"\bonly\s+(female|women|male)\b", re.I)
_PERCENT_RE = re.compile(r"(?:minimum|min\.?|at least|with|securing|secured|not less than)\s*(\d{2}(?:\.\d+)?)\s*%\s*"
                         r"(?:marks|aggregate|in aggregate|or equivalent)", re.I)
_ADVERT_CUES = [r"qualification", r"\bage\b", r"experience", r"salary|pay ?(?:scale|level|matrix)|emolument|stipend|"
                r"remuneration|consolidated|per month", r"\bposts?\b|vacanc", r"appl(?:y|ication)", r"last date|closing date"]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _windows(text: str, cue: re.Pattern[str], before: int = 40, after: int = 420) -> list[str]:
    out: list[str] = []
    for m in cue.finditer(text):
        out.append(text[max(0, m.start() - before): m.end() + after])
    return out


def _date_after(text: str) -> str | None:
    for pat, kind in _DATE_PATTERNS:
        m = pat.search(text[:60])
        if m:
            d = _parse_date(m, kind)
            if d:
                return d.isoformat()
    return None


def _age_rules(text: str) -> dict[str, Any]:
    maxes: list[int] = []
    mins: list[int] = []
    quotes: list[str] = []
    as_on: str | None = None
    for win in _windows(text, _AGE_WINDOW_RE, before=80, after=200):
        found: re.Match[str] | None = None
        for pat in _AGE_PATTERNS:
            for m in pat.finditer(win):
                lo, hi = int(m.group(1)), int(m.group(2))
                if 14 <= lo < hi <= 70:
                    mins.append(lo)
                    maxes.append(hi)
                    found = found or m
        for pat in _AGE_MAX_PATTERNS:
            for m in pat.finditer(win):
                v = int(m.group(1))
                if 18 <= v <= 70:
                    maxes.append(v)
                    found = found or m
        for pat in _AGE_MIN_PATTERNS:
            for m in pat.finditer(win):
                v = int(m.group(1))
                if 14 <= v <= 40:
                    mins.append(v)
                    found = found or m
        if found:
            quotes.append(_sentence(win, found.start(), found.end()))
            m = _AS_ON_RE.search(win)
            if m and as_on is None:
                as_on = _date_after(win[m.end():])
    if not maxes and not mins:
        return {}
    return {"ageMin": min(mins) if mins else None, "ageMaxLow": min(maxes) if maxes else None,
            "ageMax": max(maxes) if maxes else None, "ageAsOn": as_on, "ageQuote": quotes[0] if quotes else None}


def _relaxation(text: str) -> dict[str, Any] | None:
    m = _RELAX_RE.search(text)
    if not m:
        return None
    start = max(0, m.start() - 300)
    win = text[start: m.end() + 500]
    out: dict[str, Any] = {"obc": 3, "sc": 5, "st": 5, "pwbd": 10, "standard": True}
    for key, pat in _RELAX_CATS.items():
        for cm in pat.finditer(win):
            # the number of years written next to the category: "5 years for SC/ST" or "SC/ST: 5 years"
            before = list(_YEARS_RE.finditer(win[max(0, cm.start() - 30): cm.start()]))
            after = _YEARS_RE.search(win[cm.end(): cm.end() + 30])
            val = int(before[-1].group(1)) if before else int(after.group(1)) if after else None
            if val is not None and 1 <= val <= 15:
                out[key] = val
                out["standard"] = False
                if key == "sc":
                    out["st"] = val
                break
    out["quote"] = _sentence(text, m.start(), m.end())
    return out


def _sentence(text: str, start: int, end: int, limit: int = 300) -> str:
    """The sentence (or table line) around text[start:end], for quoting the notice."""
    lo = max(0, start - limit // 2)
    head = text[lo:start]
    cut = max(head.rfind(". "), head.rfind("\n"), head.rfind(": ") if head.rfind(": ") < len(head) - 60 else -1)
    s = lo + cut + 1 if cut >= 0 else lo
    tail = text[end: end + limit]
    stop = len(tail)
    for m in re.finditer(r"\.(?=\s)|\n\s*\n", tail):
        if m.group(0) == ".":
            word = re.search(r"(\S+)$", text[: end + m.start()])
            w = word.group(1) if word else ""
            if "." in w or len(w) <= 3:  # an abbreviation: "M.Sc.", "Ph.D.", "No.", "Rs."
                continue
        stop = m.start()
        break
    return _norm(text[s: end + stop + 1])[:limit]


def last_date(text: str) -> str | None:
    """The last date to apply: the first date after a 'last date' cue (within a short distance)."""
    found = find_deadline(text)
    if found:
        return found
    for cue in _LAST_DATE_RE.finditer(text or ""):
        tail = text[cue.end(): cue.end() + 120]
        best = None
        for pat, kind in _DATE_PATTERNS:
            m = pat.search(tail)
            if m and (best is None or m.start() < best[0]):
                d = _parse_date(m, kind)
                if d:
                    best = (m.start(), d)
        if best:
            return best[1].isoformat()
    return None


def _qualification_windows(text: str) -> list[str]:
    wins = [w for w in _windows(text, _QUAL_CUE_RE, before=20, after=450) if not _DOC_CUE_RE.search(w[:80])]
    return wins


def _qualification_rules(text: str) -> dict[str, Any]:
    wins = _qualification_windows(text)
    if not wins:
        return {}
    essential = " ".join(re.split(_DESIRABLE_RE, w)[0] for w in wins)
    levels = [(lvl, name) for lvl, name, pat in _LEVELS if pat.search(essential)]
    professional = sorted({k for k, pat in _PROFESSIONAL_RE.items() if pat.search(essential)})
    disciplines: list[str] = []
    for m in re.finditer(r"\b(?:degree|graduat\w*|post ?graduat\w*|b\.?\s?sc|m\.?\s?sc|b\.?\s?tech|m\.?\s?tech|b\.?\s?e|"
                         r"diploma|master'?s?|bachelor'?s?|ph\.?\s?d)\.?\s*(?:\(\w+\)\s*)?(?:degree\s*)?in\s+([^.;\n]{3,140})",
                         essential, re.I):
        for part in re.split(r",|/|\bor\b|;", m.group(1)):
            p = re.sub(r"\b(?:any|the|from|a|an|recognized|recognised|university|institute|with|of|branch(?:es)?|"
                       r"discipline|subjects?|relevant|related|field|engineering|science|sciences)\b", " ", part, flags=re.I)
            p = re.sub(r"[^A-Za-z& ]", " ", p)
            p = re.sub(r"\s+", " ", p).strip(" &")
            if 3 <= len(p) <= 40 and p.lower() not in (d.lower() for d in disciplines):
                disciplines.append(p)
    pct = [float(m.group(1)) for m in _PERCENT_RE.finditer(essential) if 35 <= float(m.group(1)) <= 90]
    # the degree named first is the main requirement ("Ph.D. with first class at the preceding degree");
    # a lower one named later is often an alternative, so it only makes the result "check"
    specific: list[tuple[int, int, int]] = []  # (position, level, end)
    for lvl, _name, pat in _LEVELS:
        for m in pat.finditer(essential):
            word = m.group(0).lower()
            if word != "degree" and not word.startswith("graduat"):
                specific.append((m.start(), lvl, m.end()))
    first = _QUAL_CUE_RE.search(wins[0])
    out: dict[str, Any] = {"qualificationQuote": _sentence(wins[0], first.start(), first.end(), limit=320) if first
                           else _norm(wins[0])[:300]}
    if specific:
        pos, primary, end = min(specific)
        out["degreeLevel"] = primary
        out["degreeLevelMin"] = min(lvl for _p, lvl, _e in specific)
        out["qualificationQuote"] = _sentence(essential, pos, end, limit=320)
    elif levels:
        out["degreeLevel"] = out["degreeLevelMin"] = min(lvl for lvl, _ in levels)
    if "degreeLevel" in out:
        out["degreeLevelName"] = next(name for lvl, name, _p in _LEVELS if lvl == out["degreeLevel"])
    if professional:
        out["professional"] = professional
    out["anyDiscipline"] = bool(_ANY_DISCIPLINE_RE.search(essential))
    if disciplines and not out["anyDiscipline"]:
        out["disciplines"] = disciplines[:20]
    if pct:
        out["minPercent"] = min(pct)
    return out


def _experience_rules(text: str) -> dict[str, Any]:
    lows: list[float] = []
    quote = None
    for win in _windows(text, _EXP_CUE_RE, before=160, after=160):
        essential = re.split(_DESIRABLE_RE, win)[0] if not _DESIRABLE_RE.search(win[:120]) else ""
        for m in _EXP_RE.finditer(essential):
            v = next((float(g) for g in m.groups() if g), None)
            if v is not None and 0 < v <= 30:
                lows.append(v)
                quote = quote or _sentence(essential, m.start(), m.end())
    if not lows:
        return {}
    return {"minExperience": min(lows), "maxExperienceAsked": max(lows), "experienceQuote": quote}


def rule_criteria(text: str) -> dict[str, Any]:
    """Everything the rules can read from the notice, as one block for all its posts."""
    text = text or ""
    post: dict[str, Any] = {"name": None}
    post.update(_age_rules(text))
    post.update(_qualification_rules(text))
    post.update(_experience_rules(text))
    exams = sorted({re.sub(r"[-\s]+", "-", m.group(1).upper()) for m in _EXAM_RE.finditer(text)})
    if exams:
        post["exams"] = exams
        m = _EXAM_RE.search(text)
        post["examQuote"] = _norm(text[max(0, m.start() - 80): m.end() + 80]) if m else None
    g = _GENDER_RE.search(text)
    if g:
        word = (g.group(1) or g.group(2) or "").lower()
        post["gender"] = "female" if word in ("female", "women") else "male"
        post["genderQuote"] = _norm(text[max(0, g.start() - 40): g.end() + 40])
    cues = sum(1 for c in _ADVERT_CUES if re.search(c, text, re.I))
    return {
        "v": CRITERIA_VERSION,
        "method": "rules",
        "posts": [post] if len(post) > 1 else [],
        "relaxation": _relaxation(text),
        "lastDate": last_date(text),
        "isAdvert": cues >= 3,
    }


# --------------------------------------------------------------------------- AI reading (optional)


class _AIPost(BaseModel):
    name: str | None = None
    age_min: int | None = None
    age_max: int | None = None
    age_quote: str | None = Field(default=None, description="Exact words from the notice giving the age limit")
    qualification: str | None = Field(default=None, description="The essential qualification, in the notice's words")
    qualification_quote: str | None = None
    degree_level: str | None = Field(default=None, description="One of: 10th, 12th, Diploma, Bachelor, Master, PhD")
    disciplines: list[str] = Field(default_factory=list)
    professional_degrees: list[str] = Field(default_factory=list, description="e.g. MBBS, B.Tech, LLB, B.Ed when required")
    min_experience_years: float | None = None
    experience_quote: str | None = None
    exams_required: list[str] = Field(default_factory=list, description="e.g. NET, GATE")
    exams_quote: str | None = None
    min_percent: float | None = None
    gender_only: str | None = Field(default=None, description="female or male, only when the post is restricted")
    gender_quote: str | None = None


class _AINotice(BaseModel):
    is_job_advertisement: bool = True
    age_as_on: str | None = Field(default=None, description="Date the age is counted on, YYYY-MM-DD")
    last_date: str | None = Field(default=None, description="Last date to apply, YYYY-MM-DD")
    posts: list[_AIPost] = Field(default_factory=list)


_AI_SYSTEM = (
    "You read official recruitment notifications (Indian government, public sector, universities, companies). "
    "Extract the eligibility rules for each post exactly as written. Copy quotes word for word from the notice. "
    "Leave a field empty when the notice does not state it. Never guess or add rules that are not written."
)
_DEGREE_WORDS = {"10th": 1, "12th": 2, "iti": 2, "diploma": 3, "bachelor": 4, "graduate": 4, "master": 5,
                 "postgraduate": 5, "post graduate": 5, "phd": 6, "ph.d": 6, "doctorate": 6}


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _grounded(quote: str | None, haystack: str) -> bool:
    """True when the quote is really in the notice (ignoring spacing and punctuation)."""
    q = _squash(quote or "")
    return len(q) >= 6 and q in haystack


def ai_criteria(text: str) -> dict[str, Any] | None:
    from app.ai.provider import get_provider

    provider = get_provider()
    if not provider.is_configured:
        return None
    body = text[:MAX_AI_CHARS]
    try:
        out = provider.generate_json(
            "Read this recruitment notice and list each post with its eligibility rules.\n\nNOTICE:\n" + body,
            response_schema=_AINotice, system_instruction=_AI_SYSTEM,
        )
    except Exception:  # noqa: BLE001 - the AI is optional; rules still apply
        logger.exception("AI reading of a notice failed")
        return None
    if out is None:
        return None
    data = out.model_dump() if hasattr(out, "model_dump") else out
    if not isinstance(data, dict):
        return None
    hay = _squash(body)
    posts: list[dict[str, Any]] = []
    for p in data.get("posts") or []:
        if not isinstance(p, dict):
            continue
        post: dict[str, Any] = {"name": (p.get("name") or None)}
        if (p.get("age_max") or p.get("age_min")) and _grounded(p.get("age_quote"), hay):
            post.update({"ageMin": p.get("age_min"), "ageMax": p.get("age_max"), "ageMaxLow": p.get("age_max"),
                         "ageQuote": p.get("age_quote")})
        if _grounded(p.get("qualification_quote") or p.get("qualification"), hay):
            post["qualificationQuote"] = p.get("qualification_quote") or p.get("qualification")
            lvl = _DEGREE_WORDS.get(str(p.get("degree_level") or "").strip().lower())
            if lvl:
                post["degreeLevel"] = lvl
                post["degreeLevelName"] = next(n for lv, n, _ in _LEVELS if lv == lvl)
            prof = [d for d in p.get("professional_degrees") or [] if _squash(d) and _squash(d) in hay]
            norm_prof = sorted({k for k, pat in _PROFESSIONAL_RE.items() for d in prof if pat.search(d)})
            if norm_prof:
                post["professional"] = norm_prof
            disc = [d for d in p.get("disciplines") or [] if _squash(d) and _squash(d) in hay]
            if disc:
                post["disciplines"] = disc[:20]
            if p.get("min_percent") and 35 <= float(p["min_percent"]) <= 90:
                post["minPercent"] = float(p["min_percent"])
        if p.get("min_experience_years") and _grounded(p.get("experience_quote"), hay):
            post["minExperience"] = float(p["min_experience_years"])
            post["maxExperienceAsked"] = float(p["min_experience_years"])
            post["experienceQuote"] = p.get("experience_quote")
        exams = [e for e in p.get("exams_required") or [] if _squash(e) and _squash(e) in hay]
        if exams and _grounded(p.get("exams_quote"), hay):
            post["exams"] = exams
            post["examQuote"] = p.get("exams_quote")
        if p.get("gender_only") in ("female", "male") and _grounded(p.get("gender_quote"), hay):
            post["gender"] = p["gender_only"]
            post["genderQuote"] = p.get("gender_quote")
        if len(post) > 1:
            posts.append(post)
    as_on = data.get("age_as_on") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("age_as_on") or "")) else None
    for post in posts:
        if as_on and "ageMax" in post:
            post["ageAsOn"] = as_on
    return {"posts": posts, "isAdvert": bool(data.get("is_job_advertisement", True)),
            "lastDate": data.get("last_date") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("last_date") or "")) else None}


def extract_criteria(text: str, use_ai: bool = True) -> dict[str, Any]:
    """The notice's eligibility rules: the rules' reading, replaced post by post by a grounded AI reading."""
    crit = rule_criteria(text)
    rules_post = crit["posts"][0] if crit["posts"] else {}
    complete = bool(rules_post.get("ageMax") or rules_post.get("ageMin")) and bool(
        rules_post.get("degreeLevel") or rules_post.get("professional"))
    # the AI reads the notice only when the rules missed the age or the qualification (it is slow and costs)
    if use_ai and len(text or "") >= 300 and not complete:
        ai = ai_criteria(text)
        if ai and ai["posts"]:
            rule_post = crit["posts"][0] if crit["posts"] else {}
            for post in ai["posts"]:
                for key in ("ageAsOn",):  # the rules' "as on" date fills a gap the AI left
                    if key not in post and rule_post.get(key):
                        post[key] = rule_post[key]
            crit["posts"] = ai["posts"]
            crit["method"] = "ai+rules"
            crit["lastDate"] = crit["lastDate"] or ai["lastDate"]
        if ai is not None and not ai["isAdvert"] and not crit["posts"]:
            crit["isAdvert"] = False
    return crit


# --------------------------------------------------------------------------- the candidate


@dataclass
class Applicant:
    dob: date | None = None
    category: str = "UR"  # UR, EWS, OBC, SC, ST
    is_pwbd: bool = False
    gender: str | None = None  # female / male / other
    degree_level: int | None = None
    degrees: list[str] = field(default_factory=list)
    subjects: list[str] = field(default_factory=list)
    marks_percent: float | None = None
    exams: list[str] = field(default_factory=list)
    experience_years: float | None = None

    @property
    def has_profile(self) -> bool:
        return bool(self.dob or self.degrees or self.degree_level)


def _level_of(degree: str) -> int | None:
    best = None
    for lvl, _name, pat in _LEVELS:
        if pat.search(degree):
            best = max(best or 0, lvl)
    return best


def _pick(value: Any) -> str:
    """A form value that may be a plain string or a picker choice ({value, label, other})."""
    if isinstance(value, dict):
        return str(value.get("other") or value.get("label") or value.get("value") or "")
    return str(value or "")


def applicant_from_profile(who: dict[str, Any]) -> Applicant:
    """The facts needed for eligibility, from the saved profile (resume form or manual form)."""
    details = who.get("details") or {}
    manual = who.get("manual_details") or {}
    dob = None
    raw_dob = who.get("dob") or (details.get("personalInfo") or {}).get("dateOfBirth") or (manual.get("personal") or {}).get("dob")
    if raw_dob:
        try:
            dob = date.fromisoformat(str(raw_dob)[:10])
        except ValueError:
            dob = None
    gender = _pick((details.get("personalInfo") or {}).get("gender")) or _pick((manual.get("personal") or {}).get("gender"))
    gender = gender.lower()
    gender = "female" if gender.startswith(("f", "w")) else "male" if gender.startswith("m") else (gender or None)
    degrees = [str(d) for d in who.get("degrees") or [] if d]
    for edu in details.get("education") or []:
        for key in ("degree", "degreeText", "level"):
            if (edu or {}).get(key):
                degrees.append(str(edu[key]))
    for edu in manual.get("education") or []:
        for key in ("degree", "level"):
            val = _pick((edu or {}).get(key))
            if val:
                degrees.append(val)
    if who.get("highest_degree"):
        degrees.append(str(who["highest_degree"]))
    unique: dict[str, str] = {}
    for d in degrees:
        key = re.sub(r"[^a-z0-9]", "", d.lower())
        if key and key not in ("other", "others", "na", "none") and key not in unique:
            unique[key] = d.strip()
    degrees = list(unique.values())
    subjects = [str(s) for s in who.get("subjects") or [] if s]
    for edu in details.get("education") or []:
        for key in ("stream", "streamOther", "specialization"):
            if (edu or {}).get(key) and str(edu[key]).lower() != "other":
                subjects.append(str(edu[key]))
    levels = [lv for lv in (_level_of(d) for d in degrees) if lv]
    exams = [str(e) for e in who.get("exams") or [] if e]
    for ex in (details.get("additionalQualifications") or {}).get("competitiveExams") or []:
        if (ex or {}).get("name"):
            exams.append(str(ex["name"]))
    years = who.get("experience_years")
    computed = (details.get("computed") or {}).get("totalExperience")
    if computed is not None:
        years = computed
    category = str(who.get("category") or "UR").upper()
    category = {"GEN": "UR", "GENERAL": "UR", "OBC-NCL": "OBC", "OBC (NCL)": "OBC"}.get(category, category)
    return Applicant(
        dob=dob, category=category, is_pwbd=bool(who.get("is_pwbd")), gender=gender,
        degree_level=max(levels) if levels else None, degrees=list(dict.fromkeys(degrees)),
        subjects=list(dict.fromkeys(subjects)), marks_percent=who.get("marks_percent"),
        exams=list(dict.fromkeys(exams)), experience_years=float(years) if years is not None else None,
    )


# --------------------------------------------------------------------------- checking


def _age_on(dob: date, on: date) -> float:
    years = on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))
    return float(years)


def _relax_years(relax: dict[str, Any] | None, a: Applicant) -> tuple[int, str]:
    if not relax:
        return 0, ""
    base = {"OBC": relax.get("obc", 3), "SC": relax.get("sc", 5), "ST": relax.get("st", 5)}.get(a.category, 0)
    extra = relax.get("pwbd", 10) if a.is_pwbd else 0
    parts = []
    if base:
        parts.append(f"{base} yrs for {a.category}")
    if extra:
        parts.append(f"{extra} yrs for PwBD")
    return int(base) + int(extra), ", ".join(parts)


def _check(key: str, label: str, status: str, required: str, yours: str, quote: str | None = None) -> dict[str, Any]:
    return {"key": key, "label": label, "status": status, "required": required, "yours": yours, "quote": quote}


def _check_post(post: dict[str, Any], crit: dict[str, Any], a: Applicant, today: date) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    # age
    if post.get("ageMax") or post.get("ageMin"):
        on = today
        if post.get("ageAsOn"):
            try:
                on = date.fromisoformat(post["ageAsOn"])
            except ValueError:
                pass
        elif crit.get("lastDate"):
            try:
                on = date.fromisoformat(crit["lastDate"])
            except ValueError:
                pass
        lo, hi_low, hi = post.get("ageMin"), post.get("ageMaxLow") or post.get("ageMax"), post.get("ageMax")
        req = (f"{lo}-{hi} years" if lo and hi else f"up to {hi} years" if hi else f"at least {lo} years")
        if hi and hi_low and hi_low != hi:
            req = f"up to {hi_low}-{hi} years (differs by post)"
        if post.get("ageAsOn"):
            req += f" as on {on.strftime('%d %b %Y')}"
        relax, why = _relax_years(crit.get("relaxation"), a)
        if relax:
            req += f"; +{why}"
        if a.dob is None:
            checks.append(_check("age", "Age", "check", req, "Add your date of birth to your profile", post.get("ageQuote")))
        else:
            age = _age_on(a.dob, on)
            yours = f"{int(age)} years" + (f" (limit +{relax} for your category)" if relax else "")
            if lo and age < lo:
                status = "fail"
            elif hi_low and age <= hi_low + relax:
                status = "pass"
            elif hi and age <= hi + relax:
                status = "partial"  # within the limit of some posts in this notice
            elif hi:
                status = "fail"
            else:
                status = "pass"
            if status == "fail" and re.search(r"prefer", post.get("ageQuote") or "", re.I):
                status = "check"  # "preferably below 35 years": not a hard limit
                req += " (preferred, not required)"
            checks.append(_check("age", "Age", status, req, yours, post.get("ageQuote")))
    # qualification
    if post.get("degreeLevel") or post.get("professional"):
        req_parts = []
        if post.get("professional"):
            req_parts.append(" / ".join(post["professional"]))
        elif post.get("degreeLevelName"):
            req_parts.append(post["degreeLevelName"])
        if post.get("disciplines"):
            req_parts.append("in " + ", ".join(post["disciplines"][:6]))
        req = " ".join(req_parts) or "As in the notice"
        yours = ", ".join(a.degrees[:4]) or "Add your education to your profile"
        if not a.degrees and a.degree_level is None:
            status = "check"
        else:
            status = "pass"
            mine_level = a.degree_level or 0
            lowest = post.get("degreeLevelMin") or post.get("degreeLevel") or 0
            if post.get("degreeLevel") and mine_level < lowest:
                status = "fail"  # below every degree the notice names
            elif post.get("degreeLevel") and mine_level < post["degreeLevel"]:
                status = "check"  # the notice names a higher degree first; a lower one may be an alternative
                yours += f" (the notice asks for a {post['degreeLevelName']} first)"
            if status == "pass" and post.get("professional"):
                have = {k for k, pat in _PROFESSIONAL_RE.items() for d in a.degrees if pat.search(d)}
                if not have & set(post["professional"]):
                    # a named professional degree (MBBS, B.Tech, LLB...) you do not have
                    status = "fail" if not post.get("degreeLevel") or len(post["professional"]) <= 2 else "check"
            if status == "pass" and post.get("disciplines") and a.subjects:
                mine = " ".join(a.subjects + a.degrees).lower()
                if not any(w.lower() in mine or any(s.lower() in w.lower() for s in a.subjects)
                           for w in post["disciplines"]):
                    status = "check"
                    yours += f" (subject: {', '.join(a.subjects[:3])}; not named in the notice's list)"
        checks.append(_check("qualification", "Qualification", status, req, yours, post.get("qualificationQuote")))
    if post.get("minPercent"):
        if a.marks_percent is None:
            checks.append(_check("marks", "Marks", "check", f"at least {post['minPercent']:g}%", "Add your marks"))
        else:
            ok = a.marks_percent >= post["minPercent"]
            checks.append(_check("marks", "Marks", "pass" if ok else "fail", f"at least {post['minPercent']:g}%",
                                 f"{a.marks_percent:g}%"))
    # experience
    if post.get("minExperience"):
        lo, hi = post["minExperience"], post.get("maxExperienceAsked") or post["minExperience"]
        req = f"{lo:g}+ years" if lo == hi else f"{lo:g}-{hi:g}+ years (differs by post)"
        if a.experience_years is None:
            checks.append(_check("experience", "Experience", "check", req, "Add your experience", post.get("experienceQuote")))
        else:
            status = "pass" if a.experience_years >= hi else "partial" if a.experience_years >= lo else "fail"
            checks.append(_check("experience", "Experience", status, req, f"{a.experience_years:g} years",
                                 post.get("experienceQuote")))
    # exams
    if post.get("exams"):
        mine = " ".join(a.exams).upper()
        have = [e for e in post["exams"] if re.sub(r"[^A-Z]", "", e.split("-")[-1]) in re.sub(r"[^A-Z ]", " ", mine).split()]
        status = "pass" if have else "check"
        checks.append(_check("exams", "Exam", status, " or ".join(post["exams"]),
                             ", ".join(a.exams[:4]) or "None in your profile", post.get("examQuote")))
    # gender
    if post.get("gender"):
        if a.gender in ("female", "male"):
            status = "pass" if a.gender == post["gender"] else "fail"
        else:
            status = "check"
        checks.append(_check("gender", "Open to", status, f"{post['gender'].capitalize()} candidates only",
                             (a.gender or "Not in your profile").capitalize(), post.get("genderQuote")))
    return checks


def _overall(checks: list[dict[str, Any]]) -> str:
    states = {c["status"] for c in checks}
    if "fail" in states:
        return "not_eligible"
    if "check" in states or "partial" in states:
        return "check"
    return "eligible" if checks else "unknown"


def evaluate(crit: dict[str, Any] | None, a: Applicant, today: date | None = None) -> dict[str, Any]:
    """Compare the notice's rules with the applicant. One result per post; the job's status is its best post."""
    today = today or date.today()
    if not crit:
        return {"status": "unknown", "summary": "The official advertisement could not be read.", "checks": [], "posts": []}
    if not a.has_profile:
        return {"status": "no_profile", "summary": "Fill in your profile to check eligibility.", "checks": [], "posts": []}
    if crit.get("lastDate") and crit["lastDate"] < today.isoformat():
        return {"status": "closed", "summary": f"Applications closed on {crit['lastDate']}.", "checks": [], "posts": []}
    posts = crit.get("posts") or []
    results = []
    for post in posts:
        checks = _check_post(post, crit, a, today)
        results.append({"name": post.get("name"), "status": _overall(checks), "checks": checks})
    if not results or not any(r["checks"] for r in results):
        return {"status": "unknown", "summary": "The advertisement does not state age, qualification or experience "
                "rules we could read. Read it before applying.", "checks": [], "posts": []}
    order = {"eligible": 0, "check": 1, "unknown": 2, "not_eligible": 3}
    best = min(results, key=lambda r: order[r["status"]])
    status = best["status"]
    eligible_posts = [r["name"] for r in results if r["status"] == "eligible" and r["name"]]
    if status == "eligible":
        summary = ("You meet the rules stated in the official advertisement"
                   + (f" for: {', '.join(eligible_posts[:3])}" if eligible_posts and len(results) > 1 else "") + ".")
    elif status == "check":
        todo = [c["label"].lower() for c in best["checks"] if c["status"] in ("check", "partial")]
        summary = "Likely eligible; check " + ", ".join(dict.fromkeys(todo)) + " in the advertisement."
    else:
        fails = [f"{c['label'].lower()} ({c['required']})" for c in best["checks"] if c["status"] == "fail"]
        summary = "Not eligible by the official advertisement: " + "; ".join(fails[:2]) + "."
    return {"status": status, "summary": summary, "checks": best["checks"], "post": best["name"],
            "posts": [{"name": r["name"], "status": r["status"]} for r in results] if len(results) > 1 else []}
