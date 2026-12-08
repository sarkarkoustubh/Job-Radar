"""Rule-based extraction of exams, certifications, skills and languages."""

from __future__ import annotations

import re

from app.resume.models import LanguageSkill, CertificationEntry, ExamEntry
from app.resume.sections import Sections

_I = re.IGNORECASE

# Canonical exam name -> pattern. Upper-case-only abbreviations avoid ordinary words ("set", "cat").
_EXAMS: list[tuple[str, re.Pattern[str]]] = [
    ("CSIR-UGC NET JRF", re.compile(r"\bCSIR[\s\-]*(?:UGC[\s\-]*)?NET[\s\-(]*(?:with\s+)?JRF\b", _I)),
    ("CSIR-UGC NET", re.compile(r"\bCSIR[\s\-]*(?:UGC[\s\-]*)?NET\b", _I)),
    ("UGC NET JRF", re.compile(r"\bUGC[\s\-]*NET[\s\-(]*(?:with\s+)?JRF\b", _I)),
    ("UGC NET", re.compile(r"\bUGC[\s\-]*NET\b", _I)),
    ("NET", re.compile(r"(?<![.\w])NET\b(?!\s*(?:framework|core|developer))")),
    ("JRF", re.compile(r"\bJRF\b(?=.*\b(?:qualified|cleared|awarded|exam|csir|ugc|fellowship)\b)", _I)),
    ("GATE", re.compile(r"\bGATE\b")),
    ("SET", re.compile(r"\b(?:WB|TN|K|MH|AP|TS|KL)?[\s\-]?SLET\b|\b(?:WB|TN|K|MH|AP|TS|KL|M)?[\s\-]?SET\b(?!\s*[-:]?\s*(?:up|theory))")),
    ("JEST", re.compile(r"\bJEST\b")),
    ("IIT JAM", re.compile(r"\b(?:IIT[\s\-]*)?JAM\b")),
    ("CTET", re.compile(r"\bCTET\b")),
    ("TET", re.compile(r"\b(?:[A-Z]{1,4}[\s\-]?)?TET\b(?<!CTET)")),
    ("NEET PG", re.compile(r"\bNEET[\s\-]*PG\b", _I)),
    ("NEET", re.compile(r"\bNEET(?:[\s\-]*UG)?\b")),
    ("JEE Advanced", re.compile(r"\bJEE[\s\-]*Adv(?:anced)?\b", _I)),
    ("JEE Main", re.compile(r"\bJEE(?:[\s\-]*Mains?)?\b")),
    ("GPAT", re.compile(r"\bGPAT\b")),
    ("AIBE", re.compile(r"\bAIBE\b|\ball\s+india\s+bar\s+exam(?:ination)?\b", _I)),
    ("CLAT", re.compile(r"\bCLAT\b")),
    ("CAT", re.compile(r"\bCAT\b(?:\s*\d{4}|\s*[-:]?\s*\d{2}(?:\.\d+)?\s*(?:%ile|percentile))?")),
    ("XAT", re.compile(r"\bXAT\b")),
    ("MAT", re.compile(r"\bMAT\b")),
    ("GMAT", re.compile(r"\bGMAT\b")),
    ("GRE", re.compile(r"\bGRE\b")),
    ("TOEFL", re.compile(r"\bTOEFL\b")),
    ("IELTS", re.compile(r"\bIELTS\b")),
    ("UPSC CSE", re.compile(r"\bUPSC\b|\bcivil\s+services\s+exam", _I)),
    ("SSC CGL", re.compile(r"\bSSC[\s\-]*CGL\b", _I)),
    ("IBPS PO", re.compile(r"\bIBPS[\s\-]*PO\b", _I)),
    ("NCLEX", re.compile(r"\bNCLEX(?:[\s\-]*RN)?\b")),
    ("USMLE", re.compile(r"\bUSMLE\b")),
    ("FMGE", re.compile(r"\bFMGE\b")),
    ("ICAR NET", re.compile(r"\bASRB[\s\-]*NET\b|\bICAR[\s\-]*NET\b", _I)),
    ("NATA", re.compile(r"\bNATA\b")),
    ("CEED", re.compile(r"\bCEED\b")),
]
_EXAM_PRIORITY_DROPS = {
    "CSIR-UGC NET JRF": {"CSIR-UGC NET", "NET", "JRF", "UGC NET", "UGC NET JRF"},
    "CSIR-UGC NET": {"NET", "UGC NET"},
    "UGC NET JRF": {"UGC NET", "NET", "JRF"},
    "UGC NET": {"NET"},
    "NEET PG": {"NEET"},
    "JEE Advanced": {"JEE Main"},
}
_NEGATED_EXAM = re.compile(
    r"\b(?:not\s+(?:yet\s+)?(?:qualified|cleared|appeared)|preparing\s+for|appearing\s+(?:for|in)|"
    r"aspiring|planning\s+to|will\s+appear|to\s+appear|awaiting)\b",
    _I,
)
_EXAM_CONTEXT = re.compile(
    r"\b(qualified|cleared|passed|score|scored|rank|air|percentile|%ile|exam|examination|valid|"
    r"certificate|fellowship|19\d{2}|20\d{2})\b",
    _I,
)


