"""Official-advertisement checks, eligibility from the advertisement, and one entry per job (offline)."""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import date, timedelta
from typing import Any

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Company, JobPosting, Profile
from app.jobs import http as jobs_http
from app.jobs import service, verify
from app.jobs.connectors.notices import items_from_notice_page
from app.jobs.eligibility import Applicant, applicant_from_profile, evaluate, rule_criteria
from app.jobs.models import FetchResult, JobItem
from app.main import app

ADVERT = """BHARAT ELECTRONICS LIMITED
Advertisement No. 383/HR/TE/2026
Recruitment of Trainee Engineer-I on contract basis for 50 posts.
Educational Qualification: B.E/B.Tech in Electronics, Electronics & Communication, Computer Science from a
recognized University with First Class.
Experience: Minimum of 2 years' experience in the relevant field. Experience in defence projects is desirable.
Upper Age Limit: 28 years as on 01.11.2026. Age relaxation: 3 years for OBC (NCL), 5 years for SC/ST and
10 years for PwBD candidates.
Pay: Rs. 40,000 per month. How to apply: apply online.
Last date for submission of online application: 25.12.2026.
"""
TODAY = date(2026, 12, 9)


def _pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(36, 36, 560, 800), text, fontsize=9)
    out = doc.tobytes()
    doc.close()
    return out


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verify, "HOST_GAP", 0.0)
    verify._host_failed.clear()
    verify._robots.clear()


# --------------------------------------------------------------------------- eligibility


def test_rules_read_the_advertisement() -> None:
    crit = rule_criteria(ADVERT)
    post = crit["posts"][0]
    assert post["ageMax"] == 28 and post["ageAsOn"] == "2026-11-01"
    assert post["professional"] == ["B.E./B.Tech"] and post["degreeLevel"] == 4
    assert "Electronics & Communication" in post["disciplines"]
    assert post["minExperience"] == 2
    assert crit["relaxation"]["obc"] == 3 and crit["relaxation"]["sc"] == 5 and crit["relaxation"]["pwbd"] == 10
    assert crit["lastDate"] == "2026-12-25" and crit["isAdvert"]
    assert post["ageQuote"].startswith("Upper Age Limit")


def test_eligibility_against_the_profile() -> None:
    crit = rule_criteria(ADVERT)
    fits = Applicant(dob=date(1999, 3, 5), category="OBC", degrees=["B.Tech"], degree_level=4,
                     subjects=["Computer Science"], experience_years=3)
    res = evaluate(crit, fits, today=TODAY)
    assert res["status"] == "eligible"
    assert {c["key"] for c in res["checks"]} == {"age", "qualification", "experience"}

    too_old = Applicant(dob=date(1996, 3, 5), category="UR", degrees=["B.Tech"], degree_level=4, experience_years=3)
    assert evaluate(crit, too_old, today=TODAY)["status"] == "not_eligible"
    # the same age is within the limit for SC (28 + 5)
    sc = Applicant(dob=date(1996, 3, 5), category="SC", degrees=["B.E."], degree_level=4, experience_years=3)
    assert evaluate(crit, sc, today=TODAY)["status"] == "eligible"
    wrong_degree = Applicant(dob=date(2000, 1, 1), degrees=["B.Sc"], degree_level=4, experience_years=3)
    assert evaluate(crit, wrong_degree, today=TODAY)["status"] == "not_eligible"
    no_exp = Applicant(dob=date(2000, 1, 1), degrees=["B.Tech"], degree_level=4)
    assert evaluate(crit, no_exp, today=TODAY)["status"] == "check"
    assert evaluate(crit, Applicant(), today=TODAY)["status"] == "no_profile"
    assert evaluate(crit, fits, today=date(2027, 1, 5))["status"] == "closed"


def test_the_word_be_is_not_a_degree() -> None:
    crit = rule_criteria("Qualification: Candidates should be graduates in any discipline. Age: up to 30 years.")
    post = crit["posts"][0]
    assert "professional" not in post and post["degreeLevel"] == 4 and post["anyDiscipline"]


