"""End-to-end FastAPI TestClient verification of all Job Radar REST endpoints and frontend API contract."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api import sources as sources_api
from app.db.database import get_db
from app.main import app
from app.pipeline.runner import PipelineRunner
from app.schemas import AdState, RunStatus

from tests.fixtures import (
    MANIT_BHOPAL_MULTI_POST_TEXT,
    NCRTC_DATA_SCIENTIST_TEXT,
    SAMPLE_CV_TEXT,
    make_text_pdf_bytes,
)


@pytest.fixture()
def api_client(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated temporary SQLite database."""
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_api_health_and_settings(api_client: TestClient) -> None:
    """Verify /api/health and /api/settings GET/PUT contract."""
    res = api_client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert isinstance(body["ai_configured"], bool)
    assert body["ai_configured"] is False

    s_get = api_client.get("/api/settings")
    assert s_get.status_code == 200
    s_body = s_get.json()
    assert "pdf_watch_folder" in s_body
    assert "auto_scan_schedule" in s_body
    assert s_body["gemini_api_key_set"] is False

    s_put = api_client.put(
        "/api/settings",
        json={"auto_scan_schedule": "daily", "auto_scan_time": "09:30", "auto_scan_lookback_days": 14},
    )
    assert s_put.status_code == 200
    updated = s_put.json()
    assert updated["auto_scan_schedule"] == "daily"
    assert updated["auto_scan_time"] == "09:30"
    assert updated["auto_scan_lookback_days"] == 14


def test_api_profiles_and_cv_upload(api_client: TestClient) -> None:
    """Verify /api/profiles CRUD and /api/profiles/upload-cv multipart parsing."""
    res = api_client.get("/api/profiles")
    assert res.status_code == 200
    profiles = res.json()
    assert len(profiles) >= 1
    default_prof = profiles[0]
    assert "who_i_am" in default_prof
    assert "what_i_want" in default_prof

    # Create a new manual-only profile
    created = api_client.post(
        "/api/profiles",
        json={
            "name": "Manual Physics Profile",
            "mode": "manual_only",
            "who_i_am": {
                "highest_degree": "M.Sc.",
                "degrees": ["B.Sc.", "M.Sc."],
                "subjects": ["Physics"],
                "marks_percent": 70.0,
                "exams": ["GATE"],
                "has_phd": False,
                "experience_years": 1.0,
                "age_years": 26,
                "category": "OBC",
                "is_pwbd": False,
                "skills": [],
            },
            "what_i_want": {"job_types": [], "preferred_states": [], "min_pay_level": 6, "keywords": []},
        },
    )
    assert created.status_code == 200
    new_prof = created.json()
    assert new_prof["name"] == "Manual Physics Profile"
    assert new_prof["mode"] == "manual_only"

    # Update profile
    upd = api_client.put(
        f"/api/profiles/{new_prof['id']}",
        json={"mode": "hybrid", "who_i_am": {"experience_years": 2.5}},
    )
    assert upd.status_code == 200
    assert upd.json()["mode"] == "hybrid"
    assert upd.json()["who_i_am"]["experience_years"] == 2.5

    # Upload CV (.txt) to default profile
    cv_res = api_client.post(
        "/api/profiles/upload-cv",
        data={"profile_id": str(default_prof["id"])},
        files={"file": ("candidate_cv.txt", SAMPLE_CV_TEXT.encode("utf-8"), "text/plain")},
    )
    assert cv_res.status_code == 200
    cv_body = cv_res.json()
    assert cv_body["cv_filename"] == "candidate_cv.txt"
    assert "profile" in cv_body
    assert "who_i_am" in cv_body
    assert any("M.Sc" in d for d in cv_body["who_i_am"]["degrees"])
    assert any("Mathematics" in s for s in cv_body["who_i_am"]["subjects"])


