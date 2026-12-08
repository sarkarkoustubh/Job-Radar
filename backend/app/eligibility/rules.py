"""Data-driven eligibility & preference rule definitions for Job Radar."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Literal

from app.ai.post_extractor import normalize_date_str
from app.schemas import (
    CriterionCheck,
    ExtractedPost,
    ProfileWhatIWant,
    ProfileWhoIAm,
)

RuleStatus = Literal["pass", "fail", "check"]
RuleEvaluator = Callable[
    [ExtractedPost, ProfileWhoIAm, ProfileWhatIWant | None, date],
    CriterionCheck | None,
]


@dataclass(frozen=True)
class RuleDefinition:
    """Data-driven rule specification producing a ``CriterionCheck`` line item."""

    criterion: str
    label: str
    category: Literal["eligibility", "preference"]
    evidence_key: str
    evaluator: RuleEvaluator
    enabled: bool = True


# ---------------------------------------------------------------------------
# Canonicalization & Domain Taxonomies
# ---------------------------------------------------------------------------

DEGREE_RANK: dict[str, int] = {
    "10th": 1,
    "12th": 2,
    "ITI": 2,
    "Diploma": 3,
    "Bachelor's": 4,
    "B.A.": 4,
    "B.Com.": 4,
    "BBA": 4,
    "BCA": 4,
    "B.Sc.": 4,
    "LL.B.": 4,
    "B.E./B.Tech.": 4,
    "Master's": 5,
    "M.A.": 5,
    "M.Com.": 5,
    "MBA": 5,
    "MCA": 5,
    "M.Sc.": 5,
    "M.E./M.Tech.": 5,
    "Ph.D.": 6,
}

# Maps a required stream degree to the set of candidate degrees that satisfy it
_STREAM_SATISFIERS: dict[str, set[str]] = {
    "10th": set(DEGREE_RANK.keys()),
    "12th": {k for k, v in DEGREE_RANK.items() if v >= 2 and k != "ITI"},
    "ITI": {"ITI", "Diploma", "B.E./B.Tech.", "M.E./M.Tech."},
    "Diploma": {"Diploma", "B.E./B.Tech.", "M.E./M.Tech."},
    "Bachelor's": {k for k, v in DEGREE_RANK.items() if v >= 4},
    "B.Sc.": {"B.Sc.", "M.Sc.", "Ph.D."},
    "B.A.": {"B.A.", "M.A.", "Ph.D."},
    "B.Com.": {"B.Com.", "M.Com.", "MBA", "Ph.D."},
    "BBA": {"BBA", "MBA"},
    "BCA": {"BCA", "MCA", "B.E./B.Tech.", "M.E./M.Tech."},
    "LL.B.": {"LL.B."},
    "B.E./B.Tech.": {"B.E./B.Tech.", "M.E./M.Tech."},
    "Master's": {k for k, v in DEGREE_RANK.items() if v >= 5},
    "M.Sc.": {"M.Sc.", "Ph.D."},
    "M.A.": {"M.A.", "Ph.D."},
    "M.Com.": {"M.Com.", "Ph.D."},
    "MBA": {"MBA"},
    "MCA": {"MCA", "M.E./M.Tech."},
    "M.E./M.Tech.": {"M.E./M.Tech.", "Ph.D."},
    "Ph.D.": {"Ph.D."},
}

_DEGREE_ALIASES: dict[str, str] = {
    "10": "10th",
    "10th": "10th",
    "ssc": "10th",
    "matric": "10th",
    "matriculation": "10th",
    "12": "12th",
    "12th": "12th",
    "10+2": "12th",
    "hsc": "12th",
    "intermediate": "12th",
    "iti": "ITI",
    "diploma": "Diploma",
    "bachelor": "Bachelor's",
    "bachelors": "Bachelor's",
    "bachelor's": "Bachelor's",
    "graduate": "Bachelor's",
    "graduation": "Bachelor's",
    "ug": "Bachelor's",
    "bsc": "B.Sc.",
    "b.sc": "B.Sc.",
    "b.sc.": "B.Sc.",
    "bachelor of science": "B.Sc.",
    "ba": "B.A.",
    "b.a": "B.A.",
    "b.a.": "B.A.",
    "bachelor of arts": "B.A.",
    "bcom": "B.Com.",
    "b.com": "B.Com.",
    "b.com.": "B.Com.",
    "bachelor of commerce": "B.Com.",
    "bba": "BBA",
    "bca": "BCA",
    "llb": "LL.B.",
    "ll.b": "LL.B.",
    "ll.b.": "LL.B.",
    "be": "B.E./B.Tech.",
    "b.e": "B.E./B.Tech.",
    "b.e.": "B.E./B.Tech.",
    "btech": "B.E./B.Tech.",
    "b.tech": "B.E./B.Tech.",
    "b.tech.": "B.E./B.Tech.",
    "b.e./b.tech.": "B.E./B.Tech.",
    "be/btech": "B.E./B.Tech.",
    "master": "Master's",
    "masters": "Master's",
    "master's": "Master's",
    "postgraduate": "Master's",
    "post graduate": "Master's",
    "pg": "Master's",
    "msc": "M.Sc.",
    "m.sc": "M.Sc.",
    "m.sc.": "M.Sc.",
    "master of science": "M.Sc.",
    "ma": "M.A.",
    "m.a": "M.A.",
    "m.a.": "M.A.",
    "master of arts": "M.A.",
    "mcom": "M.Com.",
    "m.com": "M.Com.",
    "m.com.": "M.Com.",
    "mba": "MBA",
    "pgdm": "MBA",
    "mca": "MCA",
    "me": "M.E./M.Tech.",
    "m.e": "M.E./M.Tech.",
    "m.e.": "M.E./M.Tech.",
    "mtech": "M.E./M.Tech.",
    "m.tech": "M.E./M.Tech.",
    "m.tech.": "M.E./M.Tech.",
    "m.e./m.tech.": "M.E./M.Tech.",
    "me/mtech": "M.E./M.Tech.",
    "phd": "Ph.D.",
    "ph.d": "Ph.D.",
    "ph.d.": "Ph.D.",
    "doctorate": "Ph.D.",
}

_SUBJECT_SYNONYMS: dict[str, set[str]] = {
    "mathematics": {"mathematics", "maths", "math", "mathematical sciences", "applied mathematics", "pure mathematics", "industrial mathematics", "mathematics and computing"},
    "applied mathematics": {"applied mathematics", "mathematics", "mathematical sciences", "mathematics and computing"},
    "mathematical sciences": {"mathematical sciences", "mathematics", "applied mathematics", "statistics"},
    "statistics": {"statistics", "applied statistics", "mathematical statistics", "mathematical sciences"},
    "data science": {"data science", "data analytics", "artificial intelligence", "machine learning"},
    "computer science": {"computer science", "cse", "computer science and engineering", "computer applications", "information technology"},
    "information technology": {"information technology", "it", "computer science"},
    "physics": {"physics", "applied physics", "physical sciences"},
    "physical sciences": {"physical sciences", "physics"},
    "chemistry": {"chemistry", "applied chemistry", "chemical sciences"},
    "chemical sciences": {"chemical sciences", "chemistry"},
    "life sciences": {"life sciences", "biology", "biotechnology", "zoology", "botany"},
}

_AMBIGUOUS_SUBJECT_PHRASE = re.compile(
    r"\b(?:relevant|appropriate|concerned|allied|related|respective|suitable)\s*"
    r"(?:subject|discipline|branch|field|stream|area|specialization)s?\b|^relevant\s+subject$",
    flags=re.IGNORECASE,
)

_CITY_TO_STATE: dict[str, str] = {
    "bhopal": "madhya pradesh",
    "indore": "madhya pradesh",
    "jabalpur": "madhya pradesh",
    "gwalior": "madhya pradesh",
    "manit": "madhya pradesh",
    "new delhi": "delhi",
    "delhi": "delhi",
    "ncr": "delhi",
    "mumbai": "maharashtra",
    "pune": "maharashtra",
    "nagpur": "maharashtra",
    "bengaluru": "karnataka",
    "bangalore": "karnataka",
    "surathkal": "karnataka",
    "mysuru": "karnataka",
    "chennai": "tamil nadu",
    "tiruchirappalli": "tamil nadu",
    "trichy": "tamil nadu",
    "coimbatore": "tamil nadu",
    "hyderabad": "telangana",
    "warangal": "telangana",
    "kolkata": "west bengal",
    "kharagpur": "west bengal",
    "durgapur": "west bengal",
    "kanpur": "uttar pradesh",
    "lucknow": "uttar pradesh",
    "varanasi": "uttar pradesh",
    "prayagraj": "uttar pradesh",
    "allahabad": "uttar pradesh",
    "noida": "uttar pradesh",
    "guwahati": "assam",
    "silchar": "assam",
    "roorkee": "uttarakhand",
    "dehradun": "uttarakhand",
    "jaipur": "rajasthan",
    "ajmer": "rajasthan",
    "jodhpur": "rajasthan",
    "udaipur": "rajasthan",
    "ahmedabad": "gujarat",
    "gandhinagar": "gujarat",
    "surat": "gujarat",
    "vadodara": "gujarat",
    "bhubaneswar": "odisha",
    "rourkela": "odisha",
    "patna": "bihar",
    "raipur": "chhattisgarh",
    "ranchi": "jharkhand",
    "chandigarh": "chandigarh",
    "kurukshetra": "haryana",
    "gurugram": "haryana",
    "jalandhar": "punjab",
    "mohali": "punjab",
    "amritsar": "punjab",
    "thiruvananthapuram": "kerala",
    "kozhikode": "kerala",
    "calicut": "kerala",
    "kochi": "kerala",
    "hamirpur": "himachal pradesh",
    "mandi": "himachal pradesh",
    "shimla": "himachal pradesh",
    "srinagar": "jammu & kashmir",
    "jammu": "jammu & kashmir",
}


def canonicalize_degree(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", (raw or "").strip())
    if not cleaned:
        return ""
    key = cleaned.lower()
    if key in _DEGREE_ALIASES:
        return _DEGREE_ALIASES[key]
    for k, canonical in _DEGREE_ALIASES.items():
        if k == key.rstrip("."):
            return canonical
    return cleaned


def canonicalize_exam(raw: str) -> set[str]:
    s = (raw or "").strip().upper()
    if not s:
        return set()
    out: set[str] = set()
    if "JRF" in s:
        out.add("JRF")
        out.add("NET")
    if "NET" in s:
        out.add("NET")
    if "GATE" in s:
        out.add("GATE")
    if "SET" in s or "SLET" in s:
        out.add("SET")
    if not out:
        out.add(s)
    return out


def _normalize_subject(raw: str) -> str:
    s = re.sub(r"[^a-z0-9\s&]+", " ", (raw or "").lower())
    s = re.sub(r"\s+", " ", s).strip()
    if s in {"math", "maths"}:
        return "mathematics"
    if s in {"stats"}:
        return "statistics"
    if s in {"cs", "cse"}:
        return "computer science"
    return s


def _expand_subject_family(norm_subj: str) -> set[str]:
    expanded = {norm_subj}
    if norm_subj in _SUBJECT_SYNONYMS:
        expanded |= _SUBJECT_SYNONYMS[norm_subj]
    return expanded


def _pick_evidence_quote(post: ExtractedPost, primary_key: str, *fallback_keys: str) -> str:
    quotes = post.evidence_quotes or {}
    for k in (primary_key, *fallback_keys, "degree"):
        val = (quotes.get(k) or "").strip()
        if val:
            return val
    if post.raw_eligibility_text:
        for ln in post.raw_eligibility_text.splitlines():
            if ln.strip():
                return ln.strip()
    return f"Post: {post.post_title}"


# ---------------------------------------------------------------------------
# 8 Core Eligibility Rule Evaluators
# ---------------------------------------------------------------------------


def eval_degree_and_subject(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "degree")
    cand_degrees = [
        canonicalize_degree(d)
        for d in ([*(who.degrees or []), who.highest_degree] if who.highest_degree else (who.degrees or []))
        if canonicalize_degree(d)
    ]
    # Deduplicate while preserving order
    cand_deg_set: list[str] = list(dict.fromkeys(cand_degrees))
    cand_subj_list = [s.strip() for s in (who.subjects or []) if s and s.strip()]
    cand_summary = (
        f"{', '.join(cand_deg_set) or 'No degree specified'}"
        + (f" ({', '.join(cand_subj_list)})" if cand_subj_list else "")
    )

    req_degrees = [canonicalize_degree(d) for d in (post.required_degrees or []) if canonicalize_degree(d)]
    req_subjects = [s.strip() for s in (post.required_subjects or []) if s and s.strip()]

    req_desc_parts: list[str] = []
    if req_degrees:
        req_desc_parts.append(" / ".join(req_degrees))
    if post.any_discipline:
        req_desc_parts.append("(Any discipline)")
    elif req_subjects:
        req_desc_parts.append(f"in {', '.join(req_subjects)}")
    req_summary = " ".join(req_desc_parts) or "See official advertisement qualification clause"

    if not req_degrees:
        if post.any_discipline and cand_deg_set:
            return CriterionCheck(
                criterion="degree_subject",
                label="Degree & Subject",
                status="pass",
                requirement=req_summary,
                candidate_value=cand_summary,
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    if not cand_deg_set:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    degree_ok = False
    for req_d in req_degrees:
        allowed = _STREAM_SATISFIERS.get(req_d, {req_d})
        if any(cd in allowed for cd in cand_deg_set):
            degree_ok = True
            break

    if not degree_ok:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="fail",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    # Degree matched; now verify discipline / subject
    if post.any_discipline:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="pass",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    concrete_req_subjects = [s for s in req_subjects if not _AMBIGUOUS_SUBJECT_PHRASE.search(s)]
    has_ambiguous_subject = any(_AMBIGUOUS_SUBJECT_PHRASE.search(s) for s in req_subjects) or bool(
        _AMBIGUOUS_SUBJECT_PHRASE.search(post.raw_eligibility_text or "")
    )

    if not concrete_req_subjects:
        # Either "Relevant Subject" or unspecified discipline -> NEEDS_CHECK (never silent reject!)
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary if req_subjects else f"{req_summary} (verify subject eligibility)",
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    if not cand_subj_list:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    cand_expanded: set[str] = set()
    for cs in cand_subj_list:
        cand_expanded |= _expand_subject_family(_normalize_subject(cs))

    for rs in concrete_req_subjects:
        norm_rs = _normalize_subject(rs)
        req_expanded = _expand_subject_family(norm_rs)
        if cand_expanded & req_expanded or any(norm_rs in ce or ce in norm_rs for ce in cand_expanded if len(ce) >= 4):
            return CriterionCheck(
                criterion="degree_subject",
                label="Degree & Subject",
                status="pass",
                requirement=req_summary,
                candidate_value=cand_summary,
                evidence_quote=quote,
            )

    # Concrete required subjects did not match candidate's subject; if ad also permits
    # "or relevant/allied subject", route to NEEDS_CHECK instead of silent reject.
    if has_ambiguous_subject:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="degree_subject",
        label="Degree & Subject",
        status="fail",
        requirement=req_summary,
        candidate_value=cand_summary,
        evidence_quote=quote,
    )


def eval_min_marks(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "marks", "degree")
    cand_val = f"{who.marks_percent:g}%" if who.marks_percent is not None else "Not specified"

    if post.min_marks_percent is None or post.min_marks_percent <= 0:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="pass",
            requirement="No minimum % threshold specified",
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    req_str = f"At least {post.min_marks_percent:g}% marks"
    if who.marks_percent is None or who.marks_percent <= 0:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="check",
            requirement=req_str,
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    if who.marks_percent >= post.min_marks_percent:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="pass",
            requirement=req_str,
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    # Check standard 5% SC/ST/OBC/PwBD marks relaxation if mentioned or applicable
    cat = (who.category or "UR").upper().strip()
    if (cat in {"SC", "ST", "OBC"} or who.is_pwbd) and who.marks_percent >= (post.min_marks_percent - 5.0):
        if re.search(r"5\s*%\s*relaxation|relaxation\s+of\s+5\s*%", post.raw_eligibility_text or "", re.IGNORECASE):
            return CriterionCheck(
                criterion="min_marks",
                label="Minimum Marks %",
                status="pass",
                requirement=f"{req_str} (5% relaxation applicable)",
                candidate_value=f"{cand_val} ({cat})",
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="check",
            requirement=f"{req_str} (verify 5% category relaxation)",
            candidate_value=f"{cand_val} ({cat})",
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="min_marks",
        label="Minimum Marks %",
        status="fail",
        requirement=req_str,
        candidate_value=cand_val,
        evidence_quote=quote,
    )


def eval_qualifying_exam(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "exams", "degree")
    cand_exams_raw = [e.strip() for e in (who.exams or []) if e and e.strip()]
    cand_exams_norm: set[str] = set()
    for e in cand_exams_raw:
        cand_exams_norm |= canonicalize_exam(e)
    cand_str = ", ".join(cand_exams_raw) if cand_exams_raw else "None"

    req_exams_raw = [e.strip() for e in (post.required_exams or []) if e and e.strip()]
    if not req_exams_raw:
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement="None mandatory",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    req_norm: set[str] = set()
    for e in req_exams_raw:
        req_norm |= canonicalize_exam(e)
    req_str = " / ".join(req_exams_raw)

    if cand_exams_norm & req_norm:
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement=f"Qualified {req_str}",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    # UGC Ph.D. exemption from NET/SET when candidate holds Ph.D.
    if who.has_phd and (post.phd_exempted_by_net or re.search(r"ph\.?\s*d[^\n.]{0,70}exempt", post.raw_eligibility_text or "", re.IGNORECASE)):
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement=f"Qualified {req_str} (or Ph.D. exemption)",
            candidate_value=f"Ph.D. holder ({cand_str})",
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="qualifying_exam",
        label="Qualifying Exam (NET / GATE / SET)",
        status="fail",
        requirement=f"Must qualify {req_str}",
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_phd_requirement(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "phd", "degree")
    cand_exams_norm: set[str] = set()
    for e in (who.exams or []):
        cand_exams_norm |= canonicalize_exam(e)

    cand_str = "Holds Ph.D." if who.has_phd else (
        f"No Ph.D. ({', '.join(sorted(cand_exams_norm))} qualified)" if cand_exams_norm else "No Ph.D."
    )

    if not post.phd_required:
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. not mandatory",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if who.has_phd:
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. required",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if post.phd_exempted_by_net and (cand_exams_norm & {"NET", "JRF", "SET", "GATE"}):
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. or NET/SET/GATE exemption",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="phd_requirement",
        label="Ph.D. Requirement",
        status="fail",
        requirement="Mandatory Ph.D. required (no NET exemption)",
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_experience(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "experience", "degree")
    req_exp = float(post.min_experience_years or 0.0)
    cand_exp = float(who.experience_years or 0.0)
    cand_str = f"{cand_exp:g} year(s)"

    if req_exp <= 0.0:
        return CriterionCheck(
            criterion="experience",
            label="Experience Requirement",
            status="pass",
            requirement="0 years (Freshers eligible)",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    req_str = f"Minimum {req_exp:g} year(s) mandatory experience"
    if cand_exp >= req_exp:
        return CriterionCheck(
            criterion="experience",
            label="Experience Requirement",
            status="pass",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="experience",
        label="Experience Requirement",
        status="fail",
        requirement=req_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def _resolve_candidate_age(who: ProfileWhoIAm, crucial_date: date) -> int | None:
    if who.dob:
        norm_dob = normalize_date_str(who.dob)
        if norm_dob:
            try:
                dob_dt = date.fromisoformat(norm_dob)
                years = crucial_date.year - dob_dt.year - (
                    (crucial_date.month, crucial_date.day) < (dob_dt.month, dob_dt.day)
                )
                if 14 <= years <= 85:
                    return years
            except ValueError:
                pass
    return who.age_years


def compute_age_relaxation_years(category: str, is_pwbd: bool) -> int:
    """Standard Govt of India upper-age relaxations: OBC +3, SC/ST +5, PwBD +10."""
    cat = (category or "UR").upper().strip()
    relax = 0
    if cat.startswith("OBC"):
        relax += 3
    elif cat in {"SC", "ST"}:
        relax += 5
    if is_pwbd:
        relax += 10
    return relax


def eval_age_limit(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "age", "degree")

    crucial_date = ref_date
    if post.last_date:
        norm_last = normalize_date_str(post.last_date)
        if norm_last:
            try:
                crucial_date = date.fromisoformat(norm_last)
            except ValueError:
                pass

    cand_age = _resolve_candidate_age(who, crucial_date)
    cat = (who.category or "UR").upper().strip()
    relax = compute_age_relaxation_years(cat, who.is_pwbd)
    cand_str = f"{cand_age} years ({cat}{' + PwBD' if who.is_pwbd else ''})" if cand_age is not None else "Age / DOB not provided"

    if post.max_age_years is None:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="pass",
            requirement=post.age_limit or "No upper age cap specified",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    effective_max = post.max_age_years + relax
    relax_note = f" + {relax} yrs GoI relaxation = {effective_max} yrs" if relax > 0 else ""
    req_str = f"Max {post.max_age_years} yrs{relax_note}"

    if cand_age is None:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="check",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if cand_age <= effective_max:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="pass",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="age_limit",
        label="Age Limit",
        status="fail",
        requirement=req_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_category_vacancy(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "vacancies", "degree")
    cat = (who.category or "UR").upper().strip()
    if cat in {"GENERAL", "GEN", "UNRESERVED"}:
        cat = "UR"
    elif cat.startswith("OBC"):
        cat = "OBC"

    cand_str = f"Category: {cat}{' (PwBD)' if who.is_pwbd else ''}"
    raw_bd = post.vacancies_breakdown or {}

    norm_bd: dict[str, int] = {}
    for k, v in raw_bd.items():
        ku = str(k).upper().strip()
        if ku in {"UR", "GEN", "GENERAL", "UNRESERVED"}:
            ck = "UR"
        elif ku.startswith("OBC"):
            ck = "OBC"
        elif ku in {"PWBD", "PWD", "PH"}:
            ck = "PwBD"
        else:
            ck = ku
        try:
            norm_bd[ck] = norm_bd.get(ck, 0) + int(v)
        except (TypeError, ValueError):
            continue

    if norm_bd:
        bd_summary = ", ".join(f"{k}:{v}" for k, v in norm_bd.items())
        own_seats = norm_bd.get(cat, 0)
        ur_seats = norm_bd.get("UR", 0)
        pwbd_seats = norm_bd.get("PwBD", 0) if who.is_pwbd else 0
        eligible_seats = own_seats + (ur_seats if cat != "UR" else 0) + pwbd_seats

        if eligible_seats > 0:
            return CriterionCheck(
                criterion="category_vacancy",
                label="Category Vacancy Available",
                status="pass",
                requirement=f"Vacancies ({bd_summary})",
                candidate_value=f"{cand_str} — {eligible_seats} applicable seat(s)",
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="category_vacancy",
            label="Category Vacancy Available",
            status="fail",
            requirement=f"Vacancies ({bd_summary})",
            candidate_value=f"{cand_str} — 0 seats available",
            evidence_quote=quote,
        )

    if post.vacancies_total is not None and post.vacancies_total == 0:
        return CriterionCheck(
            criterion="category_vacancy",
            label="Category Vacancy Available",
            status="fail",
            requirement="0 vacancies",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    total_str = f"{post.vacancies_total} total post(s)" if post.vacancies_total else "Open recruitment notification"
    return CriterionCheck(
        criterion="category_vacancy",
        label="Category Vacancy Available",
        status="pass",
        requirement=total_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_deadline_open(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    ref_date: date,
) -> CriterionCheck:
    quote = _pick_evidence_quote(post, "dates", "degree")

    if not post.last_date:
        return CriterionCheck(
            criterion="deadline_open",
            label="Application Deadline Open",
            status="pass",
            requirement="Open / No expired closing date stated",
            candidate_value=f"Evaluated on {ref_date.isoformat()}",
            evidence_quote=quote,
        )

    norm_last = normalize_date_str(post.last_date)
    if norm_last:
        try:
            last_dt = date.fromisoformat(norm_last)
            days_left = (last_dt - ref_date).days
            if days_left >= 0:
                return CriterionCheck(
                    criterion="deadline_open",
                    label="Application Deadline Open",
                    status="pass",
                    requirement=f"Last date: {norm_last}",
                    candidate_value=f"Open ({days_left} day(s) remaining as of {ref_date.isoformat()})",
                    evidence_quote=quote,
                )
            return CriterionCheck(
                criterion="deadline_open",
                label="Application Deadline Open",
                status="fail",
                requirement=f"Last date: {norm_last}",
                candidate_value=f"Closed ({abs(days_left)} day(s) ago as of {ref_date.isoformat()})",
                evidence_quote=quote,
            )
        except ValueError:
            pass

    # Relative or unparseable deadline string (e.g. "Within 30 days of publication")
    return CriterionCheck(
        criterion="deadline_open",
        label="Application Deadline Open",
        status="check",
        requirement=f"Last date: {post.last_date}",
        candidate_value=f"Verify exact closing date against {ref_date.isoformat()}",
        evidence_quote=quote,
    )


# ---------------------------------------------------------------------------
# Optional Preference Filter Evaluators ('ProfileWhatIWant')
# ---------------------------------------------------------------------------


def _infer_post_job_types(post: ExtractedPost) -> set[str]:
    blob = f"{post.post_title} {post.organization} {post.raw_eligibility_text}".lower()
    tags: set[str] = set()
    if re.search(r"\b(professor|faculty|lecturer|teaching)\b", blob):
        tags.update({"faculty", "teaching", "academic"})
    if re.search(r"\b(jrf|srf|fellow|project\s+associate|project\s+scientist|research\s+associate|scientist)\b", blob):
        tags.update({"research", "fellowship", "scientific", "r&d"})
    if re.search(r"\b(superintendent|registrar|assistant|clerk|ldc|udc|stenographer|attendant|mts|section\s+officer|non[\-\s]teaching)\b", blob):
        tags.update({"non-teaching", "administrative", "non_teaching", "admin"})
    if re.search(r"\b(technical|engineer|technician|data\s+scientist|analyst|programmer|developer)\b", blob):
        tags.update({"technical", "engineering", "it", "analytics"})
    if re.search(r"\b(corporation|limited|ltd|psu|ncrtc|ntpc|ongc|bhel|gail|iocl)\b", blob):
        tags.add("psu")
    return tags


def eval_pref_job_types(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.job_types:
        return None
    wanted = [jt.strip() for jt in prefs.job_types if jt and jt.strip()]
    if not wanted:
        return None

    inferred = _infer_post_job_types(post)
    blob = f"{post.post_title} {post.organization} {post.raw_eligibility_text}".lower()
    matched = any(w.lower() in inferred or w.lower() in blob for w in wanted)
    quote = _pick_evidence_quote(post, "degree")
    return CriterionCheck(
        criterion="pref_job_types",
        label="Preference: Job Type",
        status="pass" if matched else "fail",
        requirement=f"Wanted job type(s): {', '.join(wanted)}",
        candidate_value=f"Post: {post.post_title} ({', '.join(sorted(inferred)) or 'general'})",
        evidence_quote=quote,
    )


def eval_pref_states(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.preferred_states:
        return None
    wanted = [st.strip() for st in prefs.preferred_states if st and st.strip()]
    if not wanted or any(w.lower() in {"all", "all india", "any", "anywhere"} for w in wanted):
        return None

    loc_blob = f"{post.location or ''} {post.organization or ''}".lower()
    quote = _pick_evidence_quote(post, "degree")
    if not loc_blob.strip():
        return CriterionCheck(
            criterion="pref_states",
            label="Preference: State / Location",
            status="check",
            requirement=f"Preferred state(s): {', '.join(wanted)}",
            candidate_value="Post location not specified",
            evidence_quote=quote,
        )

    inferred_states: set[str] = set()
    for city, state_name in _CITY_TO_STATE.items():
        if re.search(rf"\b{re.escape(city)}\b", loc_blob):
            inferred_states.add(state_name)

    matched = any(
        w.lower() in loc_blob or w.lower() in inferred_states
        for w in wanted
    )
    return CriterionCheck(
        criterion="pref_states",
        label="Preference: State / Location",
        status="pass" if matched else "fail",
        requirement=f"Preferred state(s): {', '.join(wanted)}",
        candidate_value=post.location or post.organization or "Unknown",
        evidence_quote=quote,
    )


def eval_pref_min_pay_level(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or prefs.min_pay_level is None:
        return None

    quote = _pick_evidence_quote(post, "degree")
    if not post.pay_level:
        return CriterionCheck(
            criterion="pref_min_pay_level",
            label="Preference: Min Pay Level",
            status="check",
            requirement=f"Pay Level >= {prefs.min_pay_level}",
            candidate_value="Pay level not specified",
            evidence_quote=quote,
        )

    m_lvl = re.search(r"level\s*[\-:\s]?\s*(\d{1,2})", post.pay_level, flags=re.IGNORECASE)
    if not m_lvl:
        return CriterionCheck(
            criterion="pref_min_pay_level",
            label="Preference: Min Pay Level",
            status="check",
            requirement=f"Pay Level >= {prefs.min_pay_level}",
            candidate_value=post.pay_level,
            evidence_quote=quote,
        )

    lvl = int(m_lvl.group(1))
    return CriterionCheck(
        criterion="pref_min_pay_level",
        label="Preference: Min Pay Level",
        status="pass" if lvl >= prefs.min_pay_level else "fail",
        requirement=f"Pay Level >= {prefs.min_pay_level}",
        candidate_value=f"{post.pay_level} (Level {lvl})",
        evidence_quote=quote,
    )


def eval_pref_keywords(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.keywords:
        return None
    kws = [k.strip() for k in prefs.keywords if k and k.strip()]
    if not kws:
        return None

    haystack = " ".join(
        [
            post.post_title or "",
            post.organization or "",
            post.location or "",
            post.raw_eligibility_text or "",
            " ".join(post.required_subjects or []),
        ]
    ).lower()
    hits = [k for k in kws if k.lower() in haystack]
    quote = _pick_evidence_quote(post, "degree")
    return CriterionCheck(
        criterion="pref_keywords",
        label="Preference: Keywords",
        status="pass" if hits else "fail",
        requirement=f"Matches keyword(s): {', '.join(kws)}",
        candidate_value=f"Matched: {', '.join(hits)}" if hits else "No keyword match",
        evidence_quote=quote,
    )


# ---------------------------------------------------------------------------
# Declarative Rule Builder (add future criteria like domicile / language as data)
# ---------------------------------------------------------------------------


def build_declarative_rule(spec: dict[str, Any]) -> RuleDefinition:
    """Create a ``RuleDefinition`` from a plain dictionary specification.

    Allows adding custom criteria later (e.g., domicile, language, gender) without
    rewriting engine logic. Supported ``op`` values: ``contains_any``, ``regex_absent``,
    ``field_equals``.
    """
    criterion = str(spec["criterion"])
    label = str(spec.get("label", criterion.replace("_", " ").title()))
    op = str(spec.get("op", "contains_any"))
    values = [str(v) for v in spec.get("values", [])]
    on_mismatch: RuleStatus = spec.get("on_mismatch", "check")
    evidence_key = str(spec.get("evidence_key", "degree"))

    def _eval(
        post: ExtractedPost,
        _who: ProfileWhoIAm,
        _prefs: ProfileWhatIWant | None,
        _ref: date,
    ) -> CriterionCheck:
        blob = f"{post.post_title} {post.location or ''} {post.raw_eligibility_text}".lower()
        quote = _pick_evidence_quote(post, evidence_key)
        if op == "regex_absent":
            pat = "|".join(values)
            ok = not bool(pat and re.search(pat, blob, re.IGNORECASE))
        else:
            ok = any(v.lower() in blob for v in values) if values else True
        return CriterionCheck(
            criterion=criterion,
            label=label,
            status="pass" if ok else on_mismatch,
            requirement=str(spec.get("requirement", f"{label}: {', '.join(values)}")),
            candidate_value=str(spec.get("candidate_value", "Configured rule")),
            evidence_quote=quote,
        )

    return RuleDefinition(
        criterion=criterion,
        label=label,
        category=spec.get("category", "eligibility"),
        evidence_key=evidence_key,
        evaluator=_eval,
        enabled=bool(spec.get("enabled", True)),
    )


DEFAULT_ELIGIBILITY_RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition("degree_subject", "Degree & Subject", "eligibility", "degree", eval_degree_and_subject),
    RuleDefinition("min_marks", "Minimum Marks %", "eligibility", "marks", eval_min_marks),
    RuleDefinition("qualifying_exam", "Qualifying Exam (NET / GATE / SET)", "eligibility", "exams", eval_qualifying_exam),
    RuleDefinition("phd_requirement", "Ph.D. Requirement", "eligibility", "phd", eval_phd_requirement),
    RuleDefinition("experience", "Experience Requirement", "eligibility", "experience", eval_experience),
    RuleDefinition("age_limit", "Age Limit", "eligibility", "age", eval_age_limit),
    RuleDefinition("category_vacancy", "Category Vacancy Available", "eligibility", "vacancies", eval_category_vacancy),
    RuleDefinition("deadline_open", "Application Deadline Open", "eligibility", "dates", eval_deadline_open),
)

DEFAULT_PREFERENCE_RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition("pref_job_types", "Preference: Job Type", "preference", "degree", eval_pref_job_types),
    RuleDefinition("pref_states", "Preference: State / Location", "preference", "degree", eval_pref_states),
    RuleDefinition("pref_min_pay_level", "Preference: Min Pay Level", "preference", "degree", eval_pref_min_pay_level),
    RuleDefinition("pref_keywords", "Preference: Keywords", "preference", "degree", eval_pref_keywords),
)
