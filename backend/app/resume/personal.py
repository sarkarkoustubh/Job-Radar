"""Rule-based extraction of personal details: name, contact, date of birth, gender, category, location."""

from __future__ import annotations

import re

from app.resume.taxonomy import CITY_TO_STATE
from app.resume.models import PersonalInfo
from app.resume.sections import Sections, match_heading
from app.utils.dates import normalize_date_str

INDIAN_STATES: tuple[str, ...] = (
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry",
)
_STATE_ALIASES: dict[str, str] = {
    "orissa": "Odisha", "pondicherry": "Puducherry", "j&k": "Jammu and Kashmir", "jammu & kashmir": "Jammu and Kashmir",
    "nct of delhi": "Delhi", "new delhi": "Delhi", "uttaranchal": "Uttarakhand", "wb": "West Bengal",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<![\w/])(\+?\(?\d{1,3}\)?[\s\-.]?)?(\(?\d{2,5}\)?[\s\-.]?\d{3,5}[\s\-.]?\d{3,5})(?![\w/])")

_NAME_STOPWORDS = {
    "resume", "curriculum", "vitae", "cv", "biodata", "bio-data", "profile", "contact", "email", "phone",
    "mobile", "address", "objective", "summary", "linkedin", "github", "page", "portfolio",
}


def _label_value(lines: list[str], labels: str) -> str | None:
    """Value after a label like 'Date of Birth : 12/05/1998' (label pattern is a regex alternation)."""
    pat = re.compile(rf"(?:^|\||\s)(?:{labels})\s*(?:[:\-–=]|\s{{2,}}|\|)\s*(.+)$", re.IGNORECASE)
    for ln in lines:
        m = pat.search(ln)
        if not m:
            continue
        # "Father's Name : X" is about someone else
        if re.search(r"(father|mother|husband|wife|spouse|guardian|parent)'?s?\s*$", ln[: m.start() + 1], re.IGNORECASE):
            continue
        value = m.group(1).split("|")[0].strip(" :;,.")
        if value:
            return value
    return None


def extract_email(text: str) -> str | None:
    m = EMAIL_RE.search(text)
    return m.group(0).rstrip(".").lower() if m else None


def extract_phone(text: str) -> str | None:
    """Return the most phone-like number (prefers labelled numbers and 10-digit mobiles)."""
    candidates: list[tuple[int, str]] = []
    for ln in text.splitlines():
        labelled = bool(re.search(r"\b(?:phone|mobile|mob|cell|contact|tel|ph|whatsapp)\b", ln, re.IGNORECASE))
        for m in _PHONE_RE.finditer(ln):
            raw = m.group(0).strip()
            digits = re.sub(r"\D", "", raw)
            if not 10 <= len(digits) <= 13:
                continue
            if re.fullmatch(r"(19|20)\d{2}[\-\s]?(19|20)\d{2}", raw.replace(" ", "")):
                continue  # a year range, not a phone number
            local = digits[-10:]
            score = (2 if labelled else 0) + (1 if local[0] in "6789" else 0) + (1 if raw.startswith("+") else 0)
            candidates.append((score, _format_phone(raw, digits)))
    if not candidates:
        return None
    candidates.sort(key=lambda c: -c[0])
    return candidates[0][1]


def _format_phone(raw: str, digits: str) -> str:
    if raw.strip().startswith("+"):
        return "+" + digits
    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits


def _looks_like_name(line: str) -> bool:
    s = line.strip().strip("|").strip()
    if not s or len(s) > 40 or any(ch.isdigit() for ch in s) or "@" in s:
        return False
    words = s.replace(".", ". ").split()
    if not 2 <= len(words) <= 5:
        return False
    if any(w.lower().strip(".,:") in _NAME_STOPWORDS for w in words):
        return False
    if match_heading(s):
        return False
    letters = [w for w in words if re.fullmatch(r"[A-Za-z][A-Za-z.'\-]*", w)]
    if len(letters) != len(words):
        return False
    # Names are Title Case or ALL CAPS
    return all(w[0].isupper() for w in words)


def _tidy_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip(" ,|:-")
    if name.isupper():
        name = " ".join(w.capitalize() if len(w) > 2 or "." not in w else w for w in name.split())
        name = re.sub(r"\b([A-Z])\.", lambda m: m.group(0).upper(), name)
    return name


