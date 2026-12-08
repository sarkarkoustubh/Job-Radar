"""Rule-based extraction of work experience entries and total years of experience."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import re

from app.resume.models import ExperienceEntry
from app.resume.personal import INDIAN_STATES
from app.resume.sections import Sections

_I = re.IGNORECASE
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
    "nov": 11, "dec": 12,
}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_DATE = (
    rf"(?:\d{{1,2}}[/\-.]\d{{1,2}}[/\-.](?:19|20)\d{{2}}"  # 01/06/2019
    rf"|\d{{1,2}}(?:st|nd|rd|th)?[\s\-]+{_MON}\.?,?[\s\-]+(?:19|20)\d{{2}}"  # 12 March 2019, 12-Mar-2019
    rf"|{_MON}\.?[\s,\-'’]*(?:19|20)\d{{2}}"  # Mar 2019, March, 2019, Jan-2020, January'2020
    rf"|{_MON}\.?[\s\-]*['’]\d{{2}}(?!\d)"  # Jan '19, Jun'21
    rf"|{_MON}\.?[\s\-]\d{{2}}(?![\d:])(?!\s*,?\s*(?:19|20)\d{{2}})"  # Jun 19, Jun-19 (not "May 12, 2019")
    rf"|\d{{1,2}}[/\-.](?:19|20)\d{{2}}"  # 06/2019
    rf"|(?:19|20)\d{{2}}[/\-.]\d{{1,2}}(?![\d/\-.])"  # 2019-06
    rf"|(?<![\d.])(?:0?[1-9]|1[0-2])/\d{{2}}(?![\d/.])"  # 06/19
    rf"|(?:19|20)\d{{2}})"  # 2019
)
_OPEN_END = (
    r"present|current(?:ly)?|now|today|till\s+(?:date|now)|to\s+date|date|ongoing|continuing|working|onwards"
    r"|running|pursuing|tbd"
)
_RANGE_SEP = r"(?:-+>?|–|—|−|→|⟶|~|to|till|until|through|upto|up\s+to)"
_RANGE_RE = re.compile(
    rf"(?P<s>{_DATE})\s*{_RANGE_SEP}\s*(?P<e>{_DATE}|(?:{_OPEN_END})\b)", _I
)
# "2019 - 21", "2016-20": a full year then a two-digit year
_YY_RANGE_RE = re.compile(r"(?<![\d/.\-])(?P<s>(?:19|20)\d{2})\s*(?:-|–|—|to)\s*(?P<e>\d{2})(?![\d/.%]|\s*(?:%|cgpa|gpa))", _I)
_SINCE_RE = re.compile(rf"\b(?:since|from)\s+(?P<s>{_DATE})(?:\s*(?:onwards|till\s+date|to\s+date|-\s*present))?", _I)

_ORG_RE = re.compile(
    r"\b(ltd|limited|pvt|private|inc|llc|llp|corp|corporation|company|co\.|technologies|technology|tech|"
    r"solutions|services|systems|software|labs?|consult\w*|bank|hospital|clinic|medical\s+cent(?:er|re)|"
    r"university|college|institute|school|academy|foundation|ngo|trust|government|govt|ministry|department|"
    r"dept|council|authority|organi[sz]ation|industries|enterprises|group|associates|chambers|firm|pharma\w*|"
    r"motors|infotech|studio|agency|media|centre|center|court|office|society|mission|vidyalaya|"
    r"healthcare|laborator(?:y|ies)|research|plant|factory|retail|stores?|hotel|resort)\b",
    _I,
)
_TITLE_RE = re.compile(
    r"\b(engineer|developer|programmer|manager|assistant|associate|professor|lecturer|teacher|tutor|faculty|"
    r"intern|trainee|apprentice|analyst|consultant|officer|executive|nurse|fellow|jrf|srf|scientist|"
    r"researcher|designer|accountant|clerk|technician|lead|head|director|coordinator|specialist|administrator|"
    r"advocate|lawyer|counsel|doctor|physician|surgeon|resident|pharmacist|architect|editor|writer|"
    r"representative|supervisor|operator|instructor|principal|librarian|chemist|auditor|cashier|attendant|"
    r"staff|worker|volunteer|founder|co-founder|owner|partner|freelancer|freelance|ceo|cto|cfo|vp|president|"
    r"sales|marketing|hr|recruiter|support|agent|tester|qa|devops|sde|swe|postdoc|post-doctoral|"
    r"postdoctoral|demonstrator|counsellor|counselor|therapist|dietitian|technologist|draftsman|foreman|"
    r"inspector|surveyor|planner|buyer|merchandiser|stylist|photographer|chef|cook|steward)\b",
    _I,
)
# Words that make a piece an organisation on their own ("Infosys Limited", "IIT Bombay").
_STRONG_ORG_RE = re.compile(
    r"\b(ltd|limited|pvt|private|inc|llc|llp|plc|gmbh|corp|corporation|company|co\.|bank|hospitals?|clinic|"
    r"university|college|institute|institution|school|academy|foundation|trust|ministry|department|council|"
    r"authority|industries|enterprises|group|associates|chambers|vidyalaya|vidyapeeth|mahavidyalaya|"
    r"laborator(?:y|ies)|plant|factory|hotel|resort|court|society|commission|corporation|board|"
    r"iit|nit|iiit|iim|iiser|aiims|isro|drdo|barc|csir|icmr|icar|ongc|bhel|ntpc|sail|gail|iocl|hal|bel|"
    r"railways?|police|army|navy|air\s+force)\b",
    _I,
)


def _org_strength(seg: str) -> int:
    if _STRONG_ORG_RE.search(seg):
        return 2
    return 1 if _ORG_RE.search(seg) else 0


def _title_strength(seg: str) -> int:
    """2 when the piece ends in a role noun ("... Engineer"), 1 when it merely contains one."""
    if not _TITLE_RE.search(seg):
        return 0
    last = re.findall(r"[A-Za-z][A-Za-z\-]*", seg)
    return 2 if last and _TITLE_RE.fullmatch(last[-1]) else 1


_EXCLUDED_FROM_TOTAL = re.compile(r"\b(intern|internship|trainee|apprentice|volunteer|summer\s+project)\b", _I)
_LOCATION_WORDS = {"remote", "india", "onsite", "on-site", "hybrid", "work from home", "wfh"} | {s.lower() for s in INDIAN_STATES}
_STATED_TOTAL_RE = re.compile(
    r"(?:total\s+)?(?:work\s+|professional\s+|teaching\s+|industry\s+|relevant\s+)?experience\s*(?:of\s*)?[:\-]?\s*"
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s*(?:and\s*)?(\d{1,2})\s*months?)?"
    r"|(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)(?:\s*(?:and\s*)?(\d{1,2})\s*months?)?\s+(?:of\s+)?"
    r"(?:total\s+|work\s+|professional\s+|teaching\s+|industry\s+|relevant\s+|research\s+)?experience",
    _I,
)


def _year(y: str) -> int:
    yr = int(y)
    if yr >= 100:
        return yr
    return 2000 + yr if yr <= (date.today().year % 100) + 5 else 1900 + yr


def parse_date_token(tok: str) -> tuple[int, int | None] | None:
    """'Mar 2019' -> (2019, 3); '06/2019' -> (2019, 6); "Jun'21" -> (2021, 6); '2019' -> (2019, None)."""
    t = tok.strip().lower().replace(",", " ")
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.]((?:19|20)\d{2})", t)
    if m:
        month = int(m.group(2))
        return (int(m.group(3)), month if 1 <= month <= 12 else None)
    m = re.search(r"([a-z]{3,9})\.?[\s\-'’]*(\d{2,4})(?!\d)", t)
    if m and m.group(1)[:3] in _MONTHS:
        return (_year(m.group(2)), _MONTHS[m.group(1)[:3]])
    m = re.fullmatch(r"(\d{1,2})[/\-.]((?:19|20)\d{2})", t)
    if m:
        month = int(m.group(1))
        return (int(m.group(2)), month if 1 <= month <= 12 else None)
    m = re.fullmatch(r"((?:19|20)\d{2})[/\-.](\d{1,2})", t)
    if m:
        month = int(m.group(2))
        return (int(m.group(1)), month if 1 <= month <= 12 else None)
    m = re.fullmatch(r"(\d{1,2})/(\d{2})", t)
    if m:
        month = int(m.group(1))
        return (_year(m.group(2)), month if 1 <= month <= 12 else None)
    m = re.search(r"((?:19|20)\d{2})", t)
    return (int(m.group(1)), None) if m else None


def _fmt(d: tuple[int, int | None] | None) -> str | None:
    if d is None:
        return None
    return f"{d[0]:04d}-{d[1]:02d}" if d[1] else f"{d[0]:04d}"


def find_date_range(line: str) -> tuple[re.Match[str], str | None, str | None, bool] | None:
    """Return (match, start YYYY-MM, end YYYY-MM or None, is_current) for a date range in ``line``."""
    yy = _YY_RANGE_RE.search(line)
    if yy:
        start_y = int(yy.group("s"))
        end_y = start_y // 100 * 100 + int(yy.group("e"))
        if 0 < end_y - start_y <= 10:
            return yy, str(start_y), str(end_y), False
    m = _RANGE_RE.search(line)
    if m:
        start = parse_date_token(m.group("s"))
        end_raw = m.group("e")
        if re.fullmatch(rf"(?:{_OPEN_END})", end_raw.strip(), _I):
            return m, _fmt(start), None, True
        end = parse_date_token(end_raw)
        if start and end and (end[0] < start[0] or end[0] - start[0] > 45):
            return None
        return m, _fmt(start), _fmt(end), False
    m = _SINCE_RE.search(line)
    if m:
        return m, _fmt(parse_date_token(m.group("s"))), None, True
    return None


def _is_description(line: str) -> bool:
    s = line.strip()
    if s.startswith("- "):
        return True
    if find_date_range(s):
        return False
    return len(s) > 95 or (s.endswith(".") and len(s.split()) > 6)


@dataclass
class _Block:
    headers: list[str] = field(default_factory=list)
    desc: list[str] = field(default_factory=list)
    date_line: str | None = None


def _is_date_only(line: str) -> bool:
    rng = find_date_range(line)
    if rng is None:
        return False
    rest = line[: rng[0].start()] + line[rng[0].end():]
    rest = re.sub(r"[|,()\-–:\s]+", " ", rest).strip()
    return len(rest) <= 3 or _is_location(rest)


def _blocks(lines: list[str]) -> list[_Block]:
    if not lines:
        return []
    # "Jan 2020 - Present" on its own line, *before* the title, means every entry starts with its date.
    first_header = next((ln for ln in lines if not _is_description(ln)), lines[0])
    date_first = _is_date_only(first_header)
    blocks: list[_Block] = []
    cur = _Block()
    for ln in lines:
        if _is_description(ln):
            cur.desc.append(ln)
            continue
        has_date = find_date_range(ln) is not None
        start_new = False
        if cur.headers or cur.desc:
            if date_first:
                start_new = has_date
            else:
                start_new = bool(cur.desc) or cur.date_line is not None
        if start_new:
            blocks.append(cur)
            cur = _Block()
        cur.headers.append(ln)
        if has_date and cur.date_line is None:
            cur.date_line = ln
    if cur.headers or cur.desc:
        blocks.append(cur)
    return blocks


def _segments(text: str) -> list[str]:
    text = re.sub(r"\(\s*\)", " ", text)
    parts = re.split(r"\s*\|\s*|\s+[\-–—]\s+|\s*,\s*|\s+at\s+|\s*@\s*|\s*\(\s*|\s*\)\s*|\s*:\s+", text)
    out = []
    for p in parts:
        p = p.strip(" .;:-–")
        if not p or p.lower() in _LOCATION_WORDS or len(p) < 2:
            continue
        if re.fullmatch(r"(?:\d+\s*(?:years?|yrs?|months?|mos?)\s*)+", p, _I):
            continue  # "2 years 3 months" duration
        out.append(p)
    return out


def _is_location(seg: str) -> bool:
    from app.resume.taxonomy import CITY_TO_STATE

    low = seg.lower()
    return low in _LOCATION_WORDS or low in CITY_TO_STATE


def _title_and_org(block: _Block) -> tuple[str | None, str | None]:
    # "Software Engineer at Google" / "Software Engineer @ Google"
    for ln in block.headers:
        clean = ln
        rng = find_date_range(clean)
        if rng:
            clean = clean[: rng[0].start()] + clean[rng[0].end():]
        m = re.match(r"^\s*(.+?)\s+(?:at|@)\s+(.+?)\s*(?:[|,(\-–]|$)", clean)
        if m and _TITLE_RE.search(m.group(1)):
            return m.group(1).strip(" ,|-"), m.group(2).strip(" ,|-")

    segs: list[str] = []
    for ln in block.headers:
        clean = ln
        rng = find_date_range(clean)
        if rng:
            clean = clean[: rng[0].start()] + " | " + clean[rng[0].end():]
        segs.extend(s for s in _segments(clean) if not _is_location(s))

    # Score each piece: "Software Engineer" is a title even though "software" is an
    # org-ish word; "Indian Institute of Science" is an org even though "science" is not.
    title_cands = [s for s in segs if _title_strength(s) and _org_strength(s) < 2]
    title = max(title_cands, key=lambda s: 2 * _title_strength(s) - _org_strength(s), default=None)
    org_cands = [s for s in segs if s != title and _org_strength(s)]
    org = max(org_cands, key=_org_strength, default=None)
    if title is None:
        title = next((s for s in segs if _TITLE_RE.search(s) and s != org), None)
    unknown = [s for s in segs if s not in (title, org)]
    if title and org is None and unknown:
        org = unknown[0]
    elif org and title is None and unknown:
        title = unknown[0]
    elif title is None and org is None and unknown:
        title = unknown[0]
        org = unknown[1] if len(unknown) > 1 else None
    return title, org


# --- table layout ("Organization | Designation | From | To") -----------------

_EXP_COLUMN_ROLES: list[tuple[str, re.Pattern[str]]] = [
    ("title", re.compile(r"designation|position|role|post|title", _I)),
    ("org", re.compile(r"organi[sz]ation|company|employer|institut|hospital|firm|school|college|name", _I)),
    ("from", re.compile(r"^\s*(from|start|joining|date\s+of\s+joining)", _I)),
    ("to", re.compile(r"^\s*(to|end|till|relieving|date\s+of\s+leaving)", _I)),
    ("period", re.compile(r"duration|period|tenure|dates?|years?", _I)),
]


def _exp_table(lines: list[str]) -> tuple[list[ExperienceEntry], list[str]]:
    entries: list[ExperienceEntry] = []
    rest: list[str] = []
    roles: list[str] | None = None
    for ln in lines:
        if "|" in ln and roles is None:
            cells = [c.strip() for c in ln.split("|")]
            r = [next((role for role, pat in _EXP_COLUMN_ROLES if pat.search(c)), "other") for c in cells]
            if "title" in r and ("org" in r) and ("from" in r or "period" in r) and not find_date_range(ln):
                roles = r
                continue
        if roles and "|" in ln:
            cells = [c.strip() for c in ln.split("|")]
            by = {role: cell for role, cell in zip(roles, cells) if role != "other"}
            start = end = None
            current = False
            if "from" in by:
                start = _fmt(parse_date_token(by["from"]))
                to_raw = by.get("to", "")
                if re.search(_OPEN_END, to_raw, _I):
                    current = True
                else:
                    end = _fmt(parse_date_token(to_raw)) if to_raw else None
            elif "period" in by and find_date_range(by["period"]):
                _m, start, end, current = find_date_range(by["period"])  # type: ignore[misc]
            if by.get("title") or by.get("org"):
                entries.append(ExperienceEntry(
                    title=by.get("title"), organization=by.get("org"), start_date=start, end_date=end,
                    is_current=current,
                ))
                continue
        rest.append(ln)
    return entries, rest


def extract_experience(sections: Sections) -> list[ExperienceEntry]:
    lines = sections.get("experience")
    if not lines:
        return []
    entries, lines = _exp_table(lines)
    lines = [ln for ln in lines if not _STATED_TOTAL_RE.fullmatch(ln.strip())]

    prev_org: str | None = None
    for block in _blocks(lines):
        if block.date_line is None:
            # header-only block without dates: a company line followed by roles, or noise
            segs = [s for ln in block.headers for s in _segments(ln)]
            if len(block.headers) == 1 and segs and _ORG_RE.search(block.headers[0]) and not block.desc:
                prev_org = block.headers[0].strip(" |,")
            continue
        _m, start, end, current = find_date_range(block.date_line)  # type: ignore[misc]
        title, org = _title_and_org(block)
        if org is None and prev_org:
            org = prev_org
        if org:
            prev_org = org
        desc = "\n".join(d[2:] if d.startswith("- ") else d for d in block.desc).strip() or None
        entries.append(ExperienceEntry(
            title=title, organization=org, start_date=start, end_date=end, is_current=current,
            description=desc[:1500] if desc else None,
        ))
    return entries


def _to_month_index(value: str | None, is_end: bool) -> int | None:
    if not value:
        return None
    m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?", value)
    if not m:
        return None
    year = int(m.group(1))
    month = int(m.group(2)) if m.group(2) else 6  # year-only: assume mid-year
    return year * 12 + (month - 1) + (1 if is_end and m.group(2) else 0)


def total_experience_years(entries: list[ExperienceEntry], today: date | None = None) -> float | None:
    """Sum of non-overlapping job periods in years (internships/trainee roles excluded)."""
    ref = today or date.today()
    now_idx = ref.year * 12 + ref.month
    spans: list[tuple[int, int]] = []
    for e in entries:
        if _EXCLUDED_FROM_TOTAL.search(f"{e.title or ''} {e.organization or ''}"):
            continue
        s = _to_month_index(e.start_date, is_end=False)
        en = now_idx if e.is_current else _to_month_index(e.end_date, is_end=True)
        if s is None or en is None or en < s:
            continue
        spans.append((s, min(en, now_idx)))
    if not spans:
        return None
    spans.sort()
    merged: list[list[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    months = sum(e - s for s, e in merged)
    return round(months / 12.0, 1)


def stated_total_years(text: str) -> float | None:
    if re.search(r"\bfresher\b|\b0\s+years?\s+(?:of\s+)?experience\b", text, _I):
        return 0.0
    m = _STATED_TOTAL_RE.search(text)
    if not m:
        return None
    years = float(m.group(1) or m.group(3))
    months = int(m.group(2) or m.group(4) or 0)
    val = years + months / 12.0
    return round(val, 1) if 0 <= val <= 50 else None
