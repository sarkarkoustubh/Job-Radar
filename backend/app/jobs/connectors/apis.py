"""Free public job APIs and feeds that need no key (and USAJOBS, which needs a free one).

Each returns its whole current list (or the first pages of it); the user's keywords filter it locally,
like a company's job list. Remote OK asks for a link back to it: every job links to its Remote OK page.
"""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.jobs.http import FetchError, get_json, request
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import html_to_text, looks_remote, strip_tags, to_date

MAX_ITEMS = 600


def _epoch_date(value: Any) -> str | None:
    try:
        return datetime.fromtimestamp(int(value), tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return to_date(value)


def _salary(lo: Any, hi: Any, currency: str = "", period: str = "") -> str | None:
    try:
        lo_i = int(float(lo)) if lo not in (None, "", 0, "0") else None
        hi_i = int(float(hi)) if hi not in (None, "", 0, "0") else None
    except (TypeError, ValueError):
        return None
    if not lo_i and not hi_i:
        return None
    amount = f"{lo_i:,} - {hi_i:,}" if lo_i and hi_i and lo_i != hi_i else f"{(lo_i or hi_i):,}"
    return " ".join(x for x in (currency, amount, f"/ {period}" if period else "") if x)


def _listify(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if v]
    if isinstance(value, str) and value:
        return [value]
    return []


# --------------------------------------------------------------------------- remote-work boards


def fetch_remotive(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Remotive: every open remote job in one call (the API asks for no more than a few calls a day)."""
    data = get_json(client, "https://remotive.com/api/remote-jobs")
    items = [JobItem(
        source="remotive", external_id=f"remotive:{j.get('id')}", title=strip_tags(j.get("title")),
        company=strip_tags(j.get("company_name")), location=j.get("candidate_required_location") or "Remote",
        is_remote=True, employment_type=(j.get("job_type") or "").replace("_", " ").capitalize() or None,
        department=j.get("category") or None, salary=j.get("salary") or None, url=j.get("url") or "",
        description=html_to_text(j.get("description")) or None, posted_at=to_date(j.get("publication_date")),
    ) for j in (data.get("jobs") or [])[:MAX_ITEMS]]
    return FetchResult(items=[i for i in items if i.url and i.title], complete=True)


def fetch_arbeitnow(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Arbeitnow: jobs in Germany and Europe (and remote), 100 per page; the first pages are read."""
    items: list[JobItem] = []
    url: str | None = "https://www.arbeitnow.com/api/job-board-api"
    for _page in range(3):
        if not url:
            break
        data = get_json(client, url)
        for j in data.get("data") or []:
            items.append(JobItem(
                source="arbeitnow", external_id=f"arbeitnow:{j.get('slug')}", title=strip_tags(j.get("title")),
                company=strip_tags(j.get("company_name")), location=j.get("location") or "",
                is_remote=bool(j.get("remote")) or None,
                employment_type=", ".join(_listify(j.get("job_types"))[:2]) or None, url=j.get("url") or "",
                description=html_to_text(j.get("description")) or None, posted_at=_epoch_date(j.get("created_at")),
            ))
        url = (data.get("links") or {}).get("next")
    return FetchResult(items=[i for i in items if i.url and i.title], complete=False)


def fetch_remoteok(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    data = get_json(client, "https://remoteok.com/api")
    items: list[JobItem] = []
    for j in data if isinstance(data, list) else []:
        if not isinstance(j, dict) or not j.get("id") or not j.get("position"):
            continue  # the first entry is the API's terms of use
        items.append(JobItem(
            source="remoteok", external_id=f"remoteok:{j.get('id')}", title=strip_tags(j.get("position")),
            company=strip_tags(j.get("company")), location=j.get("location") or "Remote", is_remote=True,
            salary=_salary(j.get("salary_min"), j.get("salary_max"), "USD", "year"),
            url=j.get("url") or f"https://remoteok.com/remote-jobs/{j.get('slug')}",
            description=html_to_text(j.get("description")) or None, posted_at=to_date(j.get("date")),
            apply_url=j.get("apply_url") or None,
        ))
    return FetchResult(items=items[:MAX_ITEMS], complete=True)


def fetch_himalayas(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    items: list[JobItem] = []
    for offset in range(0, 100, 20):
        data = get_json(client, f"https://himalayas.app/jobs/api?limit=20&offset={offset}")
        jobs = data.get("jobs") or []
        for j in jobs:
            places = _listify(j.get("locationRestrictions"))
            items.append(JobItem(
                source="himalayas", external_id=f"himalayas:{j.get('guid') or j.get('applicationLink')}"[:250],
                title=strip_tags(j.get("title")), company=strip_tags(j.get("companyName")),
                location=", ".join(places[:4]) or "Remote", is_remote=True,
                employment_type=j.get("employmentType") or None,
                experience_level=", ".join(_listify(j.get("seniority"))[:2]) or None,
                salary=_salary(j.get("minSalary"), j.get("maxSalary"), j.get("currency") or "", j.get("salaryPeriod") or ""),
                department=", ".join(_listify(j.get("parentCategories") or j.get("categories"))[:2]) or None,
                url=j.get("applicationLink") or j.get("guid") or "",
                description=html_to_text(j.get("description")) or strip_tags(j.get("excerpt")) or None,
                posted_at=_epoch_date(j.get("pubDate")),
            ))
        if len(jobs) < 20:
            break
    return FetchResult(items=[i for i in items if i.url and i.title], complete=False)


def fetch_jobicy(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    data = get_json(client, "https://jobicy.com/api/v2/remote-jobs?count=100")
    items = [JobItem(
        source="jobicy", external_id=f"jobicy:{j.get('id')}", title=strip_tags(j.get("jobTitle")),
        company=strip_tags(j.get("companyName")), location=j.get("jobGeo") or "Remote", is_remote=True,
        employment_type=", ".join(_listify(j.get("jobType"))) or None, experience_level=j.get("jobLevel") or None,
        department=", ".join(_listify(j.get("jobIndustry"))) or None,
        salary=_salary(j.get("salaryMin"), j.get("salaryMax"), j.get("salaryCurrency") or "", j.get("salaryPeriod") or ""),
        url=j.get("url") or "", description=html_to_text(j.get("jobDescription")) or strip_tags(j.get("jobExcerpt")) or None,
        posted_at=to_date(j.get("pubDate")), apply_by=to_date(j.get("expiryDate")),
    ) for j in data.get("jobs") or []]
    return FetchResult(items=[i for i in items if i.url and i.title], complete=True)


def fetch_workingnomads(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    data = get_json(client, "https://www.workingnomads.com/api/exposed_jobs/")
    items = [JobItem(
        source="workingnomads", external_id=f"workingnomads:{j.get('url')}"[:250], title=strip_tags(j.get("title")),
        company=strip_tags(j.get("company_name")), location=j.get("location") or "Remote", is_remote=True,
        department=j.get("category_name") or None, url=j.get("url") or "",
        description=html_to_text(j.get("description")) or None, posted_at=to_date(j.get("pub_date")),
    ) for j in data if isinstance(j, dict)] if isinstance(data, list) else []
    return FetchResult(items=[i for i in items if i.url and i.title], complete=True)


# --------------------------------------------------------------------------- United Nations


_UN_FIELD_RE = re.compile(r"^\s*([A-Za-z/ ]+?)\s*:\s*(.*?)\s*$")


def _us_date(text: str) -> str | None:
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text or "")
    if not m:
        return None
    try:
        return datetime(int(m.group(3)), int(m.group(1)), int(m.group(2))).date().isoformat()
    except ValueError:
        return None


def fetch_un_careers(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """The UN Secretariat's official job feed (careers.un.org): every opening, with its duty station and deadline."""
    resp = request(client, "GET", "https://careers.un.org/jobfeed")
    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as exc:
        raise FetchError("The UN job feed could not be read.") from exc
    items: list[JobItem] = []
    for it in root.iter("item"):
        fields: dict[str, str] = {}
        for line in html_to_text(it.findtext("description") or "").splitlines():
            m = _UN_FIELD_RE.match(line)
            if m:
                fields[m.group(1).strip().lower()] = m.group(2)
        link = (it.findtext("link") or "").strip()
        title = re.sub(r"\s+", " ", (it.findtext("title") or "")).strip(" ,")
        if not link or not title:
            continue
        level = fields.get("level", "")
        items.append(JobItem(
            source="un", external_id=f"un:{fields.get('job id') or link}", title=title[:300],
            company=fields.get("department/office") or "United Nations", location=fields.get("duty station", ""),
            is_remote=looks_remote(fields.get("duty station")), department=fields.get("job family") or None,
            experience_level=level or None, url=link,
            description="\n".join(f"{k.title()}: {v}" for k, v in fields.items() if v) or None,
            posted_at=_us_date(fields.get("posted date", "")), apply_by=_us_date(fields.get("deadline", "")),
        ))
    return FetchResult(items=items[:MAX_ITEMS * 2], complete=True)


# --------------------------------------------------------------------------- Hacker News "Who is hiring?"


def fetch_hn_hiring(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """This month's 'Ask HN: Who is hiring?' thread: each top-level comment is a job post by the company."""
    hits = get_json(client, "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=6")
    story = next((h for h in hits.get("hits") or [] if "who is hiring" in str(h.get("title", "")).lower()), None)
    if story is None:
        return FetchResult(complete=False, error="This month's thread was not found.")
    thread = get_json(client, f"https://hn.algolia.com/api/v1/items/{story['objectID']}")
    month = to_date(story.get("created_at"))
    items: list[JobItem] = []
    for c in thread.get("children") or []:
        text = html_to_text(c.get("text"))
        if not text or len(text) < 60:
            continue
        first = text.splitlines()[0]
        parts = [p.strip() for p in re.split(r"\s+\|\s+", first) if p.strip()]
        if len(parts) < 2:
            continue
        company = re.sub(r"\(.*?\)|https?://\S+", "", parts[0]).strip()[:120]
        role = next((p for p in parts[1:] if re.search(r"engineer|developer|scientist|designer|manager|lead|analyst|"
                                                        r"architect|researcher|sre|devops|product|data|intern", p, re.I)), parts[1])
        loc = next((p for p in parts[1:] if re.search(r"remote|onsite|on-site|hybrid|,|\b[A-Z]{2}\b", p) and p != role), "")
        items.append(JobItem(
            source="hn", external_id=f"hn:{c.get('id')}", title=f"{role[:200]}", company=company,
            location=loc[:200], is_remote=looks_remote(first), url=f"https://news.ycombinator.com/item?id={c.get('id')}",
            description=text[:20000], posted_at=to_date(c.get("created_at")) or month,
        ))
    return FetchResult(items=items, complete=True)


# --------------------------------------------------------------------------- USAJOBS (free key)


def usajobs_configured() -> bool:
    return bool(os.environ.get("USAJOBS_API_KEY", "").strip() and os.environ.get("USAJOBS_EMAIL", "").strip())


def fetch_usajobs(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """US federal jobs from the official USAJOBS API (needs USAJOBS_API_KEY and USAJOBS_EMAIL in .env)."""
    if not usajobs_configured():
        return FetchResult(complete=False, error="USAJOBS needs a free API key (USAJOBS_API_KEY and USAJOBS_EMAIL in .env).")
    q = {"ResultsPerPage": "250", "Keyword": query.keywords.strip(), "LocationName": query.location.strip()}
    data = get_json(client, "https://data.usajobs.gov/api/search?" + urlencode({k: v for k, v in q.items() if v}), headers={
        "Host": "data.usajobs.gov", "User-Agent": os.environ["USAJOBS_EMAIL"].strip(),
        "Authorization-Key": os.environ["USAJOBS_API_KEY"].strip(),
    })
    items: list[JobItem] = []
    for r in ((data.get("SearchResult") or {}).get("SearchResultItems") or []):
        d = r.get("MatchedObjectDescriptor") or {}
        pay = (d.get("PositionRemuneration") or [{}])[0]
        details = ((d.get("UserArea") or {}).get("Details") or {})
        items.append(JobItem(
            source="usajobs", external_id=f"usajobs:{d.get('PositionID') or r.get('MatchedObjectId')}",
            title=strip_tags(d.get("PositionTitle")), company=d.get("OrganizationName") or d.get("DepartmentName") or "",
            location=d.get("PositionLocationDisplay") or "", is_remote=looks_remote(d.get("PositionLocationDisplay")),
            employment_type=", ".join(x.get("Name", "") for x in d.get("PositionSchedule") or []) or None,
            salary=_salary(pay.get("MinimumRange"), pay.get("MaximumRange"), "USD", (pay.get("Description") or "").lower()),
            url=d.get("PositionURI") or "",
            description="\n\n".join(x for x in (d.get("QualificationSummary"), details.get("MajorDuties") and
                                                 "\n".join(details["MajorDuties"]), details.get("Education")) if x) or None,
            posted_at=to_date(d.get("PublicationStartDate")), apply_by=to_date(d.get("ApplicationCloseDate")),
        ))
    return FetchResult(items=[i for i in items if i.url and i.title], complete=False)


# --------------------------------------------------------------------------- MyCareersFuture (Singapore)

MCF_PAGES = 3  # 100 jobs a page


def fetch_mycareersfuture(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """MyCareersFuture, Singapore's national jobs portal (Workforce Singapore): its public job API,
    searched with the user's keywords (newest jobs when there are none)."""
    items: list[JobItem] = []
    for page in range(MCF_PAGES):
        q = {"limit": "100", "page": str(page), "search": query.keywords.strip()}
        data = get_json(client, "https://api.mycareersfuture.gov.sg/v2/jobs?" + urlencode({k: v for k, v in q.items() if v}))
        rows = data.get("results") or []
        for j in rows:
            meta = j.get("metadata") or {}
            company = (j.get("hiringCompany") or {}).get("name") or (j.get("postedCompany") or {}).get("name") or ""
            pay = j.get("salary") or {}
            period = ((pay.get("type") or {}).get("salaryType") or "").lower()
            districts = (j.get("address") or {}).get("districts") or []
            area = ", ".join(d.get("location", "") for d in districts if d.get("location") and d.get("location") != "Islandwide")
            if ((j.get("status") or {}).get("jobStatus") or "Open") != "Open":
                continue
            items.append(JobItem(
                source="mycareersfuture", external_id=f"mcf:{j.get('uuid')}", title=strip_tags(j.get("title")),
                company=strip_tags(company).title() if company.isupper() else strip_tags(company),
                location=f"{area}, Singapore" if area else "Singapore",
                employment_type=", ".join(x.get("employmentType", "") for x in j.get("employmentTypes") or []) or None,
                department=", ".join(x.get("category", "") for x in j.get("categories") or []) or None,
                salary=None if meta.get("isHideSalary") else _salary(pay.get("minimum"), pay.get("maximum"), "SGD", period),
                url=meta.get("jobDetailsUrl") or "", description=html_to_text(j.get("description")) or None,
                posted_at=to_date(meta.get("newPostingDate") or meta.get("originalPostingDate")),
                apply_by=to_date(meta.get("expiryDate")),
            ))
        if len(rows) < 100:
            break
    return FetchResult(items=[i for i in items if i.url and i.title], complete=False)


API_FETCHERS = {
    "remotive": fetch_remotive,
    "arbeitnow": fetch_arbeitnow,
    "remoteok": fetch_remoteok,
    "himalayas": fetch_himalayas,
    "jobicy": fetch_jobicy,
    "workingnomads": fetch_workingnomads,
    "un": fetch_un_careers,
    "hn": fetch_hn_hiring,
    "usajobs": fetch_usajobs,
    "mycareersfuture": fetch_mycareersfuture,
}
API_LABELS = {
    "remotive": "Remotive", "arbeitnow": "Arbeitnow", "remoteok": "Remote OK", "himalayas": "Himalayas",
    "jobicy": "Jobicy", "workingnomads": "Working Nomads", "un": "UN Careers", "hn": "Hacker News",
    "usajobs": "USAJOBS", "notices": "Official notice board", "mycareersfuture": "MyCareersFuture",
    "listing": "Job board page",
}
