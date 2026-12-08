"""Canonical degree/exam/subject/location taxonomies used by the eligibility and preference rules."""

from __future__ import annotations

import re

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
STREAM_SATISFIERS: dict[str, set[str]] = {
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


DEGREE_ALIASES: dict[str, str] = {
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


SUBJECT_SYNONYMS: dict[str, set[str]] = {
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


AMBIGUOUS_SUBJECT_PHRASE = re.compile(
    r"\b(?:relevant|appropriate|concerned|allied|related|respective|suitable)\s*"
    r"(?:subject|discipline|branch|field|stream|area|specialization)s?\b|^relevant\s+subject$",
    flags=re.IGNORECASE,
)


CITY_TO_STATE: dict[str, str] = {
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
    if key in DEGREE_ALIASES:
        return DEGREE_ALIASES[key]
    for k, canonical in DEGREE_ALIASES.items():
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


def normalize_subject(raw: str) -> str:
    s = re.sub(r"[^a-z0-9\s&]+", " ", (raw or "").lower())
    s = re.sub(r"\s+", " ", s).strip()
    if s in {"math", "maths"}:
        return "mathematics"
    if s in {"stats"}:
        return "statistics"
    if s in {"cs", "cse"}:
        return "computer science"
    return s


def expand_subject_family(norm_subj: str) -> set[str]:
    expanded = {norm_subj}
    if norm_subj in SUBJECT_SYNONYMS:
        expanded |= SUBJECT_SYNONYMS[norm_subj]
    return expanded
