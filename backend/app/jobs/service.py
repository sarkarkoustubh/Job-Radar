"""Job search: keep the chosen companies' jobs fresh in the database, then search them.

Fetching happens in worker threads (network only); all database work stays on the caller's session.
"""

from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Company, JobInsight, JobPosting, Profile, ProfileCompany, utcnow
from app.jobs.connectors import COMPANY_FETCHERS, FEED_PLATFORMS, FULL_LIST_PLATFORMS, PLATFORM_LABELS, fetch_detail
from app.jobs.connectors.boards import BOARD_FETCHERS, BOARD_NAMES, configured_boards
from app.jobs.http import FetchError, make_client
from app.jobs.insights import ai_available, build_insights, cache_key
from app.jobs.matching import FEATURES_VERSION, Candidate, candidate_from_profile, experience_bucket, job_features, match
from app.jobs.models import FetchResult, JobItem, Query, SourceSpec
from app.jobs.text import location_matches

logger = logging.getLogger(__name__)

DIRECTORY_PATH = Path(__file__).with_name("companies.json")
TTL_FULL = timedelta(hours=6)  # whole job lists (Greenhouse, Lever, Ashby, careers pages)
TTL_QUERY = timedelta(hours=2)  # keyword searches on large boards
STALE_AFTER = timedelta(days=21)  # searched-board jobs not seen again for this long are dropped
RETRY_AFTER_ERROR = timedelta(minutes=15)  # a site that failed (often rate limits) is left alone this long
MAX_WORKERS = 6

_board_cache: dict[str, datetime] = {}


# --------------------------------------------------------------------------- directory


def load_directory() -> list[dict[str, Any]]:
    return json.loads(DIRECTORY_PATH.read_text(encoding="utf-8"))


def seed_directory(db: Session) -> int:
    """Add (or update) the built-in companies. Safe to run on every start."""
    existing = {c.source_key: c for c in db.scalars(select(Company)).all()}
    added = 0
    for row in load_directory():
        spec = SourceSpec(platform=row["platform"], params=row.get("params") or {})
        comp = existing.get(spec.key)
        if comp is None:
            comp = Company(source_key=spec.key, platform=spec.platform, params_json=json.dumps(spec.params))
            db.add(comp)
            added += 1
        comp.name = row["name"]
        comp.careers_url = row.get("careers_url")
        comp.domain = row.get("domain")
        comp.industry = row.get("industry")
        comp.hq = row.get("hq")
        comp.is_builtin = True
    db.commit()
    return added


def serialize_company(c: Company, selected: bool = False) -> dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "platform": PLATFORM_LABELS.get(c.platform, c.platform),
        "careersUrl": c.careers_url,
        "logoUrl": f"/api/companies/{c.id}/logo" if c.domain else None,
        "industry": c.industry,
        "hq": c.hq,
        "custom": not c.is_builtin,
        "selected": selected,
        "status": c.status,
        "statusMessage": c.status_message,
        "jobCount": c.job_count,
        "lastFetchedAt": c.last_fetched_at.isoformat() if c.last_fetched_at else None,
    }


def selected_company_ids(db: Session, profile_id: int) -> list[int]:
    return list(db.scalars(select(ProfileCompany.company_id).where(ProfileCompany.profile_id == profile_id)).all())


def select_companies(db: Session, profile_id: int, company_ids: list[int]) -> None:
    have = set(selected_company_ids(db, profile_id))
    valid = set(db.scalars(select(Company.id).where(Company.id.in_(company_ids))).all())
    for cid in company_ids:
        if cid in valid and cid not in have:
            db.add(ProfileCompany(profile_id=profile_id, company_id=cid))
            have.add(cid)
    db.commit()


def unselect_company(db: Session, profile_id: int, company_id: int) -> None:
    db.execute(delete(ProfileCompany).where(ProfileCompany.profile_id == profile_id, ProfileCompany.company_id == company_id))
    db.commit()


