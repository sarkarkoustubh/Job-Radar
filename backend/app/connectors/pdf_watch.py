"""Local PDF watch-folder connector for Employment News e-paper and uploaded PDFs."""

from __future__ import annotations

from datetime import date, datetime
import fnmatch
from pathlib import Path
import re
from typing import Any
from urllib.parse import unquote_plus

import httpx
import pymupdf

from app.config import DEFAULT_WATCH_DIR
from app.connectors.base import BaseConnector
from app.connectors.registry import register_connector
from app.connectors.urls import is_official_domain
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting

# Pattern matching Employment News filename edition ranges:
# e.g. "Issue no 34 , 21 - 27 November 2026" or "28 November - 04 December 2026"
_SAME_MONTH_RANGE_RE = re.compile(
    r"(\d{1,2})\s*[-–to]+\s*(\d{1,2})\s+"
    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*,?\s*(20\d{2})",
    re.I,
)
_CROSS_MONTH_RANGE_RE = re.compile(
    r"(\d{1,2})\s+"
    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*"
    r"[-–to]+\s*(\d{1,2})\s+"
    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*,?\s*(20\d{2})",
    re.I,
)
_ISSUE_NO_RE = re.compile(r"(Issue\s*no\.?\s*\d+)", re.I)
_PDF_CREATION_DATE_RE = re.compile(r"D:(\d{4})(\d{2})(\d{2})")

# Advertisement boundary and metadata patterns inside Employment News text
_ADVT_NO_RE = re.compile(
    r"(?:Advt\.?\s*No\.?|Advertisement\s*No\.?|Employment\s*Notice\s*No\.?|Notification\s*No\.?|Ref\.?\s*No\.?)"
    r"\s*[:\-–.]?\s*([A-Za-z0-9/._-]{3,50})",
    re.I,
)
_ORG_HEADER_RE = re.compile(
    r"^(?:MAULANA|NATIONAL|INDIAN|CENTRAL|MINISTRY|DEPARTMENT|DIRECTORATE|OFFICE OF|"
    r"UNIVERSITY OF|INSTITUTE OF|COUNCIL OF|STAFF SELECTION|UNION PUBLIC|"
    r"ALL INDIA|DEFENCE|RAILWAY|ORDNANCE|BHARAT|STEEL AUTHORITY|OIL AND|"
    r"AIRPORTS|POWER GRID|ATOMIC ENERGY|CSIR|ICAR|ICMR|DRDO|ISRO|IIT|NIT|IIIT|IISER|AIIMS|MANIT|NCRTC)\b.*",
    re.I,
)
_EN_FOOTER_SPLIT_RE = re.compile(r"(?:\bEN\s+\d+/\d+\b|\bCBC\s+\d+/\d+/\d+/\d+\b)", re.I)
_URL_RE = re.compile(
    r"(?:https?://|www\.)[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+|"
    r"\b[a-z0-9][a-z0-9-]{1,40}\.(?:gov\.in|nic\.in|ac\.in|res\.in|edu\.in|org\.in|ernet\.in)(?:/[^\s,;)\"']*)?",
    re.I,
)


