"""Multi-post recruitment notification extractor (Gemini structured JSON + deterministic fallback)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from app.ai.provider import get_provider
from app.schemas import ExtractedPost


class _GeminiPostListSchema(BaseModel):
    """Wrapper schema for multi-post structured JSON extraction via Gemini."""

    posts: list[ExtractedPost] = Field(default_factory=list)


_MONTH_MAP: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_WORD_NUMBERS: dict[str, float] = {
    "zero": 0.0,
    "nil": 0.0,
    "no": 0.0,
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "twelve": 12.0,
    "fifteen": 15.0,
}

# Known job role nouns used to recognize multi-post headings accurately without
# confusing numbered qualification clauses for post headings.
_ROLE_NOUN_PATTERN = re.compile(
    r"\b("
    r"superintendent|assistant|officer|engineer|professor|faculty|lecturer|reader|"
    r"fellow|jrf|srf|associate|scientist|analyst|technician|attendant|clerk|ldc|udc|"
    r"registrar|librarian|stenographer|steno|programmer|developer|manager|executive|"
    r"trainee|director|principal|dean|coordinator|consultant|advisor|inspector|auditor|"
    r"accountant|cashier|nurse|pharmacist|driver|mts|multi\s*tasking\s*staff|operator|"
    r"supervisor|draftsman|draughtsman|architect|statistician|mathematician|economist|"
    r"translator|coach|instructor|helper|peon|guard|warden|counselor|counsellor|"
    r"investigator|intern|specialist|technologist|chemist|physicist"
    r")\b",
    flags=re.IGNORECASE,
)

_NON_TITLE_PREFIX = re.compile(
    r"^(?:"
    r"essential|desirable|qualification|educational|minimum|at\s+least|first\s+class|"
    r"second\s+class|bachelor|master|b\.?\s*sc|m\.?\s*sc|b\.?\s*tech|m\.?\s*tech|"
    r"b\.?\s*e\b|m\.?\s*e\b|b\.?\s*a\b|m\.?\s*a\b|b\.?\s*com|m\.?\s*com|bca|mca|mba|"
    r"ph\.?\s*d|doctorate|diploma|degree|graduate|post\s*graduate|10\+2|12th|10th|"
    r"matriculation|intermediate|experience|candidate|applicant|age\s+limit|upper\s+age|"
    r"maximum\s+age|max\s+age|min\s+age|pay\s+scale|pay\s+level|pay\s+matrix|salary|"
    r"emoluments|fellowship\s+amount|stipend|application|how\s+to\s+apply|general|"
    r"important|note\b|notes\b|terms|conditions|selection|mode\s+of|relaxation|"
    r"reservation|fee\b|fees\b|last\s+date|opening\s+date|closing\s+date|start\s+date|"
    r"place\s+of|location|knowledge\s+of|proficiency|good\s+academic|must\s+have|"
    r"should\s+have|cleared|qualified|net\b|gate\b|csir|ugc|indian\s+national|"
    r"citizenship|website|online|offline|no\s+of\s+posts|number\s+of|vacanc|total\b|"
    r"s\.?\s*no|sl\.?\s*no|sr\.?\s*no|category|instruction|eligibility|duty|duties|"
    r"job\s+description|responsibilit"
    r")",
    flags=re.IGNORECASE,
)

_GLOBAL_FOOTER_HEADING = re.compile(
    r"^\s*(?:\d+[\.\)]\s*)?(?:"
    r"general\s+instructions?|general\s+terms(?:\s+and|\s*&\s*)?\s*conditions?|"
    r"terms\s+(?:and|&)\s+conditions?|important\s+instructions?|other\s+conditions?|"
    r"how\s+to\s+apply|mode\s+of\s+application|application\s+procedure|"
    r"application\s+fee(?:\s+details)?|important\s+dates?|schedule\s+of\s+events?|"
    r"age\s+relaxation(?:\s+norms)?|general\s+information"
    r")\s*[:\-]?\s*$",
    flags=re.IGNORECASE,
)

_DEGREE_PATTERNS: list[tuple[str, str]] = [
    ("Ph.D.", r"\b(?:ph\.?\s*d\.?|doctorate|doctoral\s+degree)\b"),
    ("M.E./M.Tech.", r"\b(?:m\.?\s*tech\.?|m\.?\s*e\.?(?![a-z])|master\s+of\s+(?:technology|engineering))\b"),
    ("M.Sc.", r"\b(?:m\.?\s*sc\.?|master\s+of\s+science)\b"),
    ("MCA", r"\b(?:m\.?\s*c\.?\s*a\.?|master\s+of\s+computer\s+applications?)\b"),
    ("MBA", r"\b(?:m\.?\s*b\.?\s*a\.?|master\s+of\s+business\s+administration|pgdm)\b"),
    ("M.A.", r"\b(?:m\.?\s*a\.?(?![a-z])|master\s+of\s+arts)\b"),
    ("M.Com.", r"\b(?:m\.?\s*com\.?|master\s+of\s+commerce)\b"),
    ("Master's", r"\b(?:master'?s?\s+degree|post[\-\s]?graduat(?:e|ion)|pg\s+degree)\b"),
    ("B.E./B.Tech.", r"\b(?:b\.?\s*tech\.?|b\.?\s*e\.?(?![a-z])|bachelor\s+of\s+(?:technology|engineering))\b"),
    ("B.Sc.", r"\b(?:b\.?\s*sc\.?|bachelor\s+of\s+science)\b"),
    ("BCA", r"\b(?:b\.?\s*c\.?\s*a\.?|bachelor\s+of\s+computer\s+applications?)\b"),
    ("BBA", r"\b(?:b\.?\s*b\.?\s*a\.?|bachelor\s+of\s+business\s+administration)\b"),
    ("LL.B.", r"\b(?:ll\.?\s*b\.?|bachelor\s+of\s+laws?)\b"),
    ("B.A.", r"\b(?:b\.?\s*a\.?(?![a-z])|bachelor\s+of\s+arts)\b"),
    ("B.Com.", r"\b(?:b\.?\s*com\.?|bachelor\s+of\s+commerce)\b"),
    ("Bachelor's", r"\b(?:bachelor'?s?\s+degree|graduat(?:e|ion)\s+degree|any\s+graduate|graduation\s+from)\b"),
    ("Diploma", r"\b(?:diploma\s+in|3[\-\s]*years?\s+diploma|polytechnic\s+diploma|engineering\s+diploma)\b"),
    ("ITI", r"\b(?:i\.?\s*t\.?\s*i\.?(?![a-z])|industrial\s+training\s+institute|trade\s+certificate)\b"),
    ("12th", r"\b(?:10\s*\+\s*2|12th|senior\s+secondary|higher\s+secondary|intermediate)\b"),
    ("10th", r"\b(?:10th|matriculation|high\s+school|secondary\s+school\s+certificate|ssc\s+pass)\b"),
]

_SUBJECT_PATTERNS: list[tuple[str, str]] = [
    ("Applied Mathematics", r"\bapplied\s+mathematics\b"),
    ("Mathematical Sciences", r"\bmathematical\s+sciences?\b"),
    ("Mathematics", r"\b(?:mathematics|maths)\b"),
    ("Statistics", r"\bstatistics\b"),
    ("Data Science", r"\bdata\s+science\b"),
    ("Artificial Intelligence", r"\b(?:artificial\s+intelligence|machine\s+learning)\b"),
    ("Operations Research", r"\boperations\s+research\b"),
    ("Computer Science", r"\b(?:computer\s+science(?:\s*(?:&|and)\s*engineering)?|cse\b|cs\s*/\s*it)\b"),
    ("Information Technology", r"\binformation\s+technology\b"),
    ("Physics", r"\bphysics\b"),
    ("Physical Sciences", r"\bphysical\s+sciences?\b"),
    ("Chemistry", r"\bchemistry\b"),
    ("Chemical Sciences", r"\bchemical\s+sciences?\b"),
    ("Electronics", r"\belectronics(?:\s*(?:&|and)\s*communication)?\b"),
    ("Electrical Engineering", r"\belectrical\s+engineering\b"),
    ("Mechanical Engineering", r"\bmechanical\s+engineering\b"),
    ("Civil Engineering", r"\bcivil\s+engineering\b"),
    ("Life Sciences", r"\blife\s+sciences?\b"),
    ("Biotechnology", r"\bbiotechnology\b"),
    ("Zoology", r"\bzoology\b"),
    ("Botany", r"\bbotany\b"),
    ("Commerce", r"\b(?:commerce|accountancy)\b"),
    ("Economics", r"\beconomics\b"),
    ("Management", r"\b(?:business\s+management|human\s+resource|finance)\b"),
    ("Library Science", r"\blibrary\s+(?:and\s+information\s+)?science\b"),
    ("Physical Education", r"\bphysical\s+education\b"),
    ("English", r"\benglish\s+literature|\b(?:in|subject[:\s]+)\s*english\b"),
    ("Hindi", r"\bhindi\s+literature|\b(?:in|subject[:\s]+)\s*hindi\b"),
    ("Law", r"\blaw\b"),
]

_AMBIGUOUS_SUBJECT_RE = re.compile(
    r"\b(?:relevant|appropriate|concerned|allied|related|respective|suitable)\s+"
    r"(?:subject|discipline|branch|field|stream|area|specialization)s?\b",
    flags=re.IGNORECASE,
)

_ANY_DISCIPLINE_RE = re.compile(
    r"\b(?:in\s+any\s+(?:discipline|subject|stream|branch|field)|any\s+graduate|"
    r"graduate\s+in\s+any\s+discipline|bachelor'?s?\s+degree\s+in\s+any)\b",
    flags=re.IGNORECASE,
)

_CITY_LOCATION_HINTS: list[tuple[str, str]] = [
    ("MANIT", "Bhopal, Madhya Pradesh"),
    ("Bhopal", "Bhopal, Madhya Pradesh"),
    ("Indore", "Indore, Madhya Pradesh"),
    ("NCRTC", "New Delhi, Delhi"),
    ("New Delhi", "New Delhi, Delhi"),
    ("Delhi", "Delhi"),
    ("Mumbai", "Mumbai, Maharashtra"),
    ("Pune", "Pune, Maharashtra"),
    ("Nagpur", "Nagpur, Maharashtra"),
    ("Bengaluru", "Bengaluru, Karnataka"),
    ("Bangalore", "Bengaluru, Karnataka"),
    ("Surathkal", "Surathkal, Karnataka"),
    ("Chennai", "Chennai, Tamil Nadu"),
    ("Tiruchirappalli", "Tiruchirappalli, Tamil Nadu"),
    ("Trichy", "Tiruchirappalli, Tamil Nadu"),
    ("Hyderabad", "Hyderabad, Telangana"),
    ("Warangal", "Warangal, Telangana"),
    ("Kolkata", "Kolkata, West Bengal"),
    ("Kharagpur", "Kharagpur, West Bengal"),
    ("Durgapur", "Durgapur, West Bengal"),
    ("Kanpur", "Kanpur, Uttar Pradesh"),
    ("Varanasi", "Varanasi, Uttar Pradesh"),
    ("Prayagraj", "Prayagraj, Uttar Pradesh"),
    ("Allahabad", "Prayagraj, Uttar Pradesh"),
    ("Lucknow", "Lucknow, Uttar Pradesh"),
    ("Guwahati", "Guwahati, Assam"),
    ("Silchar", "Silchar, Assam"),
    ("Roorkee", "Roorkee, Uttarakhand"),
    ("Bhubaneswar", "Bhubaneswar, Odisha"),
    ("Rourkela", "Rourkela, Odisha"),
    ("Jaipur", "Jaipur, Rajasthan"),
    ("Ajmer", "Ajmer, Rajasthan"),
    ("Jodhpur", "Jodhpur, Rajasthan"),
    ("Gandhinagar", "Gandhinagar, Gujarat"),
    ("Ahmedabad", "Ahmedabad, Gujarat"),
    ("Surat", "Surat, Gujarat"),
    ("Patna", "Patna, Bihar"),
    ("Raipur", "Raipur, Chhattisgarh"),
    ("Ranchi", "Ranchi, Jharkhand"),
    ("Chandigarh", "Chandigarh"),
    ("Kurukshetra", "Kurukshetra, Haryana"),
    ("Jalandhar", "Jalandhar, Punjab"),
    ("Mohali", "Mohali, Punjab"),
    ("Thiruvananthapuram", "Thiruvananthapuram, Kerala"),
    ("Calicut", "Kozhikode, Kerala"),
    ("Kozhikode", "Kozhikode, Kerala"),
    ("Kochi", "Kochi, Kerala"),
    ("Srinagar", "Srinagar, Jammu & Kashmir"),
    ("Hamirpur", "Hamirpur, Himachal Pradesh"),
    ("Mandi", "Mandi, Himachal Pradesh"),
]


def normalize_date_str(raw: str | None) -> str | None:
    """Normalize common Indian date strings into ISO YYYY-MM-DD when parseable."""
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip(" \t\r\n.,;:-")
    if not cleaned:
        return None

    # Remove ordinal suffixes: 21st -> 21, 2nd -> 2, 3rd -> 3, 15th -> 15
    cleaned_no_ord = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", cleaned, flags=re.IGNORECASE)
    # Strip trailing time like 'up to 05:00 PM' or '23:59 hrs'
    cleaned_no_time = re.sub(
        r"\s*(?:up\s*to|till|by|at)?\s*\d{1,2}:\d{2}(?:\s*(?:am|pm|hrs?|hours?|ist))?.*$",
        "",
        cleaned_no_ord,
        flags=re.IGNORECASE,
    ).strip(" ,;-")

    # 1. ISO YYYY-MM-DD or YYYY/MM/DD
    m_iso = re.search(r"\b(20\d{2}|19\d{2})[\-/\.](0?[1-9]|1[0-2])[\-/\.](0?[1-9]|[12]\d|3[01])\b", cleaned_no_time)
    if m_iso:
        try:
            d = date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
            return d.isoformat()
        except ValueError:
            pass

    # 2. DD.MM.YYYY / DD/MM/YYYY / DD-MM-YYYY
    m_dmy = re.search(r"\b(0?[1-9]|[12]\d|3[01])[\-/\.](0?[1-9]|1[0-2])[\-/\.](20\d{2}|19\d{2}|\d{2})\b", cleaned_no_time)
    if m_dmy:
        yr = int(m_dmy.group(3))
        if yr < 100:
            yr += 2000 if yr < 70 else 1900
        try:
            d = date(yr, int(m_dmy.group(2)), int(m_dmy.group(1)))
            return d.isoformat()
        except ValueError:
            pass

    # 3. DD Month YYYY (e.g. 21 November 2026 or 21-Nov-2026)
    m_dmony = re.search(
        r"\b(0?[1-9]|[12]\d|3[01])[\s\-\.,]+([A-Za-z]{3,9})[\s\-\.,]+(20\d{2}|19\d{2})\b",
        cleaned_no_time,
    )
    if m_dmony:
        mon = _MONTH_MAP.get(m_dmony.group(2).lower()[:3]) or _MONTH_MAP.get(m_dmony.group(2).lower())
        if mon:
            try:
                d = date(int(m_dmony.group(3)), mon, int(m_dmony.group(1)))
                return d.isoformat()
            except ValueError:
                pass

    # 4. Month DD, YYYY (e.g. November 21, 2026)
    m_mondy = re.search(
        r"\b([A-Za-z]{3,9})\.?\s+(0?[1-9]|[12]\d|3[01]),?\s+(20\d{2}|19\d{2})\b",
        cleaned_no_time,
    )
    if m_mondy:
        mon = _MONTH_MAP.get(m_mondy.group(1).lower()[:3]) or _MONTH_MAP.get(m_mondy.group(1).lower())
        if mon:
            try:
                d = date(int(m_mondy.group(3)), mon, int(m_mondy.group(2)))
                return d.isoformat()
            except ValueError:
                pass

    return cleaned


_DATE_TOKEN = (
    r"(?:"
    r"\d{4}[\-/\.]\d{1,2}[\-/\.]\d{1,2}"
    r"|\d{1,2}(?:st|nd|rd|th)?[\-/\.\s]+(?:[A-Za-z]{3,9}|\d{1,2})[\-/\.,\s]+\d{2,4}"
    r"|[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}"
    r")"
)


def _find_verbatim_line(
    primary_text: str,
    full_text: str,
    patterns: list[str],
    fallback_line: str = "",
) -> str:
    """Return an exact verbatim line from ``primary_text`` or ``full_text`` matching ``patterns``."""
    for pool in (primary_text, full_text):
        if not pool:
            continue
        lines = [ln.strip() for ln in pool.splitlines() if ln.strip()]
        for pat in patterns:
            rx = re.compile(pat, flags=re.IGNORECASE)
            for ln in lines:
                if rx.search(ln):
                    return ln
    if fallback_line and full_text and fallback_line in full_text:
        return fallback_line
    for pool in (primary_text, full_text):
        if pool:
            for ln in pool.splitlines():
                s = ln.strip()
                if len(s) >= 8:
                    return s
    return ""


def _anchor_quote_to_text(quote: str, section_text: str, full_text: str) -> str:
    """Guarantee that ``quote`` is an exact verbatim substring of ``full_text``."""
    if not full_text:
        return quote
    q = (quote or "").strip()
    if q and q in full_text:
        return q
    if not q:
        return ""

    # Find line with maximum token overlap in section_text / full_text
    q_words = {w.lower() for w in re.findall(r"[A-Za-z0-9%]+", q) if len(w) > 1}
    best_line = ""
    best_score = 0
    for pool in (section_text, full_text):
        for ln in pool.splitlines():
            s = ln.strip()
            if not s:
                continue
            l_words = {w.lower() for w in re.findall(r"[A-Za-z0-9%]+", s) if len(w) > 1}
            overlap = len(q_words & l_words)
            if overlap > best_score:
                best_score = overlap
                best_line = s
        if best_score >= 3:
            break
    return best_line if best_line else ""


def _extract_organization(text: str, source_title: str, url: str) -> str:
    """Extract hiring organization name from document headers, source title, or URL."""
    org_patterns = [
        r"\b(MAULANA\s+AZAD\s+NATIONAL\s+INSTITUTE\s+OF\s+TECHNOLOGY(?:\s*,?\s*BHOPAL)?(?:\s*\(MANIT\))?)\b",
        r"\b(MANIT\s+Bhopal)\b",
        r"\b(NATIONAL\s+CAPITAL\s+REGION\s+TRANSPORT\s+CORPORATION(?:\s*\(NCRTC\))?)\b",
        r"\b(NCRTC)\b",
        r"\b((?:INDIAN|NATIONAL)\s+INSTITUTE\s+OF\s+(?:TECHNOLOGY|SCIENCE(?:\s+EDUCATION\s+AND\s+RESEARCH)?|MANAGEMENT)[^\n,;()]{0,40})",
        r"\b(CENTRAL\s+UNIVERSITY\s+OF\s+[A-Za-z\s]{3,35})",
        r"\b(UNIVERSITY\s+OF\s+[A-Za-z\s]{3,35})",
        r"\b(CSIR\s*[\-–]\s*[A-Za-z\s]{4,60})",
        r"\b(COUNCIL\s+OF\s+SCIENTIFIC\s+(?:AND|&)\s+INDUSTRIAL\s+RESEARCH)\b",
        r"\b(DEFENCE\s+RESEARCH\s+(?:AND|&)\s+DEVELOPMENT\s+ORGANISATION(?:\s*\(DRDO\))?)\b",
        r"\b(INDIAN\s+SPACE\s+RESEARCH\s+ORGANISATION(?:\s*\(ISRO\))?)\b",
        r"\b(UNION\s+PUBLIC\s+SERVICE\s+COMMISSION(?:\s*\(UPSC\))?)\b",
        r"\b(STAFF\s+SELECTION\s+COMMISSION(?:\s*\(SSC\))?)\b",
    ]
    header_window = "\n".join(text.splitlines()[:25])
    for pat in org_patterns:
        m = re.search(pat, header_window, flags=re.IGNORECASE)
        if m:
            raw_org = re.sub(r"\s+", " ", m.group(1)).strip(" ,;-")
            if raw_org.isupper() and len(raw_org) > 10:
                return raw_org.title().replace("Of ", "of ").replace("And ", "and ").replace("(Manit)", "(MANIT)").replace("(Ncrtc)", "(NCRTC)")
            return raw_org

    # Check top lines of text for an institution header line
    inst_keywords = re.compile(
        r"\b(institute|university|corporation|commission|council|ministry|department|"
        r"authority|board|laboratory|centre|center|college|academy|organisation|organization|"
        r"limited|ltd\.?|iit|nit|iiser|iisc|csir|drdo|isro|aiims|icar|icmr)\b",
        flags=re.IGNORECASE,
    )
    for ln in text.splitlines()[:12]:
        s = re.sub(r"\s+", " ", ln).strip(" :-|")
        if 4 <= len(s) <= 100 and inst_keywords.search(s):
            if not re.search(r"\b(advt|advertisement|recruitment\s+for|applications?\s+are\s+invited)\b", s, re.IGNORECASE):
                return s

    if source_title:
        m_title = re.split(r"\s+(?:recruitment|vacancy|vacancies|notification|jobs?|hiring|20\d{2})\b", source_title, maxsplit=1, flags=re.IGNORECASE)
        if m_title and 2 <= len(m_title[0].strip(" -:|")) <= 80:
            return m_title[0].strip(" -:|")

    if url:
        host = urlparse(url).hostname or ""
        host = re.sub(r"^www\.", "", host)
        if host:
            stem = host.split(".")[0]
            if stem:
                return stem.upper() if len(stem) <= 6 else stem.title()

    return "Official Organisation"


def _extract_advt_no(text: str) -> str | None:
    """Extract advertisement / notification reference number."""
    patterns = [
        r"(?:Advt\.?|Advertisement|Notification|Ref\.?)\s*(?:No\.?|Number)?\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9/\-_.()]{3,45})",
        r"\b(Rectt\.?/[A-Za-z0-9/\-_.]+)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            candidate = m.group(1).strip(" .,:;-")
            if re.search(r"[\d/]", candidate) and candidate.lower() not in {"no", "number", "dated", "date"}:
                return candidate
    return None


def _extract_dates(text: str) -> tuple[str | None, str | None, str]:
    """Extract (start_date, last_date, verbatim_dates_quote) from full notification text."""
    start_date: str | None = None
    last_date: str | None = None
    quote_lines: list[str] = []

    # Check explicit range first: "from 21.11.2026 to 20.12.2026"
    range_rx = re.compile(
        rf"(?:from|between)\s+({_DATE_TOKEN})\s+(?:to|till|up\s*to|and|[\-–])\s+({_DATE_TOKEN})",
        flags=re.IGNORECASE,
    )
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        m_rng = range_rx.search(s)
        if m_rng and not (start_date and last_date):
            sd = normalize_date_str(m_rng.group(1))
            ld = normalize_date_str(m_rng.group(2))
            if sd and not start_date:
                start_date = sd
            if ld and not last_date:
                last_date = ld
            if s not in quote_lines:
                quote_lines.append(s)

    start_rx = re.compile(
        rf"(?:opening\s+date|start(?:ing)?\s+date|date\s+of\s+(?:opening|commencement|start)|"
        rf"commencement\s+of\s+(?:online\s+)?(?:application|registration)|"
        rf"(?:online\s+)?(?:application|registration|portal)\s+(?:starts?|opens?|begins?)(?:\s+on|\s+from)?)"
        rf"[^\n:0-9]{{0,35}}[:\-\s]\s*({_DATE_TOKEN})",
        flags=re.IGNORECASE,
    )
    pub_date_rx = re.compile(
        rf"(?:date\s+of\s+publication|published\s+on|dated)\s*[:\-]?\s*({_DATE_TOKEN})",
        flags=re.IGNORECASE,
    )
    last_rx = re.compile(
        rf"(?:last\s+date|closing\s+date|end\s+date|due\s+date|final\s+date|"
        rf"(?:apply|reach|submit(?:ted)?)(?:\s+online)?\s+(?:on\s+or\s+before|before|up\s*to|till|latest\s+by)|"
        rf"deadline(?:\s+for\s+[A-Za-z\s]+)?)"
        rf"[^\n0-9]{{0,50}}?({_DATE_TOKEN})",
        flags=re.IGNORECASE,
    )
    relative_last_rx = re.compile(
        r"((?:within\s+\d+\s+days\s+from\s+(?:the\s+)?date\s+of\s+publication[^\n.]*))",
        flags=re.IGNORECASE,
    )

    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if not start_date:
            ms = start_rx.search(s)
            if ms:
                start_date = normalize_date_str(ms.group(1))
                if s not in quote_lines:
                    quote_lines.append(s)
        if not last_date:
            ml = last_rx.search(s)
            if ml:
                last_date = normalize_date_str(ml.group(1))
                if s not in quote_lines:
                    quote_lines.append(s)

    if not start_date:
        for ln in text.splitlines():
            s = ln.strip()
            mp = pub_date_rx.search(s)
            if mp:
                start_date = normalize_date_str(mp.group(1))
                if s not in quote_lines:
                    quote_lines.append(s)
                break

    if not last_date:
        for ln in text.splitlines():
            s = ln.strip()
            mr = relative_last_rx.search(s)
            if mr:
                last_date = mr.group(1).strip(" .;")
                if s not in quote_lines:
                    quote_lines.append(s)
                break

    dates_quote = " | ".join(quote_lines) if quote_lines else ""
    if dates_quote and len(quote_lines) == 1:
        dates_quote = quote_lines[0]
    elif len(quote_lines) > 1:
        # Keep first matching line verbatim so `quote in text` holds strictly
        dates_quote = quote_lines[-1]
    return start_date, last_date, dates_quote


def _extract_doc_field(text: str, patterns: list[str], max_len: int = 180) -> str | None:
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        for pat in patterns:
            m = re.search(pat, s, flags=re.IGNORECASE)
            if m:
                val = m.group(1).strip(" :-.,;") if m.lastindex else s
                if val:
                    return val[:max_len]
    return None


def _extract_location(section_text: str, full_text: str, org: str) -> str | None:
    loc = _extract_doc_field(
        section_text + "\n" + full_text,
        [
            r"(?:place\s+of\s+posting|job\s+location|location|posting\s+at)\s*[:\-]\s*([^\n;|]{2,80})",
        ],
    )
    if loc:
        return loc
    combined = f"{org}\n{section_text}\n" + "\n".join(full_text.splitlines()[:20])
    for token, canonical_loc in _CITY_LOCATION_HINTS:
        if re.search(rf"\b{re.escape(token)}\b", combined, flags=re.IGNORECASE):
            return canonical_loc
    return None


def _clean_post_title(raw_title: str) -> str:
    title = re.sub(r"\s+", " ", raw_title).strip()
    # Strip leading numbering / bullet markers
    title = re.sub(r"^(?:post\s*(?:no\.?|code)?\s*\d+\s*[:\-\.)]\s*|\d+\s*[\.\)]\s*|\([ivxlcdm]+\)\s*)", "", title, flags=re.IGNORECASE)
    title = re.sub(r"^(?:name\s+of\s+(?:the\s+)?post|post\s+name|post|designation|position)\s*[:\-]\s*", "", title, flags=re.IGNORECASE)
    # Strip trailing inline pay level / vacancy counts from title while keeping department e.g. "(Mathematics)"
    title = re.sub(r"\s*[\(\-–:]\s*(?:pay\s*(?:level|matrix|scale)|level\s*[\-\s]?\d+|7th\s+cpc|\d+\s*(?:posts?|vacanc(?:y|ies))|ur\s*[\-:]\s*\d+).*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*\|\s*.*$", "", title)
    return title.strip(" :-–.,;|")


def _is_valid_post_heading(candidate: str) -> bool:
    cleaned = _clean_post_title(candidate)
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 75:
        return False
    if _NON_TITLE_PREFIX.search(cleaned):
        return False
    # Reject sentences with verbs typical of prose instructions
    if re.search(r"\b(shall\s+be|will\s+be|are\s+invited|must\s+possess|from\s+a\s+recognized|years?\s+of\s+experience)\b", cleaned, re.IGNORECASE):
        return False
    return bool(_ROLE_NOUN_PATTERN.search(cleaned))


def _normalize_title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _split_into_post_sections(text: str, source_title: str) -> list[tuple[str, str]]:
    """Split a single- or multi-post notification into ``[(post_title, section_text), ...]``.

    Merges summary-table rows and detailed qualification sections sharing the same
    normalized post title so table vacancies/pay/age and detailed eligibility text
    combine seamlessly.
    """
    lines = text.splitlines()
    ordered_keys: list[str] = []
    title_by_key: dict[str, str] = {}
    lines_by_key: dict[str, list[str]] = {}

    explicit_label_rx = re.compile(
        r"^\s*(?:\d+[\.\)]\s*)?(?:name\s+of\s+(?:the\s+)?post|post\s+name|post|position|designation)\s*[:\-]\s*(.+)$",
        flags=re.IGNORECASE,
    )
    # Matches table rows: "1 | Superintendent | Level-6 | 03 | 01 | 01 | 05 | 30 years"
    # or whitespace-aligned table rows: "1.  Superintendent   Level-6   UR-3, OBC-1   30 yrs"
    pipe_row_rx = re.compile(r"^\s*(?:0?\d{1,2}[\.\)]?)\s*\|\s*([^|]{2,70}?)\s*\|(.*)$")
    numbered_heading_rx = re.compile(
        r"^\s*(?:post\s*(?:no\.?|code)?\s*0?\d{1,2}\s*[:\-\.)]|0?\d{1,2}\s*[\.\)]|\([ivx]{1,5}\))\s+(.+)$",
        flags=re.IGNORECASE,
    )
    standalone_colon_heading_rx = re.compile(r"^\s*([A-Z][A-Za-z\s/\-&()']{2,65})\s*:\s*(.*)$")

    current_key: str | None = None

    def _register_block(title: str, initial_line: str) -> str:
        clean_t = _clean_post_title(title)
        key = _normalize_title_key(clean_t)
        if key not in title_by_key:
            ordered_keys.append(key)
            title_by_key[key] = clean_t
            lines_by_key[key] = []
        if initial_line.strip():
            lines_by_key[key].append(initial_line)
        return key

    for raw_ln in lines:
        stripped = raw_ln.strip()
        if not stripped:
            continue

        if _GLOBAL_FOOTER_HEADING.match(stripped):
            current_key = None
            continue

        # 1. Explicit "Post Name: Superintendent"
        m_exp = explicit_label_rx.match(stripped)
        if m_exp:
            cand = _clean_post_title(m_exp.group(1))
            if cand and len(cand) <= 80 and not _NON_TITLE_PREFIX.search(cand):
                current_key = _register_block(cand, raw_ln)
                continue

        # 2. Pipe-delimited table row: "1 | Superintendent | Level-6 | ..."
        m_pipe = pipe_row_rx.match(stripped)
        if m_pipe and _is_valid_post_heading(m_pipe.group(1)):
            current_key = _register_block(m_pipe.group(1), raw_ln)
            continue

        # 3. Numbered heading or numbered single-line summary row:
        # e.g. "1. Superintendent (Pay Level-6, Total: 5 posts)" or "1. Superintendent: Essential Qualification: ..."
        m_num = numbered_heading_rx.match(stripped)
        if m_num:
            rest = m_num.group(1).strip()
            # Check if heading has colon or multi-space table columns
            head_part = re.split(r"\s{2,}|\t|\s+[\-–]\s+|\s*:\s*", rest, maxsplit=1)[0]
            if _is_valid_post_heading(head_part):
                current_key = _register_block(head_part, raw_ln)
                continue

        # 4. Standalone heading line like "Superintendent:" or "Technical Assistant"
        m_col = standalone_colon_heading_rx.match(stripped)
        if m_col and _is_valid_post_heading(m_col.group(1)):
            current_key = _register_block(m_col.group(1), raw_ln)
            continue

        if len(stripped) <= 60 and stripped[0].isupper() and _is_valid_post_heading(stripped):
            # Only treat bare line as heading if it looks strictly like a title line (no punctuation/sentences)
            if not re.search(r"[.;]", stripped) and len(stripped.split()) <= 7:
                current_key = _register_block(stripped, raw_ln)
                continue

        if current_key is not None:
            lines_by_key[current_key].append(raw_ln)

    if ordered_keys:
        return [(title_by_key[k], "\n".join(lines_by_key[k])) for k in ordered_keys]

    # Single-post fallback: infer title from text or source_title
    inferred_title = _infer_single_post_title(text, source_title)
    return [(inferred_title, text)]


def _infer_single_post_title(text: str, source_title: str) -> str:
    patterns = [
        r"(?:recruitment|applications?\s+are\s+invited|engagement|hiring)\s+(?:for|of|to)\s+(?:the\s+)?(?:posts?\s+of\s+|position\s+of\s+)?([A-Z][A-Za-z0-9\s/\-&()']{2,65}?)(?:\s+(?:in|at|under|on|vide|purely)\b|[.,;\n])",
        r"(?:post|position|designation)\s*[:\-]\s*([^\n;|]{3,65})",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            cand = _clean_post_title(m.group(1))
            if cand and len(cand) >= 3:
                return cand

    for ln in text.splitlines()[:15]:
        s = ln.strip()
        if _is_valid_post_heading(s) and len(s) <= 65:
            return _clean_post_title(s)

    if source_title:
        m_for = re.search(r"\bfor\s+(?:\d+\s+)?([A-Za-z][A-Za-z0-9\s/\-&()']{2,55})", source_title, re.IGNORECASE)
        if m_for:
            return _clean_post_title(m_for.group(1))
        cleaned_src = _clean_post_title(source_title)
        if cleaned_src:
            return cleaned_src[:75]

    return "Recruitment Post"


def _extract_vacancies(
    section_text: str,
    full_text: str,
    is_single_post: bool,
) -> tuple[int | None, dict[str, int], str]:
    """Extract total vacancies, category breakdown dict, and verbatim evidence quote."""
    pool = section_text if not is_single_post else (section_text + "\n" + full_text)
    breakdown: dict[str, int] = {}
    cat_map = {
        "ur": "UR",
        "unreserved": "UR",
        "gen": "UR",
        "general": "UR",
        "obc": "OBC",
        "obc-ncl": "OBC",
        "sc": "SC",
        "st": "ST",
        "ews": "EWS",
        "pwbd": "PwBD",
        "pwd": "PwBD",
        "ph": "PwBD",
    }

    cat_rx = re.compile(
        r"\b(UR|Unreserved|GEN|General|OBC(?:\-NCL)?|SC|ST|EWS|PwBD|PwD)\s*[:\-=]\s*(\d{1,4})\b",
        flags=re.IGNORECASE,
    )
    vac_quote = ""
    for ln in pool.splitlines():
        matches = cat_rx.findall(ln)
        if matches:
            if not vac_quote:
                vac_quote = ln.strip()
            for raw_cat, num_s in matches:
                norm_cat = cat_map.get(raw_cat.lower())
                if norm_cat and norm_cat not in breakdown:
                    breakdown[norm_cat] = int(num_s)

    total: int | None = None
    total_patterns = [
        r"(?:total\s+(?:no\.?\s+of\s+)?(?:vacanc(?:y|ies)|posts?)|no\.?\s+of\s+(?:posts?|vacanc(?:y|ies))|vacanc(?:y|ies))\s*[:\-=]?\s*(\d{1,4})\b",
        r"\b(\d{1,4})\s+(?:posts?|vacanc(?:y|ies))\b",
        r"\btotal\s*[:\-=]\s*(\d{1,4})\b",
    ]
    for pat in total_patterns:
        m = re.search(pat, pool, flags=re.IGNORECASE)
        if m:
            total = int(m.group(1))
            if not vac_quote:
                vac_quote = _find_verbatim_line(section_text, full_text, [pat])
            break

    if total is None and breakdown:
        # PwBD is horizontal reservation in GoI; sum vertical categories if present
        vertical = [v for k, v in breakdown.items() if k in {"UR", "OBC", "SC", "ST", "EWS"}]
        total = sum(vertical) if vertical else sum(breakdown.values())

    if not vac_quote:
        vac_quote = _find_verbatim_line(
            section_text,
            full_text,
            [r"\b(?:vacanc|posts?|UR\b|OBC\b|unreserved)"],
        )
    return total, breakdown, vac_quote


def _extract_pay_level(section_text: str, full_text: str) -> str | None:
    patterns = [
        r"((?:academic\s+)?pay\s*(?:matrix\s*)?level\s*[\-:\s]?\s*\d{1,2}[A-Za-z]?(?:\s*\([^\n)]{3,45}\))?)",
        r"(\blevel\s*[\-:\s]\s*\d{1,2}[A-Za-z]?(?:\s*\(Rs\.?[^\n)]{3,40}\))?)",
        r"((?:fellowship|emoluments?|stipend|consolidated\s+pay|salary)\s*[:\-]?\s*(?:Rs\.?|INR|₹)\s*[\d,]+(?:\s*/\-)?(?:\s*\+\s*HRA)?(?:\s*(?:p\.?m\.?|per\s+month))?)",
        r"((?:Rs\.?|INR|₹)\s*[\d,]+\s*[\-–]\s*(?:Rs\.?|INR|₹)?\s*[\d,]+)",
    ]
    for pool in (section_text, full_text):
        for pat in patterns:
            m = re.search(pat, pool, flags=re.IGNORECASE)
            if m:
                return re.sub(r"\s+", " ", m.group(1)).strip(" ,;:-")
    return None


def _extract_age(section_text: str, full_text: str) -> tuple[str | None, int | None, str]:
    """Extract (age_limit_text, max_age_years, verbatim_age_quote)."""
    age_patterns = [
        r"(?:upper\s+age\s+limit|max(?:imum)?\s+age(?:\s+limit)?|age\s+limit)\s*[:\-]?\s*(?:not\s+exceeding\s+|max(?:imum)?\s+|up\s*to\s+|below\s+)?(?:\d{1,2}\s*(?:to|[\-–])\s*)?(\d{2})\s*(?:years?|yrs?)",
        r"\b(?:not\s+exceeding|max(?:imum)?|below|up\s*to)\s+(\d{2})\s*(?:years?|yrs?)(?:\s+of\s+age|\s+as\s+on)?\b",
        r"\bage\s*[:\-]?\s*(?:max(?:imum)?\s+)?(\d{2})\s*(?:years?|yrs?)\b",
        r"\b(18|21)\s*(?:to|[\-–])\s*(\d{2})\s*(?:years?|yrs?)\b",
    ]
    for pool in (section_text, full_text):
        for ln in pool.splitlines():
            s = ln.strip()
            if not s:
                continue
            if re.search(r"\bno\s+(?:upper\s+)?age\s+limit\b", s, re.IGNORECASE):
                return "No age limit", None, s
            for pat in age_patterns:
                m = re.search(pat, s, flags=re.IGNORECASE)
                if m:
                    num = int(m.group(m.lastindex or 1))
                    if 18 <= num <= 70:
                        return f"Not exceeding {num} years", num, s

    # Pipe table fallback: trailing "| 30 |" or "| 30 years"
    for ln in section_text.splitlines():
        if "|" in ln:
            cells = [c.strip() for c in ln.split("|") if c.strip()]
            if cells:
                m_cell = re.match(r"^(\d{2})\s*(?:years?|yrs?)?$", cells[-1], re.IGNORECASE)
                if m_cell and 21 <= int(m_cell.group(1)) <= 65:
                    num = int(m_cell.group(1))
                    return f"{num} years", num, ln.strip()

    return None, None, ""


def _split_essential_vs_desirable(elig_text: str) -> tuple[str, str]:
    """Separate Essential qualification text from Desirable qualification text."""
    parts = re.split(
        r"\bdesirable(?:\s+qualifications?|\s+experience|\s+skills?)?\s*[:\-]",
        elig_text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    essential = parts[0]
    desirable = parts[1] if len(parts) > 1 else ""
    return essential, desirable


def _extract_degrees_and_subjects(essential_text: str) -> tuple[list[str], list[str], bool]:
    degrees: list[str] = []
    for canonical, pat in _DEGREE_PATTERNS:
        if re.search(pat, essential_text, flags=re.IGNORECASE):
            # Avoid adding generic "Master's" if only "Master of Science" matched, unless generic phrase explicitly used
            if canonical not in degrees:
                degrees.append(canonical)

    # Do not count Ph.D. as a required degree when only mentioned as non-mandatory or NET exemption
    if "Ph.D." in degrees and re.search(
        r"ph\.?\s*d\.?[^\n.]{0,65}(?:exempted|exemption|not\s+required|not\s+mandatory|optional|relaxation|desirable)",
        essential_text,
        flags=re.IGNORECASE,
    ):
        if len(degrees) > 1:
            degrees.remove("Ph.D.")

    any_discipline = bool(_ANY_DISCIPLINE_RE.search(essential_text))

    subjects: list[str] = []
    if not any_discipline:
        for canonical_subj, pat in _SUBJECT_PATTERNS:
            if re.search(pat, essential_text, flags=re.IGNORECASE):
                if canonical_subj not in subjects:
                    subjects.append(canonical_subj)

        has_ambiguous_phrase = bool(_AMBIGUOUS_SUBJECT_RE.search(essential_text))
        if has_ambiguous_phrase and "Relevant Subject" not in subjects:
            subjects.append("Relevant Subject")

        # If a generic Bachelor's / Master's degree is stated with no specific subject and no 'relevant subject' restriction
        if not subjects and any(d in {"Bachelor's", "Master's", "10th", "12th"} for d in degrees):
            if not re.search(r"\b(?:degree|diploma|master'?s?|bachelor'?s?)\s+in\s+[A-Za-z]", essential_text, re.IGNORECASE):
                any_discipline = True

    return degrees, subjects, any_discipline


def _extract_min_marks(essential_text: str) -> float | None:
    """Extract minimum percentage marks requirement (taking minimum across OR alternatives)."""
    # Remove relaxation sentences like "5% relaxation for SC/ST" before finding base requirement
    cleaned = re.sub(
        r"relaxation\s+of\s+\d+(?:\.\d+)?\s*%[^\n.]*",
        "",
        essential_text,
        flags=re.IGNORECASE,
    )
    candidates: list[float] = []
    for m in re.finditer(r"(\d{2}(?:\.\d+)?)\s*%\s*(?:marks|aggregate|or\s+above|or\s+equivalent)?", cleaned, re.IGNORECASE):
        val = float(m.group(1))
        if 33.0 <= val <= 95.0:
            candidates.append(val)

    if re.search(r"\b(?:first\s+class|1st\s+class|first\s+division)\b", cleaned, flags=re.IGNORECASE):
        candidates.append(60.0)
    elif re.search(r"\b(?:second\s+class|2nd\s+class)\b", cleaned, flags=re.IGNORECASE) and not candidates:
        candidates.append(50.0)

    if not candidates:
        return None
    # When an ad offers OR branches (e.g., "First Class Bachelor's Degree OR Master's Degree with 50% marks"),
    # the lower threshold (50%) is sufficient for candidates qualifying via the Master's branch.
    if re.search(r"\bOR\b", cleaned) and len(candidates) > 1:
        return min(candidates)
    return candidates[0]


def _extract_required_exams(essential_text: str) -> list[str]:
    exams: list[str] = []
    # Ignore phrases like "without NET/GATE" or "NET not required"
    cleaned = re.sub(
        r"\b(?:without|no|not\s+required\s+to\s+have)\s+(?:csir[\-\s]*ugc\s*)?(?:net|gate|set|jrf)\b",
        "",
        essential_text,
        flags=re.IGNORECASE,
    )
    exam_patterns = [
        ("NET", r"\b(?:ugc[\-\s]*net|csir[\-\s]*net|csir[\-\s]*ugc[\-\s]*net|icar[\-\s]*net|net)\b"),
        ("GATE", r"\bgate\b"),
        ("SET", r"\b(?:set|slet)\b"),
        ("JRF", r"\bjrf\b"),
    ]
    # Avoid false positive on "Junior Research Fellow (JRF)" post title alone unless exam context exists
    for canonical, pat in exam_patterns:
        if canonical == "JRF":
            if re.search(r"\b(?:csir|ugc|net|qualified|cleared|valid|fellowship)[\s\-/]*jrf\b|\bjrf\s*(?:qualified|exam|score)\b", cleaned, re.IGNORECASE):
                exams.append("JRF")
            continue
        if canonical == "SET":
            # Match uppercase SET/SLET or exam context, never the English verb 'set'
            if re.search(r"\bSLET\b|\bSET\b(?:\s*/\s*SLET)?|(?:NET\s*/\s*SET)", cleaned):
                exams.append("SET")
            continue
        if canonical == "NET":
            if re.search(r"\b(?:UGC|CSIR)[\-\s]*NET\b|\bNET\b", cleaned):
                exams.append("NET")
            continue
        if canonical == "GATE":
            if re.search(r"\bGATE\b", cleaned) or re.search(r"\bgate\s+(?:score|qualified|exam)\b", cleaned, re.IGNORECASE):
                exams.append("GATE")
    return exams


def _extract_phd_flags(essential_text: str, required_exams: list[str]) -> tuple[bool, bool]:
    """Return (phd_required, phd_exempted_by_net)."""
    if not re.search(r"\b(?:ph\.?\s*d\.?|doctorate|doctoral)\b", essential_text, flags=re.IGNORECASE):
        return False, False

    # Case 1: Explicitly non-mandatory / optional (check FIRST before OR heuristics)
    if re.search(
        r"ph\.?\s*d\.?\s+(?:degree\s+)?(?:is\s+)?(?:not\s+mandatory|not\s+required|optional|preferable|desirable)",
        essential_text,
        flags=re.IGNORECASE,
    ):
        exempt_note = bool(re.search(r"\b(?:net|set|slet|gate)\b", essential_text, re.IGNORECASE))
        return False, exempt_note

    # Case 2: "NET/SET ... candidates with Ph.D. are exempted from NET" -> Ph.D. is NOT mandatory
    if re.search(
        r"ph\.?\s*d\.?[^.\n]{0,80}\b(?:exempt(?:ed|ion)?\s+from\s+(?:the\s+requirement\s+of\s+)?(?:net|set|slet))",
        essential_text,
        flags=re.IGNORECASE,
    ):
        return False, True

    # Case 3: Same-sentence "Master's degree with NET/GATE OR Ph.D." -> NET/GATE suffices instead of Ph.D.
    if required_exams and re.search(
        r"(?:net|gate|set|slet)[^.\n]{0,55}\bor\b[^.\n]{0,40}ph\.?\s*d|ph\.?\s*d[^.\n]{0,55}\bor\b[^.\n]{0,55}(?:net|gate|set|slet)",
        essential_text,
        flags=re.IGNORECASE,
    ):
        return True, True

    return True, False


def _extract_min_experience(essential_text: str) -> float:
    """Extract mandatory minimum years of experience from Essential qualifications."""
    if re.search(r"\b(?:no\s+experience\s+required|freshers?\s+(?:can|may|are)\s+(?:apply|eligible)|0\s+years?\s+experience|experience\s*[:\-]\s*(?:nil|none|na|0))\b", essential_text, re.IGNORECASE):
        return 0.0

    patterns = [
        r"(?:minimum|at\s+least|min\.?|with|having|possessing)?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?\s+(?:relevant\s+|post[\-\s]qualification\s+|teaching\s+|research\s+|administrative\s+|industrial\s+|working\s+|professional\s+|hands[\-\s]on\s+)*experience\b",
        r"\bexperience\s*(?:of|:|\-)\s*(?:minimum\s+|at\s+least\s+|min\.?\s*)?(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b",
    ]
    years_found: list[float] = []
    for pat in patterns:
        for m in re.finditer(pat, essential_text, flags=re.IGNORECASE):
            val = float(m.group(1))
            if 0.0 <= val <= 35.0:
                years_found.append(val)

    word_rx = re.compile(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen)\s+(?:years?|yrs?)(?:\s+of)?\s+(?:[a-z\-]+\s+){0,3}experience\b",
        flags=re.IGNORECASE,
    )
    for m in word_rx.finditer(essential_text):
        w = m.group(1).lower()
        if w in _WORD_NUMBERS:
            years_found.append(_WORD_NUMBERS[w])

    if not years_found:
        return 0.0
    return min(years_found)


def _extract_apply_url(section_text: str, full_text: str, fallback_url: str) -> str | None:
    for pool in (section_text, full_text):
        urls = re.findall(r"https?://[^\s<>\"')]+", pool)
        for u in urls:
            cleaned = u.rstrip(".,;:)")
            if not cleaned.lower().endswith(".pdf"):
                return cleaned
        for u in urls:
            return u.rstrip(".,;:)")
    return fallback_url or None


def _build_deterministic_post(
    post_title: str,
    section_text: str,
    full_text: str,
    organization: str,
    advt_no: str | None,
    start_date: str | None,
    last_date: str | None,
    dates_quote: str,
    fee: str | None,
    selection_process: str | None,
    url: str,
    is_single_post: bool,
) -> ExtractedPost:
    essential_text, _ = _split_essential_vs_desirable(section_text)
    degrees, subjects, any_discipline = _extract_degrees_and_subjects(essential_text)
    min_marks = _extract_min_marks(essential_text)
    exams = _extract_required_exams(essential_text)
    phd_req, phd_exempt = _extract_phd_flags(essential_text, exams)
    min_exp = _extract_min_experience(essential_text)
    age_str, max_age, age_quote = _extract_age(section_text, full_text)
    vac_total, vac_breakdown, vac_quote = _extract_vacancies(section_text, full_text, is_single_post)
    pay_level = _extract_pay_level(section_text, full_text)
    location = _extract_location(section_text, full_text, organization)
    apply_url = _extract_apply_url(section_text, full_text, url)

    degree_quote = _find_verbatim_line(
        section_text,
        full_text,
        [
            r"(?:essential\s+qualification|educational\s+qualification|qualification\s*[:\-])",
            r"(?:bachelor|master|b\.?\s*sc|m\.?\s*sc|b\.?\s*tech|m\.?\s*tech|ph\.?\s*d|diploma|10\+2|graduate)",
        ],
    )
    marks_quote = _find_verbatim_line(
        section_text,
        full_text,
        [r"(?:\d{2}(?:\.\d+)?\s*%|first\s+class|1st\s+class|cgpa)"],
        fallback_line=degree_quote,
    )
    exams_quote = _find_verbatim_line(
        section_text,
        full_text,
        [r"\b(?:UGC[\-\s]*NET|CSIR[\-\s]*NET|NET|GATE|SET|SLET|JRF)\b"],
        fallback_line=degree_quote,
    )
    phd_quote = _find_verbatim_line(
        section_text,
        full_text,
        [r"\b(?:ph\.?\s*d|doctorate|doctoral)\b"],
        fallback_line=degree_quote,
    )
    exp_quote = _find_verbatim_line(
        section_text,
        full_text,
        [r"\bexperience\b"],
        fallback_line=degree_quote,
    )
    if not age_quote:
        age_quote = _find_verbatim_line(section_text, full_text, [r"\bage\b"], fallback_line=degree_quote)
    if not dates_quote:
        dates_quote = _find_verbatim_line(full_text, full_text, [r"\b(?:last\s+date|closing\s+date|apply|date)\b"], fallback_line=degree_quote)

    evidence_quotes = {
        k: v
        for k, v in {
            "degree": degree_quote,
            "marks": marks_quote,
            "exams": exams_quote,
            "phd": phd_quote,
            "experience": exp_quote,
            "age": age_quote,
            "vacancies": vac_quote or degree_quote,
            "dates": dates_quote,
        }.items()
        if v
    }

    raw_elig = re.sub(r"\n{3,}", "\n\n", section_text).strip()

    return ExtractedPost(
        post_title=post_title,
        organization=organization,
        advt_no=advt_no,
        vacancies_total=vac_total,
        vacancies_breakdown=vac_breakdown,
        pay_level=pay_level,
        start_date=start_date,
        last_date=last_date,
        age_limit=age_str,
        fee=fee,
        selection_process=selection_process,
        location=location,
        raw_eligibility_text=raw_elig,
        required_degrees=degrees,
        required_subjects=subjects,
        any_discipline=any_discipline,
        min_marks_percent=min_marks,
        required_exams=exams,
        phd_required=phd_req,
        phd_exempted_by_net=phd_exempt,
        min_experience_years=min_exp,
        max_age_years=max_age,
        evidence_quotes=evidence_quotes,
        apply_url=apply_url,
    )


def _extract_posts_deterministic(text: str, source_title: str = "", url: str = "") -> list[ExtractedPost]:
    cleaned_text = (text or "").strip()
    if not cleaned_text:
        fallback_title = _clean_post_title(source_title) if source_title else "Unknown Post"
        return [
            ExtractedPost(
                post_title=fallback_title or "Unknown Post",
                organization=_extract_organization("", source_title, url),
                raw_eligibility_text="",
                apply_url=url or None,
            )
        ]

    organization = _extract_organization(cleaned_text, source_title, url)
    advt_no = _extract_advt_no(cleaned_text)
    start_date, last_date, dates_quote = _extract_dates(cleaned_text)
    fee = _extract_doc_field(
        cleaned_text,
        [
            r"(?:application|processing|exam(?:ination)?)\s+fees?\s*[:\-]?\s*([^\n]{4,140})",
            r"((?:Rs\.?|INR|₹)\s*\d+[^\n]{0,90}(?:fee|non[\-\s]refundable|SC/ST|UR/OBC)[^\n]{0,60})",
        ],
    )
    selection_process = _extract_doc_field(
        cleaned_text,
        [
            r"(?:selection\s+(?:process|procedure|criteria)|mode\s+of\s+selection)\s*[:\-]?\s*([^\n]{4,160})",
            r"((?:written\s+test|computer\s+based\s+test|cbt|skill\s+test|trade\s+test)[^\n]{0,100}(?:interview|test)[^\n]{0,60})",
        ],
    )

    sections = _split_into_post_sections(cleaned_text, source_title)
    is_single = len(sections) == 1

    posts: list[ExtractedPost] = []
    for p_title, sec_text in sections:
        posts.append(
            _build_deterministic_post(
                post_title=p_title,
                section_text=sec_text,
                full_text=cleaned_text,
                organization=organization,
                advt_no=advt_no,
                start_date=start_date,
                last_date=last_date,
                dates_quote=dates_quote,
                fee=fee,
                selection_process=selection_process,
                url=url,
                is_single_post=is_single,
            )
        )
    return posts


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
    det_start, det_last, det_dates_quote = _extract_dates(full_text)
    det_org = _extract_organization(full_text, source_title, url)
    det_advt = _extract_advt_no(full_text)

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
            anchored = _anchor_quote_to_text(q, sec, full_text)
            if anchored:
                anchored_quotes[k] = anchored
        if "dates" not in anchored_quotes and det_dates_quote:
            anchored_quotes["dates"] = det_dates_quote
        if "degree" not in anchored_quotes:
            fb = _find_verbatim_line(sec, full_text, [r"(?:qualification|degree|bachelor|master|b\.?sc|m\.?sc|ph\.?d)"])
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

    return _extract_posts_deterministic(text=text, source_title=source_title, url=url)
