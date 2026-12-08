"""PDF, scanned-PDF OCR, and official HTML text/link extractor for Job Radar.

Uses PyMuPDF (`fitz`) to extract text, hyperlinks, and page count while persisting
the raw artifact by SHA-256 via `app.storage.files`. Automatically detects scanned
image PDFs (< 100 chars/page) and runs Gemini Vision OCR when an API key is configured,
or flags an explicit `FAILED: Scanned PDF requires OCR / Gemini API key` failure so
blank/scanned PDFs are never silently misread.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import pymupdf as fitz  # PyMuPDF

from app.ai.provider import get_provider
from app.storage.files import normalize_ext, save_artifact

_PLAIN_URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+", re.IGNORECASE)
SCANNED_PDF_MIN_CHARS_PER_PAGE = 100
MIN_HTML_CHARS = 80


@dataclass
class ExtractionResult:
    """Outcome of extracting text and metadata from a downloaded official document."""

    ok: bool
    doc_sha256: str
    doc_ext: str
    stored_path: Path
    text: str = ""
    links: list[str] = field(default_factory=list)
    page_count: int = 1
    chars_extracted: int = 0
    ocr_used: bool = False
    failure_reason: str | None = None


def _dedupe_urls(urls: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for u in urls:
        clean = u.strip().rstrip(".,;:!?)")
        if clean and clean not in seen:
            seen.add(clean)
            ordered.append(clean)
    return ordered


def _extract_html_text_and_links(html: str, base_url: str = "") -> tuple[str, list[str]]:
    """Extract clean structured text (preserving table rows) and links from official HTML."""
    soup = BeautifulSoup(html or "", "html.parser")

    links: list[str] = []
    for a_tag in soup.find_all("a", href=True):
        href = (a_tag.get("href") or "").strip()
        if not href or href.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        resolved = urljoin(base_url, href) if base_url else href
        links.append(resolved)

    for noisy in soup(["script", "style", "noscript", "svg"]):
        noisy.decompose()

    # Format table rows with pipe separators so post_extractor preserves tabular columns
    for tr in soup.find_all("tr"):
        cells = [
            cell.get_text(" ", strip=True)
            for cell in tr.find_all(["th", "td"])
            if cell.get_text(" ", strip=True)
        ]
        if cells:
            tr.replace_with(soup.new_string("\n" + " | ".join(cells) + "\n"))

    raw_text = soup.get_text("\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw_text.splitlines()]
    clean_text = "\n".join(ln for ln in lines if ln)

    for match in _PLAIN_URL_RE.findall(clean_text):
        links.append(match)

    return clean_text, _dedupe_urls(links)


class DocumentExtractor:
    """Stores raw official document artifacts by SHA-256 and extracts text + links."""

    SCANNED_PDF_FAILURE = "FAILED: Scanned PDF requires OCR / Gemini API key"

    def __init__(
        self,
        artifacts_dir: Path | None = None,
        scanned_min_chars_per_page: int = SCANNED_PDF_MIN_CHARS_PER_PAGE,
    ) -> None:
        self.artifacts_dir = artifacts_dir
        self.scanned_min_chars_per_page = scanned_min_chars_per_page

    def extract(
        self,
        content: bytes,
        content_type: str = "",
        url: str = "",
        is_pdf: bool | None = None,
        api_key: str | None = None,
        segment_text_override: str | None = None,
    ) -> ExtractionResult:
        """Persist raw bytes to SHA-256 store and extract full text, links, and page count."""
        detected_is_pdf = (
            is_pdf
            if is_pdf is not None
            else (
                content.lstrip()[:5] == b"%PDF-"
                or "application/pdf" in (content_type or "").lower()
            )
        )
        ext_hint = "pdf" if detected_is_pdf else normalize_ext(content_type=content_type, url=url, data=content)
        sha256, stored_path = save_artifact(
            data=content,
            ext=ext_hint,
            content_type=content_type,
            url=url,
            artifacts_dir=self.artifacts_dir,
        )
        doc_ext = stored_path.suffix.lstrip(".") or ext_hint

        if detected_is_pdf:
            return self._extract_pdf(
                content=content,
                sha256=sha256,
                doc_ext=doc_ext,
                stored_path=stored_path,
                url=url,
                api_key=api_key,
                segment_text_override=segment_text_override,
            )

        return self._extract_html_or_text(
            content=content,
            sha256=sha256,
            doc_ext=doc_ext,
            stored_path=stored_path,
            url=url,
            segment_text_override=segment_text_override,
        )

    def _extract_pdf(
        self,
        content: bytes,
        sha256: str,
        doc_ext: str,
        stored_path: Path,
        url: str = "",
        api_key: str | None = None,
        segment_text_override: str | None = None,
    ) -> ExtractionResult:
        try:
            doc = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            return ExtractionResult(
                ok=False,
                doc_sha256=sha256,
                doc_ext=doc_ext,
                stored_path=stored_path,
                page_count=0,
                chars_extracted=0,
                ocr_used=False,
                failure_reason=f"FAILED: Corrupted or unreadable PDF ({exc})",
            )

        page_texts: list[str] = []
        links: list[str] = []
        try:
            page_count = len(doc)
            if page_count == 0:
                return ExtractionResult(
                    ok=False,
                    doc_sha256=sha256,
                    doc_ext=doc_ext,
                    stored_path=stored_path,
                    page_count=0,
                    chars_extracted=0,
                    ocr_used=False,
                    failure_reason="FAILED: Empty 0-page PDF document",
                )

            for page in doc:
                txt = page.get_text("text") or ""
                page_texts.append(txt.strip())
                for link_dict in page.get_links() or []:
                    uri = link_dict.get("uri")
                    if isinstance(uri, str) and uri.strip():
                        links.append(uri.strip())
        finally:
            doc.close()

        full_text = "\n\n".join(p for p in page_texts if p).strip()
        for match in _PLAIN_URL_RE.findall(full_text):
            links.append(match)
        deduped_links = _dedupe_urls(links)

        raw_char_count = sum(len(p) for p in page_texts)
        avg_chars_per_page = raw_char_count / max(page_count, 1)

        clean_override = (segment_text_override or "").strip()
        if clean_override.startswith("SCANNED_PDF_REQUIRES_OCR:"):
            clean_override = ""

        # Support pre-OCR sidecar text passed by pdf_watch (`#ocr_ad=`)
        if avg_chars_per_page < self.scanned_min_chars_per_page and "#ocr_ad=" in (url or "").lower() and len(clean_override) >= 50:
            for match in _PLAIN_URL_RE.findall(clean_override):
                deduped_links.append(match)
            return ExtractionResult(
                ok=True,
                doc_sha256=sha256,
                doc_ext=doc_ext,
                stored_path=stored_path,
                text=clean_override,
                links=_dedupe_urls(deduped_links),
                page_count=page_count,
                chars_extracted=len(clean_override),
                ocr_used=True,
                failure_reason=None,
            )

        if avg_chars_per_page < self.scanned_min_chars_per_page:
            provider = get_provider(api_key=api_key)
            if not provider.is_configured:
                return ExtractionResult(
                    ok=False,
                    doc_sha256=sha256,
                    doc_ext=doc_ext,
                    stored_path=stored_path,
                    text=full_text,
                    links=deduped_links,
                    page_count=page_count,
                    chars_extracted=raw_char_count,
                    ocr_used=False,
                    failure_reason=(
                        f"{self.SCANNED_PDF_FAILURE} "
                        f"(image-only/scanned PDF: {raw_char_count} selectable chars across {page_count} page(s))"
                    ),
                )

            ocr_text = self._run_pixmap_vision_ocr(content=content, provider=provider)
            clean_ocr = (ocr_text or "").strip()
            if len(clean_ocr) < 50:
                return ExtractionResult(
                    ok=False,
                    doc_sha256=sha256,
                    doc_ext=doc_ext,
                    stored_path=stored_path,
                    text=clean_ocr,
                    links=deduped_links,
                    page_count=page_count,
                    chars_extracted=len(clean_ocr),
                    ocr_used=True,
                    failure_reason=f"{self.SCANNED_PDF_FAILURE} (Gemini Vision OCR returned < 50 chars)",
                )

            for match in _PLAIN_URL_RE.findall(clean_ocr):
                deduped_links.append(match)

            return ExtractionResult(
                ok=True,
                doc_sha256=sha256,
                doc_ext=doc_ext,
                stored_path=stored_path,
                text=clean_ocr,
                links=_dedupe_urls(deduped_links),
                page_count=page_count,
                chars_extracted=len(clean_ocr),
                ocr_used=True,
                failure_reason=None,
            )

        # Non-scanned PDF: use segment_text_override when e-paper PDF was split into segments
        effective_text = full_text
        if clean_override and len(clean_override) >= 40:
            effective_text = clean_override

        return ExtractionResult(
            ok=True,
            doc_sha256=sha256,
            doc_ext=doc_ext,
            stored_path=stored_path,
            text=effective_text,
            links=deduped_links,
            page_count=page_count,
            chars_extracted=len(effective_text),
            ocr_used=False,
            failure_reason=None,
        )

    @staticmethod
    def _run_pixmap_vision_ocr(content: bytes, provider, max_pages: int = 25) -> str:
        """Render scanned PDF pages via PyMuPDF `page.get_pixmap()` and OCR with Gemini Vision."""
        ocr_pages: list[str] = []
        doc = fitz.open(stream=content, filetype="pdf")
        try:
            limit = min(len(doc), max_pages)
            for idx in range(limit):
                page = doc[idx]
                pix = page.get_pixmap(dpi=180)
                png_bytes = pix.tobytes("png")
                page_ocr = provider.ocr_image_bytes(png_bytes, mime_type="image/png")
                if page_ocr:
                    ocr_pages.append(page_ocr.strip())
        finally:
            doc.close()
        return "\n\n".join(p for p in ocr_pages if p)

    def _extract_html_or_text(
        self,
        content: bytes,
        sha256: str,
        doc_ext: str,
        stored_path: Path,
        url: str = "",
        segment_text_override: str | None = None,
    ) -> ExtractionResult:
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError:
            decoded = content.decode("latin-1", errors="replace")

        if doc_ext in ("html", "htm") or "<html" in decoded[:500].lower() or "<body" in decoded[:500].lower():
            clean_text, links = _extract_html_text_and_links(decoded, base_url=url)
        else:
            clean_text = decoded.strip()
            links = _dedupe_urls(_PLAIN_URL_RE.findall(clean_text))

        if segment_text_override and len(segment_text_override.strip()) >= 40:
            clean_text = segment_text_override.strip()

        chars = len(clean_text)
        if chars < MIN_HTML_CHARS:
            return ExtractionResult(
                ok=False,
                doc_sha256=sha256,
                doc_ext=doc_ext,
                stored_path=stored_path,
                text=clean_text,
                links=links,
                page_count=1,
                chars_extracted=chars,
                ocr_used=False,
                failure_reason=(
                    f"FAILED: Official document contained insufficient readable text ({chars} chars)"
                ),
            )

        return ExtractionResult(
            ok=True,
            doc_sha256=sha256,
            doc_ext=doc_ext,
            stored_path=stored_path,
            text=clean_text,
            links=links,
            page_count=1,
            chars_extracted=chars,
            ocr_used=False,
            failure_reason=None,
        )
