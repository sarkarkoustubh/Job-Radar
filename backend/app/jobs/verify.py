"""Checking each job against its official advertisement.

A job found on a third-party site (a job feed, a job board, a remote-jobs API) is followed to the hiring
organisation's own website: the listing page is read, its links are ranked (notification PDFs, "official
website", "apply" links, government and hiring-platform hosts, hosts that carry the organisation's name),
and the best ones are opened until one of them is the advertisement for this job. Jobs read from the
organisation's own site (notice boards, Greenhouse, Lever, ...) are official already; their advertisement
(often a PDF) is read too. The eligibility rules are then taken from the official text (eligibility.py).

Network work happens in a background thread with a small pool; every site is read politely (robots.txt,
one request per second per host, a host that fails is left alone for 15 minutes).
"""

from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, defer, load_only

from app.db.models import JobPosting, utcnow
from app.jobs.connectors import OFFICIAL_PLATFORMS
from app.jobs.connectors.notices import _NoticeParser, _site
from app.jobs.eligibility import extract_criteria, rule_criteria
from app.jobs.http import FetchError, get_public_document, make_client, robots_allowed
from app.jobs.text import html_to_text

logger = logging.getLogger(__name__)

MAX_DOC_BYTES = 15_000_000
MAX_TEXT = 80_000
WORKERS = 10
HOST_GAP = 1.0  # seconds between two requests to the same host
HOST_BACKOFF = timedelta(minutes=15)  # a site that did not answer is left alone this long
HOST_BLOCKED = timedelta(hours=6)  # a site that refused automated access (401/403)
RECHECK_AFTER = timedelta(days=3)  # "not found" / "unconfirmed" results are tried again after this long
RETRY_SOON = timedelta(minutes=20)  # a check that failed because a site did not answer
SWEEP_EVERY = 600  # seconds between two looks for jobs that are due a check
_TEMPORARY_NOTE_RE = re.compile(r"failed a moment ago|could not connect|took too long|busy right now|"
                                r"could not be reached|returned an error \(5\d\d\)", re.I)

# Sites that are never the hiring organisation: social networks, other job sites, link shorteners, ads.
_NOT_OFFICIAL_RE = re.compile(
    r"(^|\.)(facebook|fb|twitter|x|t|telegram|whatsapp|wa|instagram|youtube|youtu|linkedin|pinterest|reddit|"
    r"google|goo|gstatic|googleapis|googletagmanager|doubleclick|apple|bit|tinyurl|cutt|shorturl|wikipedia|"
    r"naukri|indeed|glassdoor|monster|foundit|shine|timesjobs|apna|workindia|freejobalert|sarkariresult|"
    r"sarkarinaukri|sarkarinaukriblog|jagranjosh|indgovtjobs|facultytick|freshersworld|careerpower|adda247|"
    r"testbook|sarkariexam|rojgarresult|remotive|remoteok|himalayas|jobicy|workingnomads|weworkremotely|"
    r"arbeitnow|adzuna|jooble|ziprecruiter|simplyhired|careerbuilder|wellfound|angel|ycombinator|"
    r"sciencecareers|jobs\.ac|cloudflare|gravatar|wp|wordpress|disqus|feedburner|addtoany|sharethis|"
    r"amazon|flipkart|play)\.[a-z.]+$",
    re.I,
)
_GOV_HOST_RE = re.compile(r"(\.gov|\.gov\.[a-z]{2}|\.nic\.in|\.edu|\.edu\.[a-z]{2}|\.ac\.[a-z]{2}|\.res\.in|"
                          r"\.mil|\.int|\.bank\.in|\.govt\.[a-z]{2}|s3waas\.gov\.in)$", re.I)