def _rank_or_score(line: str) -> str | None:
    m = re.search(
        r"\b(AIR\s*[:\-]?\s*\d+|all\s+india\s+rank\s*[:\-]?\s*\d+|rank\s*[:\-]?\s*\d+|"
        r"\d{1,3}(?:\.\d+)?\s*(?:percentile|%ile)|percentile\s*[:\-]?\s*\d{1,3}(?:\.\d+)?|"
        r"score\s*[:\-]?\s*\d+(?:\.\d+)?(?:\s*/\s*\d+)?|band\s*[:\-]?\s*\d(?:\.\d)?|"
        r"\d+(?:\.\d+)?\s*/\s*(?:100|120|340|800|9|990|1000)\b)",
        line,
        _I,
    )
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None


def extract_exams(sections: Sections) -> list[ExamEntry]:
    in_section = sections.get("exams")
    # Exams are also often listed under achievements, education or summary.
    other = [ln for name in ("achievements", "education", "summary", "certifications") for ln in sections.get(name)]
    other += sections.header
    skills = set(sections.get("skills"))
    found: dict[str, ExamEntry] = {}

    def add(name: str, line: str) -> None:
        yr = re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", line)
        entry = found.get(name) or ExamEntry(name=name)
        entry.year = entry.year or (int(yr[0]) if yr else None)
        entry.score_or_rank = entry.score_or_rank or _rank_or_score(line)
        found[name] = entry

    for ln in in_section + other:
        if ln in skills or _NEGATED_EXAM.search(ln):
            continue
        hits = [name for name, pat in _EXAMS if pat.search(ln)]
        for drop_from, drops in _EXAM_PRIORITY_DROPS.items():
            if drop_from in hits:
                hits = [h for h in hits if h not in drops]
        if not hits:
            continue
        if ln not in in_section and not _EXAM_CONTEXT.search(ln):
            continue  # bare mention outside an exams section ("GATE coaching")
        for name in hits:
            add(name, ln)

    # Lines under an explicit exams heading are exams even if we do not know the name.
    for ln in in_section:
        if _NEGATED_EXAM.search(ln) or any(pat.search(ln) for _n, pat in _EXAMS):
            continue
        name = re.split(r"\s*[|,:(\-–]\s*|\s+(?:qualified|cleared|in|with)\b", ln.lstrip("- "), maxsplit=1, flags=_I)[0]
        name = name.strip(" .")
        if 2 <= len(name) <= 60 and not re.fullmatch(r"[\d\s.%/]+", name):
            add(name, ln)
    return list(found.values())


# --- certifications ---------------------------------------------------------

_ISSUERS = (
    "Coursera", "Udemy", "edX", "NPTEL", "SWAYAM", "Google", "Microsoft", "AWS", "Amazon Web Services",
    "IBM", "Oracle", "Cisco", "Infosys Springboard", "LinkedIn Learning", "Simplilearn", "Great Learning",
    "HackerRank", "Meta", "Salesforce", "NIELIT", "Red Hat", "CompTIA", "PMI", "Scrum Alliance", "ICAI",
    "NSDC", "Skill India", "Spoken Tutorial", "IIT Bombay", "Tally", "Adobe", "Autodesk", "HubSpot",
    "Internshala", "Udacity", "DataCamp", "freeCodeCamp", "Kaggle", "ISRO", "IIRS",
)


