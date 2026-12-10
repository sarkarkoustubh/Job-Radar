"""Jobs from the sitemap a careers site publishes for search engines.

Many large careers sites (SAP SuccessFactors, Phenom and others) draw their job list with JavaScript, so
the page itself shows no jobs, but they list every job page in a sitemap, which their robots.txt points
search engines to. The newest job pages that match the search words are read one by one for the title,
place and description.
"""

from __future__ import annotations

import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlparse

import httpx

from app.jobs.http import FetchError, request, robots_allowed, robots_sitemaps
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import html_to_text, location_matches, looks_remote, strip_tags, to_date

SITEMAP_MAX_BYTES = 8_000_000
PAGES_PER_SEARCH = 20
CACHE_S = 3 * 3600
MIN_JOBS = 5

_JOB_URL = re.compile(r"/(job|jobs|job-?details?|jobdetail|position|requisition|vacanc(?:y|ies)|opening)s?/[^?#]*\d", re.I)
_cache: dict[str, tuple[float, list[tuple[str, str]]]] = {}
_lock = threading.Lock()


def _entries(xml: str) -> list[tuple[str, str]]:
    out = []
    for block in re.findall(r"<(?:url|sitemap)>(.*?)</(?:url|sitemap)>", xml, re.S | re.I):
        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, re.S | re.I)
        if loc:
            mod = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, re.S | re.I)
            out.append((loc.group(1).replace("&amp;", "&"), mod.group(1) if mod else ""))
    return out


def _read(client: httpx.Client, url: str, depth: int = 0) -> list[tuple[str, str]]:
    if url.endswith(".gz") or not robots_allowed(client, url):
        return []
    try:
        resp = request(client, "GET", url, retries=1, headers={"Accept": "application/xml,text/xml"})
    except FetchError:
        return []
    xml = resp.text[:SITEMAP_MAX_BYTES]
    if "<sitemapindex" in xml[:2000].lower() and depth == 0:
        children = [loc for loc, _ in _entries(xml)]
        jobby = [c for c in children if re.search(r"job|career|position|vacanc|requisition", c, re.I)]
        found: list[tuple[str, str]] = []
        for child in (jobby or children)[:4]:
            found += _read(client, child, 1)
        return found
    return _entries(xml)


def job_urls(client: httpx.Client, sitemap_url: str) -> list[tuple[str, str]]:
    """(job page address, last changed) for every job page in the sitemap, cached for a few hours."""
    with _lock:
        hit = _cache.get(sitemap_url)
    if hit and time.time() - hit[0] < CACHE_S:
        return hit[1]
    jobs = [(u, m) for u, m in _read(client, sitemap_url) if _JOB_URL.search(urlparse(u).path)]
    with _lock:
        _cache[sitemap_url] = (time.time(), jobs)
    return jobs


def find_job_sitemap(client: httpx.Client, page_url: str) -> str | None:
    """A sitemap of the careers site that lists its job pages, or None."""
    p = urlparse(page_url)
    origin = f"{p.scheme}://{p.netloc}"
    candidates = [u for u in robots_sitemaps(client, page_url) if urlparse(u).netloc == p.netloc]
    candidates.append(origin + "/sitemap.xml")
    for url in list(dict.fromkeys(candidates))[:4]:
        if len(job_urls(client, url)) >= MIN_JOBS:
            return url
    return None


def _slug_words(url: str) -> str:
    return re.sub(r"[-_/+.%]+", " ", unquote(urlparse(url).path)).lower()


def _meta(html: str, *names: str) -> str:
    for name in names:
        m = re.search(rf'<meta[^>]+(?:property|name)="{re.escape(name)}"[^>]+content="([^"]*)"', html, re.I) or re.search(
            rf'<meta[^>]+content="([^"]*)"[^>]+(?:property|name)="{re.escape(name)}"', html, re.I)
        if m and m.group(1).strip():
            return strip_tags(m.group(1))
    return ""


def _itemprop(html: str, prop: str) -> str:
    m = re.search(rf'itemprop="{prop}"[^>]*>(.*?)</(?:span|div|p|h1|h2|td)>', html, re.S | re.I)
    return m.group(1) if m else ""


def _read_job(client: httpx.Client, url: str, lastmod: str, company: str) -> JobItem | None:
    from app.jobs.connectors.page import _parse, jobs_from_jsonld

    try:
        resp = request(client, "GET", url, retries=1, headers={"Accept": "text/html"})
    except FetchError:
        return None
    html = resp.text[:2_000_000]
    ld = jobs_from_jsonld(_parse(html).jsonld, url, company)
    if ld:
        job = ld[0]
        return job.model_copy(update={"url": url, "external_id": f"{urlparse(url).netloc}:{url}"[:250],
                                      "posted_at": job.posted_at or to_date(lastmod[:10])})
    title = strip_tags(_itemprop(html, "title")) or _meta(html, "og:title", "twitter:title")
    if not title:
        m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
        title = re.split(r"\s+[|–—-]\s+", strip_tags(m.group(1)) if m else "")[0]
    title = re.sub(r"\s+", " ", title).strip()
    if not title or len(title) > 160:
        return None
    location = strip_tags(_itemprop(html, "addressLocality") or _itemprop(html, "jobLocation"))
    if not location:
        m = re.search(r'class="[^"]*jobGeoLocation[^"]*"[^>]*>(.*?)<', html, re.S | re.I)
        location = strip_tags(m.group(1)) if m else ""
    if not location:  # labelled fields ("City:", "Country:") on SuccessFactors-style job pages
        found = {}
        for label, value in re.findall(r">\s*(City|State/Province|Country(?:/Region)?|Location)\s*:\s*<[^>]*>\s*(?:<[^>]+>\s*)*([^<]{2,80})<", html, re.I):
            found.setdefault(label.lower().split("/")[0], strip_tags(value).strip())
        location = ", ".join(dict.fromkeys(v for k in ("location", "city", "state", "country") if (v := found.get(k))))
    description = html_to_text(_itemprop(html, "description")) or None
    return JobItem(
        source="page",
        external_id=f"{urlparse(url).netloc}:{url}"[:250],
        title=title,
        company=company,
        location=location,
        is_remote=looks_remote(location),
        url=url,
        description=description,
        posted_at=to_date(lastmod[:10]) if lastmod else None,
    )


def fetch_sitemap(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    sitemap_url, company = params["url"], params.get("name", "")
    if not robots_allowed(client, sitemap_url):
        raise FetchError("This site asks automated tools not to read its job list.")
    entries = job_urls(client, sitemap_url)
    if not entries:
        raise FetchError("This site's job list could not be read right now.")
    words = [w for w in re.findall(r"[a-z0-9+#]+", query.keywords.lower()) if len(w) >= 2]
    matches = [(u, m) for u, m in entries if all(w in _slug_words(u) for w in words)]
    if query.location.strip():
        near = [(u, m) for u, m in matches if location_matches(_slug_words(u), query.location)]
        matches = near or matches
    matches.sort(key=lambda x: x[1], reverse=True)
    chosen = matches[:PAGES_PER_SEARCH]
    with ThreadPoolExecutor(2) as pool:  # the site limit (http.request) keeps this polite
        items = [j for j in pool.map(lambda e: _read_job(client, e[0], e[1], company), chosen) if j]
    return FetchResult(items=items, complete=False, meta={"total": len(matches)})
