"""Job search endpoints.

``/api/companies``: the company directory, the user's chosen companies, and custom careers pages.
``/api/jobs``: search the chosen companies (and job boards), and open one job.

Handlers are plain ``def`` so FastAPI runs them in a worker thread (they wait on other websites).
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.profiles import ensure_default_profile
from app.auth import require_profile
from app.db import database
from app.db.database import get_db
from app.db.models import Company, Profile, SavedSearch
from app.jobs.connectors.apis import usajobs_configured
from app.jobs.connectors.boards import configured_boards
from app.jobs.detect import detect_source, discover_source, guess_company_name
from app.jobs.logos import cached_logo, clean_domain, fetch_logo_later
from app.jobs.http import FetchError, make_client
from app.jobs.models import Query as JobQuery
from app.jobs.service import (
    candidate_for,
    job_insights,
    refresh_sources,
    search_directory,
    search_jobs,
    select_companies,
    selected_company_ids,
    serialize_company,
    set_selected_companies,
    site_catalogue,
    visible,
    unselect_company,
    job_detail,
)

companies_router = APIRouter(prefix="/api/companies", tags=["companies"])
jobs_router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _profile_id(db: Session, profile_id: int | None) -> int:
    own = require_profile(profile_id)  # with sign-in on, always the signed-in user's own profile
    if own is not None:
        return own
    if profile_id is None:
        return ensure_default_profile(db).id
    if db.get(Profile, profile_id) is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    return profile_id


# --------------------------------------------------------------------------- companies


@companies_router.get("")
def list_companies(
    q: str = "", limit: int = Query(40, ge=1, le=5000), profile_id: int | None = None, db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    """Search the company directory by name (built-in companies plus ones users added)."""
    chosen = set(selected_company_ids(db, _profile_id(db, profile_id)))
    return [serialize_company(c, c.id in chosen) for c in search_directory(db, q, limit)
            if c.platform != "usajobs" or usajobs_configured()]  # needs a developer key to be read


@companies_router.get("/selected")
def list_selected(profile_id: int | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    ids = selected_company_ids(db, _profile_id(db, profile_id))
    rows = db.scalars(select(Company).where(Company.id.in_(ids)).order_by(Company.name)).all() if ids else []
    return [serialize_company(c, True) for c in rows if visible(c)]


class SelectPayload(BaseModel):
    company_ids: list[int] = Field(alias="companyIds")
    profile_id: int | None = Field(default=None, alias="profileId")


@companies_router.post("/selected")
def add_selected(payload: SelectPayload, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    pid = _profile_id(db, payload.profile_id)
    select_companies(db, pid, payload.company_ids)
    return list_selected(pid, db)


@companies_router.put("/selected")
def replace_selected(payload: SelectPayload, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Make the user's list exactly these companies and job sites (the source chooser saves this way)."""
    pid = _profile_id(db, payload.profile_id)
    set_selected_companies(db, pid, payload.company_ids)
    return list_selected(pid, db)


