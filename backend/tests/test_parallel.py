"""Reading many companies at once: per-site limits, answers as they come, and the search time limit."""

from __future__ import annotations

import threading
import time
from typing import Any

import httpx
import pytest
from sqlalchemy.orm import Session

from app.db.models import Company
from app.jobs import http as jobs_http
from app.jobs import service
from app.jobs.models import FetchResult, JobItem, Query


@pytest.mark.parametrize(
    "url,site",
    [
        ("https://boards-api.greenhouse.io/v1/boards/a/jobs", "greenhouse.io"),
        ("https://acme.wd5.myworkdayjobs.com/wday/cxs/acme/x/jobs", "myworkdayjobs.com"),
        ("https://www.iitb.ac.in/careers", "iitb.ac.in"),
        ("https://recruitment.nic.in/notice.pdf", "recruitment.nic.in"),
        ("https://example.com/jobs", "example.com"),
        ("http://93.184.216.34/jobs", "93.184.216.34"),
    ],
)
def test_site_of_groups_subdomains(url: str, site: str) -> None:
    assert jobs_http.site_of(url) == site


def test_requests_to_one_site_are_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    """However many companies are read in parallel, one site never gets more than PER_SITE_LIMIT at once."""
    monkeypatch.setattr(jobs_http, "PER_SITE_LIMIT", 2)
    monkeypatch.setattr(jobs_http, "site_gate", jobs_http._SiteGate())
    open_now = {"greenhouse.io": 0, "lever.co": 0}
    most = {"greenhouse.io": 0, "lever.co": 0}
    lock = threading.Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        site = jobs_http.site_of(str(request.url))
        with lock:
            open_now[site] += 1
            most[site] = max(most[site], open_now[site])
        time.sleep(0.05)
        with lock:
            open_now[site] -= 1
        return httpx.Response(200, json={})

    def one(url: str) -> None:
        with jobs_http.make_client(httpx.MockTransport(handler)) as client:
            jobs_http.request(client, "GET", url)

    urls = [f"https://boards-api.greenhouse.io/v1/boards/c{i}/jobs" for i in range(8)]
    urls += [f"https://api.lever.co/v0/postings/c{i}" for i in range(8)]
    threads = [threading.Thread(target=one, args=(u,)) for u in urls]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert most == {"greenhouse.io": 2, "lever.co": 2}


def test_busy_site_pauses_every_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 429 with Retry-After makes the next request to that site wait, whichever thread sends it."""
    waits: list[float] = []
    monkeypatch.setattr(jobs_http.time, "sleep", lambda s: waits.append(s))
    answers = iter([httpx.Response(429, headers={"Retry-After": "5"}), httpx.Response(200, json={})])
    with jobs_http.make_client(httpx.MockTransport(lambda r: next(answers))) as client:
        jobs_http.request(client, "GET", "https://jobs.example.com/a")
    assert any(w >= 4.5 for w in waits)  # waited for the site's own Retry-After, not just the default backoff


def _company(db: Session, name: str) -> Company:
    c = Company(name=name, source_key=f"greenhouse:{name.lower()}", platform="greenhouse",
                params_json=f'{{"board": "{name.lower()}"}}')
    db.add(c)
    db.flush()
    return c


def _job(source: str, n: int) -> JobItem:
    return JobItem(source="greenhouse", external_id=f"{source}:{n}", title=f"Engineer {n}", url=f"https://x/{source}/{n}")


def test_slow_site_does_not_hold_up_the_search(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fast companies are saved straight away; one still answering when the time is up is left for next time."""
    monkeypatch.setattr(service, "SEARCH_BUDGET_S", 0.5)
    release = threading.Event()

    def fake_fetch(platform: str, params: dict[str, Any], query: Query) -> FetchResult:
        if params["name"] == "Slow":
            release.wait(5)
            return FetchResult(items=[_job("slow", 1)], complete=True)
        return FetchResult(items=[_job(params["name"], 1)], complete=True)

    monkeypatch.setattr(service, "_run_company_fetch", fake_fetch)
    companies = [_company(db_session, n) for n in ("Fast1", "Slow", "Fast2")]
    started = time.monotonic()
    statuses = service.refresh_sources(db_session, companies, [], Query())
    took = time.monotonic() - started
    release.set()

    assert took < 3
    assert [s["name"] for s in statuses] == ["Fast1", "Slow", "Fast2"]  # the order asked for
    fast = [s for s in statuses if s["name"] != "Slow"]
    assert all(s["refreshed"] and s["jobCount"] == 1 for s in fast)
    slow = next(s for s in statuses if s["name"] == "Slow")
    assert slow["refreshed"] is False and "Search again" in slow["message"]
    assert service.needs_refresh(companies[1], Query(), service.utcnow())  # read again on the next search


def test_logos_do_not_open_a_database_connection_each(db_session: Session, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """A page asks for dozens of logos at once: one query serves them all (the Supabase pooler has few connections)."""
    from fastapi.testclient import TestClient

    from app.api import jobs as jobs_api
    from app.db import database
    from app.main import app

    ids = []
    for i in range(20):
        c = Company(name=f"Co{i}", source_key=f"greenhouse:co{i}", platform="greenhouse", params_json="{}", domain=f"co{i}.com")
        db_session.add(c)
        db_session.flush()
        ids.append(c.id)
    db_session.commit()
    png = tmp_path / "logo.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(jobs_api, "cached_logo", lambda domain: png if domain and domain != "co19.com" else None)
    queued: list[str] = []
    monkeypatch.setattr(jobs_api, "fetch_logo_later", lambda domain, name=None: queued.append(domain))
    opened = []
    real = database.SessionLocal
    monkeypatch.setattr(database, "SessionLocal", lambda *a, **k: opened.append(1) or real(*a, **k))

    with TestClient(app) as api:
        opened.clear()  # startup work is not counted
        codes = [api.get(f"/api/companies/{i}/logo").status_code for i in ids]
        assert api.get("/api/companies/999999/logo").status_code == 404
    assert codes == [200] * 19 + [404]  # co19.com has no logo on disk yet: answered at once,
    assert queued == ["co19.com"]  # and downloaded in the background for next time
    assert len(opened) <= 2  # one load, plus at most one reload for the unknown id
