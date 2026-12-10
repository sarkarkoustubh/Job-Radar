"""Connectors for hiring platforms with public job feeds: Greenhouse, Lever, Ashby, SmartRecruiters,
Workday, and Amazon's job search.

Greenhouse, Lever and Ashby return a company's whole job list in one call, so results are cached and
filtered locally. SmartRecruiters, Workday and Amazon can hold thousands of jobs, so they are searched
with the user's keywords and only the first pages are read.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

import httpx

from app.jobs.http import FetchError, get_json, post_json, request, robots_allowed
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import clean_text, html_to_text, looks_remote, relative_date, to_date

MAX_QUERY_RESULTS = 200  # per company, for platforms searched page by page


def _join(*parts: str | None, sep: str = ", ") -> str:
    seen: list[str] = []
    for p in parts:
        p = (p or "").strip()
        if p and p.lower() not in (s.lower() for s in seen):
            seen.append(p)
    return sep.join(seen)


# --------------------------------------------------------------------------- Greenhouse


def fetch_greenhouse(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    token = params["board"]
    data = get_json(client, f"https://boards-api.greenhouse.io/v1/boards/{quote(token)}/jobs?content=true")
    items: list[JobItem] = []
    for j in data.get("jobs", []):
        location = (j.get("location") or {}).get("name") or ""
        depts = [d.get("name") for d in j.get("departments") or [] if d.get("name")]
        desc = html_to_text(j.get("content"))
        items.append(JobItem(
            source="greenhouse",
            external_id=f"{token}:{j['id']}",
            title=(j.get("title") or "").strip(),
            company=j.get("company_name") or params.get("name", ""),
            location=location,
            is_remote=looks_remote(location),
            department=depts[0] if depts else None,
            url=j.get("absolute_url") or f"https://job-boards.greenhouse.io/{token}/jobs/{j['id']}",
            description=desc or None,
            posted_at=to_date(j.get("first_published") or j.get("updated_at")),
        ))
    return FetchResult(items=items, complete=True)


# --------------------------------------------------------------------------- Lever


def _lever_salary(rng: Any) -> str | None:
    if not isinstance(rng, dict) or not rng.get("min"):
        return None
    cur = rng.get("currency") or ""
    top = f" - {rng['max']:,}" if rng.get("max") else ""
    per = f" per {rng['interval'].replace('per-', '').replace('-', ' ')}" if rng.get("interval") else ""
    return f"{cur} {rng['min']:,}{top}{per}".strip()


def fetch_lever(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    site = params["site"]
    host = "api.eu.lever.co" if params.get("region") == "eu" else "api.lever.co"
    data = get_json(client, f"https://{host}/v0/postings/{quote(site)}?mode=json")
    if not isinstance(data, list):
        raise FetchError("This job board was not found. Check the careers page link.")
    items: list[JobItem] = []
    for j in data:
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or ([cat["location"]] if cat.get("location") else [])
        location = _join(*(str(x).title() if str(x).islower() else str(x) for x in locs))
        sections = [j.get("descriptionPlain") or html_to_text(j.get("description"))]
        for lst in j.get("lists") or []:
            sections.append(f"{lst.get('text', '').strip()}\n{html_to_text(lst.get('content'))}")
        sections.append(j.get("additionalPlain") or "")
        workplace = (j.get("workplaceType") or "").lower()
        items.append(JobItem(
            source="lever",
            external_id=f"{site}:{j['id']}",
            title=(j.get("text") or "").strip(),
            company=params.get("name", ""),
            location=location,
            is_remote=True if workplace == "remote" else looks_remote(location),
            employment_type=(cat.get("commitment") or None),
            department=cat.get("department") or cat.get("team"),
            salary=_lever_salary(j.get("salaryRange")),
            url=j.get("hostedUrl") or f"https://jobs.lever.co/{site}/{j['id']}",
            description=clean_text("\n\n".join(s for s in sections if s and s.strip())) or None,
            posted_at=to_date(j.get("createdAt")),
        ))
    return FetchResult(items=items, complete=True)


# --------------------------------------------------------------------------- Ashby


def fetch_ashby(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    org = params["org"]
    data = get_json(client, f"https://api.ashbyhq.com/posting-api/job-board/{quote(org)}?includeCompensation=true")
    items: list[JobItem] = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        extra = [s.get("location") for s in j.get("secondaryLocations") or [] if isinstance(s, dict)]
        location = _join(j.get("location"), *extra)
        comp = (j.get("compensation") or {}).get("compensationTierSummary")
        etype = {"FullTime": "Full-time", "PartTime": "Part-time", "Intern": "Internship", "Contract": "Contract",
                 "Temporary": "Temporary"}.get(j.get("employmentType") or "", j.get("employmentType"))
        items.append(JobItem(
            source="ashby",
            external_id=f"{org}:{j['id']}",
            title=(j.get("title") or "").strip(),
            company=params.get("name", ""),
            location=location,
            is_remote=True if j.get("isRemote") or (j.get("workplaceType") or "").lower() == "remote" else looks_remote(location),
            employment_type=etype,
            department=j.get("department") or j.get("team"),
            salary=comp,
            url=j.get("jobUrl") or f"https://jobs.ashbyhq.com/{org}/{j['id']}",
            description=(j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml"))) or None,
            posted_at=to_date(j.get("publishedAt")),
        ))
    return FetchResult(items=items, complete=True)


# --------------------------------------------------------------------------- SmartRecruiters


def fetch_smartrecruiters(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    cid = params["company"]
    items: list[JobItem] = []
    offset, total = 0, None
    while offset < MAX_QUERY_RESULTS:
        url = f"https://api.smartrecruiters.com/v1/companies/{quote(cid)}/postings?limit=100&offset={offset}"
        if query.keywords.strip():
            url += "&q=" + quote(query.keywords.strip())
        try:
            data = get_json(client, url)
        except FetchError:
            if items:  # keep what was read before the site stopped answering
                break
            raise
        page = data.get("content") or []
        total = data.get("totalFound", 0)
        for j in page:
            loc = j.get("location") or {}
            location = loc.get("fullLocation") or _join(loc.get("city"), loc.get("region"), loc.get("country", "").upper())
            items.append(JobItem(
                source="smartrecruiters",
                external_id=f"{cid}:{j['id']}",
                title=(j.get("name") or "").strip(),
                company=(j.get("company") or {}).get("name") or params.get("name", ""),
                location=location,
                is_remote=True if loc.get("remote") else looks_remote(location),
                employment_type=(j.get("typeOfEmployment") or {}).get("label"),
                department=(j.get("department") or {}).get("label") or (j.get("function") or {}).get("label"),
                experience_level=(j.get("experienceLevel") or {}).get("label"),
                url=f"https://jobs.smartrecruiters.com/{quote(cid)}/{j['id']}",
                detail_ref=j.get("ref") or f"https://api.smartrecruiters.com/v1/companies/{quote(cid)}/postings/{j['id']}",
                posted_at=to_date(j.get("releasedDate")),
            ))
        offset += len(page)
        if not page or offset >= (total or 0):
            break
    complete = not query.keywords.strip() and total is not None and len(items) >= total
    return FetchResult(items=items, complete=complete, meta={"total": total})


def detail_smartrecruiters(client: httpx.Client, ref: str) -> str:
    data = get_json(client, ref)
    sections = ((data.get("jobAd") or {}).get("sections") or {})
    parts = []
    for key in ("jobDescription", "qualifications", "additionalInformation", "companyDescription"):
        sec = sections.get(key) or {}
        if sec.get("text"):
            parts.append(f"{sec.get('title') or ''}\n{html_to_text(sec['text'])}")
    return clean_text("\n\n".join(parts))


# --------------------------------------------------------------------------- Workday


def _workday_base(params: dict[str, str]) -> str:
    return f"https://{params['host']}/wday/cxs/{params['tenant']}/{params['site']}"


def fetch_workday(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    base = _workday_base(params)
    search = query.keywords.strip()
    items: list[JobItem] = []
    offset, total = 0, None
    limit = 100 if search else 60  # Workday rate-limits quickly, so read a few pages only
    while offset < limit:
        try:
            data = post_json(client, f"{base}/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": search})
        except FetchError:
            if items:
                break
            raise
        page = data.get("jobPostings") or []
        if total is None:
            total = data.get("total") or 0
        for j in page:
            path = j.get("externalPath") or ""
            if not path:
                continue
            req_id = (j.get("bulletFields") or [path])[0]
            location = j.get("locationsText") or ""
            items.append(JobItem(
                source="workday",
                external_id=f"{params['tenant']}:{req_id}",
                title=(j.get("title") or "").strip(),
                company=params.get("name", ""),
                location=location,
                is_remote=looks_remote(location, j.get("remoteType")),
                url=f"https://{params['host']}/{params['site']}{path}",
                detail_ref=f"{base}{path}",
                posted_at=relative_date(j.get("postedOn") or ""),
            ))
        offset += len(page)
        if not page or offset >= (total or 0):
            break
        time.sleep(1.0)  # Workday rate-limits quick paging
    return FetchResult(items=items, complete=False, meta={"total": total})


def detail_workday(client: httpx.Client, ref: str) -> dict[str, Any]:
    info = (get_json(client, ref) or {}).get("jobPostingInfo") or {}
    extra = [loc for loc in info.get("additionalLocations") or [] if isinstance(loc, str)]
    return {
        "description": html_to_text(info.get("jobDescription")),
        "location": _join(info.get("location"), *extra),
        "employment_type": info.get("timeType"),
        "posted_at": to_date(info.get("startDate")),
    }


# --------------------------------------------------------------------------- Amazon


def fetch_amazon(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    items: list[JobItem] = []
    offset = 0
    while offset < MAX_QUERY_RESULTS:
        url = (
            "https://www.amazon.jobs/en/search.json?result_limit=100&sort=recent"
            f"&offset={offset}&base_query={quote(query.keywords.strip())}&loc_query={quote(query.location.strip())}"
        )
        try:
            data = get_json(client, url)
        except FetchError:
            if items:
                break
            raise
        page = data.get("jobs") or []
        for j in page:
            desc = "\n\n".join(
                p for p in (
                    html_to_text(j.get("description")),
                    "Basic qualifications\n" + html_to_text(j.get("basic_qualifications")) if j.get("basic_qualifications") else "",
                    "Preferred qualifications\n" + html_to_text(j.get("preferred_qualifications")) if j.get("preferred_qualifications") else "",
                ) if p
            )
            location = j.get("normalized_location") or j.get("location") or ""
            items.append(JobItem(
                source="amazon",
                external_id=f"amazon:{j.get('id_icims') or j.get('id')}",
                title=(j.get("title") or "").strip(),
                company="Amazon",
                location=location.replace(", IND", ", India").replace(", USA", ", United States"),
                is_remote=looks_remote(location),
                employment_type=(j.get("job_schedule_type") or "").replace("-", " ").capitalize() or None,
                department=j.get("job_category"),
                url="https://www.amazon.jobs" + (j.get("job_path") or ""),
                description=clean_text(desc) or None,
                posted_at=to_date(j.get("posted_date")),
            ))
        offset += len(page)
        if len(page) < 100 or offset >= (data.get("hits") or 0):
            break
    return FetchResult(items=items, complete=False, meta={"total": len(items)})



GOOGLE_FEED = "https://www.google.com/about/careers/applications/jobs/feed.xml"


def fetch_google_careers(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Google's own public jobs feed (the whole list in one XML file, about 3,000 jobs, 17 MB)."""
    import xml.etree.ElementTree as ET

    if not robots_allowed(client, GOOGLE_FEED):
        raise FetchError("This site asks automated tools not to read its job feed.")
    resp = request(client, "GET", GOOGLE_FEED, retries=1, timeout=120.0)
    try:
        root = ET.fromstring(resp.content)
    except ET.ParseError as exc:
        raise FetchError("Google's job feed could not be read.") from exc
    items: list[JobItem] = []
    for j in root.iter("job"):
        title, url = (j.findtext("title") or "").strip(), (j.findtext("url") or "").strip()
        if not title or not url:
            continue
        places: list[str] = []
        for loc in j.iter("location"):
            place = ", ".join(x for x in ((loc.findtext("city") or "").strip(), (loc.findtext("state") or "").strip(),
                                           (loc.findtext("country") or "").strip()) if x)
            if place and place not in places:
                places.append(place)
        remote = (j.findtext("isRemote") or "").strip().lower() == "yes"
        kind = (j.findtext("jobtype") or "").replace("_", " ").title() or None
        cats = [(c.text or "").replace("_", " ").title() for c in j.iter("category") if c.text]
        items.append(JobItem(
            source="googlecareers",
            external_id=f"google:{j.findtext('jobid') or url}",
            title=title,
            company="Google" + (f" ({j.findtext('employer')})" if (j.findtext("employer") or "Google") != "Google" else ""),
            location="; ".join(places[:6]),
            is_remote=True if remote else looks_remote("; ".join(places)),
            employment_type=kind,
            department=cats[0] if cats else None,
            url=url,
            description=html_to_text(j.findtext("description") or "") or None,
            posted_at=to_date((j.findtext("published") or "")[:10]),
        ))
    if not items:
        raise FetchError("Google's job feed had no jobs.")
    return FetchResult(items=items, complete=True, meta={"method": "feed"})


