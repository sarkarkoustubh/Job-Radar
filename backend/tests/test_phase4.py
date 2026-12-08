"""Phase 4: government/academic job feeds, Google Jobs (through SerpApi), and job alerts."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient

from app.jobs import service
from app.jobs.connectors.boards import configured_boards, fetch_google
from app.jobs.connectors.feeds import fetch_feed, find_deadline, items_from_feed, organisation
from app.jobs.models import FetchResult, JobItem, Query
from tests.test_jobs import client_for
from tests.test_matching import api  # noqa: F401  (fixture)

FUTURE = (date.today() + timedelta(days=20)).strftime("%d %B %Y")
PAST = (date.today() - timedelta(days=3)).strftime("%d %B %Y")

RSS = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><title>Gov jobs</title>
<item><title>DHS Theni Recruitment 2026 – Apply Offline for 3 Consultant Posts</title>
  <link>https://gov.example/articles/dhs-theni</link><guid>g1</guid><pubDate>Tue, 08 Dec 2026 16:20:43 GMT</pubDate>
  <description><![CDATA[<p>District Health Society, Theni (DHS Theni) has released the notification for 3 vacancies in Tamil Nadu.
  Eligible candidates can submit their offline applications till {FUTURE}.</p>]]></description></item>
<item><title>BEL IT Recruitment 2026 - Apply Online for 23 Posts</title>
  <link>https://gov.example/bel-it</link><guid>g2</guid><pubDate>Mon, 07 Dec 2026 10:17:01 +0000</pubDate>
  <content:encoded><![CDATA[BEL IT Recruitment 2026 Apply Online for 23 Vacancies: Bharat Electronics Limited (BEL), a Navratna Company,
  has released an advertisement. Last Date {PAST}.]]></content:encoded></item>
<item><title>IBPS PO Mains Result 2026</title><link>https://gov.example/ibps-result</link><guid>g3</guid></item>
<item><title>NTA UGC NET Admit Card 2026</title><link>https://gov.example/net-admit</link><guid>g4</guid></item>
<item><title>Govt Jobs for Diploma Holders 2026 (3552+ Vacancies Opening)</title><link>https://gov.example/roundup</link>
  <guid>g5</guid></item>
<item><title>CSIR Project Associate walk-in</title><link>https://gov.example/csir</link><guid>g6</guid>
  <category>Education wise Govt Jobs</category></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Academic</title>
<entry><title>Goa University Invited Applications for Junior Research Fellow</title><id>tag:a1</id>
  <link rel="alternate" href="https://academic.example/goa-jrf"/><published>2026-12-08T00:46:49Z</published>
  <summary>Apply before January 15, 2027. Chemical sciences project.</summary></entry></feed>"""


def test_feed_items_skip_results_and_roundups() -> None:
    items = items_from_feed(RSS.encode(), {"url": "https://gov.example/feed/", "name": "GovFeed",
                                           "department": "Government", "skip_categories": "Education wise Govt Jobs"})
    assert [i.title[:8] for i in items] == ["DHS Then", "BEL IT R"]
    dhs, bel = items
    assert dhs.company == "District Health Society" and dhs.location == "Tamil Nadu, India"
    assert dhs.apply_by == datetime.strptime(FUTURE, "%d %B %Y").date().isoformat()
    assert dhs.posted_at == "2026-12-08" and dhs.department == "Government" and dhs.source == "feed"
    assert bel.company == "Bharat Electronics Limited (BEL)"  # the title repeated before ':' is skipped


def test_atom_feed_and_deadline_formats() -> None:
    (goa,) = items_from_feed(ATOM.encode(), {"url": "https://academic.example/feed", "name": "Academic"})
    assert goa.url == "https://academic.example/goa-jrf" and goa.posted_at == "2026-12-08"
    assert goa.apply_by == "2027-01-15" and goa.company == "Goa University"
    assert find_deadline("Last Date 09-12-2026 for online form") == "2026-12-09"
    assert find_deadline("Apply on or before 5th Jan 2027.") == "2027-01-05"
    assert find_deadline("Posted on 3 December 2026.") is None  # a date without a deadline cue
    assert organisation("UKSSSC Constable Vacancy 2026", "") == "UKSSSC Constable"


def test_fetch_feed_drops_closed_jobs_and_respects_robots() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(200, content=RSS.encode(), headers={"content-type": "application/rss+xml"})

    res = fetch_feed(client_for(handler), {"url": "https://gov.example/feed/", "name": "GovFeed"}, Query())
    assert [i.title[:8] for i in res.items] == ["DHS Then", "CSIR Pro"]  # BEL's last date has passed
    assert res.complete is False  # a feed holds only the latest posts

    def blocked(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="User-agent: *\nDisallow: /")

    with pytest.raises(Exception, match="robots"):
        fetch_feed(client_for(blocked), {"url": "https://gov.example/feed/", "name": "GovFeed"}, Query())