_ATS_HOST_RE = re.compile(
    r"(greenhouse\.io|lever\.co|ashbyhq\.com|workable\.com|smartrecruiters\.com|myworkdayjobs\.com|recruitee\.com|"
    r"bamboohr\.com|jobvite\.com|icims\.com|teamtailor\.com|personio\.\w+|breezy\.hr|applytojob\.com|"
    r"zohorecruit\.\w+|freshteam\.com|rippling\.com|successfactors\.\w+|taleo\.net|oraclecloud\.com|"
    r"jobs\.ashbyhq\.com|homerun\.co|pinpointhq\.com|dover\.com|recruiterbox\.com|keka\.com|darwinbox\.\w+)$",
    re.I,
)
_OFFICIAL_TEXT_RE = re.compile(
    r"official\s*(?:website|site|notification|notice|advertisement|link|page)|notification|advertisement|advt|"
    r"detailed\s*(?:notice|advertisement)|apply\s*(?:online|now|here|for this job|link)|application\s*(?:link|portal)|"
    r"official|careers?\s*page|job\s*(?:posting|description)|\bapply\b",
    re.I,
)
_NOTICE_TEXT_RE = re.compile(r"notification|advertisement|advt|detailed\s*notice|official\s*notice|brochure", re.I)
_SKIP_TEXT_RE = re.compile(r"\b(result|admit card|answer key|syllabus|exam date|cut ?off|privacy|terms|login|"
                           r"sign ?in|sign ?up|register|subscribe|share|tweet|whatsapp|telegram|home)\b", re.I)
DIRECT_URL_SOURCES = {"himalayas", "google"}  # their job link is the employer's own page
_DOC_RE = re.compile(r"\.(pdf|docx?)(\?|#|$)", re.I)
_STOP = {
    "recruitment", "notification", "notice", "vacancy", "vacancies", "posts", "post", "apply", "online", "offline",
    "form", "forms", "jobs", "job", "last", "date", "out", "the", "for", "and", "with", "from", "new", "latest",
    "various", "advt", "advertisement", "released", "release", "official", "application", "applications",
    "invited", "invites", "inviting", "walk", "interview", "remote",
    "basis", "only", "now", "open", "opening", "openings", "hiring", "career", "careers", "limited",
    "ltd", "pvt", "private", "india", "indian", "government", "govt", "sarkari", "naukri", "check", "details",
    "eligibility", "salary", "age", "limit", "qualification", "how", "free", "alert", "result", "all",
}

_host_next: dict[str, float] = {}
_host_failed: dict[str, tuple[datetime, FetchError]] = {}  # host -> (until when, the error to repeat)
_robots: dict[str, tuple[bool, float]] = {}
_lock = threading.Lock()


# --------------------------------------------------------------------------- helpers


def tokens(text: str) -> list[str]:
    """The words that identify a job title: no years, no numbers, no recruitment filler."""
    out = []
    for w in re.findall(r"[a-z][a-z0-9+.#]*", (text or "").lower()):
        w = w.strip(".")
        if len(w) >= 3 and w not in _STOP and not re.fullmatch(r"20\d\d", w):
            out.append(w)
    return list(dict.fromkeys(out))


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _acronym(name: str) -> str:
    words = [w for w in re.findall(r"[A-Za-z]+", name) if w.lower() not in ("of", "and", "the", "for", "in")]
    return "".join(w[0] for w in words).lower() if len(words) >= 2 else ""


def _org_words(company: str) -> list[str]:
    words = [w for w in tokens(company) if w not in ("bank", "board", "commission", "university", "institute",
                                                    "corporation", "company", "services", "service", "public")]
    m = re.search(r"\(([A-Za-z&.\- ]{2,20})\)", company or "")
    if m:
        words.append(_squash(m.group(1)))
    acr = _acronym(re.sub(r"\(.*?\)", "", company or ""))
    if len(acr) >= 3:
        words.append(acr)
    return list(dict.fromkeys(w for w in words if len(w) >= 3))


def match_share(text: str, title: str, company: str) -> tuple[float, bool]:
    """How much of the job's title appears in the text, and whether the organisation is named."""
    hay = _squash(text)
    toks = [t for t in tokens(title) if t not in {_squash(w) for w in _org_words(company)}]
    share = sum(1 for t in toks if _squash(t) in hay) / len(toks) if toks else 0.0
    org = any(_squash(w) in hay for w in _org_words(company))
    return share, org


def _matches(text: str, title: str, company: str) -> bool:
    share, org = match_share(text, title, company)
    return share >= 0.6 or (org and share >= 0.34) or (org and not tokens(title))


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def is_official_host(host: str) -> bool:
    return bool(host) and not _NOT_OFFICIAL_RE.search(host)


def _throttle(host: str) -> None:
    while True:
        with _lock:
            now = time.monotonic()
            nxt = _host_next.get(host, 0.0)
            if now >= nxt:
                _host_next[host] = now + HOST_GAP
                return
            wait = nxt - now
        time.sleep(min(wait, HOST_GAP))


