"""Date parsing helpers (used by the resume parser to normalise dates)."""

from __future__ import annotations

from datetime import date
import re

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
