"""Tests for PDF watch-folder connector (real Employment News PDF + text-layer splitting) and cross-website deduplication."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.pdf_watch import (
    PDFWatchConnector,
    extract_printed_official_urls,
    parse_edition_date_range,
    split_employment_news_text,
)
from app.db.models import AdSighting, Advertisement, Run, Source
from app.pipeline.runner import PipelineRunner
from app.schemas import AdState, RunStatus

from tests.fixtures import (
    MANIT_BHOPAL_MULTI_POST_TEXT,
    NCRTC_DATA_SCIENTIST_TEXT,
    REAL_EN_PDF_PATH,
    make_text_pdf_bytes,
)


def test_pdf_watch_read_only_against_real_employment_news_pdf() -> None:
    """Verify pdf_watch.py read-only against the real Employment News PDF on disk."""
    if not REAL_EN_PDF_PATH.exists():
        pytest.skip(f"Real Employment News PDF not present on disk: {REAL_EN_PDF_PATH}")

    ed_start, ed_end, label = parse_edition_date_range(REAL_EN_PDF_PATH.name)
    assert ed_start == date(2026, 11, 21)
    assert ed_end == date(2026, 11, 27)
    assert "34" in label

    connector = PDFWatchConnector(config={"watch_dir": str(REAL_EN_PDF_PATH.parent)})
    sightings, errors, s_start, s_end = connector.scan_pdf_file(
        REAL_EN_PDF_PATH,
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 28),
    )
    assert errors == []
    assert s_start == date(2026, 11, 21)
    assert s_end == date(2026, 11, 27)
    # Never silently drops an image-only scanned Employment News PDF
    assert len(sightings) >= 1
    first = sightings[0]
    assert first.listed_date == date(2026, 11, 21)
    assert "SCANNED_PDF_REQUIRES_OCR" in first.raw_snippet or "manit.ac.in" in (first.direct_official_url or "").lower()


def test_pdf_watch_text_layer_splitting_and_manit_url_discovery(tmp_path: Path) -> None:
    """Verify pdf_watch discovers multiple ads & printed official URLs (incl. manit.ac.in) in Employment News PDF."""
    combined_en_text = (
        f"{MANIT_BHOPAL_MULTI_POST_TEXT}\n"
        "EN 34/12\n\n"
        f"{NCRTC_DATA_SCIENTIST_TEXT}\n"
        "EN 34/13\n"
    )
    pdf_name = "eneversion.nic.in_epaper_edition_1239_Issue+no+34+%2C+21+-+27+November+2026_sample.pdf"
    pdf_file = tmp_path / pdf_name
    pdf_file.write_bytes(make_text_pdf_bytes(combined_en_text, "Employment News Issue 34"))

    urls = extract_printed_official_urls(combined_en_text)
    assert any("manit.ac.in" in u.lower() for u in urls)

    segments = split_employment_news_text(combined_en_text, page_number=1)
    assert len(segments) >= 2
    assert any("manit.ac.in" in (seg.get("direct_official_url") or "").lower() for seg in segments)

    connector = PDFWatchConnector(config={"watch_dir": str(tmp_path)})
    res = connector.enumerate(date_from=date(2026, 11, 20), date_to=date(2026, 11, 28))
    assert res.errors == []
    assert res.boundary_proof.reached is True
    assert len(res.sightings) >= 2
    assert any("manit.ac.in" in (s.direct_official_url or "").lower() for s in res.sightings)


def test_deduplication_same_official_pdf_sha256_across_two_websites(db_session: Session) -> None:
    """When two websites link to the exact same official PDF (identical SHA-256), create 1 Advertisement with 2 sightings."""
    manit_pdf = make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Bhopal Rectt/NT/2026/07")

    responses: dict[str, tuple[int, str, bytes]] = {
        "https://sitea.example/list": (
            200,
            "text/html",
            b"""<html><body>
            <article class="item"><a href="https://sitea.example/job/manit">MANIT Bhopal Jobs</a><span class="dt">2026-11-24</span></article>
            <article class="item"><a href="https://sitea.example/job/old">Old Job</a><span class="dt">2026-11-10</span></article>
            </body></html>""",
        ),
        "https://sitea.example/job/manit": (
            200,
            "text/html",
            b'<html><body><a href="https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf">Official PDF</a></body></html>',
        ),
        "https://siteb.example/list": (
            200,
            "text/html",
            b"""<html><body>
            <article class="item"><a href="https://siteb.example/post/manit-nt">MANIT Non-Teaching 2026</a><span class="dt">2026-11-25</span></article>
            <article class="item"><a href="https://siteb.example/post/old">Old Job B</a><span class="dt">2026-11-10</span></article>
            </body></html>""",
        ),
        "https://siteb.example/post/manit-nt": (
            200,
            "text/html",
            b'<html><body><a href="https://www.manit.ac.in/mirror/Rectt_NT_2026_07_copy.pdf">Download Official Notification</a></body></html>',
        ),
        # Two different official URLs serving the identical PDF bytes -> same SHA-256
        "https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf": (200, "application/pdf", manit_pdf),
        "https://www.manit.ac.in/mirror/Rectt_NT_2026_07_copy.pdf": (200, "application/pdf", manit_pdf),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in responses:
            status, ctype, body = responses[url]
            return httpx.Response(status, headers={"Content-Type": ctype}, content=body, request=request)
        return httpx.Response(404, text="Not Found", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)

    src_a = Source(
        key="site_a",
        name="Site A Jobs",
        source_type="generic_config",
        base_url="https://sitea.example",
        enabled=True,
    )
    src_a.set_config(
        {
            "listing_url": "https://sitea.example/list",
            "item_selector": "article.item",
            "title_selector": "a",
            "link_selector": "a",
            "date_selector": "span.dt",
            "rate_limit_delay_seconds": 0.0,
            "respect_robots": False,
            "allowed_domains": ["sitea.example"],
        }
    )
    src_b = Source(
        key="site_b",
        name="Site B Jobs",
        source_type="generic_config",
        base_url="https://siteb.example",
        enabled=True,
    )
    src_b.set_config(
        {
            "listing_url": "https://siteb.example/list",
            "item_selector": "article.item",
            "title_selector": "a",
            "link_selector": "a",
            "date_selector": "span.dt",
            "rate_limit_delay_seconds": 0.0,
            "respect_robots": False,
            "allowed_domains": ["siteb.example"],
        }
    )
    db_session.add_all([src_a, src_b])
    db_session.commit()

    run = Run(
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 27),
        status=RunStatus.PENDING.value,
        source_ids_json=f"[{src_a.id}, {src_b.id}]",
    )
    db_session.add(run)
    db_session.commit()

    runner = PipelineRunner(http_client=client, enable_relist_verification=False)
    finished = runner.execute_run(db_session, run.id)

    ads = list(db_session.scalars(select(Advertisement)).all())
    assert len(ads) == 1
    canonical = ads[0]
    assert canonical.state == AdState.EVALUATED.value

    sightings = list(db_session.scalars(select(AdSighting).where(AdSighting.advertisement_id == canonical.id)).all())
    assert len(sightings) == 2
    assert {s.source_key for s in sightings} == {"site_a", "site_b"}
    assert finished.status == RunStatus.COMPLETE.value
    client.close()


def test_deduplication_by_org_and_advt_no_across_different_pdfs(db_session: Session) -> None:
    """When two websites host slightly re-encoded PDFs (different SHA-256) for the same (org, advt_no), dedupe into 1 Advertisement."""
    pdf_v1 = make_text_pdf_bytes(MANIT_BHOPAL_MULTI_POST_TEXT, "MANIT Official Notice Copy 1")
    pdf_v2 = make_text_pdf_bytes(
        MANIT_BHOPAL_MULTI_POST_TEXT + "\n(Published in Employment News Edition 34)",
        "MANIT Official Notice Copy 2",
    )
    assert pdf_v1 != pdf_v2

    responses: dict[str, tuple[int, str, bytes]] = {
        "https://portal1.example/jobs": (
            200,
            "text/html",
            b"""<html><body>
            <article class="item"><a href="https://portal1.example/ad/1">MANIT Rectt/NT/2026/07</a><span class="dt">2026-11-24</span></article>
            <article class="item"><a href="https://portal1.example/ad/old">Old</a><span class="dt">2026-11-10</span></article>
            </body></html>""",
        ),
        "https://portal1.example/ad/1": (
            200,
            "text/html",
            b'<html><body><a href="https://www.manit.ac.in/notice_v1.pdf">Official PDF</a></body></html>',
        ),
        "https://portal2.example/jobs": (
            200,
            "text/html",
            b"""<html><body>
            <article class="item"><a href="https://portal2.example/ad/2">MANIT Non-Teaching Rectt/NT/2026/07</a><span class="dt">2026-11-25</span></article>
            <article class="item"><a href="https://portal2.example/ad/old">Old</a><span class="dt">2026-11-10</span></article>
            </body></html>""",
        ),
        "https://portal2.example/ad/2": (
            200,
            "text/html",
            b'<html><body><a href="https://www.manit.ac.in/notice_v2.pdf">Official PDF v2</a></body></html>',
        ),
        "https://www.manit.ac.in/notice_v1.pdf": (200, "application/pdf", pdf_v1),
        "https://www.manit.ac.in/notice_v2.pdf": (200, "application/pdf", pdf_v2),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in responses:
            status, ctype, body = responses[url]
            return httpx.Response(status, headers={"Content-Type": ctype}, content=body, request=request)
        return httpx.Response(404, text="Not Found", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True)

    src1 = Source(key="portal_1", name="Portal 1", source_type="generic_config", base_url="https://portal1.example", enabled=True)
    src1.set_config(
        {
            "listing_url": "https://portal1.example/jobs",
            "item_selector": "article.item",
            "title_selector": "a",
            "link_selector": "a",
            "date_selector": "span.dt",
            "rate_limit_delay_seconds": 0.0,
            "respect_robots": False,
            "allowed_domains": ["portal1.example"],
        }
    )
    src2 = Source(key="portal_2", name="Portal 2", source_type="generic_config", base_url="https://portal2.example", enabled=True)
    src2.set_config(
        {
            "listing_url": "https://portal2.example/jobs",
            "item_selector": "article.item",
            "title_selector": "a",
            "link_selector": "a",
            "date_selector": "span.dt",
            "rate_limit_delay_seconds": 0.0,
            "respect_robots": False,
            "allowed_domains": ["portal2.example"],
        }
    )
    db_session.add_all([src1, src2])
    db_session.commit()

    run = Run(
        date_from=date(2026, 11, 20),
        date_to=date(2026, 11, 27),
        status=RunStatus.PENDING.value,
        source_ids_json=f"[{src1.id}, {src2.id}]",
    )
    db_session.add(run)
    db_session.commit()

    runner = PipelineRunner(http_client=client, enable_relist_verification=False)
    runner.execute_run(db_session, run.id)

    ads = list(db_session.scalars(select(Advertisement)).all())
    assert len(ads) == 1
    sightings = list(db_session.scalars(select(AdSighting).where(AdSighting.advertisement_id == ads[0].id)).all())
    assert len(sightings) == 2
    assert {s.source_key for s in sightings} == {"portal_1", "portal_2"}
    client.close()