def search_directory(db: Session, q: str, limit: int = 40) -> list[Company]:
    stmt = select(Company).order_by(Company.is_builtin.desc(), Company.name)
    q = q.strip()
    if q:
        stmt = select(Company).where(func.lower(Company.name).contains(q.lower())).order_by(
            func.lower(Company.name).startswith(q.lower()).desc(), Company.name
        )
    return list(db.scalars(stmt.limit(limit)).all())


# --------------------------------------------------------------------------- fetching


def _state_key(platform: str, query: Query) -> str:
    return "full" if platform in FULL_LIST_PLATFORMS | FEED_PLATFORMS else "q:" + query.cache_key


def _parse_time(value: Any) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def needs_refresh(c: Company, query: Query, now: datetime, force: bool = False) -> bool:
    if force:
        return True
    failed = _parse_time(c.fetch_state.get("error_at"))
    if failed is not None and now - failed < RETRY_AFTER_ERROR:
        return False
    last = _parse_time(c.fetch_state.get(_state_key(c.platform, query)))
    ttl = TTL_FULL if c.platform in FULL_LIST_PLATFORMS else TTL_QUERY
    return last is None or now - last > ttl


def _run_company_fetch(platform: str, params: dict[str, str], query: Query) -> FetchResult:
    fetcher = COMPANY_FETCHERS.get(platform)
    if fetcher is None:
        return FetchResult(complete=False, error="This kind of careers site is not supported yet.")
    try:
        with make_client() as client:
            return fetcher(client, params, query)
    except FetchError as exc:
        return FetchResult(complete=False, error=str(exc))
    except Exception:  # a site changed its format, or similar: report it, never crash the search
        logger.exception("Job fetch failed for %s %s", platform, params)
        return FetchResult(complete=False, error="Something went wrong while reading this site.")


def _run_board_fetch(board: str, query: Query) -> FetchResult:
    try:
        with make_client() as client:
            return BOARD_FETCHERS[board](client, query)
    except FetchError as exc:
        return FetchResult(complete=False, error=str(exc))
    except Exception:
        logger.exception("Job board fetch failed for %s", board)
        return FetchResult(complete=False, error="Something went wrong while searching this job board.")


_FIELDS = ("title", "location", "is_remote", "employment_type", "department", "experience_level", "salary", "url",
           "posted_at", "apply_by")


def save_items(db: Session, items: list[JobItem], company: Company | None, now: datetime) -> tuple[set[tuple[str, str]], int]:
    """Insert or update jobs. Returns the keys seen and how many were new."""
    unique: dict[tuple[str, str], JobItem] = {}
    for it in items:
        if it.title and it.url:
            unique.setdefault((it.source, it.external_id[:300]), it)
    existing: dict[tuple[str, str], JobPosting] = {}
    if company is not None:
        for p in db.scalars(select(JobPosting).where(JobPosting.company_id == company.id)).all():
            existing[(p.source, p.external_id)] = p
    keys = list(unique)
    missing = [k for k in keys if k not in existing]
    for i in range(0, len(missing), 400):
        chunk = missing[i : i + 400]
        for p in db.scalars(select(JobPosting).where(
            JobPosting.source.in_({k[0] for k in chunk}), JobPosting.external_id.in_([k[1] for k in chunk])
        )).all():
            existing[(p.source, p.external_id)] = p
    new = 0
    for key, it in unique.items():
        row = existing.get(key)
        if row is None:
            row = JobPosting(source=it.source, external_id=key[1], first_seen_at=now)
            db.add(row)
            new += 1
        for f in _FIELDS:
            val = getattr(it, f)
            if val not in (None, ""):
                setattr(row, f, val[:200] if isinstance(val, str) and f in ("employment_type", "department", "salary") else val)
        row.url = it.url[:1000]
        if row.title != it.title[:300] or (it.description and it.description != row.description):
            row.features_json = None  # recomputed for matching on the next search
        row.title = it.title[:300]
        row.location = (it.location or row.location or "")[:500]
        row.company_name = (it.company or (company.name if company else "") or row.company_name or "")[:200]
        if it.description:
            row.description = it.description
        if it.detail_ref:
            row.detail_ref = it.detail_ref
        if company is not None:
            row.company_id = company.id
        row.last_seen_at = now
    db.flush()
    return set(unique), new


