"""Job source connectors: hiring platforms (one company each), careers pages, and job-board search APIs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from app.jobs.connectors.ats import (
    detail_smartrecruiters,
    detail_workday,
    fetch_amazon,
    fetch_ashby,
    fetch_greenhouse,
    fetch_lever,
    fetch_smartrecruiters,
    fetch_workday,
)
from app.jobs.connectors.feeds import fetch_feed
from app.jobs.connectors.page import detail_page, fetch_page
from app.jobs.models import FetchResult, Query

Fetcher = Callable[[httpx.Client, dict[str, str], Query], FetchResult]

COMPANY_FETCHERS: dict[str, Fetcher] = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
    "smartrecruiters": fetch_smartrecruiters,
    "workday": fetch_workday,
    "amazon": fetch_amazon,
    "page": fetch_page,
    "feed": fetch_feed,
}

# Platforms that return the whole job list in one call (cached, then filtered locally). The others are
# searched with the user's keywords each time.
FULL_LIST_PLATFORMS = {"greenhouse", "lever", "ashby", "page"}
# Fetched without the user's keywords, but holding only the latest posts: jobs that drop out are kept
# until they close or go stale.
FEED_PLATFORMS = {"feed"}

PLATFORM_LABELS = {
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "ashby": "Ashby",
    "smartrecruiters": "SmartRecruiters",
    "workday": "Workday",
    "amazon": "Amazon Jobs",
    "page": "Careers page",
    "feed": "Job feed",
    "adzuna": "Adzuna",
    "jooble": "Jooble",
    "google": "Google Jobs",
}


def fetch_detail(client: httpx.Client, source: str, ref: str) -> dict[str, Any]:
    """Full description (and any better details) for a job whose list entry had no description."""
    if source == "smartrecruiters":
        return {"description": detail_smartrecruiters(client, ref)}
    if source == "workday":
        return detail_workday(client, ref)
    if source == "page":
        return {"description": detail_page(client, ref)}
    return {}


__all__ = ["COMPANY_FETCHERS", "FEED_PLATFORMS", "FULL_LIST_PLATFORMS", "PLATFORM_LABELS", "fetch_detail"]
