"""The job sites read automatically: notice pages, job-board list pages, multi-feed and official feeds,
MyCareersFuture, and how the sources list is matched to them (offline)."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.jobs import http as jobs_http
from app.jobs import service
from app.jobs.connectors.apis import fetch_mycareersfuture
from app.jobs.connectors.feeds import fetch_feed, items_from_feed
from app.jobs.connectors.notices import fetch_listing, items_from_notice_page
from app.jobs.models import Query
from app.main import app

TODAY = date(2026, 12, 9)


def _client(routes: dict[str, httpx.Response]) -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return routes.get(f"{req.url.host}{req.url.path}", httpx.Response(404))
    return jobs_http.make_client(transport=httpx.MockTransport(handler))


# --------------------------------------------------------------------------- notice pages


def test_a_page_that_never_closes_head_is_still_read() -> None:
    html = ("<html><head><title>Careers</title><meta charset='utf-8'>"
            "<div><table><tr><td><a href='LPSCRecruitment14.html'>Advt. No. LPSC/03/2026 dated 26.09.2026 - "
            "Recruitment to the post of Scientist / Engineer 'SC'</a></td></tr></table></div></html>")
    items = items_from_notice_page(html, "https://www.isro.gov.in/Careers.html", {"name": "ISRO"}, today=TODAY)
    assert [i.url for i in items] == ["https://www.isro.gov.in/LPSCRecruitment14.html"]


def test_file_name_links_take_the_row_text_and_icon_links_are_skipped() -> None:
    html = ("<ul><li>2 Advertisement for the post of Security Assistant at CSIR-CMERI [Last Date: 12/01/2027] "
            "<a href='/files/advt_security_assistant.pdf'>advt_security_assistant.pdf</a></li></ul>"
            "<div><a href='/files/gigw-2026.pdf'><img src='x.png'></a></div>")
    items = items_from_notice_page(html, "https://www.csir.res.in/en/recruitment", {"name": "CSIR"}, today=TODAY)
    assert len(items) == 1
    assert items[0].title.startswith("2 Advertisement for the post of Security Assistant")
    assert items[0].apply_by == "2027-01-12"


def test_post_name_is_found_above_hindi_and_english_links() -> None:
    html = ("<ul><li><h5>Recruitment of experienced professionals in Finance, Advt.18/26.</h5>"
            "<ul><li>Advt No. 18/26</li><li><a href='/v?t=1'>Advt.18/26_English</a></li><li><a href='/v?t=2'>Advt.18/26_Hindi</a></li>"
            "<li>Start dt: 2026-11-19</li><li>End dt: 2026-12-23</li></ul>"
            "<ul><li><a href='/v?t=3'>Short Ad</a></li></ul></li></ul>")
    items = items_from_notice_page(html, "https://careers.ntpc.co.in/recruitment/", {"name": "NTPC"}, today=TODAY)
    assert items and all(i.title.startswith("Recruitment of experienced professionals in Finance") for i in items)
    assert len(items) == 1  # the English and Hindi advertisements are one job


def test_job_board_list_page_is_read_with_its_link_pattern() -> None:
    page = ("<div class='job'><a href='jobdescription.aspx?job_id=1'>Accountant Prabhat NGO Location: Angul, Odisha "
            "Apply by: 20 Dec 2026</a></div>"
            "<div class='job'><a href='jobdescription.aspx?job_id=2'>Program Manager</a></div>"
            "<div><a href='/about.aspx'>About us and our recruitment services</a></div>")
    client = _client({"www.devnetjobsindia.org/": httpx.Response(200, text=page, headers={"content-type": "text/html"})})
    res = fetch_listing(client, {"url": "https://www.devnetjobsindia.org/", "link": r"jobdescription\.aspx\?job_id="},
                        Query())
    assert [i.title for i in res.items] == ["Accountant Prabhat NGO", "Program Manager"]
    assert {i.source for i in res.items} == {"listing"}  # a third-party board: each job is checked officially


# --------------------------------------------------------------------------- feeds


def _rss(*items: tuple[str, str, str]) -> str:
    body = "".join(f"<item><title>{t}</title><link>{link}</link><description>{d}</description>"
                   f"<pubDate>Tue, 08 Dec 2026 10:00:00 +0100</pubDate></item>" for t, link, d in items)
    return f"<?xml version='1.0'?><rss version='2.0'><channel><title>x</title>{body}</channel></rss>"


def test_official_feed_names_the_post_from_its_description() -> None:
    xml = _rss(("HR/COM/2026/2471", "https://eu-careers.europa.eu/jobs/secretary-director-1_en", "Secretary to the Director"),
               ("ENER/COM/2026/2675", "https://eu-careers.europa.eu/jobs/policy-officer-36_en",
                "We propose a job in a dynamic team of motivated colleagues working in an area that matters to every "
                "European citizen and business."))
    items = items_from_feed(xml.encode(), {"url": "https://eu-careers.europa.eu/node/244/rss_en", "official": "1",
                                           "title_from": "description"})
    assert [i.title for i in items] == ["Secretary to the Director (HR/COM/2026/2471)", "Policy officer (ENER/COM/2026/2675)"]
    assert {i.source for i in items} == {"notices"}  # the organisation's own notice


def test_several_feeds_of_one_site_are_read_together() -> None:
    a = _rss(("Assistant Professor of Physics", "https://hej.example/details.cfm?JobCode=1", ""))
    b = _rss(("Assistant Professor of Physics", "https://hej.example/details.cfm?JobCode=1", ""),
             ("Research Scientist", "https://hej.example/details.cfm?JobCode=2", ""))
    client = _client({"hej.example/rss/a": httpx.Response(200, text=a), "hej.example/rss/b": httpx.Response(200, text=b),
                      "hej.example/rss/broken": httpx.Response(200, text="<html>not a feed</html>")})
    res = fetch_feed(client, {"url": "https://hej.example/rss/a https://hej.example/rss/broken https://hej.example/rss/b"},
                     Query())
    assert [i.title for i in res.items] == ["Assistant Professor of Physics", "Research Scientist"]


# --------------------------------------------------------------------------- MyCareersFuture


def test_mycareersfuture_jobs() -> None:
    job = {"uuid": "abc", "title": "Data Engineer", "description": "<p>Build pipelines.</p>",
           "hiringCompany": {"name": "ACME PTE. LTD."}, "postedCompany": {"name": "Agency"},
           "salary": {"minimum": 5000, "maximum": 7000, "type": {"salaryType": "Monthly"}},
           "address": {"districts": [{"location": "Jurong"}]}, "employmentTypes": [{"employmentType": "Permanent"}],
           "categories": [{"category": "Information Technology"}], "status": {"jobStatus": "Open"},
           "metadata": {"jobDetailsUrl": "https://www.mycareersfuture.gov.sg/job/x-abc", "newPostingDate": "2026-12-01",
                        "expiryDate": "2026-12-31", "isHideSalary": False}}
    closed = {**job, "uuid": "old", "status": {"jobStatus": "Closed"}}
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        return httpx.Response(200, json={"results": [job, closed], "total": 2})

    client = jobs_http.make_client(transport=httpx.MockTransport(handler))
    res = fetch_mycareersfuture(client, {}, Query(keywords="data engineer"))
    (item,) = res.items
    assert item.company == "Acme Pte. Ltd." and item.location == "Jurong, Singapore"
    assert item.salary == "SGD 5,000 - 7,000 / monthly" and item.apply_by == "2026-12-31"
    assert "search=data+engineer" in seen[0] and len(seen) == 1  # one short page: no more requests


# --------------------------------------------------------------------------- the sources list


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


def test_sources_list_matches_sites_on_their_other_addresses(api: TestClient) -> None:
    sites = {s["name"]: s for s in api.get("/api/jobs/sites").json()["sites"]}
    # SBI publishes on sbi.bank.in, DRDO through its Recruitment & Assessment Centre
    assert sites["State Bank of India careers"]["mode"] == "auto"
    assert sites["DRDO (Recruitment and Assessment Centre)"]["mode"] == "auto"
    assert sites["ISRO"]["mode"] == "auto" and sites["EPSO (European Union institutions)"]["mode"] == "auto"
    # one europa.eu site does not stand in for another
    assert sites["EURES (EU/EEA public employment services) (European Union)"]["mode"] == "link"
    # every site still shown as a link says why
    assert "security check" in sites["GulfTalent (Gulf / Middle East)"]["reason"]
    assert "robots.txt" in sites["Workforce Australia (all employers) (Australia)"]["reason"]
    assert "developer key" in sites["Jooble"]["reason"]
    assert "terms" in sites["Naukri"]["reason"]


# --------------------------------------------------------------------------- Google Careers feed, robots.txt


def test_robots_query_only_rule_does_not_block_whole_site() -> None:
    """google.com's robots.txt has "Disallow: /?"; Python's parser reads that as "Disallow: /"."""
    import httpx

    from app.jobs.http import make_client, robots_allowed

    robots = "User-agent: *\nDisallow: /?\nDisallow: /search\n"
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=robots))
    with make_client(transport) as client:
        assert robots_allowed(client, "https://www.example.com/about/careers/jobs/feed.xml")
        assert not robots_allowed(client, "https://www.example.com/search?q=x")


def test_google_careers_feed() -> None:
    import httpx

    from app.jobs.connectors import COMPANY_FETCHERS
    from app.jobs.http import make_client
    from app.jobs.models import Query

    feed = (
        "<?xml version='1.0'?><jobs><updated>2026-12-09</updated>"
        "<job><published>2026-12-04T16:37:55.733Z</published><jobid>111</jobid><title>Software Engineer, DeepMind</title>"
        "<description>&lt;p&gt;Build things.&lt;/p&gt;&lt;li&gt;Python&lt;/li&gt;</description>"
        "<url>https://careers.google.com/jobs/results/111-software-engineer/</url><jobtype>FULL_TIME</jobtype>"
        "<employer>DeepMind</employer><categories><category>SOFTWARE_ENGINEERING</category></categories>"
        "<isRemote>No</isRemote><locations><location><city>Bengaluru</city><state>KA</state><country>India</country>"
        "</location></locations></job></jobs>"
    )

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="User-agent: *\nDisallow: /?\n" if req.url.path == "/robots.txt" else feed)

    with make_client(httpx.MockTransport(handler)) as client:
        result = COMPANY_FETCHERS["googlecareers"](client, {}, Query())
    job = result.items[0]
    assert len(result.items) == 1 and result.complete
    assert job.title == "Software Engineer, DeepMind" and job.company == "Google (DeepMind)"
    assert job.location == "Bengaluru, KA, India" and job.employment_type == "Full Time"
    assert job.department == "Software Engineering" and job.posted_at == "2026-12-04"
    assert "Build things." in (job.description or "")


def test_changed_builtin_source_updates_its_row_in_place(isolated_env) -> None:  # type: ignore[no-untyped-def]
    """Google was a careers-page entry and became a feed entry: same row, so jobs and selections stay; no deletes."""
    import json

    from sqlalchemy import select

    from app.db.models import Company, JobPosting, Profile, ProfileCompany
    from app.jobs.service import seed_directory
    from app.db.models import utcnow

    with isolated_env["SessionLocal"]() as db:
        seed_directory(db)
        new = db.scalars(select(Company).where(Company.name == "Google")).one()
        db.delete(new)  # as in a database seeded by the older directory: Google as a careers page
        db.flush()
        old = Company(name="Google", source_key="page:url=https://www.google.com/about/careers/applications/",
                      platform="page", params_json=json.dumps({"url": "https://www.google.com/about/careers/applications/"}),
                      is_builtin=True)
        prof = Profile(name="t")
        db.add_all([old, prof])
        db.flush()
        db.add(ProfileCompany(profile_id=prof.id, company_id=old.id))
        db.add(JobPosting(company_id=old.id, source="page", external_id="x", title="Old job", url="https://e.example/1",
                          first_seen_at=utcnow(), last_seen_at=utcnow()))
        db.commit()
        old_id = old.id
        seed_directory(db)
        rows = db.scalars(select(Company).where(Company.name == "Google")).all()
        assert [(c.id, c.platform) for c in rows] == [(old_id, "googlecareers")]
        assert db.scalars(select(ProfileCompany.company_id).where(ProfileCompany.profile_id == prof.id)).all() == [old_id]
        assert db.scalars(select(JobPosting.title).where(JobPosting.company_id == old_id)).all() == ["Old job"]


def test_robots_longest_match_wins() -> None:
    """microsoft.com's careers site: "Disallow: /" first, then Allow rules for the job API (the longest match wins)."""
    from app.jobs.http import _robots_allow

    robots = "User-agent: *\nDisallow: /\nAllow: /$\nAllow: /careers\nAllow: /api/pcsx\n"
    assert _robots_allow(robots, "https://x.example/api/pcsx/search?domain=a.com")
    assert _robots_allow(robots, "https://x.example/careers/job/1") and _robots_allow(robots, "https://x.example/")
    assert not _robots_allow(robots, "https://x.example/private") and not _robots_allow(robots, "https://x.example/api/other")
    own = "User-agent: jobradar\nDisallow: /\nUser-agent: *\nAllow: /\n"
    assert not _robots_allow(own, "https://x.example/a")  # our own group beats "*"
    assert _robots_allow("User-agent: *\nDisallow:\n", "https://x.example/a")  # empty Disallow allows everything
    assert not _robots_allow("User-agent: *\nDisallow: /*.pdf$\n", "https://x.example/a.pdf")


