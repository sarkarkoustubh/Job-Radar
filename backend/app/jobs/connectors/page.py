"""Reader for any careers page that is not on a known hiring platform.

1. Structured job data in the page (schema.org JobPosting, which sites add so search engines can list
   their jobs) is read directly.
2. Otherwise, when a Gemini key is configured, the page's text and links are given to Gemini, which lists
   the job openings it sees. Every job it returns must link to a URL that is really on the page.
3. Pages that build their job list with JavaScript after loading often contain no jobs in their HTML;
   the user is told so, and can paste the link of the actual job list instead.
"""

from __future__ import annotations

import json
import re
import time
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from app.jobs.http import FetchError, check_public_url, request, robots_allowed
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import clean_text, html_to_text, looks_remote, strip_tags, to_date

MAX_PAGE_BYTES = 3_000_000
MAX_AI_CHARS = 30_000
_browser_skip: dict[str, float] = {}  # page address -> when the headless browser may try it again


class _PageParser(HTMLParser):
    """Collects JSON-LD blocks, links (text + href) and the page title."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.jsonld: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.link_firsts: list[str] = []  # each link's first piece of text (a job card's title, without the rest of the card)
        self.title = ""
        self._in_ld = False
        self._in_title = False
        self._href: str | None = None
        self._link_text: list[str] = []
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._in_ld, self._buf = True, []
        elif tag == "title":
            self._in_title = True
        elif tag == "a" and a.get("href"):
            self._href, self._link_text = a["href"], []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_ld:
            self.jsonld.append("".join(self._buf))
            self._in_ld = False
        elif tag == "title":
            self._in_title = False
        elif tag == "a" and self._href is not None:
            self.links.append((re.sub(r"\s+", " ", " ".join(self._link_text)).strip(), self._href))
            pieces = [t for t in (re.sub(r"\s+", " ", x).strip() for x in self._link_text) if len(t) >= 3]
            self.link_firsts.append(pieces[0] if pieces else "")
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._in_ld:
            self._buf.append(data)
        if self._in_title:
            self.title += data
        if self._href is not None:
            self._link_text.append(data)


def fetch_page_html(client: httpx.Client, url: str) -> tuple[str, str]:
    """Return (final URL, HTML) for a public careers page, honouring robots.txt."""
    try:
        url = check_public_url(url)
    except ValueError as exc:
        raise FetchError(str(exc)) from exc
    if not robots_allowed(client, url):
        raise FetchError("This site asks automated tools not to read this page.")
    resp = request(client, "GET", url, retries=1, headers={"Accept": "text/html,application/xhtml+xml"})
    final = str(resp.url)
    try:
        check_public_url(final)
    except ValueError as exc:
        raise FetchError(str(exc)) from exc
    ctype = resp.headers.get("content-type", "")
    if "html" not in ctype and "xml" not in ctype:
        raise FetchError("This link is not a web page.")
    return final, resp.text[:MAX_PAGE_BYTES]


# --------------------------------------------------------------------------- JSON-LD


def _walk(node: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(node, list):
        for x in node:
            out += _walk(x)
    elif isinstance(node, dict):
        t = node.get("@type")
        types = t if isinstance(t, list) else [t]
        if "JobPosting" in types:
            out.append(node)
        for key in ("@graph", "itemListElement", "item", "mainEntity"):
            if key in node:
                out += _walk(node[key])
    return out


def _ld_location(job: dict[str, Any]) -> str:
    locs = job.get("jobLocation")
    locs = locs if isinstance(locs, list) else [locs] if locs else []
    parts: list[str] = []
    for loc in locs:
        addr = (loc or {}).get("address") if isinstance(loc, dict) else None
        if isinstance(addr, dict):
            country = addr.get("addressCountry")
            if isinstance(country, dict):
                country = country.get("name")
            piece = ", ".join(str(x) for x in (addr.get("addressLocality"), addr.get("addressRegion"), country) if x)
            if piece and piece not in parts:
                parts.append(piece)
        elif isinstance(addr, str) and addr not in parts:
            parts.append(addr)
    return "; ".join(parts)


def _ld_salary(job: dict[str, Any]) -> str | None:
    sal = job.get("baseSalary")
    if not isinstance(sal, dict):
        return None
    val = sal.get("value")
    cur = sal.get("currency") or ""
    if isinstance(val, dict):
        lo, hi, unit = val.get("minValue"), val.get("maxValue"), val.get("unitText") or ""
        amount = f"{lo} - {hi}" if lo and hi else str(lo or hi or val.get("value") or "")
        return f"{cur} {amount} {unit.lower()}".strip() if amount else None
    return f"{cur} {val}".strip() if val else None


def jobs_from_jsonld(blocks: list[str], page_url: str, company: str) -> list[JobItem]:
    items: list[JobItem] = []
    for raw in blocks:
        try:
            data = json.loads(raw.strip())
        except ValueError:
            continue
        for job in _walk(data):
            title = strip_tags(str(job.get("title") or ""))
            if not title:
                continue
            url = urljoin(page_url, str(job.get("url") or "")) if job.get("url") else page_url
            ident = job.get("identifier")
            ident = ident.get("value") if isinstance(ident, dict) else ident
            org = job.get("hiringOrganization")
            org_name = org.get("name") if isinstance(org, dict) else org
            location = _ld_location(job)
            etype = job.get("employmentType")
            remote = str(job.get("jobLocationType") or "").upper() == "TELECOMMUTE"
            items.append(JobItem(
                source="page",
                external_id=f"{urlparse(page_url).netloc}:{ident or url}:{title}"[:250],
                title=title,
                company=str(org_name or company),
                location=location,
                is_remote=True if remote else looks_remote(location),
                employment_type=", ".join(etype) if isinstance(etype, list) else (str(etype) if etype else None),
                salary=_ld_salary(job),
                url=url,
                description=html_to_text(str(job.get("description") or "")) or None,
                posted_at=to_date(job.get("datePosted")),
            ))
    return items


# --------------------------------------------------------------------------- AI reading


_AI_PROMPT = """You are reading a company's careers web page. List the job openings that appear on it.
Only include real job openings that are listed on this page (not menu links, departments, blog posts or
benefits). For each one give its title, its location if shown, and the link from the LINKS list that opens
that job. Do not invent jobs or links. If the page lists no jobs, return an empty list.

