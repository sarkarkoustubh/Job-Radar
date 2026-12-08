"""Completeness audit, strict state-machine, boundary proof, page-gap, official-link, and scanned-PDF tests."""

from __future__ import annotations

from datetime import date

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.generic_config import GenericConfigConnector
from app.db.models import Advertisement, Run, Source, SourceRun
from app.pipeline.runner import PipelineRunner
from app.schemas import AdState, RunStatus

from tests.fixtures import (
    MANIT_BHOPAL_MULTI_POST_TEXT,
    build_mock_site_pages,
    make_text_pdf_bytes,
)

MOCK_BASE_URL = "https://mockjobs.example"


def _make_mock_client(
    responses: dict[str, tuple[int, str, bytes]],
) -> httpx.Client:
    """Create an httpx.Client backed by httpx.MockTransport serving exact URLs."""

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        if url in responses:
            status, ctype, body = responses[url]
            return httpx.Response(
                status_code=status,
                headers={"Content-Type": ctype},
                content=body,
                request=request,
            )
        return httpx.Response(404, text="Not Found", request=request)

    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)


def _create_mock_source(db: Session, key: str = "mock_site", extra_cfg: dict | None = None) -> Source:
    cfg = {
        "listing_url": f"{MOCK_BASE_URL}/jobs?page=1",
        "item_selector": "article.job-card",
        "title_selector": "a.job-title",
        "link_selector": "a.job-title",
        "date_selector": "span.job-date",
        "next_page_selector": "a.next-page",
        "rate_limit_delay_seconds": 0.0,
        "respect_robots": False,
        "allowed_domains": ["mockjobs.example"],
    }
    if extra_cfg:
        cfg.update(extra_cfg)
    src = Source(
        key=key,
        name="Mock Recruitment Portal",
        source_type="generic_config",
        category="aggregator",
        base_url=MOCK_BASE_URL,
        enabled=True,
        is_builtin=False,
    )
    src.set_config(cfg)
    db.add(src)
    db.commit()
    return src


def test_full_completeness_boundary_proof_and_exact_math(db_session: Session) -> None:
    """Walk pages 1..3 until oldest_item_date < date_from, verify state transitions and exact accounting."""
    pages = build_mock_site_pages(MOCK_BASE_URL)
    client = _make_mock_client(pages)
    src = _create_mock_source(db_session, key="mock_complete_mixed")

    run = Run(
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 27),
        status=RunStatus.PENDING.value,
        source_ids_json=f"[{src.id}]",
    )
    db_session.add(run)
    db_session.commit()

    runner = PipelineRunner(http_client=client, enable_relist_verification=False)
    finished = runner.execute_run(db_session, run.id)

    sr = db_session.scalars(select(SourceRun).where(SourceRun.run_id == finished.id)).one()
    bp = sr.get_boundary_proof()

    # 1. Strict date-range enumeration & boundary proof
    assert sr.pages_walked == 3
    assert bp.reached is True
    assert bp.oldest_item_date == date(2026, 11, 15)
    assert bp.oldest_item_date < date(2026, 11, 20)
    assert bp.page_gaps == []

    # 2. Exact accounting: 4 listings in [2026-11-20, 2026-11-27], 1 older listing excluded
    assert sr.discovered_count == 4
    assert finished.discovered_count == 4
    assert sr.discovered_count == sr.evaluated_count + sr.failed_count
    assert finished.discovered_count == finished.evaluated_count + finished.failed_count

    # 2 ads have valid official PDFs (MANIT direct PDF, NCRTC 1-hop PDF) -> EVALUATED
    # 2 ads fail loudly (blog-only has NO official link; scanned PDF has <100 chars/page) -> FAILED
    assert sr.evaluated_count == 2
    assert sr.failed_count == 2
    assert sr.coverage_percent == 50.0
    # Any FAILED ad keeps status INCOMPLETE (never silently marked COMPLETE or NOT_ELIGIBLE)
    assert sr.status == RunStatus.INCOMPLETE.value
    assert finished.status == RunStatus.INCOMPLETE.value

    ads = list(db_session.scalars(select(Advertisement).where(Advertisement.run_id == finished.id)).all())
    by_url = {a.primary_listing_url: a for a in ads}

    # Verify full 7-stage state machine on EVALUATED ad (MANIT)
    manit_ad = by_url[f"{MOCK_BASE_URL}/listing/manit-nt-2026"]
    assert manit_ad.state == AdState.EVALUATED.value
    history_states = [h["state"] for h in manit_ad.get_state_history()]
    assert history_states == [
        AdState.DISCOVERED.value,
        AdState.LISTING_PAGE_READ.value,
        AdState.OFFICIAL_LINK_FOUND.value,
        AdState.OFFICIAL_DOC_DOWNLOADED.value,
        AdState.TEXT_EXTRACTED.value,
        AdState.POSTS_EXTRACTED.value,
        AdState.EVALUATED.value,
    ]
    assert manit_ad.official_pdf_url == "https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf"
    assert manit_ad.doc_sha256 is not None and len(manit_ad.doc_sha256) == 64

    # Verify 1-hop official link resolution (NCRTC official page -> PDF)
    ncrtc_ad = by_url[f"{MOCK_BASE_URL}/listing/ncrtc-ds-2026"]
    assert ncrtc_ad.state == AdState.EVALUATED.value
    assert ncrtc_ad.official_pdf_url == "https://ncrtc.gov.in/careers/NCRTC_HR_2026_19.pdf"

    # Verify missing official link -> FAILED (never silent NOT_ELIGIBLE)
    blog_ad = by_url[f"{MOCK_BASE_URL}/listing/blog-only-ad"]
    assert blog_ad.state == AdState.FAILED.value
    assert blog_ad.failure_reason is not None
    assert "official" in blog_ad.failure_reason.lower()
    assert len(blog_ad.posts) == 0

    # Verify scanned <100 chars/page PDF without OCR key -> FAILED explicitly
    scanned_ad = by_url[f"{MOCK_BASE_URL}/listing/scanned-ad-2026"]
    assert scanned_ad.state == AdState.FAILED.value
    assert scanned_ad.failure_reason is not None
    assert "ocr" in scanned_ad.failure_reason.lower() or "scanned" in scanned_ad.failure_reason.lower()
    assert (scanned_ad.chars_extracted or 0) < 100

    client.close()


