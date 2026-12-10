"""Official notice boards: the "Recruitment" / "Careers" / "Advertisements" page of a government body,
public sector company, university or research institute.

These pages list each vacancy as a link (usually to the official notification PDF) with a line of text
around it. Every link whose text reads like a vacancy is one job; results, admit cards, answer keys,
tenders and archive links are skipped. Because the page is the organisation's own, its jobs are official.
"""

from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse

import httpx

from app.jobs.connectors.feeds import _DATE_PATTERNS, _NOT_A_JOB_RE, _location, _parse_date, find_deadline
from app.jobs.http import FetchError, get_public_document, robots_allowed
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import clean_text

MAX_ITEMS = 150
_BLOCKS = {"tr", "li", "p", "div", "td", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd", "section", "article", "table",
           "tbody", "ul", "ol"}
_SKIP = {"script", "style", "noscript", "template", "svg", "nav", "footer", "select"}
# Tags that only appear in the page body: seeing one means <head> is over, even when it was never closed.
_BODY_TAGS = _BLOCKS | {"body", "header", "main", "a", "span", "img", "form", "button", "b", "strong", "font", "center"}

# A vacancy, in the link text or the line around it.
_JOB_RE = re.compile(
    r"\b(recruit\w*|vacanc\w*|advertisement|advt\.?|engagement|walk[\s-]?in|appointment of|post of|posts? for|"
    r"apprentice\w*|fellowship|research fellow|jrf|srf|project (?:staff|assistant|associate|scientist)|"
    r"faculty|deputation|contractual|consultants?|hiring|job openings?|employment notice|notification for)",
    re.I,
)
# Not a new vacancy (on top of the feed rules: results, admit cards, answer keys, ...).
# Hindi notices that are not vacancies: selection panel/list, result, answer key, admit card, interview schedule
_SKIP_HI_RE = re.compile(r"चयन पैनल|चयन सूची|चयनित अभ्यर्थि|परिणाम|उत्तर कुंजी|प्रवेश पत्र|साक्षात्कार (?:कार्यक्रम|अनुसूची)|शुद्धिपत्र")
_SKIP_RE = re.compile(
    r"\b(tender|e-?auction|rti\b|corrigendum|addendum|amendment|extension of (?:last )?date|date extended|"
    r"shortlist\w*|short-list\w*|selected candidates?|list of (?:eligible|ineligible|candidates)|"
    r"rejected|reject(?:ion)? list|status of application|waiting list|marks? obtained|result|archive|"
    r"previous|old notifications?|instructions? to candidates|faq|login|sign ?in|register|privacy|disclaimer|"
    r"sitemap|screen reader|skip to|feedback|grievance|annual report|press release|circular regarding|"
    r"distribution of vacanc\w*|interview letter|programme of interview|interview programme|time ?slot|"
    r"(final )?rejection|ineligib\w*|recruitment rules?|recruitment polic\w*|recruitment regulations?|"
    r"omr|answer (?:sheet|booklet)|recommendation list|recommended candidates|objection|score summary|"
    r"inspection of|examination centre|exam centre|reduction of|entrance exam\w*|e-?admit|"
    r"recruitment calendar|advertisement calendar|application status|mock test|model question|bio-?data|"
    r"application form(?:at)?|format of application|proforma|annexure|tentative schedule|pay equivalence|"
    r"exam(?:ination)? schedule|schedule of (?:exam|test|interview)|admit|call letter|answer keys?|aieea|"
    r"provisionally selected|closure notice|unavailable|scrutiny|calculators?|list of candidates|"
    r"details of candidates|candidates? (?:shortlisted|selected)|document verification|press ?release|"
    r"selection panel|panel of selected|date of conduct\w*|skill test|response sheets?|change of post|"
    r"cancell?ation|interview schedule|schedule of interview)",
    re.I,
)
_MENU_WORDS = 4  # a page link of this many words or fewer, with no number in it, is a menu entry
_GENERIC_LINK_RE = re.compile(r"^(click here|here|download|view|view details|details|pdf|link|apply|apply online|"
                              r"notification|advertisement|more|read more|english|hindi|new)\W*$", re.I)
_YEAR_RE = re.compile(r"(?<!\d)(20\d\d)(?!\d)")
_CLOSED_RE = re.compile(r"\b(closed|expired|withdrawn|cancell?ed)\b", re.I)
_FORM_FILE_RE = re.compile(r"/[^/]*form[^/]*$", re.I)  # ".../Application-Form-New.pdf", ".../vacancyform27.pdf"
_DOUBLE_SLD = {"co", "gov", "nic", "ac", "org", "net", "edu", "res", "bank", "mil", "govt"}


