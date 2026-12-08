"""CV / Resume parser (.pdf, .docx, .txt, .md) producing structured ProfileWhoIAm."""

from __future__ import annotations

import io
import os
import re
from datetime import date

from app.ai.post_extractor import normalize_date_str
from app.ai.provider import get_provider
from app.schemas import ProfileWhoIAm

_DEGREE_RANK: dict[str, int] = {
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

_CV_DEGREE_PATTERNS: list[tuple[str, str]] = [
    ("Ph.D.", r"\b(?:ph\.?\s*d\.?|doctor\s+of\s+philosophy|doctorate)\b"),
    ("M.E./M.Tech.", r"\b(?:m\.?\s*tech\.?|m\.?\s*e\.?(?![a-z])|master\s+of\s+(?:technology|engineering))\b"),
    ("M.Sc.", r"\b(?:m\.?\s*sc\.?|master\s+of\s+science)\b"),
    ("MCA", r"\b(?:m\.?\s*c\.?\s*a\.?|master\s+of\s+computer\s+applications?)\b"),
    ("MBA", r"\b(?:m\.?\s*b\.?\s*a\.?|master\s+of\s+business\s+administration|pgdm)\b"),
    ("M.A.", r"\b(?:m\.?\s*a\.?(?![a-z])|master\s+of\s+arts)\b"),
    ("M.Com.", r"\b(?:m\.?\s*com\.?|master\s+of\s+commerce)\b"),
    ("B.E./B.Tech.", r"\b(?:b\.?\s*tech\.?|b\.?\s*e\.?(?![a-z])|bachelor\s+of\s+(?:technology|engineering))\b"),
    ("B.Sc.", r"\b(?:b\.?\s*sc\.?|bachelor\s+of\s+science)\b"),
    ("BCA", r"\b(?:b\.?\s*c\.?\s*a\.?|bachelor\s+of\s+computer\s+applications?)\b"),
    ("BBA", r"\b(?:b\.?\s*b\.?\s*a\.?|bachelor\s+of\s+business\s+administration)\b"),
    ("LL.B.", r"\b(?:ll\.?\s*b\.?|bachelor\s+of\s+laws?)\b"),
    ("B.A.", r"\b(?:b\.?\s*a\.?(?![a-z])|bachelor\s+of\s+arts)\b"),
    ("B.Com.", r"\b(?:b\.?\s*com\.?|bachelor\s+of\s+commerce)\b"),
    ("Diploma", r"\b(?:diploma\s+in|polytechnic\s+diploma)\b"),
    ("ITI", r"\b(?:i\.?\s*t\.?\s*i\.?(?![a-z])|industrial\s+training\s+institute)\b"),
    ("12th", r"\b(?:10\s*\+\s*2|12th|class\s+xii|senior\s+secondary|higher\s+secondary|intermediate)\b"),
    ("10th", r"\b(?:10th|class\s+x\b|matriculation|secondary\s+school)\b"),
]

_CV_SUBJECT_PATTERNS: list[tuple[str, str]] = [
    ("Applied Mathematics", r"\bapplied\s+mathematics\b"),
    ("Mathematical Sciences", r"\bmathematical\s+sciences?\b"),
    ("Mathematics", r"\b(?:mathematics|maths)\b"),
    ("Statistics", r"\bstatistics\b"),
    ("Data Science", r"\bdata\s+science\b"),
    ("Operations Research", r"\boperations\s+research\b"),
    ("Computer Science", r"\b(?:computer\s+science(?:\s*(?:&|and)\s*engineering)?|computer\s+applications?)\b"),
    ("Information Technology", r"\binformation\s+technology\b"),
    ("Physics", r"\bphysics\b"),
    ("Chemistry", r"\bchemistry\b"),
    ("Electronics", r"\belectronics\b"),
    ("Electrical Engineering", r"\belectrical\s+engineering\b"),
    ("Mechanical Engineering", r"\bmechanical\s+engineering\b"),
    ("Civil Engineering", r"\bcivil\s+engineering\b"),
    ("Life Sciences", r"\blife\s+sciences?\b"),
    ("Biotechnology", r"\bbiotechnology\b"),
    ("Economics", r"\beconomics\b"),
    ("Commerce", r"\bcommerce\b"),
    ("Library Science", r"\blibrary\s+(?:and\s+information\s+)?science\b"),
    ("English", r"\b(?:b\.?a\.?|m\.?a\.?|degree)\s+(?:in\s+)?english\b"),
    ("Hindi", r"\b(?:b\.?a\.?|m\.?a\.?|degree)\s+(?:in\s+)?hindi\b"),
]

_SKILL_CATALOG: list[tuple[str, str]] = [
    ("Python", r"\bpython\b"),
    ("MATLAB", r"\bmatlab\b"),
    ("LaTeX", r"\blatex\b"),
    ("R", r"\br\s+(?:programming|language|studio)\b|\b(?:python|matlab)\s*,\s*r\b"),
    ("SQL", r"\bsql\b"),
    ("C++", r"\bc\+\+"),
    ("C", r"\bc\s+programming\b"),
    ("Java", r"\bjava\b"),
    ("Machine Learning", r"\bmachine\s+learning\b"),
    ("Data Analysis", r"\bdata\s+analysis\b"),
    ("Numerical Methods", r"\bnumerical\s+(?:methods|analysis)\b"),
    ("SageMath", r"\bsagemath\b"),
    ("Mathematica", r"\bmathematica\b"),
    ("MS Office", r"\b(?:ms\s+office|microsoft\s+office|excel|word\s+processing)\b"),
    ("Linear Algebra", r"\blinear\s+algebra\b"),
    ("Differential Equations", r"\bdifferential\s+equations?\b"),
]


def choose_highest_degree(degrees: list[str], fallback: str = "Bachelor's") -> str:
    """Return the highest-ranked degree from a list of canonical degree names."""
    if not degrees:
        return fallback
    return max(degrees, key=lambda d: _DEGREE_RANK.get(d, 0))


def _compute_age_from_iso_dob(iso_dob: str, today: date | None = None) -> int | None:
    try:
        dob_date = date.fromisoformat(iso_dob)
    except ValueError:
        return None
    ref = today or date.today()
    years = ref.year - dob_date.year - ((ref.month, ref.day) < (dob_date.month, dob_date.day))
    return years if 14 <= years <= 85 else None


def extract_text_from_cv_bytes(filename: str, content: bytes) -> str:
    """Extract plain text from ``.pdf``, ``.docx``, ``.txt``, or ``.md`` CV bytes."""
    if not content:
        return ""

    ext = os.path.splitext((filename or "").lower())[1]

    if ext == ".pdf" or content[:4] == b"%PDF":
        try:
            import pymupdf as fitz
        except ImportError:  # pragma: no cover
            import fitz  # type: ignore[no-redef]

        doc = fitz.open(stream=content, filetype="pdf")
        try:
            pages = [page.get_text("text") for page in doc]
        finally:
            doc.close()
        return "\n".join(pages).strip()

    if ext == ".docx":
        import docx  # python-docx

        document = docx.Document(io.BytesIO(content))
        chunks: list[str] = []
        for para in document.paragraphs:
            if para.text.strip():
                chunks.append(para.text.strip())
        for table in document.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    # Deduplicate merged adjacent cells in python-docx
                    dedup_cells: list[str] = []
                    for cell_text in cells:
                        if not dedup_cells or dedup_cells[-1] != cell_text:
                            dedup_cells.append(cell_text)
                    chunks.append(" | ".join(dedup_cells))
        return "\n".join(chunks).strip()

    # Plain text / Markdown / fallback
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return content.decode(enc).strip()
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace").strip()


def _has_completed_phd(text: str) -> bool:
    """Detect whether candidate has an awarded/completed Ph.D. (ignoring negated/pursuing mentions)."""
    negated = re.compile(
        r"\b(?:no\s+ph\.?\s*d|without\s+ph\.?\s*d|non[\-\s]*ph\.?\s*d|"
        r"ph\.?\s*d\.?\s*[:\-]?\s*(?:no|none|nil|false|not\s+applicable|n/?a)|"
        r"pursuing\s+ph\.?\s*d|aspiring\s+(?:for\s+)?ph\.?\s*d|seeking\s+ph\.?\s*d|"
        r"ph\.?\s*d\.?\s*\(\s*(?:pursuing|ongoing|enrolled)\s*\))",
        flags=re.IGNORECASE,
    )
    scrubbed = negated.sub("", text)
    return bool(re.search(r"\b(?:ph\.?\s*d\.?|doctor\s+of\s+philosophy|doctorate)\b", scrubbed, flags=re.IGNORECASE))


def _extract_cv_marks(text: str, highest_degree: str) -> float | None:
    """Extract percentage marks (preferring the line mentioning ``highest_degree``)."""
    deg_token = re.escape(highest_degree.rstrip("."))
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # 1. Look for % on lines mentioning the highest degree
    for ln in lines:
        if re.search(deg_token, ln, flags=re.IGNORECASE):
            m_pct = re.search(r"(\d{2}(?:\.\d+)?)\s*%", ln)
            if m_pct:
                val = float(m_pct.group(1))
                if 35.0 <= val <= 100.0:
                    return val
            m_cgpa = re.search(r"(?:cgpa|cpi|gpa)\s*[:\-=]?\s*(\d(?:\.\d+)?)(?:\s*/\s*10)?\b", ln, re.IGNORECASE)
            if m_cgpa:
                cgpa = float(m_cgpa.group(1))
                if 4.0 <= cgpa <= 10.0:
                    return round(min(cgpa * 9.5, 100.0), 1)

    # 2. General explicit marks / percentage lines
    for ln in lines:
        m_labeled = re.search(r"(?:marks|percentage|aggregate|score)\s*[:\-=]?\s*(\d{2}(?:\.\d+)?)\s*%?", ln, re.IGNORECASE)
        if m_labeled:
            val = float(m_labeled.group(1))
            if 35.0 <= val <= 100.0:
                return val

    for m_any in re.finditer(r"(\d{2}(?:\.\d+)?)\s*%", text):
        val = float(m_any.group(1))
        if 35.0 <= val <= 100.0:
            return val

    m_cgpa_any = re.search(r"(?:cgpa|cpi)\s*[:\-=]?\s*(\d(?:\.\d+)?)(?:\s*/\s*10)?\b", text, re.IGNORECASE)
    if m_cgpa_any:
        cgpa = float(m_cgpa_any.group(1))
        if 4.0 <= cgpa <= 10.0:
            return round(min(cgpa * 9.5, 100.0), 1)

    return None


def _extract_cv_exams(text: str) -> list[str]:
    neg_scrubbed = re.sub(
        r"\b(?:not\s+qualified|no|without|appearing\s+for|preparing\s+for)\s+(?:csir[\-\s]*ugc\s*)?(?:net|gate|set|jrf)\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    exams: list[str] = []
    if re.search(r"\b(?:CSIR[\-\s]*UGC[\-\s]*NET|CSIR[\-\s]*NET|UGC[\-\s]*NET|NET)\b", neg_scrubbed):
        exams.append("NET")
    elif re.search(r"\b(?:csir|ugc)[\-\s]*net\b", neg_scrubbed, re.IGNORECASE):
        exams.append("NET")

    if re.search(r"\bGATE\b", neg_scrubbed) or re.search(r"\bgate\s+(?:qualified|score|20\d{2}|air|rank)\b", neg_scrubbed, re.IGNORECASE):
        exams.append("GATE")

    if re.search(r"\b(?:SLET|SET)\b", neg_scrubbed):
        exams.append("SET")

    if re.search(r"\bJRF\b", neg_scrubbed) or re.search(r"\bjunior\s+research\s+fellowship\b", neg_scrubbed, re.IGNORECASE):
        exams.append("JRF")
        if "NET" not in exams:
            exams.insert(0, "NET")

    return exams


def _extract_cv_experience(text: str) -> float:
    if re.search(r"\b(?:fresher|0\s+years?\s+(?:of\s+)?experience|experience\s*[:\-]\s*(?:nil|none|0|fresher))\b", text, re.IGNORECASE):
        return 0.0

    patterns = [
        r"(?:total\s+|work\s+|professional\s+|teaching\s+|research\s+)?experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)",
        r"\b(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:work\s+|professional\s+|teaching\s+|research\s+|relevant\s+)?experience\b",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = float(m.group(1))
            if 0.0 <= val <= 45.0:
                return val

    months_m = re.search(r"experience\s*[:\-]?\s*(\d{1,2})\s*months?\b|\b(\d{1,2})\s*months?\s+(?:of\s+)?experience\b", text, re.IGNORECASE)
    if months_m:
        m_val = int(months_m.group(1) or months_m.group(2))
        return round(m_val / 12.0, 2)

    return 0.0


def _extract_cv_category_and_pwbd(text: str) -> tuple[str, bool]:
    category = "UR"
    m_cat = re.search(
        r"\bcategory\s*[:\-]\s*(UR|Unreserved|General|GEN|OBC(?:\-NCL)?|SC|ST|EWS)\b",
        text,
        flags=re.IGNORECASE,
    )
    if m_cat:
        raw = m_cat.group(1).upper()
        if raw in {"UR", "UNRESERVED", "GENERAL", "GEN"}:
            category = "UR"
        elif raw.startswith("OBC"):
            category = "OBC"
        else:
            category = raw

    is_pwbd = False
    if re.search(r"\b(?:pwbd|pwd|benchmark\s+disability)\s*[:\-]?\s*(?:yes|true|applicable|\d{2}%)\b", text, re.IGNORECASE):
        is_pwbd = True

    return category, is_pwbd


def _parse_cv_deterministic(text: str) -> ProfileWhoIAm:
    has_phd = _has_completed_phd(text)

    degrees: list[str] = []
    for canonical, pat in _CV_DEGREE_PATTERNS:
        if canonical == "Ph.D." and not has_phd:
            continue
        if re.search(pat, text, flags=re.IGNORECASE):
            if canonical not in degrees:
                degrees.append(canonical)

    # Sort degrees chronologically from lower to higher rank
    degrees.sort(key=lambda d: _DEGREE_RANK.get(d, 0))
    highest_degree = choose_highest_degree(degrees, fallback="Bachelor's" if not degrees else degrees[-1])

    subjects: list[str] = []
    for canonical_subj, pat in _CV_SUBJECT_PATTERNS:
        if re.search(pat, text, flags=re.IGNORECASE):
            if canonical_subj not in subjects:
                subjects.append(canonical_subj)

    marks = _extract_cv_marks(text, highest_degree)
    exams = _extract_cv_exams(text)
    exp_years = _extract_cv_experience(text)

    dob: str | None = None
    m_dob = re.search(
        r"(?:date\s+of\s+birth|d\.?\s*o\.?\s*b\.?)\s*[:\-]\s*([0-9A-Za-z\s,\-/.]{6,25})",
        text,
        flags=re.IGNORECASE,
    )
    if m_dob:
        norm = normalize_date_str(m_dob.group(1).splitlines()[0])
        if norm and re.match(r"^\d{4}-\d{2}-\d{2}$", norm):
            dob = norm

    age_years: int | None = None
    if dob:
        age_years = _compute_age_from_iso_dob(dob)
    if age_years is None:
        m_age = re.search(r"\bage\s*[:\-]\s*(\d{2})\s*(?:years?|yrs?)?\b|\b(\d{2})\s*years?\s+old\b", text, re.IGNORECASE)
        if m_age:
            val = int(m_age.group(1) or m_age.group(2))
            if 16 <= val <= 75:
                age_years = val

    category, is_pwbd = _extract_cv_category_and_pwbd(text)

    skills: list[str] = []
    for skill_name, pat in _SKILL_CATALOG:
        if re.search(pat, text, flags=re.IGNORECASE):
            skills.append(skill_name)

    return ProfileWhoIAm(
        highest_degree=highest_degree if degrees else "",
        degrees=degrees,
        subjects=subjects,
        marks_percent=marks,
        exams=exams,
        has_phd=has_phd,
        experience_years=exp_years,
        dob=dob,
        age_years=age_years,
        category=category,
        is_pwbd=is_pwbd,
        skills=skills,
    )


def parse_cv_text(text: str, api_key: str | None = None) -> ProfileWhoIAm:
    """Parse extracted CV text into a structured ``ProfileWhoIAm``."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ProfileWhoIAm(
            highest_degree="",
            degrees=[],
            subjects=[],
            marks_percent=None,
            exams=[],
            has_phd=False,
            experience_years=0.0,
            dob=None,
            age_years=None,
            category="UR",
            is_pwbd=False,
            skills=[],
        )

    provider = get_provider(api_key=api_key)
    if provider.is_configured:
        system_instruction = (
            "Extract the candidate's factual academic & recruitment eligibility profile from this CV/Resume. "
            "Use canonical degree tags: '10th', '12th', 'ITI', 'Diploma', 'B.Sc.', 'B.A.', 'B.Com.', "
            "'B.E./B.Tech.', 'BCA', 'BBA', 'LL.B.', 'M.Sc.', 'M.A.', 'M.Com.', 'M.E./M.Tech.', 'MCA', 'MBA', 'Ph.D.'. "
            "Use canonical exam tags: 'NET', 'GATE', 'SET', 'JRF'. "
            "Set has_phd=true ONLY if Ph.D. is completed/awarded (false if pursuing or not held). "
            "Normalize dob to YYYY-MM-DD if present; category must be one of UR, OBC, SC, ST, EWS."
        )
        raw = provider.generate_json(
            prompt=f"--- CANDIDATE CV ---\n{cleaned[:30000]}",
            response_schema=ProfileWhoIAm,
            system_instruction=system_instruction,
            temperature=0.0,
        )
        if raw is not None:
            prof = raw if isinstance(raw, ProfileWhoIAm) else ProfileWhoIAm.model_validate(raw)
            if prof.dob:
                prof.dob = normalize_date_str(prof.dob)
                if prof.age_years is None and prof.dob:
                    prof.age_years = _compute_age_from_iso_dob(prof.dob)
            if prof.degrees and not prof.highest_degree:
                prof.highest_degree = choose_highest_degree(prof.degrees)
            return prof

    return _parse_cv_deterministic(cleaned)


def parse_cv_bytes(
    filename: str,
    content: bytes,
    api_key: str | None = None,
) -> ProfileWhoIAm:
    """Extract text from ``.pdf``, ``.docx``, or ``.txt``/``.md`` CV bytes and parse ``ProfileWhoIAm``."""
    text = extract_text_from_cv_bytes(filename=filename, content=content)
    return parse_cv_text(text=text, api_key=api_key)