def _host_down(host: str) -> FetchError | None:
    """The error to repeat while a site that failed is being left alone, else None."""
    with _lock:
        hit = _host_failed.get(host)
    if hit is not None and utcnow() < hit[0]:
        return hit[1]
    return None


def _host_failure(host: str, exc: FetchError) -> None:
    """Remember a failure that concerns the whole site (not one missing page)."""
    if exc.temporary:
        until, err = HOST_BACKOFF, FetchError("This site did not answer a moment ago; it will be tried again later.",
                                              temporary=True)
    elif "automated access" in str(exc):
        until, err = HOST_BLOCKED, FetchError(str(exc))
    else:
        return  # a missing page or another answer about this page only
    with _lock:
        _host_failed[host] = (utcnow() + until, err)


def _allowed(client: httpx.Client, url: str) -> bool:
    host = host_of(url)
    with _lock:
        hit = _robots.get(host)
    if hit and time.monotonic() - hit[1] < 3600:
        return hit[0]
    _throttle(host)
    ok = robots_allowed(client, url)
    with _lock:
        _robots[host] = (ok, time.monotonic())
    return ok


@dataclass
class Document:
    url: str
    text: str
    html: str | None = None
    strict_tls: bool = True


def read_document(client: httpx.Client, url: str, *, ocr: bool = False) -> Document:
    """Open a page or PDF and return its text. Raises FetchError when it cannot be read."""
    host = host_of(url)
    down = _host_down(host)
    if down is not None:
        raise FetchError(str(down), temporary=down.temporary)
    if not _allowed(client, url):
        raise FetchError("This site asks automated tools not to read this page (robots.txt).")
    _throttle(host)
    try:
        resp, strict = get_public_document(client, url)
    except FetchError as exc:
        _host_failure(host, exc)
        raise
    body = resp.content
    if len(body) > MAX_DOC_BYTES:
        raise FetchError("The document is too large to read.")
    ctype = resp.headers.get("content-type", "").lower()
    final = str(resp.url)
    if "pdf" in ctype or body[:5] == b"%PDF-" or final.lower().split("?")[0].endswith(".pdf"):
        from app.resume.text import extract_resume_text

        try:
            text = extract_resume_text("notice.pdf", body).text
        except Exception as exc:  # noqa: BLE001 - a damaged PDF
            raise FetchError("The PDF could not be read.") from exc
        if len(text.strip()) < 200 and ocr:
            from app.ai.provider import get_provider

            provider = get_provider()
            if provider.is_configured:
                text = provider.ocr_pdf_bytes(body, max_pages=4) or text
        return Document(final, text[:MAX_TEXT], None, strict)
    if "wordprocessingml" in ctype or final.lower().split("?")[0].endswith(".docx"):
        from app.resume.text import extract_resume_text

        try:
            return Document(final, extract_resume_text("notice.docx", body).text[:MAX_TEXT], None, strict)
        except Exception as exc:  # noqa: BLE001
            raise FetchError("The document could not be read.") from exc
    if "html" not in ctype and "text" not in ctype and ctype:
        raise FetchError("This link is not a page or a PDF.")
    html = resp.text[:3_000_000]
    return Document(final, html_to_text(html)[:MAX_TEXT], html, strict)


def page_links(html: str, base_url: str) -> list[tuple[str, str, str]]:
    """(link text, absolute url, text around it) for every link on a page."""
    parser = _NoticeParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001
        return []
    out = []
    seen: set[str] = set()
    for text, href, block, _before in parser.links:
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        url = urldefrag(urljoin(base_url, href.strip()))[0]
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        out.append((text, url, block))
    return out


