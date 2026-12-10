"""Job search: careers-URL detection, connectors (with sample feed responses), search service and API.

No test touches the network: connectors get an httpx.MockTransport, and the service's fetch is replaced.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Generator
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Company, JobPosting
from app.jobs import http as jobs_http
from app.jobs import service
from app.jobs.connectors.ats import (
    detail_workday,
    fetch_amazon,
    fetch_ashby,
    fetch_greenhouse,
    fetch_lever,
    fetch_smartrecruiters,
    fetch_workday,
)
from app.jobs.connectors.page import fetch_page, jobs_from_jsonld
from app.jobs.detect import detect_source, find_embedded_source, guess_company_name
from app.jobs.http import FetchError, check_public_url
from app.jobs.models import FetchResult, JobItem, Query
from app.jobs.text import html_to_text, location_matches, relative_date, to_date
from app.main import app

Handler = Callable[[httpx.Request], httpx.Response]


def client_for(handler: Handler) -> httpx.Client:
    return jobs_http.make_client(transport=httpx.MockTransport(handler))


# --------------------------------------------------------------------------- detection


@pytest.mark.parametrize(
    ("url", "platform", "params"),
    [
        ("https://boards.greenhouse.io/stripe", "greenhouse", {"board": "stripe"}),
        ("https://job-boards.greenhouse.io/groww/jobs/4970739101", "greenhouse", {"board": "groww"}),
        ("https://boards.greenhouse.io/embed/job_board?for=razorpay", "greenhouse", {"board": "razorpay"}),
        ("https://jobs.lever.co/cred", "lever", {"site": "cred"}),
        ("https://jobs.eu.lever.co/acme/123", "lever", {"site": "acme", "region": "eu"}),
        ("https://jobs.ashbyhq.com/openai", "ashby", {"org": "openai"}),
        ("https://careers.smartrecruiters.com/Freshworks", "smartrecruiters", {"company": "Freshworks"}),
        ("https://accenture.wd103.myworkdayjobs.com/en-US/AccentureCareers", "workday",
         {"host": "accenture.wd103.myworkdayjobs.com", "tenant": "accenture", "site": "AccentureCareers"}),
        ("nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/x", "workday",
         {"host": "nvidia.wd5.myworkdayjobs.com", "tenant": "nvidia", "site": "NVIDIAExternalCareerSite"}),
        ("https://wd3.myworkdaysite.com/recruiting/acme/Careers", "workday",
         {"host": "wd3.myworkdaysite.com", "tenant": "acme", "site": "Careers"}),
        ("https://www.amazon.jobs/en/search", "amazon", {}),
    ],
)
def test_detect_source(url: str, platform: str, params: dict[str, str]) -> None:
    spec = detect_source(url)
    assert spec is not None and spec.platform == platform and spec.params == params


def test_detect_source_unknown_site() -> None:
    assert detect_source("https://careers.example.com/jobs") is None


def test_find_embedded_platform_in_page() -> None:
    html = ('<html><a href="https://boards.greenhouse.io/razorpaysoftwareprivatelimited/jobs/1">Job</a>'
            '<script src="https://boards.greenhouse.io/embed/job_board/js?for=razorpaysoftwareprivatelimited"></script></html>')
    spec = find_embedded_source(html)
    assert spec is not None and spec.params == {"board": "razorpaysoftwareprivatelimited"}
    assert guess_company_name(spec, "https://razorpay.com/jobs/") == "Razorpay"


def test_company_name_guesses() -> None:
    from app.jobs.models import SourceSpec

    page = SourceSpec(platform="page", params={})
    assert guess_company_name(page, "https://careers.swiggy.in/") == "Swiggy"
    assert guess_company_name(page, "https://www.flipkartcareers.com") == "Flipkart"
    spec = detect_source("https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite")
    assert spec is not None and guess_company_name(spec, "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite") == "Nvidia"


def test_public_url_check(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])
    assert check_public_url("careers.example.com") == "https://careers.example.com"
    for bad in ("http://localhost:8000", "http://127.0.0.1/x", "http://192.168.1.5/", "ftp://example.com", "http://[::1]/"):
        with pytest.raises(ValueError):
            check_public_url(bad)
    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["10.0.0.7"])
    with pytest.raises(ValueError):
        check_public_url("https://intranet.example.com")


# --------------------------------------------------------------------------- text helpers


def test_text_helpers() -> None:
    assert html_to_text("&lt;p&gt;Hello&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;") == "Hello\n\n• Python"
    assert to_date(1787308401605) == "2026-08-21"
    assert to_date("2026-09-14T03:49:28-04:00") == "2026-09-14"
    assert to_date("November 24, 2026") == "2026-11-24"
    today = date(2026, 12, 8)
    assert relative_date("Posted Today", today) == "2026-12-08"
    assert relative_date("Posted Yesterday", today) == "2026-12-07"
    assert relative_date("Posted 30+ Days Ago", today) == (today - timedelta(days=30)).isoformat()


@pytest.mark.parametrize(
    ("job_loc", "wanted", "ok"),
    [
        ("Bengaluru, Karnataka, India", "Bangalore", True),
        ("Bengaluru-VTP, India", "India", True),
        ("Gurgaon", "Gurugram", True),
        ("Hyderabad", "India", True),  # Indian cities count as India
        ("San Mateo, CA, United States", "India", False),
        ("Remote - US", "remote", True),
        ("Pune", "Mumbai, Pune", True),
        ("Campus Drive, Austin", "US", False),
    ],
)
def test_location_matching(job_loc: str, wanted: str, ok: bool) -> None:
    assert location_matches(job_loc, wanted) is ok


# --------------------------------------------------------------------------- connectors


def test_greenhouse_connector() -> None:
    payload = {"jobs": [{
        "id": 101, "title": "Backend Engineer", "absolute_url": "https://job-boards.greenhouse.io/groww/jobs/101",
        "location": {"name": "Bengaluru, India"}, "company_name": "Groww", "first_published": "2026-11-30T10:00:00Z",
        "content": "&lt;p&gt;Build &lt;strong&gt;Python&lt;/strong&gt; services&lt;/p&gt;", "departments": [{"name": "Engineering"}],
    }]}

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/boards/groww/jobs" and req.url.params["content"] == "true"
        return httpx.Response(200, json=payload)

    res = fetch_greenhouse(client_for(handler), {"board": "groww"}, Query())
    job = res.items[0]
    assert res.complete and job.external_id == "groww:101" and job.company == "Groww"
    assert job.description == "Build Python services" and job.department == "Engineering" and job.posted_at == "2026-11-30"


def test_lever_connector() -> None:
    payload = [{
        "id": "abc", "text": "Data Analyst", "hostedUrl": "https://jobs.lever.co/cred/abc", "createdAt": 1787308401605,
        "categories": {"commitment": "Full Time", "team": "Analytics", "location": "bengaluru", "allLocations": ["bengaluru"]},
        "descriptionPlain": "Analyse data.", "lists": [{"text": "Requirements", "content": "<li>SQL</li><li>Python</li>"}],
        "additionalPlain": "", "workplaceType": "hybrid", "salaryRange": {"min": 1200000, "max": 1800000, "currency": "INR", "interval": "per-year-salary"},
    }]
    res = fetch_lever(client_for(lambda r: httpx.Response(200, json=payload)), {"site": "cred", "name": "CRED"}, Query())
    job = res.items[0]
    assert job.title == "Data Analyst" and job.location == "Bengaluru" and job.company == "CRED"
    assert "Requirements" in (job.description or "") and "• SQL" in (job.description or "")
    assert job.salary is not None and job.salary.startswith("INR 1,200,000 - 1,800,000")


def test_ashby_connector_skips_unlisted() -> None:
    payload = {"jobs": [
        {"id": "1", "title": "ML Engineer", "location": "Delhi", "secondaryLocations": [{"location": "Bengaluru"}],
         "isRemote": False, "employmentType": "FullTime", "jobUrl": "https://jobs.ashbyhq.com/sarvam/1",
         "descriptionPlain": "Train models", "publishedAt": "2026-12-01T00:00:00Z", "isListed": True},
        {"id": "2", "title": "Hidden", "jobUrl": "https://jobs.ashbyhq.com/sarvam/2", "isListed": False},
    ]}
    res = fetch_ashby(client_for(lambda r: httpx.Response(200, json=payload)), {"org": "sarvam"}, Query())
    assert [j.title for j in res.items] == ["ML Engineer"]
    assert res.items[0].location == "Delhi, Bengaluru" and res.items[0].employment_type == "Full-time"


def test_smartrecruiters_connector_searches_by_keyword() -> None:
    seen: list[httpx.URL] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url)
        return httpx.Response(200, json={"totalFound": 1, "content": [{
            "id": "744", "name": "Senior Engineer", "company": {"name": "Freshworks"}, "releasedDate": "2026-12-07T22:04:58Z",
            "location": {"fullLocation": "Chennai, Tamil Nadu, India", "remote": False},
            "typeOfEmployment": {"label": "Full-time"}, "experienceLevel": {"label": "Mid-Senior Level"},
            "ref": "https://api.smartrecruiters.com/v1/companies/Freshworks/postings/744",
        }]})

    res = fetch_smartrecruiters(client_for(handler), {"company": "Freshworks"}, Query(keywords="engineer"))
    assert seen[0].params["q"] == "engineer"
    job = res.items[0]
    assert job.url == "https://jobs.smartrecruiters.com/Freshworks/744" and job.description is None
    assert job.detail_ref and job.experience_level == "Mid-Senior Level" and not res.complete


def test_workday_connector_and_detail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.jobs.connectors.ats.time.sleep", lambda s: None)
    calls: list[dict[str, Any]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST":
            body = json.loads(req.content)
            calls.append(body)
            if body["offset"] == 0:
                return httpx.Response(200, json={"total": 2, "jobPostings": [
                    {"title": "Python Developer", "externalPath": "/job/Bengaluru/Python-Developer_R1",
                     "locationsText": "Bengaluru", "postedOn": "Posted Today", "bulletFields": ["R1"]}]})
            return httpx.Response(429)  # second page rate-limited: keep the first page
        return httpx.Response(200, json={"jobPostingInfo": {
            "jobDescription": "<p>Write <b>Python</b></p>", "location": "Bengaluru", "timeType": "Full time", "startDate": "2026-12-08"}})

    monkeypatch.setattr(jobs_http.time, "sleep", lambda s: None)
    params = {"host": "acme.wd5.myworkdayjobs.com", "tenant": "acme", "site": "Careers", "name": "Acme"}
    client = client_for(handler)
    res = fetch_workday(client, params, Query(keywords="python"))
    assert calls[0]["searchText"] == "python"
    assert len(res.items) == 1 and res.items[0].external_id == "acme:R1"
    assert res.items[0].url == "https://acme.wd5.myworkdayjobs.com/Careers/job/Bengaluru/Python-Developer_R1"
    detail = detail_workday(client, res.items[0].detail_ref or "")
    assert detail["description"] == "Write Python" and detail["employment_type"] == "Full time"


def test_workday_rate_limited_from_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_http.time, "sleep", lambda s: None)
    params = {"host": "acme.wd5.myworkdayjobs.com", "tenant": "acme", "site": "Careers"}
    with pytest.raises(FetchError, match="busy"):
        fetch_workday(client_for(lambda r: httpx.Response(429)), params, Query())


def test_amazon_connector() -> None:
    payload = {"hits": 1, "jobs": [{
        "id_icims": "10611590", "title": "Security Engineer", "normalized_location": "Bengaluru, Karnataka, IND",
        "job_path": "/en/jobs/10611590/security-engineer", "posted_date": "November 24, 2026",
        "description": "Protect payments.", "basic_qualifications": "- 3+ years of Python", "job_schedule_type": "full-time",
    }]}
    res = fetch_amazon(client_for(lambda r: httpx.Response(200, json=payload)), {}, Query(keywords="security", location="India"))
    job = res.items[0]
    assert job.location == "Bengaluru, Karnataka, India" and job.url == "https://www.amazon.jobs/en/jobs/10611590/security-engineer"
    assert "Basic qualifications" in (job.description or "") and job.posted_at == "2026-11-24"


def test_page_reader_uses_structured_job_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])
    ld = {"@context": "https://schema.org", "@graph": [{
        "@type": "JobPosting", "title": "Graduate Engineer Trainee", "url": "/jobs/42", "datePosted": "2026-12-01",
        "hiringOrganization": {"name": "Acme Steel"}, "employmentType": "FULL_TIME",
        "jobLocation": {"address": {"addressLocality": "Jamshedpur", "addressRegion": "Jharkhand", "addressCountry": "IN"}},
        "description": "<p>Join our <b>GET</b> programme.</p>",
    }]}
    html = f'<html><head><title>Careers</title><script type="application/ld+json">{json.dumps(ld)}</script></head><body>Careers</body></html>'

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    res = fetch_page(client_for(handler), {"url": "https://careers.acme.example", "name": "Acme"}, Query())
    job = res.items[0]
    assert res.meta["method"] == "structured" and job.title == "Graduate Engineer Trainee"
    assert job.url == "https://careers.acme.example/jobs/42" and job.location == "Jamshedpur, Jharkhand, IN"
    assert job.company == "Acme Steel" and job.description == "Join our GET programme."


def test_page_reader_respects_robots_and_explains_js_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])

    def blocked(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /")
        return httpx.Response(200, text="<html></html>", headers={"content-type": "text/html"})

    with pytest.raises(FetchError, match="asks automated tools"):
        fetch_page(client_for(blocked), {"url": "https://careers.acme.example"}, Query())

    def js_page(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text='<html><div id="root"></div><script>app()</script></html>', headers={"content-type": "text/html"})

    res = fetch_page(client_for(js_page), {"url": "https://careers.acme.example"}, Query())
    assert res.items == [] and res.error and "JavaScript" in res.error


def test_jsonld_ignores_other_types() -> None:
    blocks = [json.dumps({"@type": "Organization", "name": "Acme"}), "not json"]
    assert jobs_from_jsonld(blocks, "https://acme.example", "Acme") == []


# --------------------------------------------------------------------------- service + API


def _item(source: str, ext: str, title: str, location: str = "Bengaluru, India", **kw: Any) -> JobItem:
    return JobItem(source=source, external_id=ext, title=title, location=location,
                   url=f"https://example.com/{ext}", **kw)


@pytest.fixture()
def api(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    service._board_cache.clear()
    try:
        with TestClient(app) as client:  # startup seeds the company directory
            yield client
    finally:
        app.dependency_overrides.clear()


def _company_id(api: TestClient, name: str) -> int:
    return next(c["id"] for c in api.get("/api/companies", params={"q": name}).json() if c["name"] == name)


def test_directory_search_and_selection(api: TestClient) -> None:
    found = api.get("/api/companies", params={"q": "gro"}).json()
    assert found[0]["name"] == "Groww" and found[0]["platform"] == "Greenhouse" and found[0]["selected"] is False
    # every directory entry, except USAJOBS while its developer key is not set
    readable = [d for d in service.load_directory() if d["platform"] != "usajobs"]
    assert len(api.get("/api/companies", params={"limit": 5000}).json()) == len(readable)

    ids = [_company_id(api, "Groww"), _company_id(api, "CRED")]
    chosen = api.post("/api/companies/selected", json={"companyIds": ids}).json()
    assert {c["name"] for c in chosen} == {"Groww", "CRED"}
    assert api.get("/api/companies", params={"q": "groww"}).json()[0]["selected"] is True
    api.delete(f"/api/companies/selected/{ids[0]}")
    assert [c["name"] for c in api.get("/api/companies/selected").json()] == ["CRED"]


def test_search_filters_ranks_and_caches(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def fake_fetch(platform: str, params: dict[str, str], query: Query) -> FetchResult:
        calls.append(params["name"])
        if params["name"] == "Groww":
            return FetchResult(items=[
                _item("greenhouse", "groww:1", "Senior Python Engineer", posted_at="2026-12-01", description="Django APIs"),
                _item("greenhouse", "groww:2", "Product Designer", description="Figma"),
                _item("greenhouse", "groww:3", "Backend Engineer", location="Remote", is_remote=True, description="Python and Go"),
                _item("greenhouse", "groww:4", "Python Engineer", location="London, UK", description="Python"),
            ], complete=True)
        return FetchResult(error="The site is busy right now.", complete=False)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    ids = [_company_id(api, "Groww"), _company_id(api, "Accenture")]
    api.post("/api/companies/selected", json={"companyIds": ids})

    res = api.post("/api/jobs/search", json={"keywords": "python engineer", "location": "India"}).json()
    titles = [j["title"] for j in res["jobs"]]
    assert titles == ["Senior Python Engineer"]  # London job filtered by location; remote job has no India
    accenture = next(s for s in res["sources"] if s["name"] == "Accenture")
    assert accenture["ok"] is False and "busy" in accenture["message"]

    res = api.post("/api/jobs/search", json={"keywords": "python", "remoteOnly": True}).json()
    assert [j["title"] for j in res["jobs"]] == ["Backend Engineer"]

    res = api.post("/api/jobs/search", json={"keywords": "python"}).json()
    assert [j["title"] for j in res["jobs"]][:2] == ["Senior Python Engineer", "Python Engineer"]  # title matches first
    assert calls.count("Groww") == 1 and calls.count("Accenture") == 1  # cached; failed site waits before retrying

    api.post("/api/jobs/search", json={"refresh": True})
    assert calls.count("Groww") == 2 and calls.count("Accenture") == 2


def test_full_list_refresh_removes_closed_jobs(api: TestClient, isolated_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    lists = iter([
        [_item("greenhouse", "g:1", "Engineer A"), _item("greenhouse", "g:2", "Engineer B")],
        [_item("greenhouse", "g:2", "Engineer B (updated)")],
    ])
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=next(lists), complete=True))
    cid = _company_id(api, "Groww")
    api.post("/api/companies/selected", json={"companyIds": [cid]})
    assert api.post("/api/jobs/search", json={}).json()["total"] == 2
    res = api.post("/api/jobs/search", json={"refresh": True}).json()
    assert [j["title"] for j in res["jobs"]] == ["Engineer B (updated)"]
    with isolated_env["SessionLocal"]() as db:
        assert db.scalar(select(Company.job_count).where(Company.id == cid)) == 1


def test_job_detail_fetched_on_open(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=[
        _item("smartrecruiters", "f:1", "Support Engineer", detail_ref="https://api.example/postings/1")], complete=False))
    monkeypatch.setattr(service, "fetch_detail", lambda client, source, ref: {"description": "Help customers with Python."})
    api.post("/api/companies/selected", json={"companyIds": [_company_id(api, "Freshworks")]})
    job = api.post("/api/jobs/search", json={"keywords": "support"}).json()["jobs"][0]
    assert job["snippet"] == ""
    detail = api.get(f"/api/jobs/{job['id']}").json()
    assert detail["description"] == "Help customers with Python."
    assert api.get("/api/jobs/999999").status_code == 404


def test_add_custom_careers_page(api: TestClient, isolated_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from app.jobs.models import SourceSpec

    monkeypatch.setattr("app.api.jobs.discover_source", lambda client, url: (
        SourceSpec(platform="greenhouse", params={"board": "zenithquartzlabs"}), "Jobs at Zenith Quartz"))
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(
        items=[_item("greenhouse", "r:1", "SDE 2")], complete=True))
    out = api.post("/api/companies/custom", json={"url": "https://zenithquartz.com/jobs/"}).json()
    assert out["company"]["name"] == "Zenithquartz" and out["company"]["custom"] is True
    assert out["company"]["selected"] is True and out["status"]["jobCount"] == 1
    again = api.post("/api/companies/custom", json={"url": "https://zenithquartz.com/jobs/"}).json()
    assert again["company"]["id"] == out["company"]["id"]  # same board is not added twice
    with isolated_env["SessionLocal"]() as db:
        assert db.scalar(select(JobPosting.title)) == "SDE 2"

    def failing(client: httpx.Client, url: str) -> Any:
        raise FetchError("This site asks automated tools not to read this page.")

    monkeypatch.setattr("app.api.jobs.discover_source", failing)
    resp = api.post("/api/companies/custom", json={"url": "https://www.google.com/about/careers"})
    assert resp.status_code == 422 and "automated tools" in resp.json()["detail"]


def test_job_boards_hidden_without_keys(api: TestClient) -> None:
    assert api.get("/api/jobs/meta").json() == {"jobBoards": False, "profileReady": False}
    res = api.post("/api/jobs/search", json={"keywords": "python"}).json()
    assert (res["jobs"], res["total"], res["sources"], res["jobBoards"]) == ([], 0, [], False)
    assert res["profileReady"] is False


# --------------------------------------------------------------------------- logos


def _png(size: int, rgb: tuple[int, int, int] = (200, 30, 30), alpha: int = 255) -> bytes:
    import pymupdf as fitz

    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, size, size), True)
    pix.set_rect(pix.irect, (*rgb, alpha))
    return pix.tobytes("png")


def test_clean_domain() -> None:
    from app.jobs.logos import clean_domain

    assert clean_domain("https://www.Groww.in/careers") == "groww.in"
    assert clean_domain("careers.swiggy.in") == "swiggy.in"
    assert clean_domain("not a domain") is None and clean_domain(None) is None


def test_logo_picks_the_largest_icon(monkeypatch: pytest.MonkeyPatch) -> None:
    import base64

    from app.jobs.logos import find_logo

    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])
    inline = base64.b64encode(_png(16)).decode()
    home = (f'<link rel="icon" href="data:image/png;base64,{inline}">'
            '<link rel="icon" sizes="32x32" href="/f32.png"><link rel="apple-touch-icon" href="/apple.png">')
    served: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        served.append(req.url.path)
        if req.url.path == "/":
            return httpx.Response(200, text=home, headers={"content-type": "text/html"})
        if req.url.path == "/apple.png":
            return httpx.Response(200, content=_png(180), headers={"content-type": "image/png"})
        if req.url.path == "/f32.png":
            return httpx.Response(200, content=_png(32), headers={"content-type": "image/png"})
        return httpx.Response(404)

    import pymupdf as fitz

    data = find_logo(client_for(handler), "acme.example")
    assert data is not None and fitz.Pixmap(data).width == 180
    assert "/f32.png" not in served  # stopped once a large enough icon was found


def test_logo_rejects_icons_invisible_on_white(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.jobs.logos import find_logo

    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/apple-touch-icon.png":
            return httpx.Response(200, content=_png(180, (255, 255, 255)), headers={"content-type": "image/png"})
        return httpx.Response(404)

    assert find_logo(client_for(handler), "acme.example") is None


def test_logo_endpoint(api: TestClient, isolated_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from app.jobs import logos

    monkeypatch.setattr(logos.config, "DATA_DIR", isolated_env["data_dir"])
    monkeypatch.setattr(logos, "find_logo", lambda client, domain, name=None: _png(64) if domain == "groww.in" else None)
    groww = api.get("/api/companies", params={"q": "groww"}).json()[0]
    assert groww["logoUrl"] == f"/api/companies/{groww['id']}/logo"
    # not downloaded yet: answered at once (never holds up the page) and fetched in the background
    assert api.get(groww["logoUrl"]).status_code == 404
    saved = isolated_env["data_dir"] / "logos" / "groww.in.png"
    for _ in range(100):
        if saved.is_file():
            break
        time.sleep(0.05)
    resp = api.get(groww["logoUrl"])
    assert resp.status_code == 200 and resp.headers["content-type"] == "image/png"
    cred = api.get("/api/companies", params={"q": "cred"}).json()[0]
    assert api.get(cred["logoUrl"]).status_code == 404  # no icon: the UI shows initials


def test_new_model_columns_are_added_to_old_tables(tmp_path: Any) -> None:
    from sqlalchemy import inspect, text

    from app.db.database import add_missing_columns, create_sqlite_engine

    eng = create_sqlite_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with eng.begin() as conn:  # a companies table from before the domain column existed
        conn.execute(text("CREATE TABLE companies (id INTEGER PRIMARY KEY, name VARCHAR(200) NOT NULL, "
                          "source_key VARCHAR(300) NOT NULL, platform VARCHAR(32) NOT NULL)"))
        conn.execute(text("INSERT INTO companies (name, source_key, platform) VALUES ('Old', 'k', 'lever')"))
    added = add_missing_columns(eng)
    assert "companies.domain" in added
    assert "domain" in {c["name"] for c in inspect(eng).get_columns("companies")}
    with eng.connect() as conn:
        assert conn.execute(text("SELECT name FROM companies")).scalar() == "Old"  # data kept
    eng.dispose()


def test_place_of_groups_locations_for_the_filter():
    from app.db.models import JobPosting
    from app.jobs.service import place_of

    def job(loc: str, remote: bool = False) -> JobPosting:
        return JobPosting(location=loc, is_remote=remote)

    assert place_of(job("Bengaluru, Karnataka")) == "Bengaluru"
    assert place_of(job("Remote - United States")) == "Remote"
    assert place_of(job("", True)) == "Remote"
    assert place_of(job("")) == "Not stated"
    assert place_of(job("PATNA")) == "Patna"


def test_logo_prefers_the_logo_the_site_declares(monkeypatch: pytest.MonkeyPatch) -> None:
    """schema.org Organization logo, then a header image marked "logo", beat a tiny favicon."""
    import pymupdf as fitz

    from app.jobs.logos import find_logo

    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])
    home = ('<link rel="icon" sizes="16x16" href="/f16.png"><img class="nav-logo" alt="Acme" src="/brand.png">'
            '<script type="application/ld+json">{"@type":"Organization","logo":{"url":"/ld-logo.png"}}</script>')

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/":
            return httpx.Response(200, text=home, headers={"content-type": "text/html"})
        sizes = {"/ld-logo.png": 300, "/brand.png": 90, "/f16.png": 16}
        if req.url.path in sizes:
            return httpx.Response(200, content=_png(sizes[req.url.path]), headers={"content-type": "image/png"})
        return httpx.Response(404)

    data = find_logo(client_for(handler), "acme.example")
    assert data is not None and fitz.Pixmap(data).width == 300


def test_logo_from_wikidata_needs_matching_website(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.jobs.logos import _wikidata_logo

    monkeypatch.setattr(jobs_http, "_resolve", lambda host: ["93.184.216.34"])

    def entity(site: str) -> dict:
        return {"claims": {"P856": [{"mainsnak": {"datavalue": {"value": site}}}],
                           "P154": [{"mainsnak": {"datavalue": {"value": "Acme logo.png"}}}]}}

    def handler(req: httpx.Request) -> httpx.Response:
        if "wikidata.org" in req.url.host:
            if req.url.params.get("action") == "wbsearchentities":
                return httpx.Response(200, json={"search": [{"id": "Q1"}, {"id": "Q2"}]})
            return httpx.Response(200, json={"entities": {"Q1": entity("https://other-acme.org/"),
                                                          "Q2": entity("https://www.acme.example/")}})
        return httpx.Response(200, content=_png(200), headers={"content-type": "image/png"})

    assert _wikidata_logo(client_for(handler), "Acme (India)", "unrelated.example") is None  # no entry has this website
    assert _wikidata_logo(client_for(handler), "Acme (India)", "acme.example") is not None


def test_background_search_answers_at_once_and_the_list_grows(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """The search answers before the sites do; each site's jobs show up as soon as that site has answered."""
    import threading
    import time as _time

    gate = threading.Event()

    def fake_fetch(platform: str, params: dict[str, str], query: Query) -> FetchResult:
        if params["name"] == "Accenture":
            gate.wait(10)  # a slow site
            return FetchResult(items=[_item("workday", "acc:1", "Data Engineer")], complete=True)
        return FetchResult(items=[_item("greenhouse", "groww:1", "Python Engineer")], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    ids = [_company_id(api, "Groww"), _company_id(api, "Accenture")]
    api.post("/api/companies/selected", json={"companyIds": ids})

    res = api.post("/api/jobs/search", json={"background": True}).json()
    assert res["reading"]["total"] == 2 and res["reading"]["active"]
    for _ in range(100):  # the quick site's jobs appear while the slow one is still being read
        res = api.post("/api/jobs/search", json={"background": True}).json()
        if res["total"] == 1:
            break
        _time.sleep(0.05)
    assert [j["title"] for j in res["jobs"]] == ["Python Engineer"] and res["reading"]["active"]
    assert res["reading"]["pending"] == ["Accenture"]
    gate.set()
    for _ in range(100):
        res = api.post("/api/jobs/search", json={"background": True}).json()
        if not res["reading"]["active"]:
            break
        _time.sleep(0.05)
    assert sorted(j["title"] for j in res["jobs"]) == ["Data Engineer", "Python Engineer"]
    assert res["reading"]["active"] is False and res["reading"]["pending"] == []


def test_search_keeps_descriptions_in_memory_and_sees_changes(api: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                              isolated_env: dict[str, Any]) -> None:
    """On a remote database the descriptions are read once; a changed description is still seen."""
    monkeypatch.setattr(service, "USE_DESCRIPTION_CACHE", True)
    monkeypatch.setattr(service, "_descriptions", {})
    monkeypatch.setattr(service, "_fits", {})
    desc = {"text": "Build data pipelines in Python and SQL."}

    def fake_fetch(platform: str, params: dict[str, str], query: Query) -> FetchResult:
        return FetchResult(items=[_item("greenhouse", "groww:1", "Data Engineer", description=desc["text"])], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    api.post("/api/companies/selected", json={"companyIds": [_company_id(api, "Groww")]})
    res = api.post("/api/jobs/search", json={"refresh": True}).json()
    assert res["jobs"][0]["snippet"].startswith("Build data pipelines")
    assert len(service._descriptions) == 1

    desc["text"] = "Design dashboards for the sales team."
    res = api.post("/api/jobs/search", json={"refresh": True}).json()
    assert res["jobs"][0]["snippet"].startswith("Design dashboards")
    with isolated_env["SessionLocal"]() as db:  # the saved text changed too
        assert db.scalars(select(JobPosting.description)).one().startswith("Design dashboards")

    # a server just started knows no texts: the page still gets its snippet, and the text is fetched in the background
    service._descriptions.clear()
    res = api.post("/api/jobs/search", json={}).json()
    assert res["jobs"][0]["snippet"].startswith("Design dashboards")
    for _ in range(100):
        if service._descriptions and not service._warming.locked():
            break
        time.sleep(0.05)
    assert list(service._descriptions.values()) == [desc["text"]]
