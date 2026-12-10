"""Job search: keep the chosen companies' jobs fresh in the database, then search them.

Fetching happens in worker threads (network only); all database work stays on the caller's session.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, as_completed, wait
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import and_, delete, event, func, inspect as sa_inspect, or_, select
from sqlalchemy.orm import Session, defer
from sqlalchemy.orm.attributes import set_committed_value

from app.db.models import Company, JobInsight, JobPosting, Profile, ProfileCompany, utcnow
from app.jobs.connectors import (COMPANY_FETCHERS, FEED_PLATFORMS, FULL_LIST_PLATFORMS, OFFICIAL_PLATFORMS,
                                 PLATFORM_LABELS, SITE_PLATFORMS, fetch_detail)
from app.jobs.connectors.apis import usajobs_configured
from app.jobs.connectors.boards import BOARD_FETCHERS, BOARD_NAMES, configured_boards
from app.jobs.http import FetchError, make_client
from app.jobs.eligibility import CRITERIA_VERSION, Applicant, applicant_from_profile, evaluate, rule_criteria
from app.jobs.insights import ai_available, build_insights, cache_key
from app.jobs.matching import FEATURES_VERSION, Candidate, candidate_from_profile, experience_bucket, job_features, match
from app.jobs.models import FetchResult, JobItem, Query, SourceSpec
from app.jobs.text import location_matches
from app.jobs.verify import apply_result, enqueue, needs_check, queue_size, ref_of, tokens, verify_job

logger = logging.getLogger(__name__)

DIRECTORY_PATH = Path(__file__).with_name("companies.json")
TTL_FULL = timedelta(hours=6)  # whole job lists (Greenhouse, Lever, Ashby, careers pages)
TTL_QUERY = timedelta(hours=2)  # keyword searches on large boards
STALE_AFTER = timedelta(days=21)  # searched-board jobs not seen again for this long are dropped
RETRY_AFTER_ERROR = timedelta(minutes=15)  # a site that failed (often rate limits) is left alone this long


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


# Companies are read in parallel, one request each at a time; http.site_gate keeps every site's own limit.
MAX_WORKERS = _env_int("JOB_RADAR_MAX_WORKERS", 16)
MAX_REFRESH_PER_SEARCH = 60  # careers pages read in one search; the rest wait for the next one (oldest first)
# a search answers after this long with what it has; slower sites are read again on the next search
SEARCH_BUDGET_S = float(_env_int("JOB_RADAR_SEARCH_BUDGET_S", 45))

_board_cache: dict[str, datetime] = {}


# --------------------------------------------------------------------------- directory


def load_directory() -> list[dict[str, Any]]:
    return json.loads(DIRECTORY_PATH.read_text(encoding="utf-8"))


_names_cache: tuple[float, frozenset[str], dict[str, str]] = (0.0, frozenset(), {})


def _directory_meta() -> tuple[frozenset[str], dict[str, str]]:
    global _names_cache
    mtime = DIRECTORY_PATH.stat().st_mtime
    if _names_cache[0] != mtime:
        rows = load_directory()
        _names_cache = (mtime, frozenset(r["name"] for r in rows),
                        {r["name"]: r["link_only"] for r in rows if r.get("link_only")})
    return _names_cache[1], _names_cache[2]


def directory_names() -> frozenset[str]:
    """Names in the current directory. A built-in row whose name is no longer listed (a duplicate that was
    removed) is hidden from the list rather than deleted: another copy of the app may still use it."""
    return _directory_meta()[0]


def link_only_reason(c: Company) -> str | None:
    """Why a built-in company's careers site cannot be read automatically (it blocks automated tools, or needs
    clicks or a sign-in to show its jobs). Such a company is offered as a link to its careers page instead."""
    return _directory_meta()[1].get(c.name) if c.is_builtin else None


def seed_directory(db: Session) -> int:
    """Add (or update) the built-in companies. Safe to run on every start.

    A built-in company whose source changed (e.g. Google: careers page -> its jobs feed) keeps its row: the row is
    updated in place, so its saved jobs and the users' selections stay. Nothing is ever deleted here, which also
    keeps two copies of the app with different directory versions from damaging each other's data. A built-in row
    this directory version no longer lists is marked "retired": it is hidden and not searched (and comes back if a
    later version lists it again).
    """
    rows = load_directory()
    specs = [SourceSpec(platform=r["platform"], params=r.get("params") or {}) for r in rows]
    wanted = {sp.key for sp in specs}
    existing = {c.source_key: c for c in db.scalars(select(Company)).all()}
    by_name: dict[str, list[Company]] = {}
    for c in existing.values():
        if c.is_builtin and c.source_key not in wanted:
            by_name.setdefault(c.name, []).append(c)  # built-in rows this directory version no longer lists
    added = 0
    for row, spec in zip(rows, specs):
        comp = existing.get(spec.key)
        if comp is None:
            old = by_name.get(row["name"])
            if old:  # same company, new source: reuse its row
                comp = old.pop()
                existing.pop(comp.source_key, None)
                comp.source_key, comp.platform, comp.params_json = spec.key, spec.platform, json.dumps(spec.params)
                comp.status, comp.status_message = "new", None
                comp.set_fetch_state({})
                existing[spec.key] = comp
            else:
                comp = Company(source_key=spec.key, platform=spec.platform, params_json=json.dumps(spec.params))
                db.add(comp)
                existing[spec.key] = comp
                added += 1
        comp.name = row["name"]
        comp.careers_url = row.get("careers_url")
        comp.domain = row.get("domain")
        comp.industry = row.get("industry")
        comp.hq = row.get("hq")
        comp.is_builtin = True
        if comp.status == RETIRED:
            comp.status, comp.status_message = "new", None
    for rest in by_name.values():  # built-in rows not listed any more and not reused above
        for comp in rest:
            comp.status, comp.status_message = RETIRED, "No longer in the directory: it could not be read reliably."
    db.commit()
    return added


RETIRED = "retired"  # status of a built-in source the directory no longer lists
# failures that say nothing about the source itself (the site or the page reader was busy)
_TEMPORARY_RE = re.compile(r"busy|took too long|Could not connect|could be read from this page automatically|"
                           r"Something went wrong", re.I)


def visible(c: Company) -> bool:
    """False for a retired built-in source (hidden from lists and never searched)."""
    return c.status != RETIRED


GOV_INDUSTRIES = {"Government jobs", "Academic & research", "International organisations"}


def company_kind(c: Company) -> str:
    """government (public sector, academic, UN), site (a job site) or company (one employer's careers site)."""
    if c.industry in GOV_INDUSTRIES or c.platform in ("notices", "un", "usajobs"):
        return "government"
    return "site" if c.platform in SITE_PLATFORMS else "company"


def serialize_company(c: Company, selected: bool = False) -> dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "kind": company_kind(c),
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
        "linkOnly": link_only_reason(c),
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


def set_selected_companies(db: Session, profile_id: int, company_ids: list[int]) -> None:
    """Make the user's list exactly these companies and sites."""
    keep = set(company_ids)
    gone = [cid for cid in selected_company_ids(db, profile_id) if cid not in keep]
    if gone:
        db.execute(delete(ProfileCompany).where(ProfileCompany.profile_id == profile_id,
                                                ProfileCompany.company_id.in_(gone)))
    select_companies(db, profile_id, company_ids)  # commits


def search_directory(db: Session, q: str, limit: int = 40) -> list[Company]:
    listed = or_(Company.is_builtin.is_(False), Company.name.in_(directory_names()))
    shown = or_(Company.status.is_(None), Company.status != RETIRED)
    stmt = select(Company).where(listed, shown).order_by(Company.is_builtin.desc(), Company.name)
    q = q.strip()
    if q:
        stmt = select(Company).where(listed, shown, func.lower(Company.name).contains(q.lower())).order_by(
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


# ---- descriptions kept in memory --------------------------------------------------------------------------
# A search reads every job of the chosen sources, and while sources are read in the background the page searches
# again every few seconds. With the database on another machine (Supabase) sending every description each time is
# slow (megabytes per search) and long transfers get cut off. So, there, jobs are read without their description:
# the text this server saved or read before is kept here, the match score is kept per job, and a description is
# fetched only when it is needed (features to compute, a job to check) or as a short snippet for the page shown.
# Every change to a saved description goes through the ORM; the events below keep this copy current.
_descriptions: dict[int, str | None] = {}
_fits: dict[int, tuple[tuple[Any, ...], dict[str, Any] | None]] = {}
DESCRIPTION_CACHE_MAX = 60_000
USE_DESCRIPTION_CACHE: bool | None = None  # None: only for a database on another machine (not SQLite)
SNIPPET_CHARS = 400
_warming = threading.Lock()


def _description_cache_on(db: Session) -> bool:
    if USE_DESCRIPTION_CACHE is not None:
        return USE_DESCRIPTION_CACHE
    return db.get_bind().dialect.name != "sqlite"


def _remember_description(job_id: int, text: str | None) -> None:
    if len(_descriptions) >= DESCRIPTION_CACHE_MAX and job_id not in _descriptions:
        _descriptions.clear()
        _fits.clear()
    _descriptions[job_id] = text
    _fits.pop(job_id, None)


@event.listens_for(JobPosting.description, "set")
def _description_changed(target: JobPosting, value: str | None, _old: Any, _initiator: Any) -> None:
    if target.id is not None:
        _remember_description(target.id, value)


@event.listens_for(JobPosting, "after_insert")
def _job_inserted(_mapper: Any, _connection: Any, target: JobPosting) -> None:
    _remember_description(target.id, target.__dict__.get("description"))


def _text_loaded(j: JobPosting) -> bool:
    return "description" not in sa_inspect(j).unloaded


def _fetch_descriptions(db: Session, ids: list[int], chars: int | None = None) -> dict[int, str | None]:
    col = JobPosting.description if chars is None else func.substr(JobPosting.description, 1, chars)
    out: dict[int, str | None] = {}
    for i in range(0, len(ids), 500):
        for jid, text in db.execute(select(JobPosting.id, col).where(JobPosting.id.in_(ids[i:i + 500]))):
            out[jid] = text
    return out


def _ensure_text(db: Session, rows: list[JobPosting]) -> None:
    """Give rows read without their description their full text: from memory, else from the database."""
    todo = [j for j in rows if j.id is not None and not _text_loaded(j)]
    got = _fetch_descriptions(db, [j.id for j in todo if j.id not in _descriptions])
    for jid, text in got.items():
        _remember_description(jid, text)
    for j in todo:
        set_committed_value(j, "description", got[j.id] if j.id in got else _descriptions.get(j.id))


def _ensure_snippet(db: Session, rows: list[JobPosting]) -> None:
    """Enough of the description for the jobs shown (``serialize_job``'s snippet), without the whole text."""
    todo = [j for j in rows if j.id is not None and not _text_loaded(j)]
    heads = _fetch_descriptions(db, [j.id for j in todo if j.id not in _descriptions], SNIPPET_CHARS)
    for j in todo:  # not remembered: only the start of the text
        set_committed_value(j, "description", heads[j.id] if j.id in heads else _descriptions.get(j.id))


def _warm_descriptions(ids: list[int]) -> None:
    """Fetch the descriptions not yet in memory, a few at a time, in the background (one fetch at a time), so the
    match scores of jobs saved before this server started also use their whole text."""
    missing = [i for i in ids if i not in _descriptions]
    if not missing or not _warming.acquire(blocking=False):
        return

    def run() -> None:
        from app.db import database

        try:
            for i in range(0, len(missing), 200):
                with database.SessionLocal() as db:
                    for jid, text in _fetch_descriptions(db, missing[i:i + 200]).items():
                        if jid not in _descriptions:
                            _remember_description(jid, text)
        except Exception:  # noqa: BLE001 - only a cache: the next search tries again
            logger.warning("Reading job descriptions in the background failed", exc_info=True)
        finally:
            _warming.release()

    threading.Thread(target=run, name="descriptions", daemon=True).start()


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()  # noqa: S324 - a change check, not security


_FIELDS = ("title", "location", "is_remote", "employment_type", "department", "experience_level", "salary", "url",
           "posted_at", "apply_by", "apply_url")


def save_items(db: Session, items: list[JobItem], company: Company | None, now: datetime) -> tuple[set[tuple[str, str]], int]:
    """Insert or update jobs. Returns the keys seen and how many were new."""
    unique: dict[tuple[str, str], JobItem] = {}
    for it in items:
        if it.title and it.url:
            unique.setdefault((it.source, it.external_id[:300]), it)
    existing: dict[tuple[str, str], JobPosting] = {}
    # on a remote database the saved texts are not downloaded: a description is compared by its MD5 (worked out
    # by the database) or with the copy in memory
    light = _description_cache_on(db)
    digest = light and db.get_bind().dialect.name == "postgresql"
    digests: dict[int, str | None] = {}

    def load(where: Any) -> None:
        cols = [JobPosting] + ([func.md5(JobPosting.description)] if digest else [])
        opts = [defer(JobPosting.official_text)] + ([defer(JobPosting.description)] if light else [])
        for row in db.execute(select(*cols).where(where).options(*opts)).all():
            existing[(row[0].source, row[0].external_id)] = row[0]
            if digest:
                digests[row[0].id] = row[1]

    if company is not None:
        load(JobPosting.company_id == company.id)
    keys = list(unique)
    missing = [k for k in keys if k not in existing]
    for i in range(0, len(missing), 400):
        chunk = missing[i : i + 400]
        load(and_(JobPosting.source.in_({k[0] for k in chunk}), JobPosting.external_id.in_([k[1] for k in chunk])))

    def text_changed(row: JobPosting, text: str) -> bool:
        if row.id is None or _text_loaded(row):
            return text != row.description
        if row.id in _descriptions:
            return text != _descriptions[row.id]
        if row.id in digests:
            return _md5(text) != digests[row.id]
        return text != row.description  # loads it
    new = 0
    for key, it in unique.items():
        row = existing.get(key)
        if row is None:
            row = JobPosting(source=it.source, external_id=key[1], first_seen_at=now)
            db.add(row)
            new += 1
        for f in _FIELDS:
            val = getattr(it, f)
            if f == "apply_by" and row.criteria_json and row.apply_by:
                continue  # the last date read from the official advertisement wins
            if val not in (None, ""):
                setattr(row, f, val[:200] if isinstance(val, str) and f in ("employment_type", "department", "salary") else val)
        row.url = it.url[:1000]
        new_text = bool(it.description) and text_changed(row, it.description or "")
        if row.title != it.title[:300] or new_text:
            row.features_json = None  # recomputed for matching on the next search
        row.title = it.title[:300]
        row.location = (it.location or row.location or "")[:500]
        row.company_name = (it.company or (company.name if company else "") or row.company_name or "")[:200]
        if new_text:
            row.description = it.description
        if it.detail_ref:
            row.detail_ref = it.detail_ref
        if company is not None:
            row.company_id = company.id
        row.last_seen_at = now
    db.flush()
    return set(unique), new


def _remember_detected_platform(db: Session, c: Company, result: FetchResult) -> None:
    """A careers page whose jobs turned out to come from a hiring platform is switched to that platform, so the
    next search reads the platform's feed directly (fast, complete) instead of rendering the page again."""
    detected = result.meta.get("detected")
    if c.platform != "page" or not result.items:
        return
    if not isinstance(detected, dict):
        # the jobs were on the page the careers page links to as its job list: read that page directly next time
        list_page = result.meta.get("list_page")
        if isinstance(list_page, str) and list_page.startswith("http"):
            detected = {"platform": "page", "params": {"url": list_page}}
        else:
            return
    spec = SourceSpec(platform=str(detected.get("platform")), params={str(k): str(v) for k, v in (detected.get("params") or {}).items()})
    if spec.platform not in COMPANY_FETCHERS or db.scalar(select(Company.id).where(Company.source_key == spec.key)) is not None:
        return
    c.source_key, c.platform, c.params_json = spec.key, spec.platform, json.dumps(spec.params)


def _apply_company_result(db: Session, c: Company, result: FetchResult, query: Query, now: datetime) -> dict[str, Any]:
    seen, new = save_items(db, result.items, c, now)
    _remember_detected_platform(db, c, result)
    if result.complete and not result.error:
        stale = [jid for jid, source, ext in db.execute(select(JobPosting.id, JobPosting.source, JobPosting.external_id)
                                                        .where(JobPosting.company_id == c.id))
                 if (source, ext) not in seen]
        for i in range(0, len(stale), 500):
            db.execute(delete(JobPosting).where(JobPosting.id.in_(stale[i : i + 500])))
    elif c.platform not in FULL_LIST_PLATFORMS:
        db.execute(delete(JobPosting).where(JobPosting.company_id == c.id, JobPosting.last_seen_at < now - STALE_AFTER))
    state = c.fetch_state
    if result.error and not result.items:
        # a busy site or reader is not a broken source: keep its last status (it is tried again after the pause)
        if not (_TEMPORARY_RE.search(result.error) and c.status in ("ok", "new")):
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
    failed = bool(result.error and not result.items)  # this search's own outcome (the saved status may be kept)
    return {"name": c.name, "companyId": c.id, "ok": not failed and c.status == "ok",
            "message": result.error if failed else c.status_message,
            "jobCount": c.job_count, "newJobs": new, "refreshed": True}


def refresh_sources(
    db: Session, companies: list[Company], boards: list[str], query: Query, force: bool = False
) -> list[dict[str, Any]]:
    """Fetch every company (and job board) whose cached jobs are out of date, in parallel."""
    now = utcnow()
    statuses: list[dict[str, Any]] = []
    for c in companies:  # careers sites that cannot be read automatically: offered as links, never an error
        reason = link_only_reason(c)
        if reason:
            statuses.append({"name": c.name, "companyId": c.id, "ok": True, "linkOnly": True, "message": reason,
                             "careersUrl": c.careers_url, "jobCount": 0, "newJobs": 0, "refreshed": False})
    companies = [c for c in companies if not link_only_reason(c)]
    due = [c for c in companies if needs_refresh(c, query, now, force)]
    # never-read companies first, then the longest-unread; the rest wait for the next search
    due.sort(key=lambda c: (c.last_fetched_at is not None, c.last_fetched_at or now))
    todo, deferred = due[:MAX_REFRESH_PER_SEARCH], due[MAX_REFRESH_PER_SEARCH:]
    skip = {c.id for c in todo}
    for c in companies:
        if c.id not in skip:
            statuses.append({"name": c.name, "companyId": c.id, "ok": c.status != "error",
                             "message": ("Not read yet: too many companies in one search. Search again to read it."
                                         if c in deferred else c.status_message),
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
    pool = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="jobfetch")
    pending: dict[Future[FetchResult], tuple[str, Company | str]] = {}
    for c in todo:
        pending[pool.submit(_run_company_fetch, c.platform, {**c.params, "name": c.name}, query)] = ("company", c)
    for b in board_todo:
        pending[pool.submit(_run_board_fetch, b, query)] = ("board", b)
    results: dict[int | str, dict[str, Any]] = {}
    deadline = time.monotonic() + SEARCH_BUDGET_S
    try:
        # save each source as soon as it answers, so one slow site never holds up the others
        while pending:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            done, _ = wait(pending, timeout=left, return_when=FIRST_COMPLETED)
            for fut in done:
                kind, source = pending.pop(fut)
                if kind == "company":
                    assert isinstance(source, Company)
                    results[source.id] = _apply_company_result(db, source, fut.result(), query, now)
                else:
                    assert isinstance(source, str)
                    result = fut.result()
                    _seen, new = save_items(db, result.items, None, now)
                    if not result.error:
                        _board_cache[f"{source}|{query.cache_key}"] = now
                    results[source] = {"name": BOARD_NAMES[source], "board": source, "ok": not result.error,
                                       "message": result.error, "newJobs": new, "refreshed": True}
    finally:
        # sites still answering are left to finish on their own; their companies stay due for the next search
        pool.shutdown(wait=False, cancel_futures=True)
    if pending:
        logger.info("Search time limit reached; %d sources still reading", len(pending))
    for kind, source in pending.values():
        if kind == "company":
            assert isinstance(source, Company)
            results[source.id] = {"name": source.name, "companyId": source.id, "ok": True,
                                  "message": "Still reading this site. Search again in a minute to include it.",
                                  "jobCount": source.job_count, "newJobs": 0, "refreshed": False}
        else:
            assert isinstance(source, str)
            results[source] = {"name": BOARD_NAMES[source], "board": source, "ok": True,
                               "message": "Still searching this job board. Search again in a minute.",
                               "newJobs": 0, "refreshed": False}
    # same order as asked for, whatever order the sites answered in
    statuses += [results[c.id] for c in todo] + [results[b] for b in board_todo]
    db.execute(delete(JobPosting).where(JobPosting.company_id.is_(None), JobPosting.last_seen_at < now - STALE_AFTER))
    # jobs whose last date to apply passed more than a week ago
    db.execute(delete(JobPosting).where(JobPosting.apply_by.is_not(None),
                                        JobPosting.apply_by < (date.today() - timedelta(days=7)).isoformat()))
    db.commit()
    return statuses


# --------------------------------------------------------------------------- reading in the background

# What each profile's latest search is still reading: the search answers at once with the jobs saved so far, and
# every source's jobs are saved the moment it answers, so the list grows while the user watches.
_reading: dict[int, dict[str, Any]] = {}
_in_flight: set[int | str] = set()  # company ids and job boards being read right now (never read twice at once)
_reading_lock = threading.Lock()
MAX_BACKGROUND_READS = 400  # sources read in one background search (the rest on the next search)


def reading_state(profile_id: int) -> dict[str, Any] | None:
    """The progress of this profile's background reading: {active, total, done, pending (a few names)}."""
    with _reading_lock:
        st = _reading.get(profile_id)
        if st is None:
            return None
        return {"active": st["done"] < st["total"], "total": st["total"], "done": st["done"],
                "pending": [n for n in st["names"] if n not in st["finished"]][:5]}


def reading_statuses(profile_id: int) -> list[dict[str, Any]]:
    with _reading_lock:
        st = _reading.get(profile_id)
        return list(st["statuses"]) if st else []


def start_background_refresh(profile_id: int, companies: list[Company], boards: list[str], query: Query,
                             force: bool = False) -> None:
    """Start reading the sources that are due, one thread per batch; each one's jobs are saved as soon as it answers."""
    now = utcnow()
    statuses: list[dict[str, Any]] = []
    for c in companies:
        reason = link_only_reason(c)
        if reason:
            statuses.append({"name": c.name, "companyId": c.id, "ok": True, "linkOnly": True, "message": reason,
                             "careersUrl": c.careers_url, "jobCount": 0, "newJobs": 0, "refreshed": False})
    readable = [c for c in companies if not link_only_reason(c)]
    with _reading_lock:
        due = [c for c in readable if c.id not in _in_flight and needs_refresh(c, query, now, force)]
        due.sort(key=lambda c: (c.last_fetched_at is not None, c.last_fetched_at or now))
        due = due[:MAX_BACKGROUND_READS]
        _in_flight.update(c.id for c in due)
    due_ids = {c.id for c in due}
    for c in readable:
        if c.id not in due_ids:
            statuses.append({"name": c.name, "companyId": c.id, "ok": c.status != "error", "message": c.status_message,
                             "jobCount": c.job_count, "newJobs": 0, "refreshed": False})
    with _reading_lock:
        board_todo = [b for b in boards if b not in _in_flight and (force or (lambda last: last is None or now - last > TTL_QUERY)(
            _board_cache.get(f"{b}|{query.cache_key}")))]
        _in_flight.update(board_todo)
    for b in boards:
        if b not in board_todo:
            statuses.append({"name": BOARD_NAMES[b], "board": b, "ok": True, "message": None, "newJobs": 0, "refreshed": False})
    with _reading_lock:
        old = _reading.get(profile_id)
        if not due and not board_todo and old is not None and old["done"] < old["total"]:
            return  # nothing new to read: the earlier search is still reading
        _reading[profile_id] = state = {"total": len(due) + len(board_todo), "done": 0, "statuses": statuses,
                                        "names": [c.name for c in due] + [BOARD_NAMES[b] for b in board_todo],
                                        "finished": set()}
    if not due and not board_todo:
        return
    jobs = [("company", c.id, c.platform, {**c.params, "name": c.name}, c.name) for c in due]
    jobs += [("board", b, "", {}, BOARD_NAMES[b]) for b in board_todo]
    threading.Thread(target=_read_in_background, args=(state, jobs, query), name="jobread", daemon=True).start()


def _read_in_background(state: dict[str, Any], jobs: list[tuple[str, Any, str, dict[str, Any], str]], query: Query) -> None:
    from app.db import database

    now = utcnow()
    pool = ThreadPoolExecutor(max_workers=MAX_WORKERS, thread_name_prefix="jobfetch")
    futures: dict[Future[FetchResult], tuple[str, Any, str]] = {}
    for kind, ident, platform, params, name in jobs:
        fut = pool.submit(_run_company_fetch, platform, params, query) if kind == "company" else pool.submit(_run_board_fetch, ident, query)
        futures[fut] = (kind, ident, name)
    try:
        for fut in as_completed(futures):
            kind, ident, name = futures[fut]
            status: dict[str, Any] | None = None
            try:
                with database.SessionLocal() as db:
                    if kind == "company":
                        c = db.get(Company, ident)
                        if c is not None:
                            status = _apply_company_result(db, c, fut.result(), query, now)
                    else:
                        result = fut.result()
                        _seen, new = save_items(db, result.items, None, now)
                        if not result.error:
                            _board_cache[f"{ident}|{query.cache_key}"] = now
                        status = {"name": BOARD_NAMES[ident], "board": ident, "ok": not result.error,
                                  "message": result.error, "newJobs": new, "refreshed": True}
                    db.commit()
            except Exception:  # one source failing to save never stops the others
                logger.exception("Saving the jobs of %s failed", name)
            finally:
                with _reading_lock:
                    _in_flight.discard(ident)
                    state["done"] += 1
                    state["finished"].add(name)
                    if status is not None:
                        state["statuses"].append(status)
    finally:
        pool.shutdown(wait=False)
        with _reading_lock:
            for _kind, ident, _p, _q, _n in jobs:
                _in_flight.discard(ident)
            state["done"] = state["total"]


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


def _features_current(j: JobPosting) -> bool:
    try:
        return bool(j.features_json) and json.loads(j.features_json or "").get("v") == FEATURES_VERSION
    except ValueError:
        return False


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


def verify_state(j: JobPosting) -> str:
    """official | verified | unconfirmed | pending | not_found | not_a_job | error."""
    if j.verify_status == "error" and j.source in OFFICIAL_PLATFORMS:
        return "official"  # its own site's notice; only the advertisement could not be opened yet
    if j.verify_status:
        return j.verify_status
    return "official" if j.source in OFFICIAL_PLATFORMS else "pending"


def criteria_of(j: JobPosting) -> dict[str, Any] | None:
    if not j.criteria_json:
        return None
    try:
        return json.loads(j.criteria_json)
    except ValueError:
        return None


def eligibility_of(j: JobPosting, applicant: Applicant | None) -> dict[str, Any] | None:
    """The eligibility check against the official advertisement (None until it has been read)."""
    if applicant is None:
        return None
    if j.verified_at is None and j.source not in OFFICIAL_PLATFORMS:
        return {"status": "pending", "summary": "Checking the official advertisement...", "checks": [], "posts": []}
    crit = criteria_of(j)
    if crit is not None and crit.get("v") != CRITERIA_VERSION and crit.get("method") == "rules" and j.official_text:
        crit = rule_criteria(j.official_text)  # read again with the current rules (saved text, no network)
        j.criteria_json = json.dumps(crit)
    if crit is None:
        if j.verified_at is None:
            return {"status": "pending", "summary": "Reading the official advertisement...", "checks": [], "posts": []}
        return {"status": "unknown", "summary": "The official advertisement could not be read. Check it before applying.",
                "checks": [], "posts": []}
    return evaluate(crit, applicant)


def _logo_for(j: JobPosting) -> str | None:
    # a job site's jobs are from many organisations: show their initials, not the site's logo
    if not j.company_id or (j.source in SITE_PLATFORMS and j.source not in ("notices", "un")):
        return None
    return f"/api/companies/{j.company_id}/logo"


def serialize_job(j: JobPosting, full: bool = False, feat: dict[str, Any] | None = None,
                  fit: dict[str, Any] | None = None, elig: dict[str, Any] | None = None,
                  also_on: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    desc = j.description or ""
    state = verify_state(j)
    out: dict[str, Any] = {
        "id": j.id,
        "title": j.title,
        "company": j.company_name,
        "companyId": j.company_id,
        "logoUrl": _logo_for(j),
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
        "verifyStatus": state,
        "verifyNote": j.verify_note or ("From the organisation's own website." if state == "official" else None),
        "officialUrl": j.official_url or (j.url if state == "official" else None),
        "officialSite": j.official_site,
        "applyUrl": j.apply_url,
        "eligibility": ({k: v for k, v in elig.items() if full or k in ("status", "summary", "post")} if elig else None),
        "alsoOn": also_on or [],
    }
    if full:
        out["description"] = desc
        out["officialText"] = (j.official_text or "")[:20000] or None
        if feat:
            out["skillsAsked"] = feat.get("skills", [])
            out["niceToHave"] = feat.get("niceSkills", [])
    return out


JOB_TYPES = ("full-time", "part-time", "internship", "contract")
EXPERIENCE_RANGES = ("0-1", "1-3", "3-5", "5-10", "10+")
VERIFY_RANK = {"official": 0, "verified": 1, "unconfirmed": 2, "pending": 3, "error": 4, "not_found": 4, "not_a_job": 9}
SHOWN_AS_VERIFIED = {"official", "verified"}
_DOC_URL_RE = re.compile(r"\.(pdf|docx?)(\?|$)", re.I)


def site_companies(db: Session) -> list[Company]:
    """Every job site in the directory (feeds, official notice boards, public job APIs)."""
    rows = list(db.scalars(select(Company).where(Company.platform.in_(SITE_PLATFORMS))).all())
    return [c for c in rows if visible(c) and (c.platform != "usajobs" or usajobs_configured())]


SITES_PATH = Path(__file__).with_name("sites.json")
# Why a site in the list is not read automatically (its "terms" or "access" in sites.json).
_LINK_REASON = {
    "forbidden": "This site's terms do not allow automated reading. The search opens on the site itself.",
    "robots": "This site asks automated tools not to read its job pages (robots.txt). The search opens on the site itself.",
    "blocked": "This site blocks automated visitors with a security check. The search opens on the site itself.",
    "login": "This site shows its jobs only after signing in. The search opens on the site itself.",
    "key": "This site's job feed needs a developer key that is not set up yet. The search opens on the site itself.",
    "down": "This site did not answer properly when it was checked. The search opens on the site itself.",
    "broken": "This site's public feed leaves out the job titles. The search opens on the site itself.",
    None: "This site builds its job list in the browser and has no public feed that can be read. "
          "The search opens on the site itself.",
}
# Job-board APIs read on every search when their developer key is set (see connectors/boards.py).
_BOARD_SITES = {"adzuna.com": "adzuna", "jooble.org": "jooble"}
# Shared parents under which each site is its own (eu-careers.europa.eu is not euraxess.ec.europa.eu).
_SECOND_LEVEL = ("co", "gov", "nic", "ac", "org", "net", "edu", "res", "bank", "govt", "com", "europa", "gc")


def _site_key(url_or_domain: str) -> str:
    first = (url_or_domain or "").strip().lower().split()[:1]  # a feed source may list several URLs
    host = re.sub(r"^https?://", "", first[0] if first else "").split("/")[0].split(":")[0]
    host = re.sub(r"^www\.", "", host)
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in _SECOND_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def site_catalogue(db: Session) -> dict[str, Any]:
    """Every site in the job-sources list. Sites read automatically carry their directory entry's status;
    the others carry a search link (with ``{q}`` for the keywords and ``{l}`` for the location)."""
    catalogue = json.loads(SITES_PATH.read_text(encoding="utf-8"))
    by_site: dict[str, list[Company]] = {}
    for c in db.scalars(select(Company).where(Company.is_builtin.is_(True))).all():
        if not visible(c):
            continue
        urls = [c.careers_url or "", str(c.params.get("url") or ""), c.domain or ""]
        for key in {_site_key(u) for u in urls if u}:
            by_site.setdefault(key, []).append(c)
    sites = []
    used: set[int] = set()
    boards = set(configured_boards())
    for s in catalogue:
        # the site itself, and the other addresses it publishes its vacancies on ("alsoAt")
        keys = dict.fromkeys(_site_key(d) for d in [s["domain"], *(s.get("alsoAt") or [])])
        matches = [c for k in keys for c in by_site.get(k, []) if c.platform != "usajobs" or usajobs_configured()]
        matches = list({c.id: c for c in matches}.values())
        entry = {k: s.get(k) for k in ("name", "domain", "url", "category", "bestFor", "reliability")}
        board = _BOARD_SITES.get(_site_key(s["domain"]))
        if board in boards and s.get("terms") != "forbidden":
            entry.update({"mode": "auto", "companyIds": [], "status": "new", "statusMessage": None, "jobCount": None,
                          "lastFetchedAt": None})
        elif matches and s.get("terms") != "forbidden":
            used.update(c.id for c in matches)
            entry.update({
                "mode": "auto", "companyIds": [c.id for c in matches],
                "status": "error" if all(c.status == "error" for c in matches) else
                          "ok" if any(c.status == "ok" for c in matches) else "new",
                "statusMessage": next((c.status_message for c in matches if c.status_message), None),
                "jobCount": sum(c.job_count or 0 for c in matches),
                "lastFetchedAt": max((c.last_fetched_at.isoformat() for c in matches if c.last_fetched_at), default=None),
            })
        else:
            entry.update({"mode": "link", "searchUrl": s.get("searchUrl")
                          or f"https://www.google.com/search?q=site%3A{s['domain'].split('/')[0]}+{{q}}+jobs",
                          "reason": _LINK_REASON.get(s.get("terms") if s.get("terms") == "forbidden" else s.get("access"),
                                                     _LINK_REASON[None])})
        sites.append(entry)
    # job sites in the directory that the list does not name (official notice boards, free job APIs)
    for c in site_companies(db):
        if c.id in used:
            continue
        sites.append({"name": c.name, "domain": _site_key(c.careers_url or str(c.params.get("url") or "")),
                      "url": c.careers_url or c.params.get("url"), "category": c.industry or "Job sites",
                      "bestFor": "", "reliability": "Official" if c.platform in OFFICIAL_PLATFORMS else "",
                      "mode": "auto", "companyIds": [c.id], "status": c.status or "new",
                      "statusMessage": c.status_message, "jobCount": c.job_count or 0,
                      "lastFetchedAt": c.last_fetched_at.isoformat() if c.last_fetched_at else None})
    auto = sum(1 for s in sites if s["mode"] == "auto")
    return {"sites": sites, "auto": auto, "links": len(sites) - auto}


def _canonical(url: str) -> str:
    u = url.strip().lower().split("#")[0]
    u = re.sub(r"^https?://(www\.)?", "", u)
    return u.rstrip("/")


_FILLER_RE = re.compile(
    r"\b(recruitment|notification|notice|apply online|online form|online application|apply now|apply|vacancy|"
    r"vacancies|posts?|advt|advertisement|out|released|last date[^|]*|20\d\d)\b|\bfor \d+\b|\|.*$|[^a-z0-9 ]+")


def _title_core(title: str) -> str:
    """'BEL Recruitment 2026 - Apply Online for 50 Trainee Engineer Posts' -> 'bel 50 trainee engineer'."""
    t = _FILLER_RE.sub(" ", (title or "").lower())
    return re.sub(r"\s+", " ", t).strip()


def _dedupe_keys(j: JobPosting) -> list[str]:
    """Keys that mark two listings as the same job: the official advertisement they lead to, or the same
    organisation and title words."""
    keys = []
    official = j.official_url or (j.url if j.source in OFFICIAL_PLATFORMS else None)
    if official and (_DOC_URL_RE.search(official) or j.source in OFFICIAL_PLATFORMS - {"page"}):
        keys.append("u:" + _canonical(official))
    toks = sorted(tokens(j.title))
    org = re.sub(r"[^a-z0-9]+", "", (j.company_name or "").lower())[:40]
    core = _title_core(j.title)
    if core:
        keys.append(f"c:{org}|{core}|{(j.location or '').strip().lower()[:40]}")
    if len(toks) >= 3 and j.source in ("feed", "notices"):
        keys.append("t:" + " ".join(toks))  # government posts: titles name the body ("BEL Trainee Engineer")
    return keys


def group_duplicates(rows: list[JobPosting], has_text: Callable[[JobPosting], bool] | None = None,
                     ) -> list[tuple[JobPosting, list[JobPosting]]]:
    """The same job listed on several sites becomes one entry: the best copy, plus the others."""
    parent = list(range(len(rows)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[str, int] = {}
    for i, j in enumerate(rows):
        for k in _dedupe_keys(j):
            if k in owner:
                a, b = find(i), find(owner[k])
                if a != b:
                    parent[a] = b
            else:
                owner[k] = i
    groups: dict[int, list[JobPosting]] = {}
    for i, j in enumerate(rows):
        groups.setdefault(find(i), []).append(j)
    out = []
    for members in groups.values():
        members.sort(key=_job_day, reverse=True)  # newest first, then (stable) the most trustworthy copy
        with_text = has_text or (lambda j: bool(j.description))
        members.sort(key=lambda j: (VERIFY_RANK.get(verify_state(j), 5), j.company_id is None, not with_text(j)))
        best = members[0]
        out.append((best, members[1:]))
    return out


_PLACE_SPLIT = re.compile(r"\s*(?:,|;|/|\||\s[-–]\s)\s*")


def place_of(j: JobPosting) -> str:
    """The main place of a job for the Location filter: the first part of its location ("Remote" for remote jobs)."""
    loc = (j.location or "").strip()
    if not loc:
        return "Remote" if j.is_remote else "Not stated"
    first = _PLACE_SPLIT.split(loc)[0].strip()[:40]
    if not first:
        return "Not stated"
    if first.lower() == "remote":
        return "Remote"
    return first.title() if first.isupper() and len(first) > 3 else first


def _job_day(j: JobPosting) -> str:
    if j.posted_at:
        return j.posted_at[:10]
    return j.first_seen_at.date().isoformat() if j.first_seen_at else ""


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
    all_sites: bool = False,
    posted_from: str | None = None,
    posted_to: str | None = None,
    verification: str = "all",
    eligibility: str | None = None,
    locations: list[str] | None = None,
    closing_within_days: int | None = None,
    hide_not_eligible: bool = False,
    background: bool = False,
) -> dict[str, Any]:
    """Refresh the chosen sources, then filter, score and sort their jobs.

    ``background=True``: answer at once with the jobs saved so far while the due sources are read in the
    background (each one's jobs saved as soon as it answers); ``reading`` in the answer tells how far that got,
    and searching again shows the jobs found since.

    ``company_ids`` (default: the user's chosen companies) decides which sites are searched; ``all_sites``
    adds every job site in the directory. ``only_company_ids`` narrows the results to some of them.
    ``fetch=False`` searches the saved jobs only. ``new_since`` keeps the jobs first found after that time.
    ``posted_from``/``posted_to`` (YYYY-MM-DD) keep jobs posted in that range (or first seen, when the site
    gives no date). ``verification``: "verified" keeps jobs confirmed on the organisation's own website,
    "all" keeps every job. ``eligibility``: "eligible" or "possible" (eligible, or to be checked).
    ``hide_not_eligible`` drops the jobs whose rules the profile does not meet. ``locations`` keeps jobs in those
    places (see ``place_of``). ``closing_within_days`` keeps jobs whose last date to apply is that soon.
    The same job on several sites is shown once (``alsoOn`` lists the other sites).
    """
    query = Query(keywords=keywords, location=location)
    ids = list(company_ids if company_ids is not None else selected_company_ids(db, profile_id))
    companies = [c for c in db.scalars(select(Company).where(Company.id.in_(ids))).all() if visible(c)] if ids else []
    ids = [c.id for c in companies]
    if all_sites:
        have = {c.id for c in companies}
        for c in site_companies(db):
            if c.id not in have:
                companies.append(c)
                ids.append(c.id)
    boards = configured_boards() if include_job_boards and (keywords.strip() or location.strip()) else []
    if fetch and background:
        start_background_refresh(profile_id, companies, boards, query, force=refresh)
        statuses = reading_statuses(profile_id)
    else:
        statuses = refresh_sources(db, companies, boards, query, force=refresh) if fetch else []
    reading = reading_state(profile_id) if background else None
    empty_facets: dict[str, Any] = {"jobTypes": {}, "experience": {}, "companies": [], "industries": {}, "posted": {},
                                    "verification": {}, "eligibility": {}, "locations": {}, "closing": {}}

    scope = []
    if ids:
        scope.append(JobPosting.company_id.in_(ids))
    if boards:
        scope.append(and_(JobPosting.company_id.is_(None), JobPosting.source.in_(boards)))
    if not scope:
        return {"jobs": [], "total": 0, "sources": statuses, "jobBoards": bool(configured_boards()),
                "facets": empty_facets, "profileReady": not candidate_for(db, profile_id).is_empty,
                "checking": {"pending": 0, "queued": queue_size()}, "reading": reading}
    # the advertisement's own text is only needed for one job's details; on a remote database the descriptions
    # are not sent either (see ``_descriptions``): only whether a job has one
    cached = _description_cache_on(db)
    light = [defer(JobPosting.official_text)] + ([defer(JobPosting.description)] if cached else [])
    has_text_col = func.coalesce(func.length(JobPosting.description), 0) > 0
    stmt = select(JobPosting, has_text_col).where(or_(*scope)).options(*light)
    words = _words(keywords)
    for w in words:
        like = f"%{w}%"
        stmt = stmt.where(or_(JobPosting.title.ilike(like), JobPosting.department.ilike(like), JobPosting.description.ilike(like)))
    found = db.execute(stmt).all()
    rows = [r[0] for r in found]
    with_text = {r[0].id for r in found if r[1]}

    cand = candidate_for(db, profile_id)
    prof = db.get(Profile, profile_id)
    applicant = applicant_from_profile(prof.get_who_i_am().model_dump()) if prof else None
    industry_of = {c.id: c.industry for c in companies}
    name_of = {c.id: c.name for c in companies}
    today = date.today()
    today_iso = today.isoformat()
    if posted_within_days:
        # the chosen time range bounds the whole search (and so which jobs are checked first)
        cutoff = (today - timedelta(days=posted_within_days)).isoformat()
        posted_from = max(posted_from or cutoff, cutoff)

    # 1. base result: keyword, location, remote, date range; then one entry per job
    kept: list[JobPosting] = []
    for j in rows:
        if j.apply_by and j.apply_by < today_iso:  # the last date to apply has passed
            continue
        if verify_state(j) == "not_a_job":
            continue
        if new_since is not None and not is_new(j, new_since):
            continue
        if remote_only and not (j.is_remote or "remote" in (j.location or "").lower()):
            continue
        if location.strip() and not location_matches(j.location, location, j.is_remote):
            continue
        day = _job_day(j)
        if posted_from and (not day or day < posted_from):
            continue
        if posted_to and (not day or day > posted_to):
            continue
        kept.append(j)
    # jobs from an organisation's own careers site: their rules come from their own text (no network needed)
    own = [j for j in kept if j.source in OFFICIAL_PLATFORMS and j.source != "notices" and needs_check(j)]
    if cached:
        _ensure_text(db, own)
    for j in own:
        apply_result(j, verify_job(None, ref_of(j)))
    groups = group_duplicates(kept, has_text=lambda j: j.id in with_text)
    if cached:  # jobs whose features are still to be worked out need their text
        _ensure_text(db, [best for best, _others in groups if not _features_current(best)])
    base: list[tuple[JobPosting, dict[str, Any], list[JobPosting], dict[str, Any] | None]] = []
    for best, others in groups:
        base.append((best, features_of(best), others, eligibility_of(best, applicant)))
    db.commit()  # store newly computed features

    # jobs still to be checked against their official advertisement: the ones in this search first
    todo = [j for j, _f, _o, _e in base if needs_check(j)]
    if todo:
        # the most useful first: posts that lead to official advertisements, newest first; with keywords or
        # a location the user is waiting for exactly these, so they all go first
        order = {"feed": 0, "notices": 1}
        todo.sort(key=lambda j: _job_day(j), reverse=True)
        todo.sort(key=lambda j: order.get(j.source, 2))
        focused = bool(words or location.strip())
        for n, j in enumerate(todo):
            enqueue([j.id], priority=0 if focused or n < 150 else 1 + order.get(j.source, 2))

    def age_days(j: JobPosting) -> int | None:
        try:
            return (today - date.fromisoformat(_job_day(j))).days
        except ValueError:
            return None

    def days_left(j: JobPosting) -> int | None:
        try:
            return (date.fromisoformat(j.apply_by) - today).days if j.apply_by else None
        except ValueError:
            return None

    # 2. facet counts over the base result, so the user sees how many jobs each filter keeps
    facets: dict[str, Any] = {"jobTypes": {}, "experience": {}, "companies": {}, "industries": {}, "posted": {},
                              "verification": {}, "eligibility": {}, "locations": {}, "closing": {}}
    for j, feat, _others, elig in base:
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
        vs = verify_state(j)
        facets["verification"][vs] = facets["verification"].get(vs, 0) + 1
        es = (elig or {}).get("status") or "unknown"
        facets["eligibility"][es] = facets["eligibility"].get(es, 0) + 1
        place = place_of(j)
        facets["locations"][place] = facets["locations"].get(place, 0) + 1
        left = days_left(j)
        if left is not None:
            for days in (3, 7, 14):
                if left <= days:
                    facets["closing"][str(days)] = facets["closing"].get(str(days), 0) + 1
    facets["companies"] = sorted(
        ({"id": cid or None, "name": name_of.get(cid, "Job boards"), "count": n} for cid, n in facets["companies"].items()),
        key=lambda x: (-x["count"], x["name"]),
    )

    # 3. filters, match score, sort
    cand_sig = repr(cand)

    def fit_of(j: JobPosting, feat: dict[str, Any]) -> dict[str, Any] | None:
        if not cached:
            return match(feat, cand, title=j.title, description=j.description, location=j.location, is_remote=j.is_remote)
        # the text may not be here yet (``_warm_descriptions`` fetches it): then the score is from the rest, and
        # worked out again once it is
        text = j.description if _text_loaded(j) else _descriptions.get(j.id)
        key = (cand_sig, -1 if text is None else len(text), j.title, j.location, j.is_remote, j.features_json)
        hit = _fits.get(j.id)
        if hit is not None and hit[0] == key:
            return hit[1]
        fit = match(feat, cand, title=j.title, description=text, location=j.location, is_remote=j.is_remote)
        _fits[j.id] = (key, fit)
        return fit

    wanted_types = {t for t in (job_types or []) if t}
    wanted_exp = {e for e in (experience or []) if e}
    wanted_ind = {i for i in (industries or []) if i}
    only = set(only_company_ids or [])
    wanted_places = {p for p in (locations or []) if p}
    scored: list[tuple[JobPosting, dict[str, Any], dict[str, Any] | None, int, list[JobPosting], dict[str, Any] | None]] = []
    for j, feat, others, elig in base:
        if verification == "verified" and verify_state(j) not in SHOWN_AS_VERIFIED:
            continue
        estatus = (elig or {}).get("status")
        if eligibility == "eligible" and estatus != "eligible":
            continue
        if eligibility == "possible" and estatus not in ("eligible", "check"):
            continue
        if hide_not_eligible and estatus in ("not_eligible", "closed"):
            continue
        if wanted_places and place_of(j) not in wanted_places:
            continue
        if closing_within_days:
            left = days_left(j)
            if left is None or left > closing_within_days:
                continue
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
        fit = fit_of(j, feat)
        if min_match and (fit is None or fit["score"] < min_match):
            continue
        title_low = j.title.lower()
        hits = sum(1 for w in words if w in title_low)
        relevance = 2 if words and hits == len(words) else 1 if hits else 0
        scored.append((j, feat, fit, relevance, others, elig))

    elig_rank = {"eligible": 4, "check": 3, "unknown": 2, "pending": 2, "no_profile": 2, "not_eligible": 1, "closed": 0}
    if sort == "newest":
        scored.sort(key=lambda x: x[0].posted_at or "", reverse=True)
    elif sort == "match":
        # eligible first, then likely eligible, then not stated, then not eligible; in each group the best
        # match with the profile first (then title matches for the keywords, then newest)
        scored.sort(key=lambda x: (elig_rank.get((x[5] or {}).get("status", ""), 2), (x[2] or {}).get("score", -1),
                                   x[3], _job_day(x[0])), reverse=True)
    else:  # relevance: title matches first, then eligibility and match score, then newest
        scored.sort(key=lambda x: (x[3], elig_rank.get((x[5] or {}).get("status", ""), 1), (x[2] or {}).get("score", -1),
                                   x[0].posted_at or ""), reverse=True)

    def also(others: list[JobPosting]) -> list[dict[str, Any]]:
        out, labels = [], set()
        for o in others:
            label = PLATFORM_LABELS.get(o.source, o.source)
            if o.source == "feed" and o.company_id:
                label = name_of.get(o.company_id, label)
            if label in labels:
                continue
            labels.add(label)
            out.append({"source": label, "url": o.url, "id": o.id})
        return out

    shown = scored[offset : offset + limit]
    if cached:
        _ensure_snippet(db, [x[0] for x in shown])
        if not (reading and reading.get("active")):
            _warm_descriptions([j.id for j, _f, _o, _e in base])
    page = [serialize_job(j, feat=feat, fit=fit, elig=elig, also_on=also(others))
            for j, feat, fit, _r, others, elig in shown]
    pending = sum(1 for j, _f, _o, _e in base if verify_state(j) == "pending")
    return {"jobs": page, "total": len(scored), "sources": statuses, "jobBoards": bool(configured_boards()),
            "facets": facets, "profileReady": not cand.is_empty,
            "checking": {"pending": pending, "queued": queue_size()}, "reading": reading}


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
    fit = elig = None
    if profile_id is not None:
        fit = match(feat, candidate_for(db, profile_id), title=j.title, description=j.description,
                    location=j.location, is_remote=j.is_remote)
        prof = db.get(Profile, profile_id)
        elig = eligibility_of(j, applicant_from_profile(prof.get_who_i_am().model_dump()) if prof else None)
    if needs_check(j):
        enqueue([j.id], priority=-1)  # the user is looking at it: check it first
    return serialize_job(j, full=True, feat=feat, fit=fit, elig=elig)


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
