"""Split resume text into sections (education, experience, skills, ...) by detecting headings."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

# Canonical section -> heading phrases (lower-case, compared after stripping punctuation).
SECTION_HEADINGS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary", "profile", "professional summary", "career summary", "profile summary", "about me",
        "objective", "career objective", "professional profile", "personal statement", "overview",
        "executive summary", "career profile",
    ),
    "personal": (
        "personal details", "personal information", "personal profile", "personal data", "personal info",
        "personal particulars", "bio data", "biodata", "contact", "contact details", "contact information",
        "contact info",
    ),
    "education": (
        "education", "educational qualification", "educational qualifications", "academic qualification",
        "academic qualifications", "academic background", "academic details", "academics", "academic profile",
        "academic record", "academic credentials", "qualifications", "qualification", "education and training",
        "education & training", "educational background", "educational details", "scholastic record",
        "education details", "academia", "academic history", "education history",
    ),
    "experience": (
        "experience", "work experience", "professional experience", "employment", "employment history",
        "employment details", "work history", "career history", "relevant experience", "teaching experience",
        "research experience", "industry experience", "internships", "internship", "internship experience",
        "professional background", "positions held", "work experience and internships",
        "experience and internships", "clinical experience", "job history", "professional history",
        "work profile", "experience summary",
    ),
    "skills": (
        "skills", "technical skills", "key skills", "core skills", "core competencies", "competencies",
        "skill set", "skillset", "areas of expertise", "expertise", "it skills", "computer skills",
        "software skills", "technical proficiency", "technical expertise", "tools and technologies",
        "tools & technologies", "technologies", "professional skills", "soft skills", "skills and abilities",
        "key competencies", "strengths", "computer proficiency", "computer knowledge", "skills summary",
        "skill highlights", "technical summary", "tools", "software", "software proficiency",
        "tools and software", "tools & software", "design tools",
    ),
    "certifications": (
        "certifications", "certification", "certificates", "certificate courses", "courses", "trainings",
        "training", "licenses", "licenses and certifications", "licences", "professional development",
        "online courses", "courses and certifications", "certifications and trainings", "workshops",
        "trainings and certifications", "professional certifications", "additional qualifications",
    ),
    "exams": (
        "competitive exams", "competitive examinations", "exams qualified", "examinations qualified",
        "qualifying exams", "qualifying examinations", "national level exams", "test scores",
        "entrance exams", "exams cleared", "qualified examinations", "national eligibility tests",
    ),
    "languages": ("languages", "languages known", "language skills", "language proficiency", "linguistic skills"),
    "projects": ("projects", "academic projects", "key projects", "personal projects", "project work", "major projects"),
    "publications": (
        "publications", "research publications", "papers", "conference papers", "research papers",
        "journal publications", "selected publications", "publications and presentations", "books",
        "papers published", "research papers published", "conference presentations",
    ),
    "achievements": (
        "achievements", "awards", "honors", "honours", "awards and achievements", "accomplishments",
        "awards and honors", "awards and honours", "scholarships", "fellowships", "awards and scholarships",
        "scholarships and awards", "honors and awards", "honours and awards", "achievements and awards",
        "recognition", "awards and recognition", "academic achievements", "distinctions",
    ),
    "activities": (
        "extracurricular activities", "activities", "extra curricular activities", "co-curricular activities",
        "positions of responsibility", "volunteering", "volunteer work", "leadership", "social work",
    ),
    "affiliations": (
        "affiliations", "professional affiliations", "memberships", "professional memberships",
        "membership", "professional bodies", "membership of professional bodies", "associations",
        "professional associations", "registration", "registrations", "professional registration",
        "council registration", "registration details",
    ),
    "patents": ("patents", "patent", "patents filed", "patents granted", "intellectual property"),
    "additional": (
        "additional information", "other information", "miscellaneous", "other details",
        "additional details", "others",
    ),
    "interests": ("hobbies", "interests", "hobbies and interests", "hobbies & interests"),
    "references": ("references", "referees", "reference"),
    "declaration": ("declaration",),
}

_SPOKEN_LANGUAGE_RE = re.compile(
    r"\b(english|hindi|bengali|bangla|marathi|telugu|tamil|gujarati|urdu|kannada|odia|oriya|malayalam|punjabi|"
    r"assamese|maithili|sanskrit|konkani|nepali|sindhi|kashmiri|manipuri|bodo|santali|dogri|bhojpuri|"
    r"rajasthani|french|german|spanish|japanese|chinese|mandarin|arabic|russian|portuguese|italian|korean|"
    r"persian|tibetan|mother\s*tongue|native|fluent)\b",
    re.IGNORECASE,
)

_HEADING_TO_SECTION: dict[str, str] = {
    phrase: section for section, phrases in SECTION_HEADINGS.items() for phrase in phrases
}


def _heading_key(line: str) -> str:
    s = line.lower().strip()
    s = re.sub(r"^[\d\.\)\(ivx]+\s+", "", s)  # "1. Education", "IV) Skills"
    s = s.replace("&", " and ").replace("/", " and ")
    s = re.sub(r"[^a-z\s\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def match_heading(line: str) -> tuple[str, str] | None:
    """If ``line`` is a section heading, return (section, rest-of-line content)."""
    raw = line.strip().strip("|").strip()
    if not raw or len(raw) > 70:
        return None
    # "Skills: Python, Java" -> heading with inline content (not table rows like "Degree | Year | %")
    m = None if "|" in raw else re.match(r"^([A-Za-z][A-Za-z &/\-]{2,45}?)\s*[:\-–]\s*(.+)$", raw)
    if m:
        key = _heading_key(m.group(1))
        if key in _HEADING_TO_SECTION:
            section = _HEADING_TO_SECTION[key]
            if section == "languages" and not _SPOKEN_LANGUAGE_RE.search(m.group(2)):
                return None  # "Languages: C++, Python" is a skills line, not spoken languages
            return section, m.group(2).strip()
    key = _heading_key(raw)
    if key in _HEADING_TO_SECTION and len(key.split()) <= 6:
        return _HEADING_TO_SECTION[key], ""
    # Unlisted wording such as "Bar Exam", "Fellowships and Exams", "Teaching Skills":
    # a short, digit-free, capitalised line whose last word names a section.
    words = key.split()
    if 1 <= len(words) <= 4 and not re.search(r"[\d:|@]", raw) and raw[:1].isupper() and not raw.endswith("."):
        last = words[-1]
        if last in _TRAILING_KEYWORDS:
            return _TRAILING_KEYWORDS[last], ""
    return None


_TRAILING_KEYWORDS: dict[str, str] = {
    "exam": "exams", "exams": "exams", "examination": "exams", "examinations": "exams", "tests": "exams",
    "skills": "skills", "competencies": "skills", "tools": "skills",
    "experience": "experience", "employment": "experience", "internships": "experience",
    "education": "education", "qualifications": "education",
    "certifications": "certifications", "certificates": "certifications", "courses": "certifications",
    "trainings": "certifications",
    "languages": "languages",
    "projects": "projects", "publications": "publications", "awards": "achievements",
    "achievements": "achievements", "hobbies": "interests", "interests": "interests",
    "memberships": "affiliations", "affiliations": "affiliations", "patents": "patents",
    "scholarships": "achievements", "honours": "achievements", "honors": "achievements",
}


@dataclass
class Sections:
    """Resume text split by section. ``header`` is everything before the first heading."""

    header: list[str] = field(default_factory=list)
    by_name: dict[str, list[str]] = field(default_factory=dict)
    all_lines: list[str] = field(default_factory=list)

    def get(self, name: str) -> list[str]:
        return self.by_name.get(name, [])

    def has(self, name: str) -> bool:
        return bool(self.by_name.get(name))


def split_sections(text: str) -> Sections:
    lines = [ln.strip() for ln in text.splitlines()]
    result = Sections(all_lines=[ln for ln in lines if ln])
    current: str | None = None
    for line in lines:
        if not line:
            continue
        hit = match_heading(line)
        if hit:
            current, rest = hit
            result.by_name.setdefault(current, [])
            if rest:
                result.by_name[current].append(rest)
            continue
        if current is None:
            result.header.append(line)
        else:
            result.by_name[current].append(line)
    return result
