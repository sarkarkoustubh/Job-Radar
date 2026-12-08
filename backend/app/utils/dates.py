"""Date parsing shared by connectors, extractors, eligibility rules and the API."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
import html as html_lib
import re

_URL_DATE_RE = re.compile(r"/(20\d{2})/(0[1-9]|1[0-2])/(0[1-9]|[12]\d|3[01])(?:/|$)")


_RELATIVE_DAYS_RE = re.compile(
    r"\b(?:posted\s+)?(\d+)\s+(day|days|week|weeks|month|months|hour|hours|min|mins|minute|minutes)\s+ago\b",
    re.I,
)


_DATE_PATTERNS: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"), ("%Y-%m-%d",)),
    (re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b"), ("%d/%m/%Y", "%m/%d/%Y")),
    (re.compile(r"\b(\d{1,2}-\d{1,2}-\d{4})\b"), ("%d-%m-%Y", "%m-%d-%Y")),
    (re.compile(r"\b(\d{1,2}\.\d{1,2}\.\d{4})\b"), ("%d.%m.%Y",)),
    (
        re.compile(
            r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*[,\s]+\d{4})\b",
            re.I,
        ),
        ("%d %B %Y", "%d %b %Y", "%d %B, %Y", "%d %b, %Y"),
    ),
    (
        re.compile(
            r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
            re.I,
        ),
        ("%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y"),
    ),
    (
        re.compile(
            r"\b(\d{1,2}-(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*-\d{4})\b",
            re.I,
        ),
        ("%d-%B-%Y", "%d-%b-%Y"),
    ),
)


def parse_date_flexible(
    text: str | None,
    explicit_format: str | None = None,
    today: date | None = None,
) -> date | None:
    """Parse common ISO, RFC-2822, Indian DD/MM/YYYY, month-name, URL, or relative dates."""
    if not text:
        return None
    raw = html_lib.unescape(str(text)).strip()
    if not raw:
        return None

    ref_today = today or date.today()

    # 1. Explicit strptime format first
    if explicit_format:
        try:
            return datetime.strptime(raw, explicit_format).date()
        except ValueError:
            pass

    # 2. ISO-8601 datetime prefix (e.g. 2026-12-07T21:01:59+00:00)
    iso_match = re.search(r"\b(\d{4})-(\d{2})-(\d{2})(?:[T\s]\d{2}:\d{2}|$|\b)", raw)
    if iso_match:
        try:
            return date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            pass

    # 3. RFC-2822 (RSS pubDate: Mon, 07 Dec 2026 21:00:55 GMT)
    if "," in raw and any(
        mon in raw for mon in ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    ):
        try:
            return parsedate_to_datetime(raw).date()
        except Exception:
            pass

    # 4. Relative phrases ("Posted 5 days ago", "Today", "Yesterday")
    lower = raw.lower()
    if re.search(r"\btoday\b|\bjust now\b", lower):
        return ref_today
    if re.search(r"\byesterday\b", lower):
        return ref_today - timedelta(days=1)
    rel_m = _RELATIVE_DAYS_RE.search(raw)
    if rel_m:
        num = int(rel_m.group(1))
        unit = rel_m.group(2).lower()
        if unit.startswith("day"):
            return ref_today - timedelta(days=num)
        if unit.startswith("week"):
            return ref_today - timedelta(days=num * 7)
        if unit.startswith("month"):
            return ref_today - timedelta(days=num * 30)
        if unit.startswith(("hour", "min")):
            return ref_today

    # 5. URL date pattern /YYYY/MM/DD/
    url_m = _URL_DATE_RE.search(raw)
    if url_m:
        try:
            return date(int(url_m.group(1)), int(url_m.group(2)), int(url_m.group(3)))
        except ValueError:
            pass

    # 6. Structured date regex patterns (Indian DD/MM/YYYY priority)
    cleaned = re.sub(r"\bSept\b", "Sep", raw, flags=re.I)
    cleaned = re.sub(r"(\d{1,2})(?:st|nd|rd|th)\b", r"\1", cleaned, flags=re.I)
    for pattern, fmts in _DATE_PATTERNS:
        m = pattern.search(cleaned)
        if not m:
            continue
        token = re.sub(r"\s+", " ", m.group(1)).strip()
        for fmt in fmts:
            try:
                return datetime.strptime(token, fmt).date()
            except ValueError:
                continue

    return None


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