def extract_name(sections: Sections) -> str | None:
    labelled = _label_value(sections.all_lines[:60], r"full\s+name|name\s+of\s+(?:the\s+)?candidate|name")
    if labelled and _looks_like_name(labelled.split(",")[0]):
        return _tidy_name(labelled.split(",")[0])
    # The name is almost always one of the first few lines of the document.
    for ln in sections.all_lines[:8]:
        first = ln.split("|")[0].strip()
        if _looks_like_name(first):
            return _tidy_name(first)
    return None


def extract_dob(lines: list[str]) -> str | None:
    raw = _label_value(lines, r"date\s+of\s+birth|d\.?\s*o\.?\s*b\.?|birth\s*date|born\s+on|dob")
    if not raw:
        return None
    raw = re.split(r"\s{2,}|\(|;", raw)[0]
    norm = normalize_date_str(raw)
    return norm if norm and re.fullmatch(r"\d{4}-\d{2}-\d{2}", norm) else None


def extract_gender(lines: list[str]) -> str | None:
    raw = _label_value(lines, r"gender|sex")
    if not raw:
        return None
    low = raw.lower()
    if low.startswith(("f", "woman")):
        return "Female"
    if low.startswith(("m", "man")):
        return "Male"
    if low.startswith(("o", "trans", "non")):
        return "Other"
    return None


def extract_category(lines: list[str]) -> str | None:
    raw = _label_value(lines, r"social\s+category|caste\s+category|reservation\s+category|category|caste")
    if not raw:
        return None
    up = raw.upper()
    if re.search(r"\bEWS\b", up):
        return "EWS"
    if re.search(r"\bOBC", up):
        return "OBC"
    if re.search(r"\bS\.?C\b|SCHEDULED\s+CASTE", up):
        return "SC"
    if re.search(r"\bS\.?T\b|SCHEDULED\s+TRIBE", up):
        return "ST"
    if re.search(r"\b(UR|GEN|GENERAL|UNRESERVED|OPEN)\b", up):
        return "UR"
    return None


def extract_pwbd(lines: list[str]) -> bool | None:
    raw = _label_value(
        lines, r"pwbd|pwd|person\s+with\s+(?:benchmark\s+)?disabilit(?:y|ies)|physically\s+(?:handicapped|challenged)|divyang|disability"
    )
    if not raw:
        return None
    low = raw.lower()
    if re.match(r"(no|nil|none|n/?a|not\s+applicable|false)\b", low):
        return False
    if re.match(r"(yes|true|applicable|\d{2}\s*%)", low):
        return True
    return None


def extract_location(sections: Sections) -> tuple[str | None, str | None]:
    """Return (state, city) from an address/location line or the resume header."""
    lines = sections.all_lines
    focus = []
    raw = _label_value(lines, r"permanent\s+address|present\s+address|current\s+address|address|location|current\s+location|residence|city")
    if raw:
        focus.append(raw)
    focus.extend(sections.header[:8])
    focus.extend(sections.get("personal"))

    state = city = None
    for chunk in focus:
        low = " " + re.sub(r"[^a-z&\s]", " ", chunk.lower()) + " "
        if state is None:
            for name in sorted(INDIAN_STATES, key=len, reverse=True):
                if f" {name.lower()} " in low:
                    state = name
                    break
            if state is None:
                for alias, name in _STATE_ALIASES.items():
                    if f" {alias} " in low:
                        state = name
                        break
        if city is None:
            for c in sorted(CITY_TO_STATE, key=len, reverse=True):
                if c in {"ncr", "manit"}:
                    continue
                if f" {c} " in low:
                    city = c.title()
                    if state is None:
                        st = CITY_TO_STATE[c]
                        state = next((s for s in INDIAN_STATES if s.lower() == st.replace("&", "and")), st.title())
                    break
        if state and city:
            break
    return state, city


def extract_personal(sections: Sections, text: str) -> PersonalInfo:
    lines = sections.all_lines
    state, city = extract_location(sections)
    return PersonalInfo(
        full_name=extract_name(sections),
        email=extract_email(text),
        phone=extract_phone(text),
        dob=extract_dob(lines),
        gender=extract_gender(lines),
        state=state,
        city=city,
        category=extract_category(lines),
        is_pwbd=extract_pwbd(lines),
    )