def _apply_company_result(db: Session, c: Company, result: FetchResult, query: Query, now: datetime) -> dict[str, Any]:
    seen, new = save_items(db, result.items, c, now)
    if result.complete and not result.error:
        stale = [p.id for p in db.scalars(select(JobPosting).where(JobPosting.company_id == c.id)).all()
                 if (p.source, p.external_id) not in seen]
        for i in range(0, len(stale), 500):
            db.execute(delete(JobPosting).where(JobPosting.id.in_(stale[i : i + 500])))
    elif c.platform not in FULL_LIST_PLATFORMS:
        db.execute(delete(JobPosting).where(JobPosting.company_id == c.id, JobPosting.last_seen_at < now - STALE_AFTER))
    state = c.fetch_state
    if result.error and not result.items:
        c.status, c.status_message = "error", result.error
        state["error_at"] = now.isoformat()
        c.set_fetch_state(state)
    else:
        c.status, c.status_message = "ok", None
        state.pop("error_at", None)
        state[_state_key(c.platform, query)] = now.isoformat()
        if len(state) > 30:  # keep the most recent searches only
            state = dict(sorted(state.items(), key=lambda kv: str(kv[1]))[-30:])
        c.set_fetch_state(state)
    c.last_fetched_at = now
    c.job_count = db.scalar(select(func.count()).select_from(JobPosting).where(JobPosting.company_id == c.id)) or 0
    return {"name": c.name, "companyId": c.id, "ok": c.status == "ok", "message": c.status_message,
            "jobCount": c.job_count, "newJobs": new, "refreshed": True}


def refresh_sources(
    db: Session, companies: list[Company], boards: list[str], query: Query, force: bool = False
) -> list[dict[str, Any]]:
    """Fetch every company (and job board) whose cached jobs are out of date, in parallel."""
    now = utcnow()
    statuses: list[dict[str, Any]] = []
    todo = [c for c in companies if needs_refresh(c, query, now, force)]
    for c in companies:
        if c not in todo:
            statuses.append({"name": c.name, "companyId": c.id, "ok": c.status != "error", "message": c.status_message,
                             "jobCount": c.job_count, "newJobs": 0, "refreshed": False})
    board_todo = []
    for b in boards:
        last = _board_cache.get(f"{b}|{query.cache_key}")
        if force or last is None or now - last > TTL_QUERY:
            board_todo.append(b)
        else:
            statuses.append({"name": BOARD_NAMES[b], "board": b, "ok": True, "message": None, "newJobs": 0, "refreshed": False})
    if not todo and not board_todo:
        return statuses
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        company_futures = [
            (c, pool.submit(_run_company_fetch, c.platform, {**c.params, "name": c.name}, query)) for c in todo
        ]
        board_futures = [(b, pool.submit(_run_board_fetch, b, query)) for b in board_todo]
        for c, fut in company_futures:
            statuses.append(_apply_company_result(db, c, fut.result(), query, now))
        for b, fut in board_futures:
            result = fut.result()
            _seen, new = save_items(db, result.items, None, now)
            if not result.error:
                _board_cache[f"{b}|{query.cache_key}"] = now
            statuses.append({"name": BOARD_NAMES[b], "board": b, "ok": not result.error, "message": result.error,
                             "newJobs": new, "refreshed": True})
    db.execute(delete(JobPosting).where(JobPosting.company_id.is_(None), JobPosting.last_seen_at < now - STALE_AFTER))
    # jobs whose last date to apply passed more than a week ago
    db.execute(delete(JobPosting).where(JobPosting.apply_by.is_not(None),
                                        JobPosting.apply_by < (date.today() - timedelta(days=7)).isoformat()))
    db.commit()
    return statuses


# --------------------------------------------------------------------------- searching


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"[\s,]+", text.lower()) if w]