def rank_links(links: list[tuple[str, str, str]], page_url: str, title: str, company: str,
               same_site: bool = False) -> list[tuple[int, str]]:
    """Links that may lead to the official advertisement, best first."""
    page_site = _site(host_of(page_url))
    orgs = [_squash(w) for w in _org_words(company)]
    title_toks = tokens(title)
    ranked: list[tuple[int, str]] = []
    for text, url, block in links:
        host = host_of(url)
        if not host or not is_official_host(host):
            continue
        site = _site(host)
        if (site == page_site) != same_site:
            continue
        label = f"{text} {url.rsplit('/', 1)[-1]}"
        if _SKIP_TEXT_RE.search(text) and not _NOTICE_TEXT_RE.search(text):
            continue
        score = 0
        is_doc = bool(_DOC_RE.search(url))
        if is_doc:
            score += 3
            if _NOTICE_TEXT_RE.search(label):
                score += 3
            if re.search(r"form|annex|corrigend|result|syllabus", url.rsplit("/", 1)[-1], re.I) and not \
                    re.search(r"advt|advertis|notif", url, re.I):
                score -= 4
        if _OFFICIAL_TEXT_RE.search(text):
            score += 4
        if _GOV_HOST_RE.search(host):
            score += 3
        if _ATS_HOST_RE.search(host):
            score += 3
        if orgs and any(o and o in _squash(host) for o in orgs):
            score += 3
        hits = sum(1 for t in title_toks if _squash(t) in _squash(f"{text} {block} {url}"))
        score += min(hits, 3)
        if score >= 4:
            ranked.append((score, url))
    ranked.sort(key=lambda x: -x[0])
    return ranked


# --------------------------------------------------------------------------- checking one job


@dataclass
class JobRef:
    id: int
    source: str
    url: str
    apply_url: str | None
    title: str
    company: str
    description: str | None


def _advert_check(text: str, ai: bool) -> dict[str, Any]:
    return extract_criteria(text, use_ai=ai) if ai else rule_criteria(text)


def _result(status: str, note: str, doc: Document | None = None, crit: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"status": status, "note": note[:500], "official_url": doc.url if doc else None,
            "official_site": host_of(doc.url) if doc else None, "official_text": doc.text if doc else None,
            "criteria": crit}


def _follow_notice(client: httpx.Client, doc: Document, job: JobRef) -> Document:
    """An official page that is not the advertisement itself: open the advertisement PDF it links to."""
    if not doc.html:
        return doc
    if rule_criteria(doc.text)["isAdvert"] and _matches(doc.text, job.title, job.company):
        return doc
    ranked = rank_links(page_links(doc.html, doc.url), doc.url, job.title, job.company, same_site=True)
    for _score, url in [r for r in ranked if _DOC_RE.search(r[1])][:3]:
        try:
            pdf = read_document(client, url, ocr=True)
        except FetchError:
            continue
        if _matches(pdf.text, job.title, job.company) or (doc.url == job.url and rule_criteria(pdf.text)["isAdvert"]):
            return pdf
    return doc


