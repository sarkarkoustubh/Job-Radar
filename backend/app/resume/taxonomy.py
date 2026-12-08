"""Reference lists for the resume parser: degree ranks, exam tags, subject synonyms, city → state."""

from __future__ import annotations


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


def choose_highest_degree(degrees: list[str], fallback: str = "Bachelor's") -> str:
    """Return the highest-ranked degree from a list of canonical degree names."""
    if not degrees:
        return fallback
    return max(degrees, key=lambda d: DEGREE_RANK.get(d, 0))