def extract_certifications(sections: Sections) -> list[CertificationEntry]:
    out: list[CertificationEntry] = []
    for ln in sections.get("certifications"):
        raw = ln.lstrip("- ").strip()
        if len(raw) < 3 or len(raw) > 200:
            continue
        year_m = re.findall(r"(?<!\d)((?:19|20)\d{2})(?!\d)", raw)
        issuer = None
        m = re.search(r"\b(?:by|from|issued\s+by|offered\s+by|via|conducted\s+by|awarded\s+by)\s+([A-Z][\w&.\- ]{1,40}?)(?=\s*[,|()\-–]|\s+(?:19|20)\d{2}|$)", raw)
        if m:
            issuer = m.group(1).strip(" .")
        if issuer is None:
            issuer = next((i for i in _ISSUERS if re.search(rf"\b{re.escape(i)}\b", raw, _I)), None)
        name = re.split(r"\s+[\-–|]\s+|\s*\|\s*|\s+(?:by|from|issued\s+by|offered\s+by|via)\s+|\s*\(", raw, maxsplit=1)[0]
        name = re.sub(r"[,\s]*(?:19|20)\d{2}\s*$", "", name).strip(" ,.:")
        if issuer and name.lower() == issuer.lower():
            name = raw.split("|")[0].strip()
        if name and len(name) >= 3:
            out.append(CertificationEntry(name=name, issuer=issuer, year=int(year_m[-1]) if year_m else None))
    return out


# --- skills -----------------------------------------------------------------

_KNOWN_SKILLS: tuple[str, ...] = (
    "Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "Go", "Rust", "Kotlin", "Swift", "PHP",
    "Ruby", "R", "MATLAB", "SQL", "MySQL", "PostgreSQL", "MongoDB", "HTML", "CSS", "React", "Angular",
    "Vue", "Node.js", "Django", "Flask", "Spring Boot", "Docker", "Kubernetes", "AWS", "Azure", "GCP",
    "Git", "Linux", "Excel", "MS Office", "MS Word", "PowerPoint", "Tally", "SAP", "Power BI", "Tableau",
    "Machine Learning", "Deep Learning", "Data Analysis", "Statistics", "LaTeX", "SPSS", "Stata",
    "AutoCAD", "SolidWorks", "CATIA", "ANSYS", "Photoshop", "Illustrator", "Figma", "Canva", "GST",
    "Accounting", "Teaching", "Communication", "Leadership", "Mathematica", "Origin", "Arduino",
    "Embedded C", "Verilog", "VHDL", "PLC", "Revit", "STAAD Pro", "Primavera", "Selenium", "Jira",
)
_SKILL_LABEL = re.compile(r"^\s*([A-Za-z][A-Za-z /&+\-]{1,40}?)\s*[:\-–]\s+(?=\S)")


def _split_skill_line(line: str) -> list[str]:
    s = line.lstrip("- ").strip()
    # "Programming Languages: Python, Java" -> drop the category label
    m = _SKILL_LABEL.match(s)
    if m and ("," in s or "|" in s or len(m.group(1).split()) <= 4):
        s = s[m.end():]
    parts = re.split(r"\s*[,;|•·]\s*|\s+/\s+|\s{2,}", s)
    out: list[str] = []
    for p in parts:
        p = re.sub(r"\((?:basic|intermediate|advanced|expert|beginner|proficient)\)", "", p, flags=_I)
        p = re.sub(r"^\s*(?:and|&)\s+", "", p, flags=_I).strip(" .:-")
        if not p or len(p) > 40 or len(p.split()) > 5:
            continue
        if re.fullmatch(r"[\d\s.%/]+", p):
            continue
        out.append(p)
    return out


def extract_skills(sections: Sections, text: str) -> list[str]:
    skills: list[str] = []
    seen: set[str] = set()

    def add(s: str) -> None:
        key = s.lower()
        if key not in seen:
            seen.add(key)
            skills.append(s)

    for ln in sections.get("skills"):
        if re.match(r"^\s*-?\s*languages?\s*(?:known|spoken)?\s*[:\-]", ln, _I) and _human_languages(ln):
            continue  # spoken languages: handled by extract_languages ("Languages: C++, Python" is a skill line)
        for s in _split_skill_line(ln):
            add(s)
    if skills:
        return skills
    # No skills section: fall back to well-known skill names anywhere in the text.
    for name in _KNOWN_SKILLS:
        pat = rf"(?<![\w.+#]){re.escape(name)}(?![\w+#])"
        flags = 0 if len(name) <= 3 else _I
        if re.search(pat, text, flags):
            add(name)
    return skills


# --- languages --------------------------------------------------------------

