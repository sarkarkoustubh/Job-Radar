"""Job feeds (RSS/Atom): government and academic job sites publish their latest posts as a feed.

Reading the feed is lighter for the site and steadier than reading its pages. Posts that are not job
openings (results, admit cards, answer keys, exam dates, roundup pages) are skipped. A feed holds only
the latest posts, so a job that drops out of it is kept (``complete=False``) until it closes or goes stale.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import httpx

from app.jobs.http import FetchError, request, robots_allowed
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import html_to_text, looks_remote, strip_boilerplate

MAX_ITEMS = 200
_CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
_ATOM = "{http://www.w3.org/2005/Atom}"

# Posts about exams and results, not openings.
_NOT_A_JOB_RE = re.compile(
    r"\b(result|results|admit card|hall ticket|answer key|exam date|exam city|exam schedule|syllabus|"
    r"cut ?off|merit list|score ?card|marks|interview schedule|interview date|document verification|"
    r"call letter|provisional list|selection list|final list|admission|counselling|counseling|"
    r"date sheet|time ?table|correction window|re-?open(ed)?)\b",
    re.I,
)
# Roundup pages such as "Govt Jobs for Diploma Holders 2026 (3552+ Vacancies Opening)".
_ROUNDUP_RE = re.compile(r"\bjobs\b[^|]*\(\s*\d[\d,]*\+?\s*(vacanc|all india|jobs|posts|openings)", re.I)

_ORG_IN_TEXT_RE = re.compile(
    r"^(?:The\s+)?(.{3,140}?)\s*,?\s+(?:has|have)\s+(?:officially\s+)?(?:released|published|issued|announced|invited|notified|"
    r"come out|started|opened)",
    re.I,
)
_ORG_ABBR_RE = re.compile(r"^([^,(]{3,100}\([A-Za-z&.\-/ ]{2,30}\))")
_ORG_IN_TITLE_RE = re.compile(
    r"^(.{2,80}?)\s+(?:recruitment|vacancy|vacancies|notification|online form|apply|applications?|invite[sd]?|inviting|"
    r"walk[- ]in|jobs?\b|hiring)",
    re.I,
)

_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_DATE_PATTERNS = [
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s\-]+({_MONTHS})[a-z]*[\s\-,]+(\d{{4}})\b", re.I), "dmy_name"),
    (re.compile(rf"\b({_MONTHS})[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I), "mdy_name"),
    (re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b"), "dmy_num"),
]
_DEADLINE_RE = re.compile(
    r"(last date|closing date|apply (?:on or )?before|on or before|till|until|up ?to|deadline|ends on|closes on)"
    r"[^.\n]{0,40}?",
    re.I,
)


def _parse_date(m: re.Match[str], kind: str) -> date | None:
    try:
        if kind == "dmy_name":
            d, mon, y = m.group(1), m.group(2), m.group(3)
            return datetime.strptime(f"{d} {mon[:3]} {y}", "%d %b %Y").date()
        if kind == "mdy_name":
            mon, d, y = m.group(1), m.group(2), m.group(3)
            return datetime.strptime(f"{d} {mon[:3]} {y}", "%d %b %Y").date()
        d, mo, y = (int(x) for x in m.groups())
        return date(y, mo, d)  # Indian sites write dates day first
    except ValueError:
        return None


def find_deadline(text: str) -> str | None:
    """The last date to apply, from phrases like 'till 18 December 2026' or 'Last Date 09-12-2026'."""
    for cue in _DEADLINE_RE.finditer(text or ""):
        tail = text[cue.start(): cue.end() + 40]
        for pat, kind in _DATE_PATTERNS:
            m = pat.search(tail)
            if m:
                d = _parse_date(m, kind)
                if d:
                    return d.isoformat()
    return None


def organisation(title: str, text: str) -> str:
    """The hiring organisation, from 'X (ABC) has released ...' in the text, else from the title."""
    text = text.strip()
    # some posts start by repeating the title: "BEL IT Recruitment 2026 Apply Online for 23 Vacancies: Bharat ..."
    lead = re.match(r"^[^:\n]{5,160}:\s+(?=[A-Z])", text)
    if lead and re.search(r"recruitment|vacanc|notification|apply", lead.group(0), re.I):
        text = text[lead.end():]
    m = _ORG_IN_TEXT_RE.match(text)
    if m:
        org = m.group(1).strip()
        abbr = _ORG_ABBR_RE.match(org)
        org = abbr.group(1) if abbr else org.split(",")[0]
        if 3 <= len(org) <= 100:
            return org.strip()
    m = _ORG_IN_TITLE_RE.match(title.strip())
    if m and len(m.group(1)) <= 80:
        return m.group(1).strip(" -–:")
    return ""


def _pub_date(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    try:
        return parsedate_to_datetime(value).date().isoformat()  # RSS: 'Tue, 08 Dec 2026 16:20:43 GMT'
    except (TypeError, ValueError):
        pass
    m = re.match(r"(\d{4}-\d{2}-\d{2})", value)  # Atom: ISO 8601
    return m.group(1) if m else None


def _entries(root: ET.Element) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for it in root.iter("item"):  # RSS 2.0
        out.append({
            "title": it.findtext("title") or "",
            "link": (it.findtext("link") or "").strip(),
            "id": (it.findtext("guid") or it.findtext("link") or "").strip(),
            "date": it.findtext("pubDate"),
            "html": it.findtext(_CONTENT) or it.findtext("description") or "",
            "categories": [c.text or "" for c in it.findall("category")],
        })
    for e in root.iter(f"{_ATOM}entry"):  # Atom
        link = ""
        for ln in e.findall(f"{_ATOM}link"):
            if ln.get("rel") in (None, "alternate"):
                link = ln.get("href") or ""
                break
        out.append({
            "title": e.findtext(f"{_ATOM}title") or "",
            "link": link.strip(),
            "id": (e.findtext(f"{_ATOM}id") or link).strip(),
            "date": e.findtext(f"{_ATOM}published") or e.findtext(f"{_ATOM}updated"),
            "html": e.findtext(f"{_ATOM}content") or e.findtext(f"{_ATOM}summary") or "",
            "categories": [c.get("term") or "" for c in e.findall(f"{_ATOM}category")],
        })
    return out


_STATE_RE: re.Pattern[str] | None = None


def _location(text: str) -> str:
    """The first Indian state named in the post (as 'State, India'), else 'India'."""
    global _STATE_RE
    if _STATE_RE is None:
        from app.resume.personal import INDIAN_STATES

        names = sorted(INDIAN_STATES, key=len, reverse=True)
        _STATE_RE = re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b", re.I)
    m = _STATE_RE.search(text)
    if not m:
        return "India"
    from app.resume.personal import INDIAN_STATES

    name = next((n for n in INDIAN_STATES if n.lower() == m.group(1).lower()), m.group(1))
    return f"{name}, India"


def items_from_feed(xml_bytes: bytes, params: dict[str, str]) -> list[JobItem]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise FetchError("The job feed could not be read (it is not valid RSS/Atom).") from exc
    skip_cats = {c.strip().lower() for c in params.get("skip_categories", "").split("|") if c.strip()}
    host = urlparse(params["url"]).netloc
    feed_name = params.get("name", "")
    items: list[JobItem] = []
    for e in _entries(root)[:MAX_ITEMS]:
        title = re.sub(r"\s+", " ", html_to_text(str(e["title"]))).strip()
        link = str(e["link"])
        if not title or not link.startswith(("http://", "https://")):
            continue
        cats = [str(c).strip().lower() for c in e["categories"]]  # type: ignore[union-attr]
        if _NOT_A_JOB_RE.search(title) or _ROUNDUP_RE.search(title) or skip_cats & set(cats):
            continue
        text = strip_boilerplate(html_to_text(str(e["html"])))
        text = re.sub(r"The post .{0,200} appeared first on .{0,80}\.?$", "", text).strip()
        if params.get("title_from") == "description":
            # the feed's title is only a reference ("HR/COM/2026/2471"): the post's name is the description,
            # or, when that is a paragraph, the job page's address (".../jobs/policy-officer-26_en")
            first = text.splitlines()[0].strip() if text else ""
            if not first or len(first) > 90:
                slug = re.sub(r"(?:[-_]\d+)?(?:_[a-z]{2})?$", "", link.rstrip("/").rsplit("/", 1)[-1])
                first = slug.replace("-", " ").strip().capitalize()
            if first:
                title = f"{first} ({title})"
        both = f"{title}\n{text}"
        items.append(JobItem(
            # an organisation's own feed (EU institutions, a public service commission) is its official notice
            source="notices" if params.get("official") else "feed",
            external_id=f"{host}:{e['id'] or link}"[:250],
            title=title[:300],
            company=organisation(title, text) or feed_name,
            location=params["location"] if "location" in params else _location(both),
            is_remote=looks_remote(title, params.get("location")),
            department=params.get("department") or None,
            url=link,
            description=text or None,
            posted_at=_pub_date(str(e["date"] or "")),
            apply_by=find_deadline(both),
        ))
    return items


def fetch_feed(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """All recent job posts from one feed, or from several feeds of one site (``url`` holds them separated by
    spaces). Filtered locally with the user's keywords, like a full list."""
    items: list[JobItem] = []
    seen: set[str] = set()
    urls = params["url"].split()
    if not robots_allowed(client, urls[0]):
        raise FetchError("This site does not allow automated reading of its job feed (robots.txt).")
    failed: FetchError | None = None
    for url in urls:
        try:
            resp = request(client, "GET", url)
            found = items_from_feed(resp.content, {**params, "url": url})
        except FetchError as exc:
            if len(urls) == 1 or exc.temporary:
                raise  # a site that is down is left alone for a while (all its feeds)
            failed = exc  # one broken feed of several: keep the others
            continue
        for it in found:
            if it.external_id not in seen:
                seen.add(it.external_id)
                items.append(it)
    if failed is not None and not items:
        raise failed
    today = date.today().isoformat()
    items = [it for it in items if not it.apply_by or it.apply_by >= today]
    return FetchResult(items=items, complete=False, meta={"count": len(items)})