def is_new(j: JobPosting, since: datetime) -> bool:
    """First found after ``since``, and not an old posting (a company added later brings its old jobs too)."""
    seen = j.first_seen_at if j.first_seen_at.tzinfo else j.first_seen_at.replace(tzinfo=timezone.utc)
    since = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
    if seen <= since:
        return False
    return not j.posted_at or j.posted_at >= (since.date() - timedelta(days=2)).isoformat()


def features_of(j: JobPosting) -> dict[str, Any]:
    """The job's matching features, computed from its text the first time (stored on the row)."""
    if j.features_json:
        try:
            feat = json.loads(j.features_json)
            if feat.get("v") == FEATURES_VERSION:
                return feat
        except ValueError:
            pass
    feat = job_features(j.title, j.description, j.employment_type, j.experience_level)
    j.features_json = json.dumps(feat)
    return feat


def candidate_for(db: Session, profile_id: int) -> Candidate:
    prof = db.get(Profile, profile_id)
    if prof is None:
        return Candidate()
    who = prof.get_who_i_am()
    return candidate_from_profile(who.details, who.model_dump(exclude={"details"}))


def serialize_job(j: JobPosting, full: bool = False, feat: dict[str, Any] | None = None,
                  fit: dict[str, Any] | None = None) -> dict[str, Any]:
    desc = j.description or ""
    out: dict[str, Any] = {
        "id": j.id,
        "title": j.title,
        "company": j.company_name,
        "companyId": j.company_id,
        # a feed's jobs are from many organisations: show their initials, not the feed site's logo
        "logoUrl": f"/api/companies/{j.company_id}/logo" if j.company_id and j.source != "feed" else None,
        "location": j.location,
        "isRemote": bool(j.is_remote),
        "employmentType": j.employment_type,
        "department": j.department,
        "experienceLevel": j.experience_level,
        "salary": j.salary,
        "url": j.url,
        "postedAt": j.posted_at,
        "applyBy": j.apply_by,
        "source": PLATFORM_LABELS.get(j.source, j.source),
        "snippet": re.sub(r"\s+", " ", desc[:400]).strip()[:280],
        "jobType": (feat or {}).get("jobType"),
        "experienceRange": experience_bucket(feat) if feat else None,
        "match": fit,
    }
    if full:
        out["description"] = desc
        if feat:
            out["skillsAsked"] = feat.get("skills", [])
            out["niceToHave"] = feat.get("niceSkills", [])
    return out


JOB_TYPES = ("full-time", "part-time", "internship", "contract")
EXPERIENCE_RANGES = ("0-1", "1-3", "3-5", "5-10", "10+")


