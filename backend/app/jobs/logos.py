"""Company logos, taken from the company's own website and cached on disk.

The best icon the site offers is used: its app icon (apple-touch-icon) or the largest icon its home page
declares, else /favicon.ico. As a last resort Google's public favicon service is asked. Logos are saved in
``data/logos`` so each is downloaded once; the browser only ever loads them from this server.
"""

from __future__ import annotations

import re
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import httpx

from app import config
from app.jobs.http import check_public_url, make_client

MAX_ICON_BYTES = 1_000_000
RETRY_MISSING_AFTER = 3 * 24 * 3600  # seconds before trying again for a site with no usable icon
GOOD_ENOUGH = 120  # px: stop looking once an icon this large is found

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def logos_dir() -> Path:
    d = config.DATA_DIR / "logos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def clean_domain(value: str | None) -> str | None:
    """'https://www.Groww.in/careers' -> 'groww.in'."""
    if not value:
        return None
    host = re.sub(r"^[a-z]+://", "", value.strip().lower()).split("/")[0].split(":")[0]
    host = re.sub(r"^(www\d?|careers?|jobs?|apply|join)\.", "", host)
    return host if re.fullmatch(r"[a-z0-9\-]+(\.[a-z0-9\-]+)+", host) else None


class _IconLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.icons: list[tuple[int, str]] = []  # (declared size, href)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "link":
            return
        a = {k: (v or "") for k, v in attrs}
        rel = a.get("rel", "").lower()
        href = a.get("href", "")
        if not href or "icon" not in rel or "mask-icon" in rel:
            return
        sizes = [int(n) for n in re.findall(r"(\d+)x\d+", a.get("sizes", ""))]
        # SVG icons rank below a large app icon: some use CSS/masks that do not render outside a browser
        size = max(sizes) if sizes else (180 if "apple-touch-icon" in rel else 100 if href.lower().endswith(".svg") else 32)
        self.icons.append((size, href))


def _visible_on_white(pix: object) -> bool:
    """False for icons that would be invisible on a white card (e.g. a white logo on a transparent background)."""
    w, h, n, alpha = pix.width, pix.height, pix.n, pix.alpha  # type: ignore[attr-defined]
    samples = pix.samples  # type: ignore[attr-defined]
    step = max(1, (w * h) // 4000)
    seen = shown = 0
    for i in range(0, w * h, step):
        px = samples[i * n : i * n + n]
        a = px[-1] if alpha else 255
        seen += 1
        if a > 40 and not all(c > 235 for c in px[: min(3, n - alpha)]):
            shown += 1
    return seen > 0 and shown / seen >= 0.02


def _ico_to_png(data: bytes) -> bytes | None:
    """PyMuPDF cannot read .ico files (many big sites only have a favicon.ico): decode the largest size with Pillow."""
    try:
        import io

        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            if img.format != "ICO":
                return None
            sizes = sorted(getattr(img, "ico", None).sizes()) if getattr(img, "ico", None) else []
            if sizes:
                img.size = sizes[-1]
            out = io.BytesIO()
            img.convert("RGBA").save(out, "PNG")
            return out.getvalue()
    except Exception:
        return None


def _to_png(data: bytes, content_type: str) -> tuple[bytes, int] | None:
    """PNG bytes and the icon's smaller side in pixels; None when the image cannot be read."""
    import pymupdf as fitz

    if data[:4] == b"\x00\x00\x01\x00":  # ICO header
        data = _ico_to_png(data) or data
    try:
        if "svg" in content_type or data.lstrip()[:5] in (b"<svg ", b"<?xml"):
            doc = fitz.open(stream=data, filetype="svg")
            page = doc[0]
            scale = 256 / max(page.rect.width, page.rect.height, 1)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True)
            return (pix.tobytes("png"), 256) if _visible_on_white(pix) else None
        pix = fitz.Pixmap(data)
        if pix.width < 8 or pix.height < 8:
            return None
        if pix.n - pix.alpha >= 4:  # CMYK -> RGB
            pix = fitz.Pixmap(fitz.csRGB, pix)
        if not _visible_on_white(pix):
            return None
        return pix.tobytes("png"), min(pix.width, pix.height)
    except Exception:
        return None