def test_applicant_from_saved_profile() -> None:
    a = applicant_from_profile({
        "category": "OBC", "is_pwbd": False, "experience_years": 1,
        "details": {"personalInfo": {"dateOfBirth": "1999-03-05", "gender": "Female"},
                    "education": [{"degree": "B.Tech", "stream": "Computer Science"}],
                    "additionalQualifications": {"competitiveExams": [{"name": "GATE"}]}},
    })
    assert a.dob == date(1999, 3, 5) and a.gender == "female" and a.degree_level == 4
    assert "Computer Science" in a.subjects and "GATE" in a.exams and a.category == "OBC"


# --------------------------------------------------------------------------- finding the official advertisement


def _client(routes: dict[str, httpx.Response]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        key = f"{req.url.host}{req.url.path}"
        return routes.get(key, httpx.Response(404))
    return jobs_http.make_client(transport=httpx.MockTransport(handler))


def _html(body: str) -> httpx.Response:
    return httpx.Response(200, text=f"<html><body>{body}</body></html>", headers={"content-type": "text/html"})


def _pdf_resp(text: str) -> httpx.Response:
    return httpx.Response(200, content=_pdf(text), headers={"content-type": "application/pdf"})


LISTING = """<h1>BEL Trainee Engineer Recruitment 2026 - Apply Online for 50 Posts</h1>
<p>Bharat Electronics Limited (BEL) has released a notification.</p>
<table><tr><td>Official Notification</td><td><a href="https://bel-india.in/advt/trainee-engineer-383.pdf">Click Here</a></td></tr>
<tr><td>Official Website</td><td><a href="https://bel-india.in/">Click Here</a></td></tr>
<tr><td>Join Telegram</td><td><a href="https://t.me/jobs">Click Here</a></td></tr></table>"""


def test_third_party_job_is_verified_on_the_official_pdf() -> None:
    client = _client({
        "www.jobsite.example/post/bel-trainee": _html(LISTING),
        "bel-india.in/advt/trainee-engineer-383.pdf": _pdf_resp(ADVERT),
    })
    ref = verify.JobRef(1, "feed", "https://www.jobsite.example/post/bel-trainee", None,
                        "BEL Trainee Engineer Recruitment 2026 - Apply Online for 50 Posts", "Bharat Electronics Limited (BEL)", None)
    res = verify.verify_job(client, ref)
    assert res["status"] == "verified", res["note"]
    assert res["official_url"] == "https://bel-india.in/advt/trainee-engineer-383.pdf"
    assert res["official_site"] == "bel-india.in"
    assert res["criteria"]["posts"][0]["ageMax"] == 28


def test_official_link_to_a_different_job_is_not_accepted() -> None:
    client = _client({
        "www.jobsite.example/post/bel-trainee": _html(LISTING),
        "bel-india.in/advt/trainee-engineer-383.pdf": _pdf_resp("Recruitment of Deputy Manager (Finance). Qualification: CA."
                                                                 " Age: up to 35 years. Last date 20.12.2026."),
        "bel-india.in/": _html("<p>Welcome to our corporate website.</p>"),
    })
    ref = verify.JobRef(1, "feed", "https://www.jobsite.example/post/bel-trainee", None,
                        "Hindustan Shipyard Welder Recruitment 2026", "Hindustan Shipyard", None)
    assert verify.verify_job(client, ref)["status"] == "not_found"


def test_listing_without_official_links_is_not_found() -> None:
    client = _client({"www.jobsite.example/post/x": _html('<p>Great job!</p><a href="https://t.me/x">Telegram</a>')})
    ref = verify.JobRef(1, "feed", "https://www.jobsite.example/post/x", None, "Clerk Recruitment 2026", "Some Bank", None)
    res = verify.verify_job(client, ref)
    assert res["status"] == "not_found" and res["official_url"] is None


def test_a_site_that_does_not_answer_is_tried_again_soon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_http.time, "sleep", lambda _s: None)
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(503)

    client = jobs_http.make_client(transport=httpx.MockTransport(handler))
    ref = verify.JobRef(1, "feed", "https://www.jobsite.example/post/a", None, "Clerk Recruitment 2026", "Some Bank", None)
    res = verify.verify_job(client, ref)
    assert res["status"] == "error", res["note"]  # not "not found": the listing was never read
    n = len(calls)
    again = verify.verify_job(client, verify.JobRef(2, "feed", "https://www.jobsite.example/post/b", None,
                                                    "Peon Recruitment 2026", "Some Bank", None))
    assert again["status"] == "error" and len(calls) == n  # the site is left alone for a while

    now = verify.utcnow()
    job = JobPosting(source="feed", external_id="x", title="t", url="u", verify_status="error",
                     verified_at=now - timedelta(minutes=5))
    assert not verify.needs_check(job, now)
    job.verified_at = now - timedelta(minutes=30)
    assert verify.needs_check(job, now)
    # older results saved as "not found" because the site did not answer are tried again too
    job.verify_status, job.verify_note = "not_found", "The listing could not be read (Could not connect (ConnectError).)"
    assert verify.needs_check(job, now)
    job.verify_note = "The organisation's website was checked, but this advertisement was not found there."
    assert not verify.needs_check(job, now)


