"""Text helpers for job data: HTML to readable text, dates, and locations."""

from __future__ import annotations

import html
import re
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser

_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "table"}
_SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "head"}


class _TextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag == "li":
            self.parts.append("\n• ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            self._skip = max(0, self._skip - 1)
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw: str | None) -> str:
    """Readable plain text from an HTML fragment (also handles HTML that was escaped twice)."""
    if not raw:
        return ""
    if "&lt;" in raw and "<" not in raw:
        raw = html.unescape(raw)
    parser = _TextParser()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:  # malformed HTML: fall back to a crude tag strip
        return clean_text(re.sub(r"<[^>]+>", " ", raw))
    return clean_text("".join(parser.parts))


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ").replace(" ", " ").replace("​", "")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in text.split("\n")]
    out: list[str] = []
    for ln in lines:
        if ln in ("", "•"):
            if out and out[-1] != "":
                out.append("")
            continue
        out.append(ln)
    return "\n".join(out).strip()


def strip_tags(text: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def to_date(value: object) -> str | None:
    """YYYY-MM-DD from an ISO string, epoch milliseconds, or a date like 'November 24, 2026'."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        secs = value / 1000 if value > 10**11 else value
        return datetime.fromtimestamp(secs, tz=timezone.utc).date().isoformat()
    s = str(value).strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return relative_date(s)


def relative_date(text: str, today: date | None = None) -> str | None:
    """'Posted Today', 'Posted Yesterday', 'Posted 3 Days Ago', '30+ Days Ago', '2 weeks ago' -> a date."""
    today = today or date.today()
    low = text.lower()
    if "today" in low or "just" in low or "hour" in low:
        return today.isoformat()
    if "yesterday" in low:
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+?\s*(day|week|month)s?", low)
    if m:
        n = int(m.group(1)) * {"day": 1, "week": 7, "month": 30}[m.group(2)]
        return (today - timedelta(days=n)).isoformat()
    return None


_CITY_ALIASES: dict[str, tuple[str, ...]] = {
    "bengaluru": ("bangalore", "bengaluru", "blr"),
    "mumbai": ("mumbai", "bombay"),
    "gurugram": ("gurugram", "gurgaon"),
    "chennai": ("chennai", "madras"),
    "kolkata": ("kolkata", "calcutta"),
    "delhi": ("delhi", "new delhi", "ncr"),
    "pune": ("pune", "poona"),
    "thiruvananthapuram": ("thiruvananthapuram", "trivandrum"),
    "kochi": ("kochi", "cochin"),
    "mysuru": ("mysuru", "mysore"),
    # Many Indian postings name only the city, so a search for "India" also accepts the main cities.
    "india": (
        "india", "ind", "bharat", "bengaluru", "bangalore", "mumbai", "new delhi", "delhi", "gurugram", "gurgaon",
        "noida", "hyderabad", "chennai", "pune", "kolkata", "ahmedabad", "jaipur", "kochi", "coimbatore",
        "thiruvananthapuram", "chandigarh", "indore", "mysuru", "vadodara", "nagpur", "bhubaneswar", "lucknow",
    ),
    "united states": ("united states", "usa", "u.s.", "us"),
    "united kingdom": ("united kingdom", "uk", "england", "london"),
}


def location_terms(location: str) -> list[tuple[str, ...]]:
    """Each part of a wanted location ('Bangalore, India') as a group of accepted spellings."""
    groups: list[tuple[str, ...]] = []
    for part in re.split(r"[,/;|]| or ", location.lower()):
        part = part.strip()
        if not part:
            continue
        aliases = next((v for v in _CITY_ALIASES.values() if part in (a.strip() for a in v)), (part,))
        groups.append(aliases)
    return groups


def location_matches(job_location: str, wanted: str, is_remote: bool | None = None) -> bool:
    """True when the job's location matches any part of the wanted location."""
    groups = location_terms(wanted)
    if not groups:
        return True
    loc = " " + (job_location or "").lower() + " "
    for aliases in groups:
        if aliases == ("remote",):
            if is_remote or "remote" in loc or "anywhere" in loc:
                return True
            continue
        for a in aliases:
            a = a.strip()
            if re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", loc):
                return True
    return False


def looks_remote(*texts: str | None) -> bool | None:
    blob = " ".join(t for t in texts if t).lower()
    if not blob:
        return None
    if re.search(r"\b(remote|work from home|wfh|anywhere|telecommute|distributed)\b", blob):
        return True
    return None


# Legal and process notes at the end of many job posts (equal opportunity, accommodation, privacy, fraud).
# They are not about the job, and words in them ("onboarding", "recruiting") would read as skills.
_BOILERPLATE_RE = re.compile(
    r"equal (employment )?opportunit|\beeo\b|reasonable accommodation|accommodations? (during|in) the|"
    r"(regardless of|without regard to) (race|age|gender|religion)|protected (veteran|characteristic|status)|"
    r"privacy (notice|policy)|applicant privacy|recruitment fraud|fraudulent (job|offer|recruit)|"
    r"(do not|never) (ask|charge) .{0,40}(fee|money|payment)|e-?verify|"
    r"/content/en/how-we-hire|if you would like to request an accommodation",
    re.I,
)


def strip_boilerplate(text: str | None) -> str:
    """The description without its legal/process paragraphs (equal opportunity, accommodation, privacy...)."""
    return "\n".join(ln for ln in (text or "").split("\n") if not _BOILERPLATE_RE.search(ln))
