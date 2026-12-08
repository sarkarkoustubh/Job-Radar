"""Rule-based extraction of education entries from any field (science, engineering, medicine, law, ...)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import re

from app.resume.models import EducationEntry
from app.resume.sections import Sections

# (level, regex) in priority order. Abbreviations are matched case-sensitively where the
# lower-case form is an ordinary word ("ME", "MA", "BE", "MS").
_I = re.IGNORECASE
_LONG_FORM = r"(?:[A-Z][a-z]+|and|&|of)(?:\s+(?:[A-Z][a-z]+|and|&|of)){0,4}?"
_DEGREE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("PhD", re.compile(r"\bph\.?\s?d\b\.?|\bd\.\s?phil\b\.?|\bdoctor\s+of\s+philosophy\b|\bdoctorate\b", _I)),
    ("Master's", re.compile(rf"(?i:\bmaster'?s?\s+(?:degree\s+)?(?:of|in))\s+{_LONG_FORM}(?=\s+(?:in|with|from|at|speciali[sz]ation)\b|\s*[,(|:;\-]|\s+\d|\s*$)")),
    ("Master's", re.compile(r"\bmaster'?s\s+degree\b|\bpost[\s\-]?graduat(?:e|ion)\b(?!\s+diploma)", _I)),
    ("Master's", re.compile(r"\bm\.?\s?phil\b\.?|\bll\.?\s?m\b\.?|\bm\.\s?d\.(?=\s|$|\()|\bMD\b|\bM\.\s?S\.(?=\s|$|\()|\bMS\b(?=\s+(?:in\b|\())", _I)),
    ("Master's", re.compile(
        r"\bm\.?\s?sc\b\.?|\bm\.?\s?tech\b\.?|\bm\.?\s?com\b\.?|\bm\.?\s?pharm(?:a|acy)?\b\.?|\bm\.?\s?ed\b\.?(?!\w)"
        r"|\bm\.?\s?arch\b\.?|\bm\.?\s?des\b\.?|\bm\.?\s?lib(?:\.?\s?i\.?\s?sc)?\b\.?|\bm\.?\s?p\.?\s?ed\b\.?"
        r"|\bm\.?\s?voc\b\.?|\bm\.?\s?stat\b\.?|\bm\.?\s?v\.?\s?sc\b\.?|\bmba\b|\bmca\b|\bmsw\b|\bmph\b|\bmfa\b|\bmds\b"
        r"|\bmms\b|\bmha\b|\bpgdm\b|\bpgdba\b|\bm\.\s?a\.|\bm\.\s?e\.", _I)),
    ("Master's", re.compile(r"\bMA\b(?=\s+(?:in\b|\(|[A-Z]))|\bME\b(?=\s+(?:in\b|\(|[A-Z]))|\bM\s?E\b(?=\s*\()")),
    ("Bachelor's", re.compile(rf"(?i:\bbachelor'?s?\s+(?:degree\s+)?(?:of|in))\s+{_LONG_FORM}(?=\s+(?:in|with|from|at|speciali[sz]ation)\b|\s*[,(|:;\-]|\s+\d|\s*$)")),
    ("Bachelor's", re.compile(r"\bbachelor'?s\s+degree\b|\bgraduation\b|\bunder[\s\-]?graduate\b", _I)),
    ("Bachelor's", re.compile(
        r"\bb\.?\s?sc\b\.?|\bb\.?\s?tech\b\.?|\bb\.?\s?com\b\.?|\bb\.?\s?pharm(?:a|acy)?\b\.?|\bb\.?\s?ed\b\.?(?!\w)"
        r"|\bb\.?\s?arch\b\.?|\bb\.?\s?des\b\.?|\bb\.?\s?lib(?:\.?\s?i\.?\s?sc)?\b\.?|\bb\.?\s?p\.?\s?ed\b\.?"
        r"|\bb\.?\s?voc\b\.?|\bb\.?\s?stat\b\.?|\bb\.?\s?v\.?\s?sc\b\.?|\bll\.?\s?b\b\.?|\bmbbs\b|\bbds\b|\bbams\b"
        r"|\bbhms\b|\bbums\b|\bbnys\b|\bbba\b|\bbbm\b|\bbca\b|\bbsw\b|\bbpt\b|\bbfa\b|\bbhm(?:ct)?\b|\bbms\b"
        r"|\bb\.\s?a\.|\bb\.\s?e\.|\bb\.\s?s\.", _I)),
    ("Bachelor's", re.compile(r"\bBA\b(?=\s+(?:in\b|\(|[A-Z]|LL))|\bBE\b(?=\s+(?:in\b|\(|[A-Z]))|\bBS\b(?=\s+(?:in\b|\())")),
    ("Diploma", re.compile(
        r"\bpost[\s\-]?graduate\s+diploma\b|\bpg\s+diploma\b|\bdiploma\b|\bd\.?\s?pharm(?:a)?\b\.?"
        r"|\bd\.?\s?el\.?\s?ed\b\.?|\bgnm\b|\banm\b|\bdmlt\b", _I)),
    ("Other", re.compile(r"\bI\.?T\.?I\b\.?|\bindustrial\s+training\s+institute\b")),
    ("12th", re.compile(
        r"\bclass\s*(?:xii|12)(?:th)?\b|\b12th\b|\bxii(?:th)?\b|\bh\.?\s?s\.?\s?c\b\.?|\bhigher\s+secondary\b"
        r"|\bsenior\s+secondary\b|\bsr\.?\s+secondary\b|(?<!CA\s)\bintermediate\b|\b10\s?\+\s?2\b|\bplus\s+two\b"
        r"|\bisc\b|\baissce\b|\bpre[\s\-]?university\b|\bpuc\b|\buchcha\s+madhyamik\b|\bhs\s+exam", _I)),
    ("10th", re.compile(
        r"\bclass\s*(?:x|10)(?:th)?\b|\b10th\b|\bs\.?\s?s\.?\s?c\b\.?(?!\s*(?:cgl|chsl|gd|mts|je|steno))"
        r"|\bsecondary\s+school(?:\s+certificate)?\b|\bmatriculation\b|\bmatric\b|\bhigh\s+school\b"
        r"|\bicse\b|\baisse\b|\bsslc\b|\bhslc\b|\bmadhyamik\b", _I)),
]
_LEVEL_RANK = {"10th": 1, "12th": 2, "Other": 2, "Diploma": 3, "Bachelor's": 4, "Master's": 5, "PhD": 6}

_INSTITUTION_RE = re.compile(
    r"\b(university|universiti|college|institute|institution|school|vidyalaya|vidyapee?th|vidyapith|academy|"
    r"polytechnic|mahavidyalaya|campus|iit|nit|iiit|iiser|iisc|bits|aiims|kendriya|navodaya|convent|"
    r"centre|center|faculty\s+of|gurukul)\b",
    _I,
)
_BOARD_RE = re.compile(
    r"\b(board|cbse|icse|isc|cisce|nios|wbbse|wbchse|bseb|bihar\s+board|up\s+board|state\s+board|council|"
    r"bieap|pseb|hbse|rbse|gseb|mpbse|jac)\b",
    _I,
)
_UNIVERSITY_RE = re.compile(r"\buniversit(?:y|i)\b|\bvidyapee?th\b|\bdeemed\b", _I)
_PURSUING_RE = re.compile(
    r"\b(pursuing|ongoing|currently|present|till\s+date|to\s+date|expected|appearing|in\s+progress|"
    r"thesis\s+submitted|final\s+year|perusing)\b",
    _I,
)
_YEAR_RE = re.compile(r"(?<![\d.])(19[5-9]\d|20[0-4]\d)(?![\d.%])")
_PERCENT_RE = re.compile(r"(?<![\d.])(\d{2}(?:\.\d{1,2})?)\s*(?:%|percent\b|pct\b)", _I)
_PERCENT_LABEL_RE = re.compile(r"\b(?:percentage|marks|aggregate|score)\s*(?:obtained)?\s*[:\-=]?\s*(\d{2}(?:\.\d{1,2})?)\b(?!\s*/)", _I)
_CGPA_LABEL_RE = re.compile(
    r"\b(?:c\.?\s?g\.?\s?p\.?\s?a|cpi|o?gpa|sgpa|cgpi|grade\s+point\s+average)\b\.?\s*(?:of\s*)?[:\-=]?\s*"
    r"(\d{1,2}(?:\.\d{1,3})?)(?:\s*(?:/|out\s+of)\s*(\d{1,2}(?:\.\d+)?))?",
    _I,
)
_CGPA_TRAILING_RE = re.compile(
    r"(?<![\d.])(\d{1,2}(?:\.\d{1,3})?)\s*(?:/\s*(\d{1,2}(?:\.\d+)?))?\s*(?:c\.?\s?g\.?\s?p\.?\s?a|cpi|gpa|sgpa|cgpi)\b",
    _I,
)
_OUT_OF_10_RE = re.compile(r"(?<![\d./])(\d(?:\.\d{1,3})?)\s*/\s*(10|4|4\.0|5)(?![\d.])(?!\s*/)")

_BRANCH_ABBREVIATIONS = {
    "cse": "Computer Science and Engineering", "cs": "Computer Science", "it": "Information Technology",
    "ece": "Electronics and Communication Engineering", "eee": "Electrical and Electronics Engineering",
    "ee": "Electrical Engineering", "me": "Mechanical Engineering", "mech": "Mechanical Engineering",
    "ce": "Civil Engineering", "civil": "Civil Engineering", "che": "Chemical Engineering",
    "pcm": "Science (PCM)", "pcb": "Science (PCB)", "pcmb": "Science (PCMB)", "ai": "Artificial Intelligence",
    "aiml": "Artificial Intelligence and Machine Learning", "ds": "Data Science", "ei": "Electronics and Instrumentation",
}
_FIELD_STOPWORDS = {
    "thesis", "title", "topic", "pursuing", "awarded", "submitted", "regular", "full-time", "part-time",
    "completed", "ongoing", "distance", "correspondence", "first", "second", "division", "class", "grade",
}
_STREAM_RE = re.compile(r"\b(science|commerce|arts|humanities|pcm|pcb|pcmb|vocational)\b(?:\s*\(([A-Za-z ,]+)\))?", _I)


@dataclass
class _Draft:
    level: str
    degree: str
    anchor_line: str
    lines: list[str] = field(default_factory=list)


def _find_degrees(line: str) -> list[tuple[str, re.Match[str]]]:
    """All non-overlapping degree mentions in a line, left to right."""
    hits: list[tuple[str, re.Match[str]]] = []
    taken: list[tuple[int, int]] = []
    for level, pat in _DEGREE_PATTERNS:
        for m in pat.finditer(line):
            span = m.span()
            if any(span[0] < e and s < span[1] for s, e in taken):
                continue
            hits.append((level, m))
            taken.append(span)
    return sorted(hits, key=lambda h: h[1].start())


def _is_institution_only(line: str) -> bool:
    return bool(_INSTITUTION_RE.search(line)) and not _find_degrees(line)


# ---------------------------------------------------------------------------
# Field / institution / years / score from an entry's lines
# ---------------------------------------------------------------------------

_FIELD_STOP = re.compile(
    r"\s+(?:from|at|with|under|affiliated)\b|\s*[|,;]|\s+[\-–]\s+|\s+\(?\d|\s+(?:c\.?g\.?p\.?a|cpi|gpa|percentage|marks)\b"
    r"|\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
    _I,
)


def _clean_field(raw: str) -> str | None:
    s = raw.strip(" .:-–()[]")
    s = re.sub(r"\(?\s*hons?\.?\s*\)?|\(?\s*honou?rs\s*\)?", "", s, flags=_I).strip(" .:-–()")
    s = re.sub(r"^(?:in|of|specialization|specialisation|major|stream|branch)\s*[:\-]?\s+", "", s, flags=_I)
    s = s.strip(" .:-–()")
    if not s or len(s) < 2 or len(s) > 70 or re.search(r"\d", s):
        return None
    if s.split()[0].lower() in _FIELD_STOPWORDS:
        return None
    if _INSTITUTION_RE.search(s) or _BOARD_RE.search(s) or _YEAR_RE.search(s):
        return None
    low = s.lower()
    if low in _BRANCH_ABBREVIATIONS:
        return _BRANCH_ABBREVIATIONS[low]
    if low in {"pursuing", "completed", "ongoing", "degree", "course", "regular", "distance"}:
        return None
    return s if not s.islower() else s.title()


def _field_after(line: str, m: re.Match[str]) -> str | None:
    tail = line[m.end():]
    # "(Computer Science)" or "(CSE)" right after the degree
    paren = re.match(r"\s*\(([^)]{2,60})\)", tail)
    if paren:
        inner = re.sub(r"hons?\.?|honou?rs", "", paren.group(1), flags=_I).strip(" ,.")
        if inner:
            cleaned = _clean_field(inner)
            if cleaned:
                return cleaned
        tail = tail[paren.end():]
    tail = re.sub(r"^\s*\(?\s*hons?\.?\s*\)?|^\s*honou?rs\b", "", tail, flags=_I)
    tail = re.sub(r"^\s*(?:in|of|[:\-–,]|specialization\s*[:\-]?|major\s*[:\-]?)\s*", "", tail, flags=_I)
    stop = _FIELD_STOP.search(tail)
    candidate = tail[: stop.start()] if stop else tail
    words = candidate.split()
    # Field names are capitalised words; stop at the first lower-case filler word.
    kept: list[str] = []
    for w in words:
        if w.lower() in {"and", "&", "of", "with", "in"} or w[:1].isupper() or w.lower() in _BRANCH_ABBREVIATIONS:
            kept.append(w)
        else:
            break
    while kept and kept[-1].lower() in {"and", "&", "of", "with", "in"}:
        kept.pop()
    return _clean_field(" ".join(kept)) if kept else None


def _field_from_long_form(degree_text: str) -> tuple[str, str | None]:
    """'Master's in Data Science' -> ('Master's', 'Data Science'); 'Bachelor of Science' stays whole."""
    m = re.match(r"^((?:master|bachelor)'?s?)\s+(?:degree\s+)?in\s+(.+)$", degree_text, _I)
    if m:
        return degree_text, _clean_field(m.group(2))
    return degree_text, None


def _split_segments(line: str) -> list[str]:
    parts = re.split(r"\s*\|\s*|\s*;\s*|\s+[\-–]\s+|,\s*(?=[A-Z\d])|\s+from\s+|\s+at\s+", line)
    return [p.strip(" ,.") for p in parts if p and p.strip(" ,.")]


def _institution_and_board(lines: list[str], degree_spans: list[str]) -> tuple[str | None, str | None]:
    institution = board = None
    for ln in lines:
        # "XYZ College (Affiliated to University of Calcutta)"
        aff = re.search(r"\((?:affiliated\s+to|under|of)\s+([^)]+)\)", ln, _I)
        if aff and board is None:
            board = aff.group(1).strip(" .")
            ln = ln[: aff.start()] + ln[aff.end():]
        for seg in _split_segments(ln):
            seg_clean = seg
            for d in degree_spans:
                seg_clean = seg_clean.replace(d, " ")
            seg_clean = re.sub(r"\s+", " ", seg_clean).strip(" ,.:-()")
            if not seg_clean or _YEAR_RE.fullmatch(seg_clean) or len(seg_clean) < 3:
                continue
            is_inst = bool(_INSTITUTION_RE.search(seg_clean))
            is_board = bool(_BOARD_RE.search(seg_clean))
            is_univ = bool(_UNIVERSITY_RE.search(seg_clean))
            if is_board and not re.search(r"\b(school|college|vidyalaya|institute)\b", seg_clean, _I):
                if board is None:
                    board = _strip_location(seg_clean)
                continue
            if is_inst:
                if institution is None:
                    institution = _strip_location(seg_clean)
                elif is_univ and board is None and seg_clean != institution:
                    board = _strip_location(seg_clean)
    if institution and board and institution == board:
        board = None
    if institution is None and board and _UNIVERSITY_RE.search(board) and not _BOARD_RE.search(board):
        institution = board
    if institution and board is None and _UNIVERSITY_RE.search(institution):
        board = institution
    if institution is None and lines:
        institution = _bare_institution(lines[0], degree_spans)
    return institution, board


def _bare_institution(line: str, degree_spans: list[str]) -> str | None:
    """Institution without a keyword ("B.Pharm, Jamia Hamdard, New Delhi, 2017"): the first
    capitalised piece of the degree line that is not the degree, a field, a place, a year or a score."""
    for d in degree_spans:
        line = line.replace(d, " | ")
    for seg in _split_segments(line):
        seg = re.sub(r"\s+", " ", seg).strip(" ,.:-()")
        if len(seg) < 4 or not seg[:1].isupper() or re.search(r"\d|%", seg) or _is_place(seg):
            continue
        if _looks_like_field(seg) or re.match(r"(?:in|of|with|and|from)\b", seg, _I):
            continue
        if re.search(r"\b(pursuing|completed|appearing|passed|grade|division|class|cgpa|gpa|percentage)\b", seg, _I):
            continue
        return seg
    return None


def _looks_like_field(seg: str) -> bool:
    from app.resume.taxonomy import SUBJECT_SYNONYMS

    low = seg.lower()
    if any(low in names for names in SUBJECT_SYNONYMS.values()):
        return True
    return bool(re.search(
        r"\b(engineering|science|sciences|studies|technology|arts|commerce|management|education|mathematics|"
        r"physics|chemistry|biology|economics|english|hindi|history|geography|accounting|finance|nursing|"
        r"pharmacy|medicine|surgery|law|literature|psychology|sociology|botany|zoology|statistics)\b", low))


def _strip_location(seg: str) -> str:
    """Drop a trailing place name: 'St. Xavier's College, Kolkata' -> 'St. Xavier's College'."""
    seg = re.sub(r"\s*\((?:[A-Z][a-z]+(?:,\s*)?)+\)\s*$", "", seg)  # trailing "(Kolkata)"
    while True:
        m = re.search(r",\s*([A-Za-z .]+?)\s*(?:[\-–]\s*\d{6})?\s*$", seg)
        if not m or not _is_place(m.group(1)):
            break
        seg = seg[: m.start()]
    return seg.strip(" ,.:-")


def _is_place(name: str) -> bool:
    from app.resume.taxonomy import CITY_TO_STATE
    from app.resume.personal import INDIAN_STATES

    low = name.strip(" .").lower()
    return low in CITY_TO_STATE or low in {s.lower() for s in INDIAN_STATES} or low in {"india", "remote"}


def _short_year_range(blob: str) -> tuple[int | None, int | None, bool] | None:
    """Years from ranges written with two-digit years, like "Aug'18 - May'22" or "06/18 - 05/22"."""
    from app.resume.experience import find_date_range

    rng = find_date_range(blob)
    if not rng:
        return None
    _m, start, end, current = rng
    s = int(start[:4]) if start else None
    e = int(end[:4]) if end else None
    return (s, e, current) if s or e else None


def _years_and_status(lines: list[str]) -> tuple[int | None, int | None, str | None]:
    blob = " ".join(lines)
    years = [int(y) for y in _YEAR_RE.findall(blob)]
    pursuing = bool(_PURSUING_RE.search(blob))
    start = end = None
    rng = re.search(r"(19[5-9]\d|20[0-4]\d)\s*(?:[\-–]|to|till)\s*(19[5-9]\d|20[0-4]\d|\d{2}\b(?!\s*%|\.\d)|present|current|now|till\s+date|date|ongoing)", blob, _I)
    if rng:
        start = int(rng.group(1))
        tail = rng.group(2).lower()
        if tail.isdigit():
            end = int(tail) if len(tail) == 4 else int(str(start)[:2] + tail)
            if not 0 <= end - start <= 10:
                start, end = None, (max(years) if years else None)
        else:
            pursuing = True
    elif not years and (alt := _short_year_range(blob)):
        start, end, current = alt
        pursuing = pursuing or current
    elif years:
        end = max(years)
        if len(years) >= 2:
            start = min(years)
            if start == end:
                start = None
    this_year = date.today().year
    if end is not None and end > this_year:
        pursuing = True
    status = "pursuing" if pursuing else "completed"
    return start, end, status


def _score(lines: list[str]) -> tuple[float | None, str | None, float | None]:
    blob = " ".join(lines)
    m = _CGPA_LABEL_RE.search(blob) or _CGPA_TRAILING_RE.search(blob)
    if m:
        val = float(m.group(1))
        scale = float(m.group(2)) if m.group(2) else (4.0 if val <= 4.0 and re.search(r"\bgpa\b", blob, _I) and not re.search(r"cgpa", blob, _I) else 10.0)
        if 0 < val <= scale:
            return val, "cgpa", scale
    m = _PERCENT_RE.search(blob) or _PERCENT_LABEL_RE.search(blob)
    if m:
        val = float(m.group(1))
        if 30.0 <= val <= 100.0:
            return val, "percent", None
    m = _OUT_OF_10_RE.search(blob)
    if m:
        val, scale = float(m.group(1)), float(m.group(2))
        if 0 < val <= scale:
            return val, "cgpa", scale
    return None, None, None


# ---------------------------------------------------------------------------
# Table-shaped education sections ("Qualification | Board | Year | Percentage")
# ---------------------------------------------------------------------------

_COLUMN_ROLES: list[tuple[str, re.Pattern[str]]] = [
    ("board", re.compile(r"board|universit", _I)),
    ("institution", re.compile(r"institut|school|college|name\s+of", _I)),
    ("year", re.compile(r"year|passing|session|batch|duration|period", _I)),
    ("score", re.compile(r"percent|marks|%|c?gpa|cpi|grade|score|division|result|aggregate", _I)),
    ("field", re.compile(r"subject|stream|speciali[sz]ation|discipline|branch|major", _I)),
    ("degree", re.compile(r"qualification|degree|course|exam|class|standard|program|level|education", _I)),
]


def _header_roles(line: str) -> list[str] | None:
    if "|" not in line:
        return None
    cells = [c.strip() for c in line.split("|")]
    if any(len(c) > 40 for c in cells) or _find_degrees(line) and not re.search(r"qualification|degree|course", line, _I):
        return None
    roles: list[str] = []
    for c in cells:
        role = next((r for r, pat in _COLUMN_ROLES if pat.search(c)), "other")
        roles.append(role)
    return roles if sum(r != "other" for r in roles) >= 2 and "degree" in roles else None


def _entry_from_table_row(cells: list[str], roles: list[str]) -> EducationEntry | None:
    by_role: dict[str, str] = {}
    for cell, role in zip(cells, roles):
        if role != "other" and cell and role not in by_role:
            by_role[role] = cell
    deg_cell = by_role.get("degree", cells[0] if cells else "")
    hits = _find_degrees(deg_cell)
    if not hits:
        return None
    level = max((h[0] for h in hits), key=lambda lv: _LEVEL_RANK[lv])
    degree_text = " ".join(h[1].group(0).strip() for h in hits).strip()
    field_val = _clean_field(by_role["field"]) if by_role.get("field") else _field_after(deg_cell, hits[-1][1])
    if field_val is None and level in ("10th", "12th"):
        sm = _STREAM_RE.search(deg_cell)
        field_val = _stream_name(sm) if sm else None
    start, end, status = _years_and_status([by_role.get("year", ""), deg_cell])
    score_cell = by_role.get("score", "")
    score, stype, scale = _score([score_cell])
    if score is None and re.fullmatch(r"\d{2}(?:\.\d{1,2})?", score_cell.strip()):
        score, stype = float(score_cell), "percent"
    elif score is None and re.fullmatch(r"\d(?:\.\d{1,3})?", score_cell.strip()):
        score, stype, scale = float(score_cell), "cgpa", 10.0
    inst = _strip_location(by_role["institution"]) if by_role.get("institution") else None
    board = _strip_location(by_role["board"]) if by_role.get("board") else None
    # A "Board/University" column often holds a college name for degree rows.
    if board and inst is None and not (_BOARD_RE.search(board) or _UNIVERSITY_RE.search(board)) and _INSTITUTION_RE.search(board):
        inst, board = board, None
    return EducationEntry(
        level=level, degree=_tidy_degree(degree_text, level), field=field_val, institution=inst,
        university_or_board=board, start_year=start, end_year=end, status=status,
        score=score, score_type=stype, score_scale=scale,
    )


def _stream_name(m: re.Match[str]) -> str:
    base = m.group(1).lower()
    if base in _BRANCH_ABBREVIATIONS:
        return _BRANCH_ABBREVIATIONS[base]
    name = base.title()
    return f"{name} ({m.group(2).strip()})" if m.group(2) else name


def _tidy_degree(text: str, level: str) -> str:
    t = re.sub(r"\s+", " ", text).strip(" ,;:-")
    if level in ("10th", "12th"):
        return {"10th": "Class 10", "12th": "Class 12"}[level] if re.fullmatch(r"(?i)(class\s*)?(x|xii|10th|12th|10|12)", t) else t
    return t


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def _section_lines(sections: Sections) -> tuple[list[str], bool]:
    if sections.has("education"):
        return sections.get("education"), True
    # No education heading: use every line that mentions a degree (outside experience/projects).
    skip = set(sections.get("experience")) | set(sections.get("projects")) | set(sections.get("certifications"))
    return [ln for ln in sections.all_lines if ln not in skip and _find_degrees(ln)], False


def extract_education(sections: Sections) -> list[EducationEntry]:
    lines, has_section = _section_lines(sections)
    entries: list[EducationEntry] = []

    # 1. Table layout
    roles: list[str] | None = None
    free_lines: list[str] = []
    for ln in lines:
        hr = _header_roles(ln)
        if hr:
            roles = hr
            continue
        if roles and "|" in ln:
            cells = [c.strip() for c in ln.split("|")]
            if abs(len(cells) - len(roles)) <= 1:
                entry = _entry_from_table_row(cells + [""] * (len(roles) - len(cells)), roles)
                if entry:
                    entries.append(entry)
                    continue
        free_lines.append(ln)

    # 2. Free-text layout: anchor each entry on a line that names a degree.
    drafts: list[_Draft] = []
    pending: list[str] = []  # lines seen before the next degree line
    institution_first = bool(free_lines) and not _find_degrees(free_lines[0]) and _is_institution_only(free_lines[0])
    for ln in free_lines:
        hits = _find_degrees(ln)
        if hits:
            level = max((h[0] for h in hits), key=lambda lv: _LEVEL_RANK[lv])
            degree_text = " ".join(h[1].group(0).strip() for h in hits)
            draft = _Draft(level=level, degree=degree_text, anchor_line=ln, lines=[ln])
            if institution_first:
                draft.lines = pending + draft.lines
            elif pending and drafts:
                drafts[-1].lines.extend(pending)
            pending = []
            drafts.append(draft)
            continue
        if not has_section:
            continue
        if institution_first and _is_institution_only(ln):
            pending.append(ln)
        elif drafts:
            drafts[-1].lines.append(ln)
        else:
            pending.append(ln)
    if pending and drafts and not institution_first:
        drafts[-1].lines.extend(pending)

    for d in drafts:
        entries.append(_entry_from_draft(d))

    return _dedupe(entries)


def _entry_from_draft(d: _Draft) -> EducationEntry:
    hits = _find_degrees(d.anchor_line)
    degree_spans = [h[1].group(0) for h in hits]
    degree_text, long_field = _field_from_long_form(d.degree.strip())
    field_val = long_field or (_field_after(d.anchor_line, hits[-1][1]) if hits else None)
    specialization = None
    for ln in d.lines:
        m = re.search(r"\b(specializ|specialis|major|stream|subject|branch|discipline)\w*\s*(?:in\s+)?[:\-]?\s+([^|,;]+)", ln, _I)
        if not m or (m.group(1).lower() not in ("specializ", "specialis") and not re.search(r"[:\-]", ln[m.start():m.start(2)])):
            continue
        value = _clean_field(m.group(2))
        if field_val is None:
            field_val = value
        elif m.group(1).lower().startswith("speciali") and value and value != field_val:
            specialization = value
        break
    if field_val is None and d.level in ("10th", "12th"):
        sm = _STREAM_RE.search(d.anchor_line)
        field_val = _stream_name(sm) if sm else None
    institution, board = _institution_and_board(d.lines, degree_spans)
    start, end, status = _years_and_status(d.lines)
    if d.level == "PhD" and re.search(r"\b(awarded|completed|conferred)\b", " ".join(d.lines), _I):
        status = "completed"
    score, stype, scale = _score(d.lines)
    return EducationEntry(
        level=d.level, degree=_tidy_degree(degree_text, d.level), field=field_val, specialization=specialization,
        institution=institution,
        university_or_board=board, start_year=start, end_year=end, status=status,
        score=score, score_type=stype, score_scale=scale,
    )


def _dedupe(entries: list[EducationEntry]) -> list[EducationEntry]:
    out: list[EducationEntry] = []
    for e in entries:
        dup = next(
            (o for o in out if o.level == e.level and (o.degree or "").lower() == (e.degree or "").lower()
             and (o.end_year == e.end_year or None in (o.end_year, e.end_year))),
            None,
        )
        if dup is None:
            out.append(e)
            continue
        # keep the richer one, fill gaps from the other
        for name, value in e.model_dump().items():
            if getattr(dup, name) in (None, "") and value not in (None, ""):
                setattr(dup, name, value)
    return out