def _download(client: httpx.Client, url: str) -> tuple[bytes, str] | None:
    if url.startswith("data:"):  # icon embedded in the page
        m = re.match(r"data:(image/[\w.+-]+)?(;base64)?,(.*)$", url, re.DOTALL)
        if not m or not m.group(2):
            return None
        import base64

        try:
            data = base64.b64decode(m.group(3), validate=False)
        except ValueError:
            return None
        return (data, m.group(1) or "image/png") if 0 < len(data) <= MAX_ICON_BYTES else None
    try:
        resp = client.get(url, timeout=12.0)
    except (httpx.HTTPError, ValueError):
        return None
    ctype = resp.headers.get("content-type", "").lower()
    if resp.status_code != 200 or not resp.content or len(resp.content) > MAX_ICON_BYTES:
        return None
    if not (ctype.startswith("image/") or url.lower().endswith((".ico", ".png", ".svg"))):
        return None
    return resp.content, ctype


def find_logo(client: httpx.Client, domain: str) -> bytes | None:
    """The best icon for a website, as PNG bytes."""
    try:
        home = check_public_url(f"https://{domain}/")
    except ValueError:
        return None
    candidates: list[tuple[int, str]] = []
    try:
        resp = client.get(home, timeout=12.0, headers={"Accept": "text/html"})
        if resp.status_code == 200 and "html" in resp.headers.get("content-type", ""):
            parser = _IconLinks()
            parser.feed(resp.text[:500_000])
            base = str(resp.url)
            candidates += [(size, href if href.startswith("data:") else urljoin(base, href)) for size, href in parser.icons]
    except (httpx.HTTPError, ValueError):
        pass
    candidates.sort(key=lambda c: c[0], reverse=True)
    candidates += [(180, f"https://{domain}/apple-touch-icon.png"), (32, f"https://{domain}/favicon.ico")]
    best: tuple[int, bytes] | None = None
    tried: set[str] = set()
    for _size, url in candidates:
        if url in tried or len(tried) >= 6:
            continue
        tried.add(url)
        got = _download(client, url)
        if not got:
            continue
        png = _to_png(*got)
        if png and (best is None or png[1] > best[0]):
            best = (png[1], png[0])
            if best[0] >= GOOD_ENOUGH:
                break
    if best is None or best[0] < 48:
        got = _download(client, f"https://www.google.com/s2/favicons?domain={domain}&sz=128")
        png = _to_png(*got) if got else None
        if png and png[1] >= 32 and (best is None or png[1] > best[0]):
            best = (png[1], png[0])
    return best[1] if best else None


def get_logo(domain: str | None) -> Path | None:
    """Path of the cached PNG logo for a domain, downloading it the first time. None when there is none."""
    domain = clean_domain(domain)
    if not domain:
        return None
    folder = logos_dir()
    png, missing = folder / f"{domain}.png", folder / f"{domain}.none"
    if png.is_file():
        return png
    if missing.is_file() and time.time() - missing.stat().st_mtime < RETRY_MISSING_AFTER:
        return None
    with _locks_guard:
        lock = _locks.setdefault(domain, threading.Lock())
    with lock:
        if png.is_file():
            return png
        with make_client() as client:
            data = find_logo(client, domain)
        if data:
            png.write_bytes(data)
            missing.unlink(missing_ok=True)
            return png
        missing.write_text("no usable icon")
        return None


def warm_logo_cache(domains: list[str], workers: int = 6) -> None:
    """Download missing logos in the background (called at startup for the built-in directory)."""
    from concurrent.futures import ThreadPoolExecutor

    def one(domain: str) -> None:
        try:
            get_logo(domain)
        except Exception:  # a logo is cosmetic: never let it disturb the app
            pass

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, domains))