def search_jobs(
    db: Session,
    profile_id: int,
    keywords: str = "",
    location: str = "",
    remote_only: bool = False,
    company_ids: list[int] | None = None,
    include_job_boards: bool = True,
    refresh: bool = False,
    limit: int = 50,
    offset: int = 0,
    job_types: list[str] | None = None,
    experience: list[str] | None = None,
    posted_within_days: int | None = None,
    salary_only: bool = False,
    industries: list[str] | None = None,
    only_company_ids: list[int] | None = None,
    min_match: int | None = None,
    sort: str = "relevance",
    fetch: bool = True,
    new_since: datetime | None = None,
) -> dict[str, Any]:
    """Refresh the chosen sources, then filter, score and sort their jobs.

    ``company_ids`` (default: the user's chosen companies) decides which sites are searched;
    ``only_company_ids`` narrows the results to some of them (a result filter, like the others).
    ``fetch=False`` searches the saved jobs only (no website is contacted). ``new_since`` keeps the jobs
    first found after that time (for alerts).
    """
    query = Query(keywords=keywords, location=location)
    ids = company_ids if company_ids is not None else selected_company_ids(db, profile_id)
    companies = list(db.scalars(select(Company).where(Company.id.in_(ids))).all()) if ids else []
    boards = configured_boards() if include_job_boards and (keywords.strip() or location.strip()) else []
    statuses = refresh_sources(db, companies, boards, query, force=refresh) if fetch else []
    empty_facets: dict[str, Any] = {"jobTypes": {}, "experience": {}, "companies": [], "industries": {}, "posted": {}}

    scope = []
    if ids:
        scope.append(JobPosting.company_id.in_(ids))
    if boards:
        scope.append(and_(JobPosting.company_id.is_(None), JobPosting.source.in_(boards)))
    if not scope:
        return {"jobs": [], "total": 0, "sources": statuses, "jobBoards": bool(configured_boards()),
                "facets": empty_facets, "profileReady": not candidate_for(db, profile_id).is_empty}
    stmt = select(JobPosting).where(or_(*scope))
    words = _words(keywords)
    for w in words:
        like = f"%{w}%"
        stmt = stmt.where(or_(JobPosting.title.ilike(like), JobPosting.department.ilike(like), JobPosting.description.ilike(like)))
    rows = db.scalars(stmt).all()

    cand = candidate_for(db, profile_id)
    industry_of = {c.id: c.industry for c in companies}
    name_of = {c.id: c.name for c in companies}
    today = date.today()
    today_iso = today.isoformat()

    # 1. base result: keyword, location, remote, duplicates
    base: list[tuple[JobPosting, dict[str, Any]]] = []
    seen: set[tuple[str, str]] = set()
    for j in sorted(rows, key=lambda r: r.company_id is None):  # company sites first, so their copy wins duplicates
        if j.apply_by and j.apply_by < today_iso:  # the last date to apply has passed
            continue
        if new_since is not None and not is_new(j, new_since):
            continue
        if remote_only and not (j.is_remote or "remote" in (j.location or "").lower()):
            continue
        if location.strip() and not location_matches(j.location, location, j.is_remote):
            continue
        # the same job from a job board and from the company's own site: keep the company's copy
        dupe = (j.title.strip().lower(), j.company_name.strip().lower(), (j.location or "").strip().lower()[:60])
        if j.company_id is None and dupe in seen:
            continue
        seen.add(dupe)
        base.append((j, features_of(j)))
    db.commit()  # store newly computed features

    def age_days(j: JobPosting) -> int | None:
        try:
            return (today - date.fromisoformat(j.posted_at or "")).days
        except ValueError:
            return None

    # 2. facet counts over the base result, so the user sees how many jobs each filter keeps
    facets: dict[str, Any] = {"jobTypes": {}, "experience": {}, "companies": {}, "industries": {}, "posted": {}}
    for j, feat in base:
        jt = feat.get("jobType") or "unspecified"
        facets["jobTypes"][jt] = facets["jobTypes"].get(jt, 0) + 1
        eb = experience_bucket(feat) or "unspecified"
        facets["experience"][eb] = facets["experience"].get(eb, 0) + 1
        key = j.company_id or 0
        facets["companies"][key] = facets["companies"].get(key, 0) + 1
        ind = industry_of.get(j.company_id or -1) or "Other"
        facets["industries"][ind] = facets["industries"].get(ind, 0) + 1
        d = age_days(j)
        for days in (1, 7, 30):
            if d is not None and d <= days:
                facets["posted"][str(days)] = facets["posted"].get(str(days), 0) + 1
    facets["companies"] = sorted(
        ({"id": cid or None, "name": name_of.get(cid, "Job boards"), "count": n} for cid, n in facets["companies"].items()),
        key=lambda x: (-x["count"], x["name"]),
    )

    # 3. filters, match score, sort
    wanted_types = {t for t in (job_types or []) if t}
    wanted_exp = {e for e in (experience or []) if e}
    wanted_ind = {i for i in (industries or []) if i}
    only = set(only_company_ids or [])
    scored: list[tuple[JobPosting, dict[str, Any], dict[str, Any] | None, int]] = []
    for j, feat in base:
        if wanted_types and (feat.get("jobType") or "unspecified") not in wanted_types:
            continue
        if wanted_exp and (experience_bucket(feat) or "unspecified") not in wanted_exp:
            continue
        if wanted_ind and (industry_of.get(j.company_id or -1) or "Other") not in wanted_ind:
            continue
        if only and (j.company_id or 0) not in only:
            continue
        if salary_only and not j.salary:
            continue
        if posted_within_days:
            d = age_days(j)
            if d is None or d > posted_within_days:
                continue
        fit = match(feat, cand, title=j.title, description=j.description, location=j.location, is_remote=j.is_remote)
        if min_match and (fit is None or fit["score"] < min_match):
            continue
        title_low = j.title.lower()
        hits = sum(1 for w in words if w in title_low)
        relevance = 2 if words and hits == len(words) else 1 if hits else 0
        scored.append((j, feat, fit, relevance))

    if sort == "newest":
        scored.sort(key=lambda x: x[0].posted_at or "", reverse=True)
    elif sort == "match":
        scored.sort(key=lambda x: ((x[2] or {}).get("score", -1), x[0].posted_at or ""), reverse=True)
    else:  # relevance: title matches first, then match score, then newest
        scored.sort(key=lambda x: (x[3], (x[2] or {}).get("score", -1), x[0].posted_at or ""), reverse=True)

    page = [serialize_job(j, feat=feat, fit=fit) for j, feat, fit, _r in scored[offset : offset + limit]]
    return {"jobs": page, "total": len(scored), "sources": statuses, "jobBoards": bool(configured_boards()),
            "facets": facets, "profileReady": not cand.is_empty}