def parse_edition_date_range(
    filename: str,
    pdf_meta: dict[str, Any] | None = None,
    file_path: Path | None = None,
) -> tuple[date | None, date | None, str]:
    """Extract `(edition_start, edition_end, issue_label)` from filename, PDF metadata, or mtime."""
    decoded = unquote_plus(filename)
    meta_title = unquote_plus(str((pdf_meta or {}).get("title") or ""))
    combined = f"{decoded} {meta_title}"

    issue_m = _ISSUE_NO_RE.search(combined)
    issue_prefix = issue_m.group(1).strip() if issue_m else ""

    # 1. Cross-month range: "28 November - 04 December 2026"
    m_cross = _CROSS_MONTH_RANGE_RE.search(combined)
    if m_cross:
        d1, mon1, d2, mon2, yr = m_cross.groups()
        year = int(yr)
        end_dt = parse_date_flexible(f"{d2} {mon2} {year}")
        start_year = year - 1 if mon1.lower().startswith("dec") and mon2.lower().startswith("jan") else year
        start_dt = parse_date_flexible(f"{d1} {mon1} {start_year}")
        if start_dt and end_dt:
            label = f"{issue_prefix}, {d1} {mon1} - {d2} {mon2} {year}".lstrip(", ")
            return start_dt, end_dt, label

    # 2. Same-month range: "21 - 27 November 2026"
    m_same = _SAME_MONTH_RANGE_RE.search(combined)
    if m_same:
        d1, d2, mon, yr = m_same.groups()
        start_dt = parse_date_flexible(f"{d1} {mon} {yr}")
        end_dt = parse_date_flexible(f"{d2} {mon} {yr}")
        if start_dt and end_dt:
            label = f"{issue_prefix}, {d1} - {d2} {mon} {yr}".lstrip(", ")
            return start_dt, end_dt, label

    # 3. Single date in filename/title
    single = parse_date_flexible(decoded) or parse_date_flexible(meta_title)
    if single:
        label = f"{issue_prefix}, {single.isoformat()}".lstrip(", ")
        return single, single, label

    # 4. PDF creationDate metadata (e.g. D:20261207181651+00'00')
    creation = str((pdf_meta or {}).get("creationDate") or "")
    m_cd = _PDF_CREATION_DATE_RE.search(creation)
    if m_cd:
        try:
            dt = date(int(m_cd.group(1)), int(m_cd.group(2)), int(m_cd.group(3)))
            return dt, dt, Path(filename).stem
        except ValueError:
            pass

    # 5. File modification time fallback
    if file_path is not None and file_path.exists():
        mtime_dt = datetime.fromtimestamp(file_path.stat().st_mtime).date()
        return mtime_dt, mtime_dt, file_path.stem

    return None, None, Path(filename).stem


def extract_printed_official_urls(text: str) -> list[str]:
    """Extract and normalize printed official URLs (e.g. `www.manit.ac.in` -> `https://www.manit.ac.in`)."""
    urls: list[str] = []
    seen: set[str] = set()
    for raw in _URL_RE.findall(text or ""):
        cleaned = raw.strip().rstrip(".,;:!?)']\"")
        if not cleaned or "@" in cleaned:
            continue
        if not cleaned.lower().startswith(("http://", "https://")):
            cleaned = f"https://{cleaned}"
        norm = cleaned.lower()
        if norm in seen:
            continue
        seen.add(norm)
        urls.append(cleaned)

    # Sort official domains and PDFs first
    urls.sort(
        key=lambda u: (
            1 if ".pdf" in u.lower() else 0,
            1 if is_official_domain(u) else 0,
        ),
        reverse=True,
    )
    return urls


def split_employment_news_text(text: str, page_number: int = 1) -> list[dict[str, Any]]:
    """Split extracted Employment News page text into individual advertisement segments."""
    if not text or len(text.strip()) < 30:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []

    # First try splitting by explicit EN/CBC footer markers if multiple ads exist on one page
    segments_raw: list[str] = []
    if len(_EN_FOOTER_SPLIT_RE.findall(text)) >= 2:
        parts = _EN_FOOTER_SPLIT_RE.split(text)
        segments_raw = [p.strip() for p in parts if len(p.strip()) >= 60]
    else:
        # Split on organisation headers or Advt. No. transitions when a segment already has content
        current: list[str] = []
        current_has_advt = False
        for line in lines:
            is_org_hdr = bool(_ORG_HEADER_RE.match(line)) and len(line) >= 12
            is_advt = bool(_ADVT_NO_RE.search(line))
            if current and len("\n".join(current)) >= 120:
                if is_org_hdr and (current_has_advt or len(current) >= 4):
                    segments_raw.append("\n".join(current))
                    current = [line]
                    current_has_advt = is_advt
                    continue
                if is_advt and current_has_advt:
                    # Keep preceding line if it looks like the new ad's header
                    carry = []
                    if len(current) >= 2 and len(current[-1]) <= 120:
                        carry = [current.pop()]
                    segments_raw.append("\n".join(current))
                    current = carry + [line]
                    current_has_advt = True
                    continue
            current.append(line)
            if is_advt:
                current_has_advt = True
        if current:
            segments_raw.append("\n".join(current))

    if not segments_raw:
        segments_raw = [text.strip()]

    results: list[dict[str, Any]] = []
    for seg in segments_raw:
        seg_lines = [ln.strip() for ln in seg.splitlines() if ln.strip()]
        advt_m = _ADVT_NO_RE.search(seg)
        advt_no = advt_m.group(1).strip() if advt_m else None

        # Choose meaningful title: org header line + optional advt_no
        org_line = next((ln for ln in seg_lines[:6] if _ORG_HEADER_RE.match(ln)), None)
        if not org_line:
            org_line = next((ln for ln in seg_lines[:5] if len(ln) >= 10), seg_lines[0])
        title = org_line[:140]
        if advt_no and advt_no.lower() not in title.lower():
            title = f"{title} (Advt. No. {advt_no})"

        urls = extract_printed_official_urls(seg)
        direct_url = urls[0] if urls else None

        results.append(
            {
                "title": title,
                "advt_no": advt_no,
                "raw_snippet": seg[:2000],
                "direct_official_url": direct_url,
                "all_urls": urls,
                "page_number": page_number,
            }
        )
    return results