def test_google_jobs_through_serpapi(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "google" not in configured_boards()
    monkeypatch.setenv("SERPAPI_KEY", "test-key")
    assert "google" in configured_boards()
    pages = {
        "": {"jobs_results": [{
            "title": "Data Analyst", "company_name": "Acme", "location": "Pune, Maharashtra, India", "via": "LinkedIn",
            "description": "Work with SQL.", "job_highlights": [{"title": "Qualifications", "items": ["2+ years SQL"]}],
            "detected_extensions": {"posted_at": "3 days ago", "schedule_type": "Full-time", "salary": "₹6–8 LPA"},
            "apply_options": [{"title": "Acme Careers", "link": "https://acme.example/jobs/1"}], "job_id": "abc",
        }], "serpapi_pagination": {"next_page_token": "tok2"}},
        "tok2": {"jobs_results": [{"title": "BI Analyst", "company_name": "Beta", "location": "Anywhere",
                                   "detected_extensions": {"work_from_home": True}, "share_link": "https://g.example/2",
                                   "job_id": "def"}]},
    }
    seen: list[dict[str, list[str]]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        q = parse_qs(req.url.query.decode())
        seen.append(q)
        return httpx.Response(200, json=pages[q.get("next_page_token", [""])[0]])

    res = fetch_google(client_for(handler), Query(keywords="data analyst", location="Pune"))
    assert seen[0]["engine"] == ["google_jobs"] and seen[0]["q"] == ["data analyst"] and seen[0]["gl"] == ["in"]
    a, b = res.items
    assert a.url == "https://acme.example/jobs/1" and a.department == "via LinkedIn" and a.salary == "₹6–8 LPA"
    assert "• 2+ years SQL" in (a.description or "") and a.posted_at == (date.today() - timedelta(days=3)).isoformat()
    assert b.is_remote is True and b.url == "https://g.example/2"


# --------------------------------------------------------------------------- service + alerts


def _select(api: TestClient, name: str) -> int:  # noqa: F811
    comp = next(c for c in api.get("/api/companies", params={"q": name.split()[0], "limit": 200}).json() if c["name"] == name)
    api.post("/api/companies/selected", json={"companyIds": [comp["id"]]})
    return comp["id"]


def test_government_feeds_are_in_the_directory(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    items = items_from_feed(RSS.encode(), {"url": "https://gov.example/feed/", "name": "FreeJobAlert"})
    items.append(JobItem(source="feed", external_id="gov:old", title="Clerk Recruitment 2026", url="https://gov.example/old",
                         apply_by=(date.today() - timedelta(days=1)).isoformat()))
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=items, complete=False))
    _select(api, "FreeJobAlert (Government jobs)")
    res = api.post("/api/jobs/search", json={}).json()
    titles = [j["title"][:8] for j in res["jobs"]]
    assert "Clerk Re" not in titles and "BEL IT R" not in titles  # closed: last date passed
    dhs = next(j for j in res["jobs"] if j["title"].startswith("DHS"))
    assert dhs["company"] == "District Health Society" and dhs["logoUrl"] is None and dhs["applyBy"]
    assert res["facets"]["industries"] == {"Government jobs": 2}  # DHS and CSIR


def test_alerts_count_only_new_jobs(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    batch: list[JobItem] = [
        JobItem(source="greenhouse", external_id="g:1", title="Backend Engineer", url="https://x/1",
                posted_at=date.today().isoformat()),
    ]
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=list(batch), complete=True))
    _select(api, "Groww")
    api.post("/api/jobs/search", json={"keywords": "engineer"})

    alert = api.post("/api/alerts", json={"search": {"keywords": "engineer", "sort": "newest", "limit": 5}}).json()
    assert alert["name"] == "engineer" and alert["newCount"] == 0 and alert["search"] == {"keywords": "engineer", "sort": "newest"}
    assert api.post("/api/alerts", json={"search": {"keywords": "engineer", "sort": "newest"}}).json()["id"] == alert["id"]

    # two new jobs appear (one matches the alert), plus an old posting from a company added later
    batch += [
        JobItem(source="greenhouse", external_id="g:2", title="Platform Engineer", url="https://x/2",
                posted_at=date.today().isoformat()),
        JobItem(source="greenhouse", external_id="g:3", title="Designer", url="https://x/3"),
        JobItem(source="greenhouse", external_id="g:4", title="Old Engineer", url="https://x/4",
                posted_at=(date.today() - timedelta(days=60)).isoformat()),
    ]
    api.post("/api/jobs/search", json={"keywords": "engineer", "refresh": True})
    assert api.get("/api/alerts").json()[0]["newCount"] == 1
    assert api.get("/api/alerts/summary").json() == {"alerts": 1, "newCount": 1}
    new_jobs = api.post("/api/jobs/search", json={"keywords": "engineer", "alertId": alert["id"]}).json()["jobs"]
    assert [j["title"] for j in new_jobs] == ["Platform Engineer"]

    assert api.post(f"/api/alerts/{alert['id']}/seen").json()["newCount"] == 0
    assert api.patch(f"/api/alerts/{alert['id']}", json={"name": "Engineering"}).json()["name"] == "Engineering"
    assert api.delete(f"/api/alerts/{alert['id']}").status_code == 200
    assert api.get("/api/alerts").json() == []
    assert api.post("/api/jobs/search", json={"alertId": 999}).status_code == 404


def test_is_new_ignores_timezone_and_old_postings() -> None:
    from app.db.models import JobPosting

    since = datetime.now(timezone.utc) - timedelta(hours=1)
    fresh = JobPosting(first_seen_at=datetime.now(timezone.utc).replace(tzinfo=None), posted_at=None)
    old = JobPosting(first_seen_at=datetime.now(timezone.utc), posted_at="2020-01-01")
    assert service.is_new(fresh, since) and not service.is_new(old, since)


def test_check_all_alerts_reruns_saved_searches(api: TestClient, monkeypatch: pytest.MonkeyPatch,  # noqa: F811
                                                isolated_env: dict[str, Any]) -> None:
    from app.api import alerts as alerts_api

    calls: list[str] = []

    def fake_fetch(p: str, params: dict[str, str], q: Query) -> FetchResult:
        calls.append(q.keywords)
        return FetchResult(items=[], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    _select(api, "Groww")
    api.post("/api/alerts", json={"search": {"keywords": "analyst"}})
    monkeypatch.setattr(alerts_api.database, "SessionLocal", isolated_env["SessionLocal"])
    assert alerts_api.check_all_alerts() == 1
    assert api.get("/api/alerts").json()[0]["lastCheckedAt"] is not None