def job_detail(db: Session, job_id: int, profile_id: int | None = None) -> dict[str, Any] | None:
    """One job with its full description (fetched from the site the first time, when needed)."""
    j = db.get(JobPosting, job_id)
    if j is None:
        return None
    if not j.description and j.detail_ref:
        try:
            with make_client() as client:
                extra = fetch_detail(client, j.source, j.detail_ref)
        except FetchError as exc:
            extra = {"error": str(exc)}
        except Exception:
            logger.exception("Job detail fetch failed for job %s", job_id)
            extra = {"error": "The full description could not be loaded. Open the job on the company's site."}
        if extra.get("description"):
            j.description = extra["description"]
            j.features_json = None
            for f in ("location", "employment_type", "posted_at"):
                if extra.get(f) and not (f == "location" and j.location and len(j.location) > len(extra[f])):
                    setattr(j, f, extra[f])
            db.commit()
        elif extra.get("error"):
            out = _detail_out(db, j, profile_id)
            out["detailError"] = extra["error"]
            return out
    return _detail_out(db, j, profile_id)


def _detail_out(db: Session, j: JobPosting, profile_id: int | None) -> dict[str, Any]:
    feat = features_of(j)
    db.commit()
    fit = None
    if profile_id is not None:
        fit = match(feat, candidate_for(db, profile_id), title=j.title, description=j.description,
                    location=j.location, is_remote=j.is_remote)
    return serialize_job(j, full=True, feat=feat, fit=fit)


def job_insights(db: Session, job_id: int, profile_id: int) -> dict[str, Any] | None:
    """Key points of the job and advice for this profile, cached until the job text or the profile changes."""
    j = db.get(JobPosting, job_id)
    if j is None:
        return None
    prof = db.get(Profile, profile_id)
    who = prof.get_who_i_am() if prof else None
    details = who.details if who else None
    possible = ai_available()
    key = cache_key(j.description, details, possible)
    row = db.get(JobInsight, (job_id, profile_id))
    if row is not None and row.cache_key == key:
        try:
            return json.loads(row.data_json)
        except ValueError:
            pass
    feat = features_of(j)
    cand = candidate_for(db, profile_id)
    fit = match(feat, cand, title=j.title, description=j.description, location=j.location, is_remote=j.is_remote)
    out = build_insights(title=j.title, company=j.company_name, description=j.description, feat=feat,
                         fit=fit, details=details, years=cand.years)
    # a failed Gemini call is not cached, so the better version is tried again after the cooldown
    if not (possible and out["hasDescription"] and not out["enhanced"] and len(j.description or "") >= 200):
        if row is None:
            row = JobInsight(job_id=job_id, profile_id=profile_id, cache_key=key, data_json="")
            db.add(row)
        row.cache_key = key
        row.data_json = json.dumps(out)
        row.created_at = utcnow()
    db.commit()
    return out