# --------------------------------------------------------------------------- Eightfold (Microsoft and others)

EIGHTFOLD_PAGE = 10
EIGHTFOLD_MAX = 100  # most recent matches per search


def _eightfold_base(params: dict[str, str]) -> str:
    return f"https://{params['host']}/api/pcsx"


def fetch_eightfold(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Jobs from a careers site built on Eightfold (its public ``/api/pcsx`` search, which its robots.txt allows)."""
    base, domain = _eightfold_base(params), params["domain"]
    if not robots_allowed(client, f"{base}/search"):
        raise FetchError("This site asks automated tools not to read its job list.")
    items: list[JobItem] = []
    start, total = 0, None
    while start < EIGHTFOLD_MAX:
        url = (f"{base}/search?domain={quote(domain)}&query={quote(query.keywords.strip())}"
               f"&location={quote(query.location.strip())}&start={start}&sort_by=timestamp")
        try:
            data = (get_json(client, url, headers={"Accept": "application/json"}) or {}).get("data") or {}
        except FetchError:
            if items:
                break
            raise
        page = data.get("positions") or []
        if total is None:
            total = data.get("count") or 0
        for j in page:
            pid, title = j.get("id"), (j.get("name") or "").strip()
            if not pid or not title:
                continue
            places = [x for x in (j.get("locations") or []) if isinstance(x, str)]
            location = "; ".join(places[:4])
            posted = j.get("postedTs")
            items.append(JobItem(
                source="eightfold",
                external_id=f"{domain}:{pid}",
                title=title,
                company=params.get("name", ""),
                location=location,
                is_remote=True if str(j.get("workLocationOption") or "").lower() == "remote" else looks_remote(location),
                department=j.get("department") or None,
                url=f"https://{params['host']}{j.get('positionUrl') or '/careers/job/' + str(pid)}",
                detail_ref=f"{params['host']}|{domain}|{pid}",
                posted_at=(datetime.fromtimestamp(int(posted), tz=timezone.utc).date().isoformat()
                           if isinstance(posted, (int, float)) and posted > 0 else None),
            ))
        start += len(page)
        if not page or start >= (total or 0):
            break
        time.sleep(0.3)
    return FetchResult(items=items, complete=False, meta={"total": total})


ORACLE_PAGE = 25
ORACLE_MAX = 100  # most recent matches per search


def fetch_oracle(client: httpx.Client, params: dict[str, str], query: Query) -> FetchResult:
    """Jobs from an Oracle Recruiting Cloud careers site ("Candidate Experience"), through the public job
    search its own pages use (no sign-in)."""
    host, site = params["host"], params.get("site") or "CX_1"
    base = f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
    if not robots_allowed(client, base):
        raise FetchError("This site asks automated tools not to read its job list.")
    keyword = query.keywords.strip().replace('"', " ")
    items: list[JobItem] = []
    offset, total = 0, None
    while offset < ORACLE_MAX:
        finder = f"findReqs;siteNumber={site},limit={ORACLE_PAGE},offset={offset},sortBy=POSTING_DATES_DESC"
        if keyword:
            finder += f',keyword="{keyword}"'
        url = f"{base}?onlyData=true&expand=requisitionList.secondaryLocations&finder={quote(finder, safe='=;,')}"
        try:
            data = get_json(client, url, headers={"Accept": "application/json"}) or {}
        except FetchError:
            if items:
                break
            raise
        block = (data.get("items") or [{}])[0]
        if total is None:
            total = block.get("TotalJobsCount") or 0
        page = block.get("requisitionList") or []
        for j in page:
            jid, title = j.get("Id"), (j.get("Title") or "").strip()
            if not jid or not title:
                continue
            places = [j.get("PrimaryLocation") or ""] + [x.get("Name") or "" for x in (j.get("secondaryLocations") or []) if isinstance(x, dict)]
            location = "; ".join(dict.fromkeys(p for p in places if p))[:300]
            items.append(JobItem(
                source="oracle",
                external_id=f"{host}:{jid}",
                title=title,
                company=params.get("name", ""),
                location=location,
                is_remote=True if str(j.get("WorkplaceType") or "").lower().startswith("remote") else looks_remote(location),
                department=j.get("JobFamily") or j.get("Organization") or None,
                employment_type=j.get("JobSchedule") or None,
                url=f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{jid}",
                detail_ref=f"{host}|{site}|{jid}",
                posted_at=to_date(j.get("PostedDate")),
                description=clean_text(j.get("ShortDescriptionStr") or "") or None,
            ))
        offset += len(page)
        if not page or offset >= (total or 0):
            break
        time.sleep(0.3)
    return FetchResult(items=items, complete=False, meta={"total": total})


def detail_oracle(client: httpx.Client, ref: str) -> dict[str, Any]:
    host, site, jid = ref.split("|", 2)
    finder = quote(f'ById;Id="{jid}",siteNumber={site}', safe="=;,")
    url = f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder={finder}"
    info = ((get_json(client, url, headers={"Accept": "application/json"}) or {}).get("items") or [{}])[0]
    parts = [info.get(k) or "" for k in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr")]
    return {"description": html_to_text("\n".join(p for p in parts if p)) or None}


def detail_eightfold(client: httpx.Client, ref: str) -> dict[str, Any]:
    host, domain, pid = ref.split("|", 2)
    url = f"https://{host}/api/pcsx/position_details?position_id={quote(pid)}&domain={quote(domain)}&hl=en"
    info = (get_json(client, url, headers={"Accept": "application/json"}) or {}).get("data") or {}
    return {"description": html_to_text(info.get("jobDescription")), "department": info.get("department") or None}