def _site(host: str) -> str:
    """The registrable part of a host: careers.ntpc.co.in -> ntpc.co.in, ibpsreg.ibps.in -> ibps.in."""
    parts = host.lower().split(":")[0].split(".")
    if len(parts) >= 3 and parts[-2] in _DOUBLE_SLD:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class _NoticeParser(HTMLParser):
    """Collects (link text, href, text of the block the link sits in, the text blocks just before it).

    The blocks before a link matter when the link itself only says "Detailed Advertisement": the post's
    name is then in the heading or row above it.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str, str, list[str]]] = []
        self._skip = 0
        self._head = False
        self._block: list[str] = []  # text of the current block, links included
        self._open: list[int] = []  # indexes in self.links of links waiting for their block text
        self._recent: list[str] = []  # the last few non-empty blocks
        self._href: str | None = None
        self._text: list[str] = []

    def _flush(self) -> None:
        block = re.sub(r"\s+", " ", clean_text(" ".join(self._block))).strip()
        for idx in self._open:
            text, href, _, before = self.links[idx]
            self.links[idx] = (text, href, block, before)
        self._open = []
        self._block = []
        if block:
            self._recent = (self._recent + [block])[-8:]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "head":
            self._head = True
            return
        if tag in _BODY_TAGS:
            self._head = False  # some pages never close <head>
        if tag in _SKIP:
            self._skip += 1
            return
        if tag in _BLOCKS and tag not in ("td",):
            self._flush()
        if tag == "a" and not self._skip and not self._head:
            href = dict(attrs).get("href")
            if href:
                self._href, self._text = href, []

    def handle_endtag(self, tag: str) -> None:
        if tag == "head":
            self._head = False
            return
        if tag in _SKIP:
            self._skip = max(0, self._skip - 1)
            return
        if tag == "a" and self._href is not None:
            text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self.links.append((text, self._href, "", list(self._recent)))
            self._open.append(len(self.links) - 1)
            self._href = None
        elif tag in _BLOCKS and tag not in ("td",):
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._skip or self._head:
            return
        self._block.append(data)
        if self._href is not None:
            self._text.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


def _unspace(text: str) -> str:
    """'D O W N L O A D' (letter-spaced text) -> 'DOWNLOAD'."""
    return re.sub(r"(?<!\S)(?:\S ){2,}\S(?!\S)", lambda m: m.group(0).replace(" ", ""), text)


_FILLER_RE = re.compile(
    r"\b(download|detailed|brief|window|short|advertisement|advt|notification|notice|hindi|english|new|pdf|kb|mb|"
    r"click|here|view|details?|read|more|biodata|application|form|link|file|size|open|tab|to|the|of|in|and|for|"
    r"apply|online)\b|[\d()/\[\].,:;|&\-–_]+",
    re.I,
)


def _tidy(text: str) -> str:
    text = _unspace(text.replace("_", " "))  # "Advt.18/26_Hindi"
    text = re.sub(r"\[?\s*\(?\s*(?:pdf,?\s*)?\d+(?:\.\d+)?\s*(?:kb|mb)\s*\)?\s*\]?", "", text, flags=re.I)  # "(245 KB)"
    text = re.sub(r"\b(click here|to view (?:the )?detailed advertisement|download|view details|read more|"
                  r"open_in_new|opens in a (?:new )?tab|pdf size)\b\W*", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip(" -–|:,.[]()")


def _is_generic(text: str) -> bool:
    """True for link text that does not name the post: "Detailed Advertisement", "Download (Hindi / English)",
    or a file name ("advt_security_assistant.pdf")."""
    if re.fullmatch(r"\s*\S+\.(pdf|docx?|jpe?g|png)\s*", text, re.I):
        return True
    t = _tidy(text)
    return len(t) < 15 or bool(_GENERIC_LINK_RE.match(t)) or len(_FILLER_RE.sub("", t).strip()) < 6


def _title(link_text: str, block: str, before: list[str]) -> str:
    """A readable title: the link text when it says something, else the line around the link, else the
    heading above it (the post's name when the link only says "Detailed Advertisement")."""
    if not _is_generic(link_text):
        return _tidy(link_text)[:300]
    rest = _tidy(block.replace(link_text, " ")) if block else ""
    if len(rest) >= 20 and not _is_generic(rest):
        return rest[:300]
    for prev in reversed(before):
        p = _tidy(prev)
        if len(p) >= 20 and _JOB_RE.search(p) and not re.fullmatch(r"advertisement no\W.*", p, re.I):
            return p[:300]
    for prev in reversed(before):
        p = _tidy(prev)
        if len(p) >= 20 and not _DATE_LINE_RE.match(p):
            return p[:300]
    return (rest or _tidy(link_text))[:300]


# the details a job board prints after the post's name, inside the same link
_LISTING_TAIL_RE = re.compile(r"\s+(?:location|apply by|posted on|last date|deadline|closing date)\s*:", re.I)
_DATE_LINE_RE = re.compile(r"^(start|end|last|closing|opening|posting|publish\w*)\s*(dt|date)\b", re.I)


def _first_date(text: str) -> date | None:
    for pat, kind in _DATE_PATTERNS:
        m = pat.search(text)
        if m:
            d = _parse_date(m, kind)
            if d:
                return d
    return None


def items_from_notice_page(html: str, base_url: str, params: dict[str, str], today: date | None = None) -> list[JobItem]:
    today = today or date.today()
    parser = _NoticeParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:  # noqa: BLE001 - a page we cannot parse
        raise FetchError("The notice page could not be read.") from exc
    org = params.get("name", "").split(" (")[0]
    include = re.compile(params["include"], re.I) if params.get("include") else None
    # a job board's own page: every link whose address matches this pattern is one job
    link_re = re.compile(params["link"], re.I) if params.get("link") else None
    host = urlparse(base_url).netloc
    seen: set[str] = set()
    by_title: dict[str, int] = {}
    items: list[JobItem] = []
    for text, href, block, before in parser.links:
        if href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        url = urldefrag(urljoin(base_url, href.strip()))[0]
        if not url.startswith(("http://", "https://")) or url in seen or url.rstrip("/") == base_url.rstrip("/"):
            continue
        is_doc = bool(re.search(r"\.(pdf|docx?)(\?|/|$)", url, re.I))
        if not is_doc and _site(urlparse(url).netloc) != _site(host):
            continue  # a page on another site (an apply portal, a news site): not this body's notice
        if is_doc and _FORM_FILE_RE.search(url.split("?")[0]) and not re.search(r"advt|advertis|notif", url, re.I):
            continue  # an application form, not the advertisement
        if link_re is not None:
            if not link_re.search(url):
                continue
        if not text.strip() and not block.strip():
            continue  # an icon link with no words around it: page furniture
        generic = _is_generic(text)
        # the words that describe this link: its own text, its block, and (for "Detailed Advertisement"
        # links) the heading above it
        title = _title(text, block, before)
        context = " ".join([*(before[-2:] if generic else []), block or text])
        about = f"{text} {title}"
        if link_re is not None:
            if _CLOSED_RE.search(about) or _NOT_A_JOB_RE.search(about) or len(_tidy(text)) < 4:
                continue
            title = _LISTING_TAIL_RE.split(title)[0].strip() or title
        else:
            if include is not None:
                if not include.search(f"{about} {context}"):
                    continue
            elif not _JOB_RE.search(about) and not (is_doc and _JOB_RE.search(block)):
                continue
            if _SKIP_RE.search(about) or _SKIP_HI_RE.search(about) or _NOT_A_JOB_RE.search(about) or _CLOSED_RE.search(f"{about} {block}"):
                continue
            words = re.findall(r"[A-Za-z]+", _tidy(text))
            if not is_doc and len(words) <= _MENU_WORDS and not re.search(r"\d", text):
                continue  # a menu entry ("Careers", "Faculty Recruitment", "Recruitment Notices")
        if len(title) < (4 if link_re is not None else 12):
            continue
        years = [int(y) for y in _YEAR_RE.findall(f"{title} {url}")]
        if years and max(years) < today.year - 1:
            continue  # an old notice still on the page
        apply_by = find_deadline(context)
        if apply_by and apply_by < today.isoformat():
            continue  # closed
        posted = _first_date(context.replace(apply_by or "\x00", ""))
        posted_at = posted.isoformat() if posted and posted <= today and (not apply_by or posted.isoformat() <= apply_by) else None
        if posted_at and posted_at < date(today.year - 1, today.month, 1).isoformat():
            continue
        seen.add(url)
        item = JobItem(
            source="listing" if link_re is not None else "notices",
            external_id=f"{host}:{url}"[:250],
            title=title,
            company=org,
            location=_location(f"{title} {context}") if params.get("country", "India") == "India" else params.get("country", ""),
            department=params.get("department") or None,
            url=url,
            description=context[:2000] if context and context != text else None,
            posted_at=posted_at,
            apply_by=apply_by,
        )
        # the same advertisement in Hindi and English: keep one (the English one when we can tell)
        key = re.sub(r"\b(hindi|english|kannada|marathi|tamil)\b", "", title, flags=re.I)
        for pat, _kind in _DATE_PATTERNS:
            key = pat.sub("", key)
        key = re.sub(r"\W+", " ", key).strip().lower()
        if key in by_title:
            if "hindi" in items[by_title[key]].url.lower() and "hindi" not in url.lower():
                items[by_title[key]] = item
            continue
        by_title[key] = len(items)
        items.append(item)
        if len(items) >= MAX_ITEMS:
            break
    return items


def fetch_notices(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Every current vacancy notice on an organisation's recruitment page (filtered locally by keyword)."""
    url = params["url"]
    if not robots_allowed(client, url):
        raise FetchError("This site asks automated tools not to read its recruitment page (robots.txt).")
    resp, _strict = get_public_document(client, url)
    if "html" not in resp.headers.get("content-type", "html"):
        raise FetchError("The recruitment page is not a web page.")
    items = items_from_notice_page(resp.text[:3_000_000], str(resp.url), params)
    return FetchResult(items=items, complete=True, meta={"count": len(items)})


def fetch_listing(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Every job on a job board's own list page (a third-party site: each job is then checked on the
    hiring organisation's website). ``params["link"]`` is the pattern of the board's job links."""
    if not params.get("link"):
        raise FetchError("This job board has no job-link pattern set up.")
    return fetch_notices(client, params, query)