Return JSON: {"jobs": [{"title": "...", "location": "...", "url": "..."}]}

PAGE TEXT:
{text}

LINKS (text -> url):
{links}
"""


def jobs_from_ai(text: str, links: list[tuple[str, str]], page_url: str, company: str) -> list[JobItem] | None:
    """Ask Gemini to list the jobs on the page. Returns None when no key is configured or the call fails."""
    from app.ai.provider import get_provider

    provider = get_provider()
    if not provider.is_configured:
        return None
    abs_links = []
    for label, href in links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        abs_links.append((label[:120], urljoin(page_url, href)))
    link_lines = "\n".join(f"{t} -> {u}" for t, u in abs_links[:600])
    prompt = _AI_PROMPT.replace("{text}", text[:MAX_AI_CHARS]).replace("{links}", link_lines[:MAX_AI_CHARS])
    data = provider.generate_json(prompt)
    if not isinstance(data, dict):
        return None
    valid_urls = {u.rstrip("/") for _t, u in abs_links}
    low_text = text.lower()
    items: list[JobItem] = []
    for job in data.get("jobs") or []:
        if not isinstance(job, dict):
            continue
        title = strip_tags(str(job.get("title") or ""))
        url = urljoin(page_url, str(job.get("url") or "")).rstrip("/")
        # grounding: the title must be on the page and the link must be one of the page's links
        if not title or title.lower() not in low_text or url not in valid_urls:
            continue
        location = strip_tags(str(job.get("location") or ""))
        items.append(JobItem(
            source="page",
            external_id=f"{urlparse(page_url).netloc}:{url}:{title}"[:250],
            title=title,
            company=company,
            location=location,
            is_remote=looks_remote(location),
            url=url,
        ))
    return items


# --------------------------------------------------------------------------- entry point


_JOB_HREF = re.compile(r"/(jobs?|positions?|openings?|vacanc(?:y|ies)|requisitions?|job-?details?|careers?/[^/]+/[^/]+)/[^/?#]*\d|[?&](job_?id|req_?id|jid|requisition)=", re.I)
_NOT_TITLE = re.compile(r"^(apply|apply now|apply here|quick apply|view|read more|learn more|know more|see all|see details|all jobs|search|login|sign in|"
                        r"home|careers?|jobs?|next|previous|load more|explore|view all|view job|view more|view details|details|show more|share|save|\d+)$", re.I)


# link texts and headings that are not a job's title (buttons, "see more", documents, page headings)
_GENERIC_TITLE = re.compile(
    r"^(apply( now| here| online| today)?|quick apply|view( and apply)?( job| jobs| details| more| all)?|read more|learn more|"
    r"know more|see (all|details|more)|more( details| info)?|details|click here|download|share|save|"
    r"careers?( at .+)?|jobs?( at .+)?|(current |latest |all )?(job )?(openings|opportunities|vacancies)|open (positions|roles)|"
    r"multiple (positions|openings|vacancies)( available)?|join (us|our team)|work with us|"
    r"और देखें|अधिक (पढ़ें|जानें|देखें)|यहाँ क्लिक करें|डाउनलोड)[\s.!:>»→-]*$|^transcript\b|\((pdf|doc|docx)\b[^)]*\)\s*$",
    re.I,
)


def real_jobs(items: list[JobItem]) -> list[JobItem]:
    """Drop entries whose title is a button, a "see more" link, a document or a heading, and repeats."""
    seen: set[tuple[str, str]] = set()
    out: list[JobItem] = []
    for it in items:
        title = re.sub(r"\s+", " ", it.title).strip()
        if len(title) < 3 or _GENERIC_TITLE.search(title):
            continue
        key = (title.lower(), (it.url or "").split("#")[0].rstrip("/"))
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def jobs_from_links(links: list[tuple[str, str]], page_url: str, company: str) -> list[JobItem]:
    """Job links on a page whose list was drawn by JavaScript: links that look like a single job's page, with
    the link text as the title. Needs at least 3 distinct jobs, so a stray link is not taken for a job list."""
    seen: set[str] = set()
    items: list[JobItem] = []
    for label, href in links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        url = urljoin(page_url, href).split("#")[0]
        title = re.sub(r"\s+", " ", label).strip()
        if not (8 <= len(title) <= 140) or _NOT_TITLE.match(title) or not _JOB_HREF.search(url) or url in seen:
            continue
        seen.add(url)
        items.append(JobItem(source="page", external_id=f"{urlparse(page_url).netloc}:{url}:{title}"[:250],
                             title=title, company=company, url=url))
    return items if len(items) >= 3 else []


_LIST_TEXT = re.compile(
    r"\b((search|view|see|browse|explore|find|all|current|open|latest|our)\s+(all\s+|our\s+|current\s+|open\s+)?"
    r"(jobs?|openings?|positions?|roles?|opportunities|vacanc(y|ies)|requisitions?)|job\s*(search|openings?|listings?|board)|"
    r"(open|available)\s+positions?|current\s+vacanc(y|ies)|search\s+(and|&)\s+apply)\b", re.I)
_LIST_HREF = re.compile(
    r"(job-?search|search-?results|search-?jobs|jobs?/search|/jobs/?($|[?#])|/openings|/vacanc|/open-positions|"
    r"/current-openings|/careers?/(jobs|search|openings|opportunities)|/job-?list|/requisitions|candidate/jobs|/careersection/)", re.I)
# job boards whose pages are never read (their terms forbid it)
_NEVER_FOLLOW = ("linkedin.com", "naukri.com", "indeed.", "glassdoor.", "monster.", "foundit.in", "shine.com", "instahyre.com")


def find_list_links(links: list[tuple[str, str]], page_url: str) -> list[str]:
    """The page's own links to its full job list ("Search jobs", "View openings", .../job-search), best first."""
    here = page_url.split("#")[0].rstrip("/")
    scored: dict[str, int] = {}
    for label, href in links:
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        url = urljoin(page_url, href).split("#")[0]
        host = urlparse(url).netloc.lower()
        if not url.startswith("http") or url.rstrip("/") == here or any(b in host for b in _NEVER_FOLLOW):
            continue
        if _JOB_HREF.search(url):  # a single job's page, not the list
            continue
        score = (2 if _LIST_TEXT.search(label or "") else 0) + (1 if _LIST_HREF.search(url) else 0)
        if score and re.search(r"[?&](categor|team|department|function|location)|/c/", url, re.I):
            score -= 1  # a filtered part of the list, not the whole list
        if score > 0:
            scored[url] = max(score, scored.get(url, 0))
    return sorted(scored, key=lambda u: (-scored[u], len(u)))


