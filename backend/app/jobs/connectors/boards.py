"""Job-board search APIs (Adzuna, Jooble, Google Jobs). They search many companies at once by keyword and location.

Each needs a developer key in the server's .env (ADZUNA_APP_ID + ADZUNA_APP_KEY, JOOBLE_API_KEY, SERPAPI_KEY
for Google Jobs through SerpApi, a paid service with a small free plan). Without a key the board is skipped.
Keys are never shown to users.
"""

from __future__ import annotations

import os
from urllib.parse import quote, urlencode

import httpx

from app.jobs.http import get_json, post_json
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import looks_remote, relative_date, strip_tags, to_date

MAX_BOARD_RESULTS = 100


def adzuna_configured() -> bool:
    return bool(os.environ.get("ADZUNA_APP_ID", "").strip() and os.environ.get("ADZUNA_APP_KEY", "").strip())


def jooble_configured() -> bool:
    return bool(os.environ.get("JOOBLE_API_KEY", "").strip())


def google_configured() -> bool:
    return bool(os.environ.get("SERPAPI_KEY", "").strip())


def configured_boards() -> list[str]:
    return [name for name, ok in (("adzuna", adzuna_configured()), ("jooble", jooble_configured()),
                                  ("google", google_configured())) if ok]


def _salary(lo: float | None, hi: float | None, currency: str) -> str | None:
    if not lo and not hi:
        return None
    if lo and hi and int(lo) != int(hi):
        return f"{currency} {int(lo):,} - {int(hi):,}".strip()
    return f"{currency} {int(lo or hi):,}".strip()  # type: ignore[arg-type]


def fetch_adzuna(client: httpx.Client, query: Query) -> FetchResult:
    country = os.environ.get("ADZUNA_COUNTRY", "in").strip().lower() or "in"
    currency = {"in": "INR", "gb": "GBP", "us": "USD"}.get(country, "")
    items: list[JobItem] = []
    for page in (1, 2):
        params = {
            "app_id": os.environ["ADZUNA_APP_ID"].strip(),
            "app_key": os.environ["ADZUNA_APP_KEY"].strip(),
            "results_per_page": "50",
            "what": query.keywords.strip(),
            "where": query.location.strip(),
            "sort_by": "date",
            "content-type": "application/json",
        }
        data = get_json(client, f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}?" + urlencode({k: v for k, v in params.items() if v}))
        results = data.get("results") or []
        for j in results:
            location = (j.get("location") or {}).get("display_name") or ""
            contract = " ".join(x for x in (j.get("contract_time"), j.get("contract_type")) if x).replace("_", " ")
            items.append(JobItem(
                source="adzuna",
                external_id=f"adzuna:{j.get('id')}",
                title=strip_tags(j.get("title")),
                company=strip_tags((j.get("company") or {}).get("display_name")),
                location=location,
                is_remote=looks_remote(location, j.get("title")),
                employment_type=contract.capitalize() or None,
                department=(j.get("category") or {}).get("label"),
                salary=_salary(j.get("salary_min"), j.get("salary_max"), currency),
                url=j.get("redirect_url") or "",
                description=strip_tags(j.get("description")) or None,  # a snippet; the full text is on the job page
                posted_at=to_date(j.get("created")),
            ))
        if len(results) < 50 or len(items) >= MAX_BOARD_RESULTS:
            break
    return FetchResult(items=[i for i in items if i.url], complete=False)


def fetch_jooble(client: httpx.Client, query: Query) -> FetchResult:
    key = os.environ["JOOBLE_API_KEY"].strip()
    items: list[JobItem] = []
    for page in (1, 2):
        data = post_json(client, f"https://jooble.org/api/{quote(key)}", {
            "keywords": query.keywords.strip(), "location": query.location.strip(), "page": str(page),
        })
        jobs = data.get("jobs") or []
        for j in jobs:
            location = j.get("location") or ""
            items.append(JobItem(
                source="jooble",
                external_id=f"jooble:{j.get('id') or j.get('link')}",
                title=strip_tags(j.get("title")),
                company=strip_tags(j.get("company")),
                location=location,
                is_remote=looks_remote(location, j.get("title")),
                employment_type=j.get("type") or None,
                salary=j.get("salary") or None,
                url=j.get("link") or "",
                description=strip_tags(j.get("snippet")) or None,
                posted_at=to_date(j.get("updated")),
            ))
        if len(jobs) < 20 or len(items) >= MAX_BOARD_RESULTS:
            break
    return FetchResult(items=[i for i in items if i.url], complete=False)


GOOGLE_PAGES = 2  # each page is one paid SerpApi search (10 jobs); results are cached for 2 hours per search


def _google_description(j: dict) -> str | None:
    parts = [str(j.get("description") or "").strip()]
    for h in j.get("job_highlights") or []:
        items = [str(x).strip() for x in (h or {}).get("items") or [] if str(x).strip()]
        if items:
            heading = (h or {}).get("title") or "Highlights"
            parts.append(heading + "\n" + "\n".join(f"• {x}" for x in items))
    text = "\n\n".join(p for p in parts if p)
    return text or None


def fetch_google(client: httpx.Client, query: Query) -> FetchResult:
    """Google's job results (they gather postings from company sites and job boards) through SerpApi."""
    params = {
        "engine": "google_jobs",
        "q": query.keywords.strip() or "jobs",
        "location": query.location.strip(),
        "gl": os.environ.get("GOOGLE_JOBS_COUNTRY", "in").strip().lower() or "in",
        "hl": "en",
        "api_key": os.environ["SERPAPI_KEY"].strip(),
    }
    items: list[JobItem] = []
    token = ""
    for _page in range(GOOGLE_PAGES):
        q = {k: v for k, v in params.items() if v}
        if token:
            q["next_page_token"] = token
        data = get_json(client, "https://serpapi.com/search.json?" + urlencode(q))
        if data.get("error") and not data.get("jobs_results"):
            if items or "hasn't returned any results" in str(data["error"]):
                break
            return FetchResult(complete=False, error="Google Jobs could not be searched right now.")
        for j in data.get("jobs_results") or []:
            ext = j.get("detected_extensions") or {}
            apply = next((a.get("link") for a in j.get("apply_options") or [] if a.get("link")), None)
            location = str(j.get("location") or "").strip()
            via = str(j.get("via") or "").removeprefix("via ").strip()
            items.append(JobItem(
                source="google",
                external_id=f"google:{j.get('job_id') or apply or j.get('share_link')}"[:250],
                title=strip_tags(j.get("title")),
                company=strip_tags(j.get("company_name")),
                location=location,
                is_remote=bool(ext.get("work_from_home")) or looks_remote(location, j.get("title")),
                employment_type=ext.get("schedule_type") or None,
                salary=ext.get("salary") or None,
                department=f"via {via}" if via else None,
                url=apply or j.get("share_link") or "",
                description=_google_description(j),
                posted_at=relative_date(str(ext.get("posted_at") or "")) if ext.get("posted_at") else None,
            ))
        token = str((data.get("serpapi_pagination") or {}).get("next_page_token") or "")
        if not token:
            break
    return FetchResult(items=[i for i in items if i.url and i.title], complete=False)


BOARD_FETCHERS = {"adzuna": fetch_adzuna, "jooble": fetch_jooble, "google": fetch_google}
BOARD_NAMES = {"adzuna": "Adzuna", "jooble": "Jooble", "google": "Google Jobs"}