@companies_router.delete("/selected/{company_id}")
def remove_selected(company_id: int, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    unselect_company(db, _profile_id(db, profile_id), company_id)
    return {"removed": True, "companyId": company_id}


# company id -> (website, name), for logos. A page shows dozens of logos at once; looking each company up in
# the database would open dozens of connections (too many for the Supabase pooler), so one query fills this map
# and it is refreshed every few minutes, or at once when an unknown id is asked for (a company just added).
_LOGO_MAP_TTL_S = 300.0
_logo_map: dict[int, tuple[str | None, str]] = {}
_logo_map_at = 0.0
_logo_map_lock = threading.Lock()


def _logo_source(company_id: int) -> tuple[str | None, str] | None:
    global _logo_map, _logo_map_at
    now = time.monotonic()
    hit = _logo_map.get(company_id)
    if hit is not None and now - _logo_map_at < _LOGO_MAP_TTL_S:
        return hit
    with _logo_map_lock:
        hit = _logo_map.get(company_id)
        fresh = time.monotonic() - _logo_map_at < 5.0  # another request reloaded it a moment ago
        if hit is None and fresh:
            return None
        if hit is not None and time.monotonic() - _logo_map_at < _LOGO_MAP_TTL_S:
            return hit
        with database.SessionLocal() as db:
            rows = db.execute(select(Company.id, Company.domain, Company.name)).all()
        _logo_map = {r.id: (r.domain, r.name) for r in rows}
        _logo_map_at = time.monotonic()
        return _logo_map.get(company_id)


@companies_router.get("/{company_id}/logo", include_in_schema=False)
def company_logo(company_id: int) -> FileResponse:
    """The company's logo (from its own website, cached on disk). 404 when it has none; the UI then shows initials.
    A logo not downloaded yet is fetched in the background and the 404 says so (the page asks again shortly).
    Browsers revalidate it (no-cache): a company id can mean another company after a database change."""
    source = _logo_source(company_id)
    path = cached_logo(source[0]) if source is not None else None
    if path is None:
        if source is not None and source[0]:
            fetch_logo_later(source[0], source[1])
        raise HTTPException(status_code=404, detail="No logo")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


class CustomPayload(BaseModel):
    url: str
    name: str | None = None
    profile_id: int | None = Field(default=None, alias="profileId")


@companies_router.post("/custom")
def add_custom(payload: CustomPayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Add a company from its careers page link. The hiring platform behind it is detected automatically,
    the company is added to the user's list, and its jobs are read once to check the link works."""
    pid = _profile_id(db, payload.profile_id)
    url = payload.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Please paste the link of a careers page.")
    try:
        with make_client() as client:
            spec, title = discover_source(client, url)
    except FetchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    company = db.scalars(select(Company).where(Company.source_key == spec.key)).first()
    if company is None:
        name = (payload.name or "").strip() or guess_company_name(spec, url, title)
        company = Company(
            name=name[:200], source_key=spec.key, platform=spec.platform, params_json=json.dumps(spec.params),
            careers_url=url if "://" in url else "https://" + url, is_builtin=False,
            # the company's own site (for its logo), when the user pasted that rather than a job-board link
            domain=clean_domain(url) if detect_source(url) is None else None,
        )
        db.add(company)
        db.commit()
    elif not visible(company):  # a built-in source the directory dropped: the user's own link brings it back as theirs
        company.is_builtin, company.status, company.status_message = False, "new", None
        if payload.name and payload.name.strip():
            company.name = payload.name.strip()[:200]
        db.commit()
    elif payload.name and payload.name.strip() and not company.is_builtin:
        company.name = payload.name.strip()[:200]
    select_companies(db, pid, [company.id])
    status = refresh_sources(db, [company], [], JobQuery(), force=company.status != "ok")
    db.refresh(company)
    return {"company": serialize_company(company, True), "status": status[0] if status else None}


# --------------------------------------------------------------------------- jobs


class SearchPayload(BaseModel):
    keywords: str = ""
    location: str = ""
    remote_only: bool = Field(default=False, alias="remoteOnly")
    company_ids: list[int] | None = Field(default=None, alias="companyIds")
    include_job_boards: bool = Field(default=True, alias="includeJobBoards")
    refresh: bool = False
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    profile_id: int | None = Field(default=None, alias="profileId")
    job_types: list[str] | None = Field(default=None, alias="jobTypes")
    experience: list[str] | None = None
    posted_within_days: int | None = Field(default=None, alias="postedWithinDays", ge=1, le=365)
    salary_only: bool = Field(default=False, alias="salaryOnly")
    industries: list[str] | None = None
    only_company_ids: list[int] | None = Field(default=None, alias="onlyCompanyIds")
    min_match: int | None = Field(default=None, alias="minMatch", ge=0, le=100)
    sort: Literal["relevance", "match", "newest"] = "relevance"
    alert_id: int | None = Field(default=None, alias="alertId")  # only the jobs new since the alert was last viewed
    all_sites: bool = Field(default=False, alias="allSites")  # also every job site in the directory
    posted_from: str | None = Field(default=None, alias="postedFrom", pattern=r"^\d{4}-\d{2}-\d{2}$")
    posted_to: str | None = Field(default=None, alias="postedTo", pattern=r"^\d{4}-\d{2}-\d{2}$")
    verification: Literal["all", "verified"] = "all"
    eligibility: Literal["eligible", "possible"] | None = None
    locations: list[str] | None = None
    closing_within_days: int | None = Field(default=None, alias="closingWithinDays", ge=1, le=365)
    hide_not_eligible: bool = Field(default=False, alias="hideNotEligible")
    # answer at once and read the sources in the background (search again to see the jobs found since)
    background: bool = False

    model_config = {"populate_by_name": True}


def search_kwargs(payload: SearchPayload) -> dict[str, Any]:
    """The search request as keyword arguments for ``search_jobs``."""
    return dict(
        keywords=payload.keywords, location=payload.location, remote_only=payload.remote_only,
        company_ids=payload.company_ids, include_job_boards=payload.include_job_boards, refresh=payload.refresh,
        limit=payload.limit, offset=payload.offset, job_types=payload.job_types, experience=payload.experience,
        posted_within_days=payload.posted_within_days, salary_only=payload.salary_only,
        industries=payload.industries, only_company_ids=payload.only_company_ids, min_match=payload.min_match,
        sort=payload.sort, all_sites=payload.all_sites, posted_from=payload.posted_from, posted_to=payload.posted_to,
        verification=payload.verification, eligibility=payload.eligibility, locations=payload.locations,
        closing_within_days=payload.closing_within_days, hide_not_eligible=payload.hide_not_eligible,
        background=payload.background,
    )


@jobs_router.get("/meta")
def jobs_meta(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Whether keyword search across job boards is available, and whether the profile is filled in enough to
    check eligibility and match."""
    return {"jobBoards": bool(configured_boards()), "profileReady": not candidate_for(db, _profile_id(db, None)).is_empty}


@jobs_router.get("/sites")
def job_sites(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Every job website in the catalogue: read automatically (with its status), or opened as a search link."""
    return site_catalogue(db)


@jobs_router.post("/search")
def search(payload: SearchPayload, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Refresh the chosen companies' jobs when they are out of date, then search them."""
    pid = _profile_id(db, payload.profile_id)
    new_since = None
    if payload.alert_id is not None:
        alert = db.get(SavedSearch, payload.alert_id)
        if alert is None or alert.profile_id != pid:
            raise HTTPException(status_code=404, detail="Alert not found")
        new_since = alert.last_viewed_at
    return search_jobs(db, pid, **search_kwargs(payload), new_since=new_since)


@jobs_router.get("/{job_id}/insights")
def get_job_insights(job_id: int, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    out = job_insights(db, job_id, _profile_id(db, profile_id))
    if out is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return out


@jobs_router.get("/{job_id}")
def get_job(job_id: int, profile_id: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    out = job_detail(db, job_id, _profile_id(db, profile_id))
    if out is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return out