def _parse(html: str) -> _PageParser:
    parser = _PageParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        pass
    return parser


def _read_html(html: str, final_url: str, company: str, *, rendered: bool) -> tuple[list[JobItem], str, bool]:
    """(jobs, method, page had text). Structured data first, then the AI reader, then job links."""
    parser = _parse(html)
    items = jobs_from_jsonld(parser.jsonld, final_url, company)
    if items:
        return items, "structured", True
    text = html_to_text(html)
    ai_items = jobs_from_ai(text, parser.links, final_url, company) if len(text) > 200 else None
    if ai_items:
        ai_items = real_jobs(ai_items)
        if ai_items:
            return ai_items, "ai", True
    titled = [(first or label, href) for (label, href), first in zip(parser.links, parser.link_firsts)]
    link_items = real_jobs(jobs_from_links(titled, final_url, company))
    if link_items:
        return link_items, "links", True
    return [], ("ai-none" if ai_items is None else "ai-empty") if len(text) >= 500 else "js", len(text) >= 500


def _platform_result(client: httpx.Client, blob: str, company: str, query: Query) -> FetchResult | None:
    """A known hiring platform the page links to or loads its jobs from, read directly (the whole list)."""
    from app.jobs.connectors import COMPANY_FETCHERS
    from app.jobs.detect import find_embedded_source

    spec = find_embedded_source(blob)
    if spec is None or spec.platform == "page" or spec.platform not in COMPANY_FETCHERS:
        return None
    try:
        result = COMPANY_FETCHERS[spec.platform](client, {**spec.params, "name": company}, query)
    except FetchError:
        return None
    if not result.items:
        return None
    result.meta.update(detected=spec.model_dump())
    return result