def test_api_sources_and_add_website_test_preview(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify /api/sources list, create, patch, and /api/sources/test ('Add Website' preview)."""
    res = api_client.get("/api/sources")
    assert res.status_code == 200
    sources = res.json()
    keys = {s["key"] for s in sources}
    # All 7 Tier-1 websites + pdf_watch seeded
    for expected in (
        "employment_news",
        "cu_chayan",
        "freejobalert",
        "sarkariresult",
        "indgovtjobs",
        "facultytick",
        "scifellow",
        "pdf_watch",
    ):
        assert expected in keys

    # Mock generic_config.test_preview HTTP fetch via httpx.MockTransport
    from app.connectors import generic_config as gc_mod

    html_page = b"""<!doctype html><html><body>
      <div class="rec-card">
        <a class="rec-link" href="https://customportal.example/job/101">IIT Mathematics Project Associate 2026</a>
        <span class="rec-date">2026-11-24</span>
      </div>
      <div class="rec-card">
        <a class="rec-link" href="https://customportal.example/job/102">CSIR Technical Officer 2026</a>
        <span class="rec-date">2026-11-23</span>
      </div>
    </body></html>"""

    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"Content-Type": "text/html"}, content=html_page, request=request)

    orig_test_preview = gc_mod.test_preview

    def _patched_test_preview(cfg: dict[str, Any]) -> dict[str, Any]:
        client = httpx.Client(transport=httpx.MockTransport(mock_handler), follow_redirects=True)
        try:
            cfg = dict(cfg)
            cfg["respect_robots"] = False
            return orig_test_preview(cfg, http_client=client)
        finally:
            client.close()

    monkeypatch.setattr(sources_api, "test_preview", _patched_test_preview)

    preview_res = api_client.post(
        "/api/sources/test",
        json={
            "listing_url": "https://customportal.example/jobs",
            "item_selector": "div.rec-card",
            "title_selector": "a.rec-link",
            "link_selector": "a.rec-link",
            "date_selector": "span.rec-date",
        },
    )
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert preview["ok"] is True
    assert preview["items_found"] == 2
    assert len(preview["sample_items"]) == 2
    assert preview["sample_items"][0]["listed_date"] == "2026-11-24"
    assert preview["page_url"] == "https://customportal.example/jobs"

    # Save the custom website via POST /api/sources and toggle via PATCH /api/sources/{id}
    create_res = api_client.post(
        "/api/sources",
        json={
            "name": "Custom Research Portal",
            "base_url": "https://customportal.example",
            "source_type": "generic_config",
            "config": {
                "listing_url": "https://customportal.example/jobs",
                "item_selector": "div.rec-card",
                "title_selector": "a.rec-link",
                "link_selector": "a.rec-link",
                "date_selector": "span.rec-date",
            },
        },
    )
    assert create_res.status_code == 200
    created_src = create_res.json()
    assert created_src["enabled"] is True

    patch_res = api_client.patch(f"/api/sources/{created_src['id']}", json={"enabled": False})
    assert patch_res.status_code == 200
    assert patch_res.json()["enabled"] is False


def test_api_end_to_end_runs_jobs_detail_artifacts_and_tracker(
    api_client: TestClient,
    isolated_env: dict[str, Any],
) -> None:
    """Exercise /api/runs/upload-pdf, /api/runs, /api/runs/{id}, /api/jobs, /api/jobs/{id}, /api/jobs/evaluate-preview, /api/artifacts/{sha256}, and /api/tracker/{id}."""
    # 1. Upload MANIT multi-post official PDF via /api/runs/upload-pdf
    manit_pdf = make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Bhopal Rectt/NT/2026/07")
    up_manit = api_client.post(
        "/api/runs/upload-pdf",
        data={"date_from": "2026-11-20", "date_to": "2026-11-27"},
        files={"file": ("manit_nt_2026_07.pdf", manit_pdf, "application/pdf")},
    )
    assert up_manit.status_code == 200
    run_manit = up_manit.json()
    assert run_manit["status"] == RunStatus.COMPLETE.value
    assert run_manit["total_discovered"] == 1
    assert run_manit["total_evaluated"] == 1
    assert run_manit["total_failed"] == 0
    assert run_manit["coverage_percent"] == 100.0

    # 2. Upload NCRTC Data Scientist PDF (2 yrs exp -> NOT_ELIGIBLE for default fresher profile)
    ncrtc_pdf = make_text_pdf_bytes(NCRTC_DATA_SCIENTIST_TEXT, "NCRTC Data Scientist")
    up_ncrtc = api_client.post(
        "/api/runs/upload-pdf",
        data={"date_from": "2026-11-20", "date_to": "2026-11-27"},
        files={"file": ("ncrtc_ds_2026.pdf", ncrtc_pdf, "application/pdf")},
    )
    assert up_ncrtc.status_code == 200

    # 3. Verify GET /api/runs and GET /api/runs/{id} match Frontend RunDetailResponse
    runs_list = api_client.get("/api/runs")
    assert runs_list.status_code == 200
    assert len(runs_list.json()) >= 2

    run_detail_res = api_client.get(f"/api/runs/{run_manit['id']}")
    assert run_detail_res.status_code == 200
    run_detail = run_detail_res.json()
    assert set(run_detail.keys()) >= {"run", "source_runs", "ads_ledger"}
    assert len(run_detail["ads_ledger"]) == 1
    ad_entry = run_detail["ads_ledger"][0]
    assert ad_entry["state"] == AdState.EVALUATED.value
    assert ad_entry["doc_sha256"] and len(ad_entry["doc_sha256"]) == 64
    assert ad_entry["local_pdf_url"] == f"/api/artifacts/{ad_entry['doc_sha256']}"

    # 4. Stream local PDF artifact via /api/artifacts/{sha256}
    art_res = api_client.get(ad_entry["local_pdf_url"])
    assert art_res.status_code == 200
    assert art_res.headers["content-type"].startswith("application/pdf")
    assert art_res.content.startswith(b"%PDF-")

    # 5. Verify GET /api/jobs tabs + counts + frontend JobListItem keys
    all_jobs_res = api_client.get("/api/jobs", params={"tab": "all"})
    assert all_jobs_res.status_code == 200
    all_jobs = all_jobs_res.json()
    assert all_jobs["total"] >= 3
    counts = all_jobs["counts"]
    assert set(counts.keys()) == {"eligible", "needs_check", "all", "saved", "failed_ads"}
    assert counts["eligible"] >= 1
    assert counts["all"] == all_jobs["total"]

    elig_res = api_client.get("/api/jobs", params={"tab": "eligible"})
    assert elig_res.status_code == 200
    elig_items = elig_res.json()["items"]
    assert len(elig_items) == counts["eligible"]
    assert all(it["verdict"] == "ELIGIBLE" for it in elig_items)

    # Check exact JobListItem fields expected by frontend
    sup_item = next(it for it in elig_items if "superintendent" in it["post_title"].lower())
    for required_key in (
        "id",
        "advertisement_id",
        "post_title",
        "organization",
        "advt_no",
        "pay_level",
        "start_date",
        "last_date",
        "days_left",
        "vacancies_total",
        "verdict",
        "verdict_summary",
        "official_pdf_url",
        "official_page_url",
        "apply_url",
        "sources_seen",
        "tracker_status",
        "ad_state",
    ):
        assert required_key in sup_item

    # 6. Verify manual/hybrid filter override on /api/jobs & /api/jobs/evaluate-preview
    # Default fresher (0 yrs exp) fails NCRTC Data Scientist; overriding experience_years=3 makes it ELIGIBLE!
    preview_res = api_client.post(
        "/api/jobs/evaluate-preview",
        json={
            "mode": "manual_only",
            "tab": "eligible",
            "who_i_am": {
                "degrees": ["M.Sc."],
                "subjects": ["Mathematics"],
                "marks_percent": 70.0,
                "exams": ["NET", "GATE"],
                "experience_years": 3.0,
                "age_years": 27,
                "category": "UR",
            },
            "what_i_want": {},
        },
    )
    assert preview_res.status_code == 200
    preview_titles = [it["post_title"].lower() for it in preview_res.json()["items"]]
    assert any("data scientist" in t for t in preview_titles)

    # 7. Verify GET /api/jobs/{id} full contract (start_date, last_date, pay_level, ai_overview, checklist, official_pdf_url, state_history)
    detail_res = api_client.get(f"/api/jobs/{sup_item['id']}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["start_date"] is not None
    assert detail["last_date"] is not None
    assert detail["pay_level"] is not None
    assert detail["ai_overview"] is not None
    assert detail["ai_overview"]["is_ai_generated"] is True
    assert len(detail["ai_overview"]["day_to_day"]) >= 2
    assert isinstance(detail["checklist"], list) and len(detail["checklist"]) >= 5
    assert "official_pdf_url" in detail
    assert detail["local_pdf_url"] == ad_entry["local_pdf_url"]
    assert isinstance(detail["state_history"], list) and len(detail["state_history"]) >= 5
    # Verify frontend StateAuditTrail keys (`state`, `timestamp`/`at`, `detail`)
    assert all("state" in h and ("timestamp" in h or "at" in h) and "detail" in h for h in detail["state_history"])

    # 8. Verify PUT /api/tracker/{id} and `saved` tab updates
    tr_res = api_client.put(
        f"/api/tracker/{sup_item['id']}",
        json={"status": "saved", "notes": "Prepare certificates before 22 Dec"},
    )
    assert tr_res.status_code == 200
    assert tr_res.json()["status"] == "saved"
    assert tr_res.json()["notes"] == "Prepare certificates before 22 Dec"

    saved_tab = api_client.get("/api/jobs", params={"tab": "saved"})
    assert saved_tab.status_code == 200
    assert saved_tab.json()["total"] == 1
    assert saved_tab.json()["items"][0]["id"] == sup_item["id"]
    assert saved_tab.json()["items"][0]["tracker_status"] == "saved"


def test_api_start_run_sync_with_pdf_watch_folder(
    api_client: TestClient,
    tmp_path: Path,
) -> None:
    """Verify POST /api/runs with sync=True runs the pipeline cleanly against a temp PDF watch folder."""
    pdf_file = tmp_path / "eneversion.nic.in_epaper_edition_1239_Issue+no+34+%2C+21+-+27+November+2026_test.pdf"
    pdf_file.write_bytes(make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Notice"))

    # Point settings pdf_watch_folder to our temp folder
    upd = api_client.put("/api/settings", json={"pdf_watch_folder": str(tmp_path)})
    assert upd.status_code == 200

    sources = api_client.get("/api/sources").json()
    pdf_src = next(s for s in sources if s["key"] == "pdf_watch")

    run_res = api_client.post(
        "/api/runs",
        json={
            "date_from": "2026-11-20",
            "date_to": "2026-11-27",
            "source_ids": [pdf_src["id"]],
            "sync": True,
        },
    )
    assert run_res.status_code == 200
    run_body = run_res.json()
    assert run_body["id"] > 0
    assert run_body["total_discovered"] == run_body["total_evaluated"] + run_body["total_failed"]
