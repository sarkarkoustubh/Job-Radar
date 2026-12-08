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