def test_one_missing_page_does_not_block_the_site() -> None:
    client = _client({
        "www.jobsite.example/post/bel-trainee": _html(LISTING),
        "bel-india.in/advt/trainee-engineer-383.pdf": _pdf_resp(ADVERT),
    })
    with pytest.raises(jobs_http.FetchError) as err:
        verify.read_document(client, "https://bel-india.in/advt/old-notice.pdf")
    assert not err.value.temporary
    ref = verify.JobRef(1, "feed", "https://www.jobsite.example/post/bel-trainee", None,
                        "BEL Trainee Engineer Recruitment 2026 - Apply Online for 50 Posts", "Bharat Electronics Limited (BEL)", None)
    assert verify.verify_job(client, ref)["status"] == "verified"


def test_notice_board_pdf_is_read_and_non_adverts_dropped() -> None:
    client = _client({
        "bel-india.in/advt/383.pdf": _pdf_resp(ADVERT),
        "bel-india.in/advt/holidays.pdf": _pdf_resp("List of holidays for the year 2027. " * 30),
    })
    ok = verify.verify_job(client, verify.JobRef(1, "notices", "https://bel-india.in/advt/383.pdf", None,
                                                 "Recruitment of Trainee Engineer-I", "Bharat Electronics", None))
    assert ok["status"] == "official" and ok["criteria"]["posts"][0]["minExperience"] == 2
    bad = verify.verify_job(client, verify.JobRef(2, "notices", "https://bel-india.in/advt/holidays.pdf", None,
                                                  "Holidays 2027 advertisement", "Bharat Electronics", None))
    assert bad["status"] == "not_a_job"


def test_ranked_links_prefer_the_notification_pdf() -> None:
    links = verify.page_links(LISTING, "https://www.jobsite.example/post/bel-trainee")
    ranked = verify.rank_links(links, "https://www.jobsite.example/post/bel-trainee", "BEL Trainee Engineer", "BEL")
    assert ranked[0][1].endswith(".pdf")
    assert all("t.me" not in url for _s, url in ranked)


# --------------------------------------------------------------------------- search: verified, eligible, once


