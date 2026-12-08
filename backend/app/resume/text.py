"""Turn an uploaded resume file into clean, reading-order text.

* PDF: text blocks are re-ordered so two-column layouts read column by column, blocks on the
  same visual row are joined with " | ", and detected tables are emitted one row per line.
* DOCX: paragraphs and tables in document order, plus header and text-box content.
* TXT / MD: decoded as-is.
* Images and scanned PDFs have no text layer; the caller must use AI vision for those.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import io
import os
import re
import unicodedata

PDF_EXTS = {".pdf"}
DOCX_EXTS = {".docx"}
TEXT_EXTS = {".txt", ".md", ".text"}
IMAGE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
SUPPORTED_EXTS = PDF_EXTS | DOCX_EXTS | TEXT_EXTS | set(IMAGE_MIME)

# A PDF page with fewer extractable characters than this is treated as a scan.
_SCANNED_CHARS_PER_PAGE = 60


@dataclass
class ExtractedText:
    text: str
    kind: str  # "pdf" | "docx" | "text" | "image"
    mime_type: str
    page_count: int = 0
    is_scanned: bool = False
    warnings: list[str] = field(default_factory=list)


class UnsupportedResumeFormat(ValueError):
    """Raised for file types the parser cannot read (e.g. legacy .doc)."""


_BULLETS = "•●○◦▪▫■□►▸▶➢➤➣➔→⇒✓✔✦✧★☆◆◇❖⦿⁃∙·"
_BULLET_RE = re.compile(rf"^\s*[{re.escape(_BULLETS)}\-\*]+\s*")


def normalize_text(raw: str) -> str:
    """Normalise unicode, bullets, dashes and whitespace while keeping line structure."""
    text = unicodedata.normalize("NFKC", raw or "")
    text = text.replace(" ", " ").replace("​", "").replace("﻿", "")
    text = re.sub(r"[‐-―−]", "-", text)  # unicode dashes -> "-"
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    lines: list[str] = []
    for line in text.splitlines():
        # Markdown: "## Heading", "**bold**", "__bold__", "`code`"
        line = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line).replace("`", "")
        line = _BULLET_RE.sub("- ", line) if _BULLET_RE.match(line) else line
        line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(line)
    out = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def _ext(filename: str) -> str:
    return os.path.splitext((filename or "").lower())[1]


def extract_resume_text(filename: str, content: bytes) -> ExtractedText:
    """Extract reading-order text from resume bytes. Raises UnsupportedResumeFormat."""
    ext = _ext(filename)
    if content[:4] == b"%PDF":
        ext = ".pdf"
    elif content[:2] == b"PK" and ext not in DOCX_EXTS:
        ext = ".docx"

    if ext in PDF_EXTS:
        return _extract_pdf(content)
    if ext in DOCX_EXTS:
        return ExtractedText(text=normalize_text(_extract_docx(content)), kind="docx", mime_type=_DOCX_MIME)
    if ext in IMAGE_MIME:
        return ExtractedText(text="", kind="image", mime_type=IMAGE_MIME[ext], is_scanned=True)
    if ext == ".doc" or content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise UnsupportedResumeFormat(
            "Old Word .doc files are not supported. Please save the resume as PDF or DOCX and upload again."
        )
    if ext in TEXT_EXTS or not ext:
        return ExtractedText(text=normalize_text(_decode_text(content)), kind="text", mime_type="text/plain")
    raise UnsupportedResumeFormat(
        f"Unsupported file type '{ext}'. Upload a PDF, DOCX, TXT, or an image (PNG/JPG) of the resume."
    )


_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _decode_text(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


@dataclass
class _Block:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    is_table: bool = False

    @property
    def single_line(self) -> bool:
        return "\n" not in self.text.strip()


def _extract_pdf(content: bytes) -> ExtractedText:
    try:
        import pymupdf as fitz
    except ImportError:  # pragma: no cover
        import fitz  # type: ignore[no-redef]

    warnings: list[str] = []
    doc = fitz.open(stream=content, filetype="pdf")
    try:
        page_texts: list[str] = []
        total_chars = 0
        for page in doc:
            page_text = _pdf_page_text(page)
            total_chars += len(page_text.replace(" ", "").replace("\n", ""))
            page_texts.append(page_text)
        page_count = len(doc)
    finally:
        doc.close()

    is_scanned = page_count > 0 and total_chars < _SCANNED_CHARS_PER_PAGE * page_count
    if is_scanned:
        warnings.append("This PDF looks scanned (it has almost no selectable text).")
    return ExtractedText(
        text=normalize_text("\n".join(page_texts)),
        kind="pdf",
        mime_type="application/pdf",
        page_count=page_count,
        is_scanned=is_scanned,
        warnings=warnings,
    )


def _pdf_page_text(page) -> str:  # noqa: ANN001 - pymupdf Page
    width = float(page.rect.width)
    tables: list[_Block] = []
    try:
        found = page.find_tables()
        for tab in getattr(found, "tables", []):
            rows = [[_clean_cell(c) for c in row] for row in tab.extract()]
            rows = [r for r in rows if any(r)]
            if len(rows) < 2 or max(len(r) for r in rows) < 2:
                continue
            lines = [" | ".join(_dedupe_adjacent([c for c in r if c])) for r in rows]
            x0, y0, x1, y1 = tab.bbox
            tables.append(_Block(x0, y0, x1, y1, "\n".join(lines), is_table=True))
    except Exception:  # table detection is best-effort
        tables = []

    blocks: list[_Block] = []
    for b in page.get_text("blocks", sort=True):
        x0, y0, x1, y1, text, _no, btype = b[:7]
        if btype != 0 or not str(text).strip():
            continue
        blk = _Block(float(x0), float(y0), float(x1), float(y1), str(text).strip())
        if any(_mostly_inside(blk, t) for t in tables):
            continue
        blocks.append(blk)
    blocks.extend(tables)
    if not blocks:
        return ""

    ordered = _reading_order(blocks, width)
    return "\n".join(_join_rows(ordered))


def _clean_cell(cell: object) -> str:
    return re.sub(r"\s+", " ", str(cell or "")).strip()


def _dedupe_adjacent(cells: list[str]) -> list[str]:
    out: list[str] = []
    for c in cells:
        if not out or out[-1] != c:
            out.append(c)
    return out


def _mostly_inside(inner: _Block, outer: _Block) -> bool:
    ix0, iy0 = max(inner.x0, outer.x0), max(inner.y0, outer.y0)
    ix1, iy1 = min(inner.x1, outer.x1), min(inner.y1, outer.y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    inter = (ix1 - ix0) * (iy1 - iy0)
    area = max((inner.x1 - inner.x0) * (inner.y1 - inner.y0), 1.0)
    return inter / area > 0.6


def _reading_order(blocks: list[_Block], width: float) -> list[_Block]:
    """Order blocks top-to-bottom, reading a two-column page one column at a time."""
    split = _find_column_split(blocks, width)
    if split is None:
        return sorted(blocks, key=lambda b: (round(b.y0, 0), b.x0))

    spanning = [b for b in blocks if b.x0 < split - 2 and b.x1 > split + 2]
    left = [b for b in blocks if b not in spanning and b.x1 <= split + 2]
    right = [b for b in blocks if b not in spanning and b not in left]
    col_top = min(b.y0 for b in left + right)
    header = sorted([b for b in spanning if b.y1 <= col_top + 2], key=lambda b: (b.y0, b.x0))
    footer = sorted([b for b in spanning if b not in header], key=lambda b: (b.y0, b.x0))
    by_y = lambda b: (round(b.y0, 0), b.x0)  # noqa: E731
    return header + sorted(left, key=by_y) + sorted(right, key=by_y) + footer


def _find_column_split(blocks: list[_Block], width: float) -> float | None:
    """Return the x of a clear vertical gutter between two text columns, if the page has one."""
    if len(blocks) < 6:
        return None
    best: tuple[int, float] | None = None
    for i in range(20, 81, 2):
        x = width * i / 100.0
        crossing = sum(1 for b in blocks if b.x0 < x - 2 and b.x1 > x + 2)
        left = [b for b in blocks if b.x1 <= x + 2]
        right = [b for b in blocks if b.x0 >= x - 2]
        if len(left) < 3 or len(right) < 3:
            continue
        # Both sides must hold real text and overlap vertically (true side-by-side columns).
        l_chars = sum(len(b.text) for b in left)
        r_chars = sum(len(b.text) for b in right)
        if min(l_chars, r_chars) < 0.12 * (l_chars + r_chars):
            continue
        l_span = (min(b.y0 for b in left), max(b.y1 for b in left))
        r_span = (min(b.y0 for b in right), max(b.y1 for b in right))
        overlap = min(l_span[1], r_span[1]) - max(l_span[0], r_span[0])
        if overlap < 0.4 * min(l_span[1] - l_span[0], r_span[1] - r_span[0]):
            continue
        # A row of "Title ... Date" blocks also leaves a gap; real columns have many
        # blocks on each side that do not share a row with a block on the other side.
        rows_shared = sum(
            1 for lb in left if any(abs(lb.y0 - rb.y0) < 3 and lb.single_line and rb.single_line for rb in right)
        )
        if rows_shared > 0.6 * len(left):
            continue
        if crossing <= 3 and (best is None or crossing < best[0]):
            best = (crossing, x)
    return best[1] if best else None


def _join_rows(blocks: list[_Block]) -> list[str]:
    """Join single-line blocks that sit on the same visual row (e.g. 'Title | Jan 2020 - Present')."""
    out: list[str] = []
    prev: _Block | None = None
    for b in blocks:
        if (
            prev is not None
            and not b.is_table
            and not prev.is_table
            and b.single_line
            and prev.single_line
            and abs(b.y0 - prev.y0) < 3
            and b.x0 > prev.x0
        ):
            out[-1] = f"{out[-1]} | {b.text.strip()}"
            prev = b
            continue
        out.append(b.text)
        prev = b
    return out


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _extract_docx(content: bytes) -> str:
    import docx  # python-docx

    document = docx.Document(io.BytesIO(content))
    chunks: list[str] = []

    for section in document.sections:
        for para in section.header.paragraphs:
            if para.text.strip():
                chunks.append(para.text.strip())

    for child in document.element.body.iterchildren():
        tag = child.tag
        if tag == f"{_W_NS}p":
            chunks.extend(_docx_paragraph_lines(child))
        elif tag == f"{_W_NS}tbl":
            chunks.extend(_docx_table_lines(child))
    return "\n".join(chunks)


def _docx_paragraph_lines(p_elem) -> list[str]:  # noqa: ANN001 - lxml element
    own = "".join(t.text or "" for t in p_elem.iter(f"{_W_NS}t") if not _inside_textbox(t, p_elem))
    lines = [own.strip()] if own.strip() else []
    for box in p_elem.iter(f"{_W_NS}txbxContent"):
        for inner in box.iter(f"{_W_NS}p"):
            txt = "".join(t.text or "" for t in inner.iter(f"{_W_NS}t")).strip()
            if txt:
                lines.append(txt)
    return lines


def _inside_textbox(t_elem, stop) -> bool:  # noqa: ANN001
    node = t_elem.getparent()
    while node is not None and node is not stop:
        if node.tag == f"{_W_NS}txbxContent":
            return True
        node = node.getparent()
    return False


def _docx_cell_paragraphs(cell) -> list[str]:  # noqa: ANN001
    """Paragraph texts of a table cell, in order (nested tables flattened)."""
    out: list[str] = []
    for child in cell.iterchildren():
        if child.tag == f"{_W_NS}p":
            out.extend(_docx_paragraph_lines(child))
        elif child.tag == f"{_W_NS}tbl":
            out.extend(_docx_table_lines(child))
    return out


def _docx_table_lines(tbl_elem) -> list[str]:  # noqa: ANN001
    rows = [r for r in tbl_elem.iterchildren() if r.tag == f"{_W_NS}tr"]
    grid = [[_docx_cell_paragraphs(c) for c in row.iterchildren() if c.tag == f"{_W_NS}tc"] for row in rows]

    # A table whose cells hold several paragraphs is a page-layout table (e.g. sidebar + main
    # column), not a data table: read it cell by cell instead of joining cells into one line.
    is_layout = any(len(cell) > 2 for row in grid for cell in row)
    lines: list[str] = []
    if is_layout:
        n_cols = max((len(r) for r in grid), default=0)
        for col in range(n_cols):
            for row in grid:
                if col < len(row):
                    lines.extend(row[col])
        return lines

    for row in grid:
        cells = _dedupe_adjacent([" ".join(c).strip() for c in row if " ".join(c).strip()])
        if cells:
            lines.append(" | ".join(cells))
    return lines