def verify_job(client: httpx.Client | None, job: JobRef) -> dict[str, Any]:
    """Find and read the official advertisement for one job. Network only, no database."""
    gov_like = job.source in ("notices", "feed")
    if job.source in OFFICIAL_PLATFORMS and job.source != "notices":
        text = job.description or ""
        doc = Document(job.url, text[:MAX_TEXT]) if text else None
        crit = rule_criteria(text) if text else None
        return _result("official", "Listed on the organisation's own careers site.", doc, crit)
    if client is None:
        raise FetchError("No connection to read the official website.")
    if job.source == "notices":
        try:
            doc = _follow_notice(client, read_document(client, job.url, ocr=True), job)
        except FetchError as exc:
            # "error" is tried again soon; a notice is still shown as official (see service.verify_state)
            return _result("error" if exc.temporary else "official",
                           f"From the organisation's own website. The advertisement could not be opened: {exc}")
        crit = _advert_check(doc.text, ai=True) if len(doc.text) >= 200 else None
        if crit is not None and not crit["isAdvert"] and not crit["posts"] and len(doc.text) >= 600:
            return _result("not_a_job", "This notice is not a job advertisement.", doc, crit)
        note = "Read from the advertisement on the organisation's own website."
        if crit is None:
            note = "From the organisation's own website (the advertisement is a scanned image)."
        return _result("official", note, doc, crit)

    # a third-party listing: look for the organisation's own page
    candidates: list[tuple[int, str]] = []
    if job.apply_url:
        candidates.append((99, job.apply_url))  # may be the board's redirect to the employer: checked after reading
    listing_note = ""
    listing_temporary = False
    if job.source in DIRECT_URL_SOURCES and is_official_host(host_of(job.url)) and job.url != job.apply_url:
        candidates.append((90, job.url))  # a board whose link is the employer's own job page
    else:
        try:
            listing = read_document(client, job.url)
        except FetchError as exc:
            listing = None
            listing_note = str(exc)
            listing_temporary = exc.temporary
        if listing is not None:
            landed = host_of(listing.url)
            if is_official_host(landed) and _site(landed) != _site(host_of(job.url)):
                candidates.append((95, listing.url))  # the board's link redirected to the employer's page
            elif listing.html:
                candidates += rank_links(page_links(listing.html, listing.url), listing.url, job.title, job.company)
    if not candidates and job.description:
        for url in re.findall(r"https?://[^\s<>\"')\]]+", job.description):
            if is_official_host(host_of(url)):
                candidates.append((5, url.rstrip(".,;")))
    seen: set[str] = set()
    tried = read = 0
    fallback: Document | None = None
    for _score, url in candidates:
        if url in seen or tried >= 4:
            continue
        seen.add(url)
        tried += 1
        try:
            doc = read_document(client, url, ocr=gov_like)
        except FetchError as exc:
            listing_temporary = listing_temporary or exc.temporary
            continue
        read += 1
        if not is_official_host(host_of(doc.url)):
            continue  # a redirect that stayed on a job board
        doc = _follow_notice(client, doc, job)
        if _matches(doc.text, job.title, job.company):
            ai = gov_like or bool(_GOV_HOST_RE.search(host_of(doc.url)))
            crit = _advert_check(doc.text, ai=ai) if len(doc.text) >= 200 else None
            return _result("verified", f"Found on the organisation's own website ({host_of(doc.url)}).", doc, crit)
        if fallback is None and len(doc.text) < 400 and _ATS_HOST_RE.search(host_of(doc.url)):
            fallback = doc  # a hiring-platform page that needs a browser to show its text
    if fallback is not None:
        return {**_result("unconfirmed", "The organisation's application page was found, but its text could not be "
                                         "read to compare.", fallback), "official_text": None}
    if not candidates:
        note = "No link to the organisation's own website was found in this listing."
        if listing_note:
            note = f"The listing could not be read ({listing_note})"
        return _result("error" if listing_temporary else "not_found", note)
    if read == 0 and listing_temporary:
        return _result("error", "The organisation's website did not answer; it will be checked again later.")
    return _result("not_found", "The organisation's website was checked, but this advertisement was not found there.")


# --------------------------------------------------------------------------- saving results


def ref_of(j: JobPosting) -> JobRef:
    return JobRef(j.id, j.source, j.url, j.apply_url, j.title, j.company_name or "", j.description)


def apply_result(j: JobPosting, res: dict[str, Any]) -> None:
    j.verify_status = res["status"]
    j.verify_note = res["note"]
    j.verified_at = utcnow()
    if res.get("official_url"):
        j.official_url = res["official_url"][:1000]
        j.official_site = (res.get("official_site") or "")[:300]
    if res.get("official_text"):
        j.official_text = res["official_text"]
    crit = res.get("criteria")
    j.criteria_json = json.dumps(crit) if crit else None
    if crit:
        last = crit.get("lastDate")
        today = date.today().isoformat()
        # the official last date wins over the one a third-party site wrote
        if last and last >= (date.today() - timedelta(days=400)).isoformat():
            j.apply_by = last
        elif last and last < today and not j.apply_by:
            j.apply_by = last


def needs_check(j: JobPosting, now: datetime | None = None) -> bool:
    if j.verified_at is None:
        return True
    now = now or utcnow()
    at = j.verified_at if j.verified_at.tzinfo else j.verified_at.replace(tzinfo=now.tzinfo)
    if j.verify_status == "error" or (j.verify_status == "not_found" and _TEMPORARY_NOTE_RE.search(j.verify_note or "")):
        return now - at > RETRY_SOON  # a site did not answer: worth another try soon
    return j.verify_status in ("not_found", "unconfirmed") and now - at > RECHECK_AFTER


def _safe_verify(client: httpx.Client, ref: JobRef) -> dict[str, Any]:
    try:
        return verify_job(client, ref)
    except FetchError as exc:
        return _result("error", str(exc))
    except Exception:  # noqa: BLE001 - one odd page must not stop the others
        logger.exception("Checking job %s failed", ref.id)
        return _result("error", "Something went wrong while checking this job.")