@pytest.fixture()
def api(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    service._board_cache.clear()
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_search_shows_each_job_once_with_verification(api: TestClient, isolated_env: dict[str, Any],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    pdf = "https://bel-india.in/advt/trainee-engineer-383.pdf"
    soon = (date.today() + timedelta(days=10)).isoformat()

    def fake_fetch(platform: str, params: dict[str, str], query: Any) -> FetchResult:
        name = params["name"]
        if platform == "notices" and name.startswith("Bharat Electronics"):
            return FetchResult(items=[JobItem(source="notices", external_id=f"bel:{pdf}", title="Recruitment of Trainee Engineer-I",
                                              company="Bharat Electronics", url=pdf, location="India")], complete=True)
        if platform == "feed" and "FreeJobAlert" in name:
            return FetchResult(items=[
                JobItem(source="feed", external_id="fja:1", title="BEL Trainee Engineer Recruitment 2026", company="BEL",
                        url="https://www.freejobalert.com/bel-te", location="India", apply_by=soon),
                JobItem(source="feed", external_id="fja:2", title="XYZ Clerk Recruitment 2026", company="XYZ",
                        url="https://www.freejobalert.com/xyz", location="India"),
            ], complete=True)
        if platform == "feed" and "SarkariResult" in name:
            return FetchResult(items=[JobItem(source="feed", external_id="sr:1", title="BEL Trainee Engineer Online Form 2026",
                                              company="BEL", url="https://www.sarkariresult.com/bel", location="India")],
                               complete=True)
        return FetchResult(items=[], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    monkeypatch.setattr(service, "enqueue", lambda ids, priority=1: None)

    res = api.post("/api/jobs/search", json={"allSites": True}).json()
    assert res["checking"]["pending"] == 2  # the two BEL posts are one job; the clerk post
    assert {j["verifyStatus"] for j in res["jobs"]} == {"official", "pending"}

    # the background check found that both third-party BEL posts lead to the same official PDF
    with isolated_env["SessionLocal"]() as db:
        crit = json.dumps(rule_criteria(ADVERT))
        for j in db.scalars(select(JobPosting)).all():
            if "BEL" in j.title or "Trainee" in j.title:
                j.verify_status = "official" if j.source == "notices" else "verified"
                j.official_url, j.official_site, j.criteria_json = pdf, "bel-india.in", crit
            else:
                j.verify_status = "not_found"
            j.verified_at = j.first_seen_at
        prof = db.scalars(select(Profile)).first()
        who = prof.get_who_i_am()
        who.dob = "1999-03-05"
        who.degrees = ["B.Tech"]
        who.experience_years = 3
        prof.set_who_i_am(who) if hasattr(prof, "set_who_i_am") else setattr(prof, "who_i_am_json", who.model_dump_json())
        db.commit()

    res = api.post("/api/jobs/search", json={"allSites": True, "verification": "verified"}).json()
    assert res["total"] == 1  # one entry for the three copies; the unconfirmed clerk post is hidden
    job = res["jobs"][0]
    assert job["verifyStatus"] == "official" and job["officialUrl"] == pdf
    assert sorted(a["source"] for a in job["alsoOn"]) == ["FreeJobAlert (Government jobs)", "SarkariResult (Government jobs)"]
    assert job["eligibility"]["status"] == "eligible"

    every = api.post("/api/jobs/search", json={"allSites": True, "verification": "all"}).json()
    assert every["total"] == 2
    assert every["facets"]["verification"] == {"official": 1, "not_found": 1}

    eligible = api.post("/api/jobs/search", json={"allSites": True, "eligibility": "eligible"}).json()
    assert [j["title"] for j in eligible["jobs"]] == ["Recruitment of Trainee Engineer-I"]

    detail = api.get(f"/api/jobs/{job['id']}").json()
    assert {c["key"] for c in detail["eligibility"]["checks"]} == {"age", "qualification", "experience"}


def test_date_range_filter(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_fetch(platform: str, params: dict[str, str], query: Any) -> FetchResult:
        return FetchResult(items=[
            JobItem(source="greenhouse", external_id="g:1", title="Old Job", url="https://e.example/1", posted_at="2026-11-01"),
            JobItem(source="greenhouse", external_id="g:2", title="New Job", url="https://e.example/2", posted_at="2026-12-05"),
        ], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    monkeypatch.setattr(service, "enqueue", lambda ids, priority=1: None)
    with TestClient(app):
        pass
    cid = api.get("/api/companies", params={"q": "Groww"}).json()[0]["id"]
    api.post("/api/companies/selected", json={"companyIds": [cid]})
    res = api.post("/api/jobs/search", json={"postedFrom": "2026-12-01", "postedTo": "2026-12-31"}).json()
    assert [j["title"] for j in res["jobs"]] == ["New Job"]


def test_best_match_puts_eligible_jobs_first(api: TestClient, isolated_env: dict[str, Any],
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    today = date.today()
    recent, old = (today - timedelta(days=2)).isoformat(), (today - timedelta(days=60)).isoformat()
    too_young = ADVERT.replace("Upper Age Limit: 28 years", "Upper Age Limit: 22 years")

    def fake_fetch(platform: str, params: dict[str, str], query: Any) -> FetchResult:
        return FetchResult(items=[
            JobItem(source="greenhouse", external_id="g:1", title="Trainee Engineer A", url="https://e.example/1",
                    posted_at=recent, description=too_young),
            JobItem(source="greenhouse", external_id="g:2", title="Product Designer", url="https://e.example/2",
                    posted_at=recent, description="Design our app. Figma, user research."),
            JobItem(source="greenhouse", external_id="g:3", title="Trainee Engineer B", url="https://e.example/3",
                    posted_at=recent, description=ADVERT),
            JobItem(source="greenhouse", external_id="g:4", title="Old Engineer Post", url="https://e.example/4",
                    posted_at=old, description=ADVERT),
        ], complete=True)

    queued: list[int] = []
    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    monkeypatch.setattr(service, "enqueue", lambda ids, priority=1: queued.extend(ids))
    directory = api.get("/api/companies", params={"limit": 5000}).json()  # also creates the profile
    with isolated_env["SessionLocal"]() as db:
        prof = db.scalars(select(Profile)).first()
        who = prof.get_who_i_am()
        who.dob, who.degrees, who.experience_years = "1999-03-05", ["B.Tech"], 3
        prof.set_who_i_am(who) if hasattr(prof, "set_who_i_am") else setattr(prof, "who_i_am_json", who.model_dump_json())
        db.commit()

    groww = next(c for c in directory if c["name"] == "Groww")
    assert groww["kind"] == "company"
    assert {c["kind"] for c in directory} >= {"company", "government", "site"}
    # the chooser saves the whole selection at once
    chosen = api.put("/api/companies/selected", json={"companyIds": [groww["id"]]}).json()
    assert [c["id"] for c in chosen] == [groww["id"]]

    res = api.post("/api/jobs/search", json={"sort": "match", "postedWithinDays": 30, "verification": "all"}).json()
    titles = [j["title"] for j in res["jobs"]]
    assert "Old Engineer Post" not in titles  # outside the time range
    assert titles[0] == "Trainee Engineer B" and res["jobs"][0]["eligibility"]["status"] == "eligible"
    assert titles[-1] == "Trainee Engineer A" and res["jobs"][-1]["eligibility"]["status"] == "not_eligible"


def test_sites_catalogue(api: TestClient) -> None:
    data = api.get("/api/jobs/sites").json()
    by_domain = {s["domain"]: s for s in data["sites"]}
    assert by_domain["naukri.com"]["mode"] == "link" and "{q}" in by_domain["naukri.com"]["searchUrl"]
    assert "terms" in by_domain["naukri.com"]["reason"]
    assert by_domain["freejobalert.com"]["mode"] == "auto"
    assert data["auto"] >= 20 and data["links"] >= 50


def test_queue_moves_jobs_forward(monkeypatch: pytest.MonkeyPatch) -> None:
    import queue as _q

    monkeypatch.setattr(verify, "_queue", _q.PriorityQueue())
    monkeypatch.setattr(verify, "_queued", {})
    verify.enqueue([1, 2], priority=5)
    verify.enqueue([2], priority=0)  # the user searched for it: sooner
    verify.enqueue([1], priority=9)  # a worse priority changes nothing
    assert verify._queued == {1: 5, 2: 0}
    order = [verify._queue.get_nowait() for _ in range(verify._queue.qsize())]
    live = [job for prio, _c, job in order if verify._queued.get(job) == prio]
    assert live == [2, 1]


def test_notice_items_still_parse() -> None:
    html = '<table><tr><td>Recruitment of Trainee Engineer-I (Advt 383/2026)</td><td><a href="/a/383.pdf">Download</a></td></tr></table>'
    items = items_from_notice_page(html, "https://bel-india.in/jobs/", {"name": "Bharat Electronics (official)"}, today=TODAY)
    assert items and items[0].url == "https://bel-india.in/a/383.pdf"


def test_company_rows_exist(isolated_env: dict[str, Any], api: TestClient) -> None:
    with isolated_env["SessionLocal"]() as db:
        platforms = {c.platform for c in db.scalars(select(Company)).all()}
    assert {"notices", "remotive", "un", "hn", "feed"} <= platforms
