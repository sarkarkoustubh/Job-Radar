"""Match a candidate profile with a job: a 0-100 score with the reasons behind it.

Job side (``job_features``): skills asked for (required vs nice-to-have), years of experience, degree
level, job type and seniority, read once from the title and description and stored with the job.

Candidate side (``Candidate``): skills, past job titles, years of experience, highest degree, fields of
study and location, from the saved profile form.

The score is a weighted average of the parts that can be judged for this job: skills 45%, role/title 20%,
experience 20%, education 10%, location 5%. Parts that cannot be judged (e.g. a job with no description)
are left out rather than guessed, and the result says what it was based on.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.jobs.skills import SOFT_SKILLS, canonical_skill, find_skills, mentions, tokens, _ngrams
from app.jobs.text import location_matches, strip_boilerplate

FEATURES_VERSION = 4

WEIGHTS = {"skills": 0.45, "role": 0.20, "experience": 0.20, "education": 0.10, "location": 0.05}
TITLE_ONLY_CAP = 60  # highest score for a job known only by its title

# --------------------------------------------------------------------------- job side

_NICE_HEADING_RE = re.compile(
    r"(?im)^\W*(?:preferred|nice[\s-]to[\s-]have|good[\s-]to[\s-]have|bonus|pluses|plus points|"
    r"desired|desirable|additional|preferred qualifications|what would make you stand out|it'?s a plus)\b.*$"
)
_REQUIRED_HEADING_RE = re.compile(
    r"(?im)^\W*(?:requirements?|required|minimum qualifications|basic qualifications|must[\s-]have|"
    r"what you(?:'ll)? need|who you are|qualifications|skills|what we(?:'re)? looking for|you have|you bring)\b.*$"
)
_YEARS_RANGE_RE = re.compile(r"(\d{1,2})(?:\.\d)?\s*\+?\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)
_YEARS_MIN_RE = re.compile(
    r"(?:(?:minimum|min\.?|at\s+least|over|more\s+than)\s+(?:of\s+)?(\d{1,2})\s*\+?\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*\+\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*(?:years?|yrs?)(?:\s+of)?(?:\s+[\w/&,-]+){0,5}?\s+(?:experience|exp\b))",
    re.I,
)
_FRESHER_RE = re.compile(r"\b(fresher|freshers|no experience (?:required|needed)|entry[\s-]level|new grad|graduate program|campus hire)\b", re.I)

_DEGREE_PATTERNS: list[tuple[int, re.Pattern[str]]] = [
    (6, re.compile(r"\b(ph\.?\s?d|doctorate|doctoral)\b", re.I)),
    (5, re.compile(r"\b(master'?s|m\.?\s?tech|m\.?\s?e\b|m\.?\s?s\b|msc|m\.sc|mba|pgdm|post[\s-]?graduate|mca|m\.?com)\b", re.I)),
    (4, re.compile(r"\b(bachelor'?s?|b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bsc|bca|bba|b\.?com|undergraduate degree|graduate degree|"
                   r"degree in|university degree|college degree|graduation)\b", re.I)),
    (3, re.compile(r"\b(diploma)\b", re.I)),
    (2, re.compile(r"\b(12th|higher secondary|hsc|class xii)\b", re.I)),
]

_SENIORITY: list[tuple[re.Pattern[str], int, str]] = [
    (re.compile(r"\b(intern|internship|trainee|apprentice)\b", re.I), 0, "internship"),
    (re.compile(r"\b(graduate|fresher|entry[\s-]level|new grad|junior|jr\.?|associate|level\s*i\b|\bi$)", re.I), 1, "entry"),
    (re.compile(r"\b(ii\b|level\s*2|sde[\s-]?2|mid[\s-]?level)", re.I), 3, "mid"),
    (re.compile(r"\b(senior|sr\.?|iii\b|lead|level\s*3)\b", re.I), 5, "senior"),
    (re.compile(r"\b(staff|principal|architect|manager|head of)\b", re.I), 8, "senior"),
    (re.compile(r"\b(director|vice president|vp|chief|cxo|cto|cfo)\b", re.I), 12, "executive"),
]


_ALTERNATIVES_RE = re.compile(r"\b(or|one of|any of|such as|e\.g|for example|similar|like|equivalent|either)\b", re.I)


def _alternative_groups(text: str) -> list[list[str]]:
    """Skills listed as alternatives on one line ("Python, Java, Go or similar"): any one of them is enough."""
    groups: list[list[str]] = []
    for line in re.split(r"[\n;]|(?<=[a-z0-9)])\.\s", text):
        if not _ALTERNATIVES_RE.search(line):
            continue
        found = [s for s in find_skills(line) if s not in SOFT_SKILLS]
        if len(found) >= 2:
            groups.append(found)
    return groups


def _split_nice(desc: str) -> tuple[str, str]:
    """(required part, nice-to-have part) of a description."""
    m = _NICE_HEADING_RE.search(desc)
    if not m:
        return desc, ""
    nice_start = m.start()
    # the nice-to-have part ends at the next "requirements"-style heading after it, if any
    nxt = _REQUIRED_HEADING_RE.search(desc, m.end())
    end = nxt.start() if nxt else len(desc)
    return desc[:nice_start] + "\n" + desc[end:], desc[nice_start:end]


def _years_required(text: str) -> tuple[int | None, int | None]:
    lows: list[int] = []
    highs: list[int] = []
    for m in _YEARS_RANGE_RE.finditer(text):
        lo, hi = int(m.group(1)), int(m.group(2))
        if 0 <= lo <= hi <= 30:
            lows.append(lo)
            highs.append(hi)
    for m in _YEARS_MIN_RE.finditer(text):
        val = next((int(g) for g in m.groups() if g), None)
        if val is not None and 0 <= val <= 30:
            lows.append(val)
    if not lows:
        return None, None
    return min(lows), (max(highs) if highs else None)


def _degree_required(text: str) -> int | None:
    levels = [lvl for lvl, pat in _DEGREE_PATTERNS if pat.search(text)]
    return min(levels) if levels else None  # "Bachelor's or Master's" -> Bachelor's is enough


def job_type_of(title: str, employment_type: str | None) -> str | None:
    blob = f"{employment_type or ''} {title}".lower()
    if re.search(r"\bintern(ship)?\b|\btrainee\b|\bapprentice", blob):
        return "internship"
    if re.search(r"contract|contractor|temporary|temp\b|freelance|fixed[\s-]term", blob):
        return "contract"
    if re.search(r"part[\s-]?time", blob):
        return "part-time"
    if re.search(r"full[\s-]?time|permanent|regular", blob):
        return "full-time"
    return None


def job_features(title: str, description: str | None, employment_type: str | None = None,
                 experience_level: str | None = None) -> dict[str, Any]:
    """Everything the matcher needs from a job, computed once and stored."""
    desc = strip_boilerplate(description)
    required_text, nice_text = _split_nice(desc)
    req_skills = find_skills(f"{title_head(title)}\n{required_text}")
    nice_skills = [s for s in find_skills(nice_text) if s not in req_skills]
    groups = [g for g in _alternative_groups(required_text) if set(g) <= set(req_skills)]
    min_years, max_years = _years_required(f"{experience_level or ''}\n{desc}")
    seniority_years, seniority = None, None
    for pat, yrs, label in _SENIORITY:
        if pat.search(title):
            seniority_years, seniority = yrs, label
    if min_years is None and _FRESHER_RE.search(f"{title}\n{desc}"):
        min_years, max_years = 0, max_years if max_years is not None else 1
    return {
        "v": FEATURES_VERSION,
        "skills": req_skills,
        "niceSkills": nice_skills,
        "skillGroups": groups,
        "minYears": min_years,
        "maxYears": max_years,
        "seniorityYears": seniority_years,
        "seniority": seniority,
        "degreeLevel": _degree_required(desc),
        "jobType": job_type_of(title, employment_type),
        "hasDescription": len(desc) > 200,
    }


def experience_bucket(feat: dict[str, Any]) -> str | None:
    """'0-1', '1-3', '3-5', '5-10', '10+' from the years asked for (or the title's seniority)."""
    yrs = feat.get("minYears")
    if yrs is None:
        yrs = feat.get("seniorityYears")
    if yrs is None:
        return None
    return "0-1" if yrs <= 1 else "1-3" if yrs < 3 else "3-5" if yrs < 5 else "5-10" if yrs < 10 else "10+"


# --------------------------------------------------------------------------- candidate side

_DEGREE_RANK = {
    "10th": 1, "12th": 2, "iti": 2, "diploma": 3, "bachelor": 4, "b.": 4, "bba": 4, "bca": 4, "llb": 4, "ll.b": 4,
    "master": 5, "m.": 5, "mba": 5, "mca": 5, "pgdm": 5, "ph.d": 6, "phd": 6, "doctor": 6,
}
_TITLE_SYNONYMS = {
    "developer": "engineer", "development": "engineer", "engineering": "engineer", "programmer": "engineer", "sde": "engineer", "swe": "engineer", "dev": "engineer",
    "analytics": "analyst", "analysis": "analyst", "mgr": "manager", "ml": "machine learning",
    "ai": "artificial intelligence", "frontend": "front end", "front-end": "front end", "backend": "back end",
    "back-end": "back end", "fullstack": "full stack", "full-stack": "full stack", "qa": "quality",
    "tester": "quality", "test": "quality", "hr": "human resources", "ux": "design", "ui": "design",
    "designer": "design", "consultant": "consulting", "accountant": "accounting", "teacher": "teaching",
    "lecturer": "teaching", "professor": "teaching", "researcher": "research", "scientist": "science",
}
_TITLE_STOP = {
    "senior", "sr", "junior", "jr", "lead", "staff", "principal", "associate", "intern", "trainee", "i", "ii", "iii",
    "iv", "level", "1", "2", "3", "of", "and", "the", "for", "a", "an", "in", "to", "with", "head", "chief", "global",
    "team", "remote", "hybrid", "india", "contract", "full", "time", "part", "&", "-", "/", "experienced", "executive",
}


def title_head(title: str) -> str:
    """The role part of a title, without the team: "Software Dev Engineer II, 3P Pricing" -> "Software Dev Engineer II"."""
    return re.split(r"\s*(?:,|\||\(|\s[-–—:]\s)\s*", title.strip())[0] or title


def _title_terms(title: str) -> set[str]:
    """The role words of a title: "Software Dev Engineer II, 3P Pricing" -> {software, engineer}."""
    words = [w for w in re.split(r"[^a-z0-9+#.]+", title_head(title).lower()) if w]
    out: set[str] = set()
    for w in words:
        w = _TITLE_SYNONYMS.get(w, w)
        for part in w.split():
            if part not in _TITLE_STOP and not part.isdigit():
                out.add(part)
    return out


@dataclass
class Candidate:
    skills: list[str] = field(default_factory=list)  # canonical where known
    titles: list[str] = field(default_factory=list)
    years: float | None = None
    degree_level: int | None = None
    fields: list[str] = field(default_factory=list)
    city: str | None = None
    state: str | None = None
    relocate: bool | None = None

    @property
    def is_empty(self) -> bool:
        return not (self.skills or self.titles or self.degree_level)


def _degree_level(text: str | None) -> int | None:
    low = (text or "").lower().replace(" ", "")
    best = None
    for key, rank in _DEGREE_RANK.items():
        if key in low:
            best = max(best or 0, rank)
    return best


def candidate_from_profile(details: dict[str, Any] | None, who: dict[str, Any] | None = None) -> Candidate:
    """Build the candidate from the saved profile form (camelCase) and the derived facts."""
    form = details or {}
    who = who or {}
    skills: list[str] = []

    def add(skill: str) -> None:
        canon = canonical_skill(skill)
        if canon and canon.lower() not in (s.lower() for s in skills):
            skills.append(canon)

    ls = form.get("languagesAndSkills") or {}
    for s in ls.get("skills") or who.get("skills") or []:
        if isinstance(s, str) and s.strip():
            add(s)
    for cert in ls.get("certifications") or []:
        for s in find_skills(str((cert or {}).get("name") or "")):
            add(s)
    titles: list[str] = []
    for exp in form.get("experience") or []:
        exp = exp or {}
        if exp.get("jobTitle"):
            titles.append(str(exp["jobTitle"]))
        for s in find_skills(f"{exp.get('jobTitle') or ''}\n{exp.get('responsibilities') or ''}"):
            add(s)
    levels, fields_ = [], []
    for edu in form.get("education") or []:
        edu = edu or {}
        lvl = _degree_level(edu.get("degree")) or _degree_level(edu.get("degreeText")) or _degree_level(edu.get("level"))
        if lvl:
            levels.append(lvl)
        for f in (edu.get("stream"), edu.get("streamOther"), edu.get("specialization")):
            if f and str(f).lower() != "other":
                fields_.append(str(f))
    if not levels and who.get("highest_degree"):
        lvl = _degree_level(who.get("highest_degree"))
        if lvl:
            levels.append(lvl)
    computed = form.get("computed") or {}
    years = computed.get("totalExperience")
    if years is None:
        years = who.get("experience_years") if (who.get("experience_years") or titles) else None
    if years is None and form:
        years = 0.0 if not titles else None
    personal = form.get("personalInfo") or {}
    return Candidate(
        skills=skills, titles=titles, years=float(years) if years is not None else None,
        degree_level=max(levels) if levels else None, fields=fields_,
        city=personal.get("currentCity"), state=personal.get("state"), relocate=personal.get("willingToRelocate"),
    )


# --------------------------------------------------------------------------- scoring


def _label(score: int) -> str:
    return "Strong match" if score >= 75 else "Good match" if score >= 55 else "Fair match" if score >= 35 else "Low match"


def match(feat: dict[str, Any], cand: Candidate, *, title: str, description: str | None,
          location: str, is_remote: bool | None) -> dict[str, Any] | None:
    """Score one job for one candidate. None when the profile is empty."""
    if cand.is_empty:
        return None
    parts: dict[str, float] = {}
    notes: list[str] = []

    # skills: of the skills the job asks for, which does the candidate have?
    job_text_grams = _ngrams(tokens(f"{title}\n{description or ''}"))
    cand_lower = {s.lower() for s in cand.skills}
    req = [s for s in feat.get("skills", [])]
    nice = [s for s in feat.get("niceSkills", [])]
    groups = [g for g in feat.get("skillGroups", []) if g]
    in_group = {s for g in groups for s in g}
    singles = [s for s in req if s not in in_group]
    have_req = [s for s in req if s.lower() in cand_lower]
    have_nice = [s for s in nice if s.lower() in cand_lower]
    # the candidate's own skills that are not in our vocabulary but appear in the description
    extra = [s for s in cand.skills if s not in req and s not in nice and s not in SOFT_SKILLS and mentions(job_text_grams, s)]
    missing = [s for s in singles if s.lower() not in cand_lower]
    for g in groups:  # a list of alternatives is missing only when the candidate has none of them
        if not any(s.lower() in cand_lower for s in g):
            missing.append(" / ".join(g) if len(g) <= 3 else f"one of {', '.join(g[:3])}…")
    missing_nice = [s for s in nice if s.lower() not in cand_lower]

    def weight(s: str) -> float:
        return 0.3 if s in SOFT_SKILLS else 1.0

    total = sum(weight(s) for s in singles) + len(groups) + 0.5 * sum(weight(s) for s in nice)
    if total > 0:
        got = (
            sum(weight(s) for s in singles if s.lower() in cand_lower)
            + sum(1 for g in groups if any(s.lower() in cand_lower for s in g))
            + 0.5 * sum(weight(s) for s in have_nice)
            + 0.5 * len(extra)
        )
        parts["skills"] = min(1.0, got / total)

    # role: does the job title look like the candidate's past roles or skills?
    job_terms = _title_terms(title)
    if job_terms and (cand.titles or cand.skills):
        best = 0.0
        for t in cand.titles:
            common = job_terms & _title_terms(t)
            best = max(best, len(common) / len(job_terms))
        skill_terms = {w for s in cand.skills for w in _title_terms(s)}
        best = max(best, 0.6 * len(job_terms & skill_terms) / len(job_terms))
        if cand.titles or best > 0:
            parts["role"] = min(1.0, best)

    # experience
    need = feat.get("minYears")
    need_src = "asks for"
    if need is None and feat.get("seniorityYears") is not None:
        need, need_src = feat["seniorityYears"], "title suggests"
    if need is not None and cand.years is not None:
        yrs = cand.years
        if yrs + 0.25 >= need:
            score = 1.0
            hi = feat.get("maxYears")
            if hi is not None and yrs > hi + 4:
                score = 0.75
                notes.append(f"You may be overqualified: the role is for up to {hi} years.")
        else:
            score = max(0.0, 1 - (need - yrs) * 0.3)
            notes.append(f"The job {need_src} {need}+ years of experience; you have {_years_text(yrs)}.")
        parts["experience"] = score
    elif need is not None:
        notes.append(f"The job {need_src} {need}+ years of experience.")

    # education
    lvl = feat.get("degreeLevel")
    if lvl is not None and cand.degree_level is not None:
        if cand.degree_level >= lvl:
            parts["education"] = 1.0
        else:
            parts["education"] = 0.5 if cand.degree_level == lvl - 1 else 0.0
            notes.append(f"The job asks for a {_degree_name(lvl)} degree.")

    # location
    if location or is_remote:
        if is_remote:
            parts["location"] = 1.0
        elif cand.city or cand.state:
            wanted = ", ".join(x for x in (cand.city, cand.state) if x)
            if location_matches(location, wanted):
                parts["location"] = 1.0
            else:
                parts["location"] = 0.7 if cand.relocate else 0.3
                if not cand.relocate:
                    notes.append(f"Based in {location.split(';')[0][:60]}; you are in {wanted}.")

    if not parts:
        return None
    weights = dict(WEIGHTS)
    if "skills" in parts:  # a description naming only one or two skills is thin evidence: count it less
        weights["skills"] *= min(1.0, total / 3)
    wsum = sum(weights[k] for k in parts)
    score = round(100 * sum(weights[k] * v for k, v in parts.items()) / wsum)
    basis = "full" if feat.get("hasDescription") else "title"
    if basis == "title":  # judged from the title alone until the full description is loaded
        score = min(score, TITLE_ONLY_CAP)
    return {
        "score": score,
        "label": _label(score),
        "matchedSkills": (have_req + have_nice + extra)[:12],
        "missingSkills": [s for s in missing if s not in SOFT_SKILLS][:12],
        "niceToHaveMissing": [s for s in missing_nice if s not in SOFT_SKILLS][:8],
        "notes": notes,
        "basis": basis,
        "parts": {k: round(v * 100) for k, v in parts.items()},
    }


def _years_text(yrs: float) -> str:
    if yrs <= 0:
        return "no work experience yet"
    whole = round(yrs, 1)
    return f"{whole:g} year" + ("" if whole == 1 else "s")


def _degree_name(level: int) -> str:
    return {2: "12th pass", 3: "diploma", 4: "bachelor's", 5: "master's", 6: "doctoral"}.get(level, "higher")

