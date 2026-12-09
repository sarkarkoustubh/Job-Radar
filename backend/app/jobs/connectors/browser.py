"""Optional headless browser, used only for careers pages that build their job list with JavaScript.

The plain reader (``page.py``) runs first. Only when it finds no jobs is the page opened here, so that the
JavaScript runs and the finished HTML can be read the same way. This is optional:

- Playwright must be installed and its browser downloaded (``playwright install --only-shell chromium``).
- ``PLAYWRIGHT_BROWSERS_PATH`` (in ``.env``) says where the browser is, so it can live on any drive.
- Without them, or under pytest, ``render_page`` returns None and nothing else changes.

The page's robots.txt has already been honoured by the caller. The browser identifies itself with the same
honest user agent, loads no images, fonts or media, and one browser is kept running while pages are being read (and closed after a minute idle), one page at a time.
"""

from __future__ import annotations

import logging
import os
import queue
import sys
import threading
from concurrent.futures import Future
from pathlib import Path

from app.jobs.http import USER_AGENT

logger = logging.getLogger(__name__)

NAV_TIMEOUT_MS = 15_000
IDLE_MS = 5_000  # wait for the network to go quiet, at most this long
SETTLE_MS = 1_200  # then a moment more, for lists that draw a little later
IDLE_CLOSE_S = 60  # close the browser after this long without a request (frees about 150 MB)
WAIT_FOR_RESULT_S = 45

_ready: bool | None = None
_jobs: queue.Queue[tuple[str, Future]] = queue.Queue()
_worker: threading.Thread | None = None
_worker_lock = threading.Lock()


def available() -> bool:
    """True when Playwright and a browser are installed (checked once)."""
    global _ready
    if "pytest" in sys.modules:
        return False
    if _ready is None:
        try:
            import playwright.sync_api  # noqa: F401
        except ImportError:
            _ready = False
        else:
            path = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
            _ready = bool(path) and Path(path).is_dir() and any(Path(path).glob("chromium*"))
        if not _ready:
            logger.info("Headless browser not set up; JavaScript-only careers pages stay unreadable.")
    return _ready


def _temp_dir() -> str | None:
    """Keep the browser's temporary files next to the browser (not on the system drive)."""
    base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    tmp = Path(base).parent / "tmp" if base else None
    return str(tmp) if tmp and tmp.is_dir() else None


def _read(browser: object, url: str) -> tuple[str, str] | None:
    from playwright.sync_api import Error as PlaywrightError

    ctx = browser.new_context(user_agent=USER_AGENT)  # type: ignore[attr-defined]
    try:
        ctx.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "font", "media", "stylesheet") else r.continue_())
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        try:
            page.wait_for_load_state("networkidle", timeout=IDLE_MS)
        except PlaywrightError:
            pass  # some pages never go quiet; read what is there
        page.wait_for_timeout(SETTLE_MS)
        return page.url, page.content()[:3_000_000]
    finally:
        ctx.close()


def _run() -> None:
    """The one thread that owns the browser (Playwright's sync API must stay on the thread that started it)."""
    global _worker
    from playwright.sync_api import sync_playwright

    env = dict(os.environ)
    if (tmp := _temp_dir()):
        env["TEMP"] = env["TMP"] = tmp
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, env=env)
            try:
                while True:
                    try:
                        url, fut = _jobs.get(timeout=IDLE_CLOSE_S)
                    except queue.Empty:
                        with _worker_lock:
                            if _jobs.empty():
                                _worker = None
                                return
                        continue
                    try:
                        fut.set_result(_read(browser, url))
                    except Exception as exc:  # a page problem must never break the search
                        logger.info("Headless browser could not read %s: %s", url, type(exc).__name__)
                        fut.set_result(None)
            finally:
                browser.close()
    except Exception as exc:
        logger.info("Headless browser could not start: %s", type(exc).__name__)
        with _worker_lock:
            _worker = None
        while not _jobs.empty():  # nobody is going to read these
            try:
                _jobs.get_nowait()[1].set_result(None)
            except (queue.Empty, Exception):
                break


def render_page(url: str) -> tuple[str, str] | None:
    """(final URL, HTML after JavaScript ran) for a public page; None when the browser is unavailable or fails."""
    global _worker
    if not available():
        return None
    fut: Future = Future()
    with _worker_lock:
        _jobs.put((url, fut))
        if _worker is None:
            _worker = threading.Thread(target=_run, daemon=True, name="headless-browser")
            _worker.start()
    try:
        return fut.result(timeout=WAIT_FOR_RESULT_S)
    except Exception:
        return None