@register_connector("pdf_watch")
class PDFWatchConnector(BaseConnector):
    """Watches a local folder (default `d:\\Downloads`) for Employment News & uploaded PDFs."""

    source_key = "pdf_watch"
    source_name = "PDF Watch Folder"
    base_url = DEFAULT_WATCH_DIR
    default_allowed_domains = ()

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        cfg = dict(config or {})
        cfg.setdefault("respect_robots", False)
        cfg.setdefault("rate_limit_delay_seconds", 0.0)
        super().__init__(config=cfg, http_client=http_client)
        self.watch_dir = Path(str(cfg.get("watch_dir") or cfg.get("base_url") or DEFAULT_WATCH_DIR))
        raw_patterns = cfg.get("patterns")
        if isinstance(raw_patterns, list) and raw_patterns:
            self.patterns = [str(p) for p in raw_patterns if str(p).strip()]
        else:
            self.patterns = ["eneversion.nic.in_epaper_*.pdf"]

    def _matches_patterns(self, filename: str) -> bool:
        lower = filename.lower()
        return any(fnmatch.fnmatch(lower, pat.lower()) for pat in self.patterns)

    def scan_pdf_file(
        self,
        pdf_path: str | Path,
        date_from: date | None = None,
        date_to: date | None = None,
        check_date_overlap: bool = True,
    ) -> tuple[list[Sighting], list[str], date | None, date | None]:
        """Inspect a single local PDF file and return `(sightings, errors, edition_start, edition_end)`."""
        path = Path(pdf_path).resolve()
        if not path.exists() or not path.is_file():
            return [], [f"PDF file not found: {path}"], None, None

        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:
            return [], [f"Failed to open PDF {path.name}: {type(exc).__name__}: {exc}"], None, None

        try:
            page_count = len(doc)
            meta = dict(doc.metadata or {})
            ed_start, ed_end, issue_label = parse_edition_date_range(path.name, meta, path)

            if check_date_overlap and date_from and date_to and ed_start and ed_end:
                if ed_end < date_from or ed_start > date_to:
                    return [], [], ed_start, ed_end

            sightings: list[Sighting] = []
            total_text_chars = 0
            text_pages: list[tuple[int, str]] = []

            for idx in range(page_count):
                page_txt = doc[idx].get_text("text") or ""
                stripped = page_txt.strip()
                total_text_chars += len(stripped)
                if len(stripped) >= 40:
                    text_pages.append((idx + 1, page_txt))

            file_uri = path.as_uri()
            listed_dt = ed_start or ed_end

            if text_pages:
                for page_no, page_txt in text_pages:
                    segments = split_employment_news_text(page_txt, page_number=page_no)
                    for seg_idx, seg in enumerate(segments, start=1):
                        listing_url = (
                            file_uri
                            if (page_count == 1 and len(segments) == 1)
                            else f"{file_uri}#page={page_no}&ad={seg_idx}"
                        )
                        sightings.append(
                            Sighting(
                                source_key=self.source_key,
                                source_name=self.source_name,
                                listing_url=listing_url,
                                title=seg["title"],
                                listed_date=listed_dt,
                                page_number=page_no,
                                raw_snippet=seg["raw_snippet"],
                                direct_official_url=seg["direct_official_url"],
                            )
                        )
                return sightings, [], ed_start, ed_end

            # Check for optional OCR text sidecar next to scanned PDF (e.g. `<name>.ocr.txt`)
            for sidecar_suffix in (".ocr.txt", ".txt"):
                sidecar = path.with_suffix(sidecar_suffix)
                if sidecar.exists() and sidecar.is_file():
                    sidecar_text = sidecar.read_text(encoding="utf-8", errors="replace")
                    segments = split_employment_news_text(sidecar_text, page_number=1)
                    if segments:
                        for seg_idx, seg in enumerate(segments, start=1):
                            sightings.append(
                                Sighting(
                                    source_key=self.source_key,
                                    source_name=self.source_name,
                                    listing_url=f"{file_uri}#ocr_ad={seg_idx}",
                                    title=seg["title"],
                                    listed_date=listed_dt,
                                    page_number=1,
                                    raw_snippet=seg["raw_snippet"],
                                    direct_official_url=seg["direct_official_url"],
                                )
                            )
                        return sightings, [], ed_start, ed_end

            # Scanned image-only PDF (e.g. Chrome Print-to-PDF of eneversion.nic.in e-paper):
            # Never silently drop it — emit an explicit Sighting so the pipeline runs OCR or marks FAILED loudly.
            sightings.append(
                Sighting(
                    source_key=self.source_key,
                    source_name=self.source_name,
                    listing_url=file_uri,
                    title=f"Employment News {issue_label} ({page_count} scanned pages — OCR required)",
                    listed_date=listed_dt,
                    page_number=1,
                    raw_snippet=(
                        f"SCANNED_PDF_REQUIRES_OCR: Image-only PDF ({page_count} pages, "
                        f"{total_text_chars} embedded text chars). Edition: {issue_label}. "
                        f"File: {path.name}. Configure Gemini API key for Vision OCR to split ads."
                    ),
                    direct_official_url=None,
                )
            )
            return sightings, [], ed_start, ed_end
        finally:
            doc.close()

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        explicit_files = self.config.get("pdf_paths")
        candidate_files: list[Path] = []
        errors: list[str] = []

        if explicit_files:
            for item in explicit_files:
                candidate_files.append(Path(str(item)))
        else:
            if not self.watch_dir.exists() or not self.watch_dir.is_dir():
                return ConnectorEnumerationResult(
                    source_key=self.source_key,
                    pages_walked=0,
                    sightings=[],
                    boundary_proof=BoundaryProof(
                        reached=False,
                        stop_reason=f"watch_dir_not_found: {self.watch_dir}",
                        last_page=0,
                        page_gaps=[1],
                    ),
                    errors=[f"PDF watch folder does not exist: {self.watch_dir}"],
                )
            for entry in sorted(self.watch_dir.iterdir()):
                if entry.is_file() and entry.suffix.lower() == ".pdf" and self._matches_patterns(entry.name):
                    candidate_files.append(entry)

        all_sightings: list[Sighting] = []
        oldest_seen: date | None = None
        newest_seen: date | None = None
        files_checked = 0
        files_matched = 0

        for idx, pdf_path in enumerate(candidate_files[: max(max_pages, len(candidate_files))], start=1):
            files_checked += 1
            sightings, file_errs, ed_start, ed_end = self.scan_pdf_file(
                pdf_path,
                date_from=date_from,
                date_to=date_to,
                check_date_overlap=not bool(explicit_files),
            )
            if file_errs:
                errors.extend(file_errs)
                continue

            if ed_start:
                if oldest_seen is None or ed_start < oldest_seen:
                    oldest_seen = ed_start
                if newest_seen is None or ed_start > newest_seen:
                    newest_seen = ed_start
            if ed_end and (newest_seen is None or ed_end > newest_seen):
                newest_seen = ed_end

            if sightings:
                files_matched += 1
                all_sightings.extend(sightings)

        stop_reason = (
            f"scanned_{files_checked}_pdf_files_in_watch_folder (matched={files_matched}, "
            f"range={date_from}..{date_to})"
        )
        proof = BoundaryProof(
            reached=len(errors) == 0,
            stop_reason=stop_reason,
            last_page=max(files_checked, 1),
            oldest_item_date=oldest_seen,
            newest_item_date=newest_seen,
            cross_checked_source=str(self.watch_dir),
            page_gaps=[1] if errors else [],
        )
        return ConnectorEnumerationResult(
            source_key=self.source_key,
            pages_walked=files_checked,
            sightings=all_sightings,
            boundary_proof=proof,
            errors=errors,
        )