def test_eightfold_search_and_detail() -> None:
    import httpx

    from app.jobs.connectors import COMPANY_FETCHERS, fetch_detail
    from app.jobs.http import make_client
    from app.jobs.models import Query

    pos = {"id": 77, "name": "Software Engineer 2", "locations": ["India, Telangana, Hyderabad"], "department": "Engineering",
           "postedTs": 1796838755, "workLocationOption": "onsite", "positionUrl": "/careers/job/77"}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\nAllow: /api/pcsx\n")
        if req.url.path.endswith("/search"):
            assert req.url.params["domain"] == "example.com" and req.url.params["query"] == "engineer"
            return httpx.Response(200, json={"data": {"count": 1, "positions": [pos] if req.url.params["start"] == "0" else []}})
        return httpx.Response(200, json={"data": {"jobDescription": "<p>Build <b>things</b></p>", "department": "Engineering"}})

    with make_client(httpx.MockTransport(handler)) as client:
        result = COMPANY_FETCHERS["eightfold"](client, {"host": "jobs.example.com", "domain": "example.com", "name": "Example"},
                                               Query(keywords="engineer"))
        job = result.items[0]
        assert job.title == "Software Engineer 2" and job.company == "Example" and job.location == "India, Telangana, Hyderabad"
        assert job.url == "https://jobs.example.com/careers/job/77" and job.posted_at == "2026-12-09"
        assert fetch_detail(client, "eightfold", job.detail_ref or "")["description"] == "Build things"
