"""Job source connectors: hiring platforms (one company each), careers pages, and job-board search APIs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from app.jobs.connectors.ats import (
    detail_eightfold,
    detail_oracle,
    detail_smartrecruiters,
    detail_workday,
    fetch_amazon,
    fetch_google_careers,
    fetch_ashby,
    fetch_eightfold,
    fetch_greenhouse,
    fetch_lever,
    fetch_oracle,
    fetch_smartrecruiters,
    fetch_workday,
)
from app.jobs.connectors.apis import API_FETCHERS, API_LABELS
from app.jobs.connectors.feeds import fetch_feed
from app.jobs.connectors.notices import fetch_listing, fetch_notices
from app.jobs.connectors.page import detail_page, fetch_page
from app.jobs.connectors.sitemap import fetch_sitemap
from app.jobs.models import FetchResult, Query

Fetcher = Callable[[httpx.Client, dict[str, str], Query], FetchResult]

COMPANY_FETCHERS: dict[str, Fetcher] = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
    "smartrecruiters": fetch_smartrecruiters,
    "workday": fetch_workday,
    "amazon": fetch_amazon,
    "googlecareers": fetch_google_careers,
    "eightfold": fetch_eightfold,
    "oracle": fetch_oracle,
    "page": fetch_page,
    "sitemap": fetch_sitemap,
    "feed": fetch_feed,
    "notices": fetch_notices,
    "listing": fetch_listing,
    **API_FETCHERS,
}

# Platforms that return the whole job list in one call (cached, then filtered locally). The others are
# searched with the user's keywords each time.
FULL_LIST_PLATFORMS = {"greenhouse", "lever", "ashby", "googlecareers", "page", "notices", "listing", "remotive", "remoteok", "jobicy",
                       "workingnomads", "un", "hn"}
# Fetched without the user's keywords, but holding only the latest posts: jobs that drop out are kept
# until they close or go stale.
FEED_PLATFORMS = {"feed", "arbeitnow", "himalayas"}
# Job sites (feeds, official notice boards, public job APIs) rather than single companies: searched by default.
SITE_PLATFORMS = {"feed", "notices", "listing", *API_FETCHERS}
# Platforms whose jobs come straight from the hiring organisation's own site (no need to look for the original).
OFFICIAL_PLATFORMS = {"greenhouse", "lever", "ashby", "smartrecruiters", "workday", "amazon", "eightfold", "oracle", "googlecareers", "page", "sitemap", "notices",
                      "un", "usajobs"}

PLATFORM_LABELS = {
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "ashby": "Ashby",
    "smartrecruiters": "SmartRecruiters",
    "workday": "Workday",
    "amazon": "Amazon Jobs",
    "googlecareers": "Google Careers",
    "eightfold": "Eightfold",
    "oracle": "Oracle Recruiting",
    "page": "Careers page",
    "sitemap": "Careers site",
    "feed": "Job feed",
    "adzuna": "Adzuna",
    "jooble": "Jooble",
    "google": "Google Jobs",
    **API_LABELS,
}


def fetch_detail(client: httpx.Client, source: str, ref: str) -> dict[str, Any]:
    """Full description (and any better details) for a job whose list entry had no description."""
    if source == "smartrecruiters":
        return {"description": detail_smartrecruiters(client, ref)}
    if source == "workday":
        return detail_workday(client, ref)
    if source == "eightfold":
        return detail_eightfold(client, ref)
    if source == "oracle":
        return detail_oracle(client, ref)
    if source == "page":
        return {"description": detail_page(client, ref)}
    return {}


__all__ = ["COMPANY_FETCHERS", "FEED_PLATFORMS", "FULL_LIST_PLATFORMS", "OFFICIAL_PLATFORMS", "PLATFORM_LABELS",
           "SITE_PLATFORMS", "fetch_detail"]