def verify_jobs(db: Session, ids: list[int], client: httpx.Client | None = None, workers: int = WORKERS) -> int:
    """Check these jobs now (network in a thread pool, database on this session). Returns how many."""
    rows = [j for j in db.scalars(select(JobPosting).where(JobPosting.id.in_(ids))
                                  .options(defer(JobPosting.official_text))).all() if needs_check(j)]
    if not rows:
        return 0
    by_id = {j.id: j for j in rows}
    # jobs from an organisation's own careers site need no network: done at once
    quick = [j for j in rows if j.source in OFFICIAL_PLATFORMS and j.source != "notices"]
    for j in quick:
        apply_result(j, verify_job(None, ref_of(j)))
    rows = [j for j in rows if j not in quick]
    if not rows:
        db.commit()
        return len(quick)
    refs = [ref_of(j) for j in rows]
    own = client is None
    cl = client or make_client()
    try:
        if workers <= 1 or len(refs) == 1:
            results = [_safe_verify(cl, r) for r in refs]
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda r: _safe_verify(cl, r), refs))
    finally:
        if own:
            cl.close()
    for ref, res in zip(refs, results):
        j = by_id.get(ref.id)
        if j is not None:
            apply_result(j, res)
    db.commit()
    return len(rows) + len(quick)


def verify_pending(db: Session, limit: int = 20, client: httpx.Client | None = None) -> int:
    ids = list(db.scalars(select(JobPosting.id).where(JobPosting.verified_at.is_(None)).limit(limit)).all())
    return verify_jobs(db, ids, client=client)


# --------------------------------------------------------------------------- background worker

_queue: queue.PriorityQueue[tuple[int, int, int]] = queue.PriorityQueue()
_queued: dict[int, int] = {}  # job id -> its current priority (an older, lower-priority entry is skipped)
_running: set[int] = set()
_counter = 0
_started = False


def enqueue(ids: list[int], priority: int = 1) -> None:
    """Ask the background worker to check these jobs (lower priority number = sooner). A job already
    waiting is moved forward when asked for with a better priority."""
    global _counter
    with _lock:
        for i in ids:
            if i in _running or (i in _queued and _queued[i] <= priority):
                continue
            _queued[i] = priority
            _counter += 1
            _queue.put((priority, _counter, i))


def queue_size() -> int:
    return len(_queued) + len(_running)


def _worker_loop() -> None:
    from app.db import database

    # one job at a time per thread: a slow site holds up only its own thread
    while True:
        prio, _c, job_id = _queue.get()
        with _lock:
            if _queued.get(job_id) != prio:
                continue  # moved forward (a newer entry exists) or already done
            del _queued[job_id]
            _running.add(job_id)
        try:
            with database.SessionLocal() as db:
                verify_jobs(db, [job_id], workers=1)
        except Exception:  # noqa: BLE001
            logger.exception("Background job check failed")
            time.sleep(2)
        finally:
            with _lock:
                _running.discard(job_id)


def due_for_check(db: Session) -> list[int]:
    """Jobs never checked, and jobs whose last check is due to be repeated (see needs_check)."""
    rows = db.scalars(select(JobPosting).where(or_(JobPosting.verified_at.is_(None),
                                                   JobPosting.verify_status.in_(("error", "not_found",
                                                                                 "unconfirmed"))))
                      .options(load_only(JobPosting.id, JobPosting.verified_at, JobPosting.verify_status,
                                         JobPosting.verify_note))).all()
    return [j.id for j in rows if needs_check(j)]


def _sweep_loop() -> None:
    from app.db import database

    while True:
        try:
            with database.SessionLocal() as db:
                enqueue(due_for_check(db), priority=5)
        except Exception:  # noqa: BLE001
            logger.exception("Could not queue jobs for checking")
        time.sleep(SWEEP_EVERY)


def start_verifier() -> None:
    """Start the background checker; it queues every job not yet checked, and looks again every few
    minutes for jobs due another try (a site that did not answer, or an old "not found")."""
    global _started
    if _started:
        return
    _started = True
    for n in range(WORKERS):
        threading.Thread(target=_worker_loop, name=f"job-verifier-{n}", daemon=True).start()
    threading.Thread(target=_sweep_loop, name="job-verifier-sweep", daemon=True).start()