_LANGUAGES = (
    "English", "Hindi", "Bengali", "Bangla", "Marathi", "Telugu", "Tamil", "Gujarati", "Urdu", "Kannada",
    "Odia", "Oriya", "Malayalam", "Punjabi", "Assamese", "Maithili", "Sanskrit", "Konkani", "Nepali",
    "Sindhi", "Kashmiri", "Manipuri", "Bodo", "Santali", "Dogri", "Bhojpuri", "Rajasthani", "French",
    "German", "Spanish", "Japanese", "Chinese", "Mandarin", "Arabic", "Russian", "Portuguese", "Italian",
    "Korean", "Persian", "Tibetan",
)


def _human_languages(line: str) -> list[str]:
    out: list[str] = []
    for lang in _LANGUAGES:
        if re.search(rf"\b{lang}\b", line, _I):
            name = "Bengali" if lang == "Bangla" else "Odia" if lang == "Oriya" else lang
            if name not in out:
                out.append(name)
    return out


def _language_lines(sections: Sections) -> list[str]:
    lines = list(sections.get("languages"))
    for ln in sections.get("personal") + sections.header + sections.get("skills") + sections.get("summary"):
        if re.search(r"\blanguages?\s*(?:known|spoken)?\s*[:\-]", ln, _I):
            lines.append(ln)
    return lines


def extract_languages(sections: Sections) -> list[str]:
    out: list[str] = []
    for ln in _language_lines(sections):
        for name in _human_languages(ln):
            if name not in out:
                out.append(name)
    return out


# Proficiency words -> the form's levels (Native, Fluent, Proficient, Intermediate, Basic).
_PROFICIENCY: list[tuple[str, re.Pattern[str]]] = [
    ("Native", re.compile(r"\b(native|mother\s*tongue|first\s+language|bilingual)\b", _I)),
    ("Fluent", re.compile(r"\b(fluent|fluency|full\s+professional|c2)\b", _I)),
    ("Proficient", re.compile(r"\b(proficient|professional\s+working|advanced|expert|c1)\b", _I)),
    ("Intermediate", re.compile(r"\b(intermediate|conversational|working\s+knowledge|limited\s+working|b1|b2)\b", _I)),
    ("Basic", re.compile(r"\b(basic|beginner|elementary|elementary\s+proficiency|a1|a2)\b", _I)),
]


def extract_language_skills(sections: Sections) -> list[LanguageSkill]:
    """Languages with a stated proficiency: "English (Fluent)", "Hindi - Native", "Bengali: mother tongue"."""
    out: list[LanguageSkill] = []
    seen: set[str] = set()
    for ln in _language_lines(sections):
        hits = [(m.start(), name) for name in _human_languages(ln)
                for m in [re.search(rf"\b{'Bangla|Bengali' if name == 'Bengali' else 'Oriya|Odia' if name == 'Odia' else name}\b", ln, _I)] if m]
        hits.sort()
        for i, (pos, name) in enumerate(hits):
            if name in seen:
                continue
            seen.add(name)
            end = hits[i + 1][0] if i + 1 < len(hits) else len(ln)
            chunk = ln[pos:end]
            level = next((lvl for lvl, pat in _PROFICIENCY if pat.search(chunk)), None)
            if level is None and re.search(r"\bread\b.*\bwrite\b.*\bspeak\b|\bspeak\b.*\bread\b.*\bwrite\b", chunk, _I):
                level = "Proficient"
            out.append(LanguageSkill(name=name, proficiency=level))
    return out


# --- free-text item sections (publications, awards, affiliations, patents) --

def _items(lines: list[str], max_items: int = 30) -> list[str]:
    """One item per bullet/numbered line; unbulleted lines continue the previous item."""
    items: list[str] = []
    bulleted = sum(1 for ln in lines if re.match(r"^\s*(?:-|\d{1,2}[.)]|\[\d{1,2}\])\s+", ln))
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        starts_new = bool(re.match(r"^\s*(?:-|\d{1,2}[.)]|\[\d{1,2}\])\s+", s)) or not bulleted or not items
        s = re.sub(r"^\s*(?:-|\d{1,2}[.)]|\[\d{1,2}\])\s+", "", s).strip()
        if not s:
            continue
        if starts_new:
            items.append(s)
        else:
            items[-1] = f"{items[-1]} {s}"
    return [i[:500] for i in items if len(i) >= 4][:max_items]


def extract_items(sections: Sections, section: str) -> list[str]:
    return _items(sections.get(section))