def _render(client: httpx.Client, url: str, company: str, query: Query) -> tuple[FetchResult | None, list[str], bool]:
    """Run the page's JavaScript in the headless browser (when set up) and read it.
    Returns (result, the rendered page's job-list links, page had text)."""
    from app.jobs.connectors.browser import render_page

    if time.time() < _browser_skip.get(url, 0):  # a page the browser found nothing on is not tried again for a day
        return None, [], False
    shown = render_page(url)
    if not shown:
        return None, [], False
    rendered_url, rendered_html, requested = shown
    result = _platform_result(client, "\n".join(requested) + "\n" + rendered_html, company, query)
    if result:
        result.meta["method"] = "browser-platform"
        return result, [], True
    items, method, has_text = _read_html(rendered_html, rendered_url, company, rendered=True)
    if items:
        return FetchResult(items=items, complete=True, meta={"method": "browser-" + method}), [], True
    _browser_skip[url] = time.time() + 24 * 3600
    return None, find_list_links(_parse(rendered_html).links, rendered_url), has_text


def _try_list_page(client: httpx.Client, url: str, company: str, query: Query) -> FetchResult | None:
    """Read a page the careers page links to as its job list (plain first, then rendered)."""
    try:
        if not robots_allowed(client, check_public_url(url)):
            return None
        final, html = fetch_page_html(client, url)
    except (FetchError, ValueError):
        return None
    result = _platform_result(client, html, company, query)
    if result is None:
        items, method, _ = _read_html(html, final, company, rendered=False)
        result = FetchResult(items=items, complete=True, meta={"method": method}) if items else None
    if result is None:
        result, _, _ = _render(client, final, company, query)
    if result is not None:
        result.meta["list_page"] = final
    return result


def fetch_page(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    url = params["url"]
    company = params.get("name", "")
    final_url, html = fetch_page_html(client, url)
    # 1. a hiring platform the page links to, then jobs written into the page itself
    result = _platform_result(client, html, company, query)
    if result:
        result.meta["method"] = "platform"
        return result
    items, method, has_text = _read_html(html, final_url, company, rendered=False)
    if items:
        return FetchResult(items=items, complete=True, meta={"method": method})
    # 2. the page's own "Search jobs" / "View openings" link (careers home pages often show no jobs)
    tried: set[str] = set()
    for link in find_list_links(_parse(html).links, final_url)[:2]:
        tried.add(link)
        result = _try_list_page(client, link, company, query)
        if result:
            return result
    # 3. the job pages the site lists in its sitemap for search engines
    from app.jobs.connectors.sitemap import fetch_sitemap, find_job_sitemap

    sitemap = find_job_sitemap(client, final_url)
    if sitemap:
        try:
            result = fetch_sitemap(client, {"url": sitemap, "name": company}, query)
        except FetchError:
            result = None
        if result and result.items:
            result.meta.update(method="sitemap", detected={"platform": "sitemap", "params": {"url": sitemap}})
            return result
    # 4. the page drawn by its JavaScript, and then the job-list link that only the drawn page shows
    result, more_links, rendered_text = _render(client, final_url, company, query)
    if result:
        return result
    has_text = has_text or rendered_text
    for link in [x for x in more_links if x not in tried][:1]:
        result = _try_list_page(client, link, company, query)
        if result:
            return result
    if not has_text:
        msg = ("This page loads its job list with JavaScript, so no jobs could be read from it. "
               "Try pasting the link of the page that shows the actual list of jobs.")
    elif method == "ai-none":
        msg = "No job listings could be read from this page automatically."
    else:
        msg = "No job openings were found on this page."
    return FetchResult(items=[], complete=False, error=msg, meta={"method": "none"})


def detail_page(client: httpx.Client, url: str) -> str:
    """Full description of a job found on a careers page (from its own job page)."""
    final_url, html = fetch_page_html(client, url)
    parser = _PageParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        pass
    ld = jobs_from_jsonld(parser.jsonld, final_url, "")
    if ld and ld[0].description:
        return ld[0].description
    return clean_text(html_to_text(html))[:20_000]