def test_clean_run_achieves_complete_100_percent(db_session: Session) -> None:
    """When all pages succeed, boundary is proven, and every ad reaches EVALUATED, run is COMPLETE (100%)."""
    manit_pdf = make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Bhopal Rectt/NT/2026/07")
    pages = {
        f"{MOCK_BASE_URL}/jobs?page=1": (
            200,
            "text/html",
            f"""<html><body>
            <article class="job-card">
              <a class="job-title" href="{MOCK_BASE_URL}/listing/manit-clean">MANIT Bhopal Notice</a>
              <span class="job-date">2026-11-24</span>
            </article>
            <a class="next-page" href="{MOCK_BASE_URL}/jobs?page=2">Next</a>
            </body></html>""".encode("utf-8"),
        ),
        f"{MOCK_BASE_URL}/jobs?page=2": (
            200,
            "text/html",
            f"""<html><body>
            <article class="job-card">
              <a class="job-title" href="{MOCK_BASE_URL}/listing/before-range">Old Notice</a>
              <span class="job-date">2026-11-10</span>
            </article>
            </body></html>""".encode("utf-8"),
        ),
        f"{MOCK_BASE_URL}/listing/manit-clean": (
            200,
            "text/html",
            b'<html><body><a href="https://www.manit.ac.in/recruitment/clean.pdf">Official PDF</a></body></html>',
        ),
        "https://www.manit.ac.in/recruitment/clean.pdf": (200, "application/pdf", manit_pdf),
    }
    client = _make_mock_client(pages)
    src = _create_mock_source(db_session, key="mock_all_green")

    run = Run(
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 27),
        status=RunStatus.PENDING.value,
        source_ids_json=f"[{src.id}]",
    )
    db_session.add(run)
    db_session.commit()

    runner = PipelineRunner(http_client=client, enable_relist_verification=False)
    finished = runner.execute_run(db_session, run.id)

    sr = db_session.scalars(select(SourceRun).where(SourceRun.run_id == finished.id)).one()
    assert sr.status == RunStatus.COMPLETE.value
    assert finished.status == RunStatus.COMPLETE.value
    assert sr.coverage_percent == 100.0
    assert finished.coverage_percent == 100.0
    assert sr.discovered_count == 1
    assert sr.evaluated_count == 1
    assert sr.failed_count == 0
    assert sr.get_boundary_proof().reached is True
    assert sr.get_boundary_proof().oldest_item_date == date(2026, 11, 10)
    client.close()


def test_pagination_gap_marks_run_incomplete(db_session: Session) -> None:
    """If page 2 returns HTTP 500, page_gaps=[2] is recorded and SourceRun + Run are INCOMPLETE."""
    pages = build_mock_site_pages(MOCK_BASE_URL)
    # Break page 2 with HTTP 500 while page 3 still has the boundary item
    pages[f"{MOCK_BASE_URL}/jobs?page=2"] = (500, "text/html", b"Internal Server Error")

    client = _make_mock_client(pages)
    src = _create_mock_source(
        db_session,
        key="mock_page_gap",
        extra_cfg={"page_url_template": f"{MOCK_BASE_URL}/jobs?page={{page}}"},
    )

    # First verify connector directly records page gap
    connector = GenericConfigConnector(config=src.get_config(), http_client=client)
    enum_res = connector.enumerate(date_from=date(2026, 11, 20), date_to=date(2026, 11, 27), max_pages=5)
    assert 2 in enum_res.boundary_proof.page_gaps
    assert enum_res.boundary_proof.reached is False
    assert len(enum_res.errors) >= 1

    # Now verify full pipeline auditor marks both SourceRun and Run INCOMPLETE
    run = Run(
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 27),
        status=RunStatus.PENDING.value,
        source_ids_json=f"[{src.id}]",
    )
    db_session.add(run)
    db_session.commit()

    runner = PipelineRunner(http_client=client, enable_relist_verification=False)
    finished = runner.execute_run(db_session, run.id)
    sr = db_session.scalars(select(SourceRun).where(SourceRun.run_id == finished.id)).one()

    assert sr.status == RunStatus.INCOMPLETE.value
    assert finished.status == RunStatus.INCOMPLETE.value
    assert 2 in sr.get_boundary_proof().page_gaps
    assert sr.boundary_reached is False
    assert sr.discovered_count == sr.evaluated_count + sr.failed_count
    client.close()
