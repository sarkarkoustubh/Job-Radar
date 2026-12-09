"""Optional headless browser, used only for careers pages that build their job list with JavaScript.

The plain reader (``page.py``) runs first. Only when it finds no jobs is the page opened here, so that the
JavaScript runs and the finished HTML can be read the same way. This is optional:

- Playwright must be installed and its browser downloaded (``playwright install --only-shell chromium``).
- ``PLAYWRIGHT_BROWSERS_PATH`` (in ``.env``) says where the browser is, so it can live on any drive.
- Without them, or under pytest, ``render_page`` returns None and nothing else changes.

The page's robots.txt has already been honoured by the caller. The browser identifies itself with the same
honest user agent, loads no images, fonts or media, and a few browsers are kept running while pages are being read (and closed after a minute idle).

Besides the page's HTML, the addresses the page requested are returned: a JavaScript careers site usually loads its
jobs from a hiring platform (Greenhouse, Workday, ...), and those addresses name it.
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
IDLE_CLOSE_S = 60  # close a browser after this long without a request (frees about 150 MB)
WAIT_FOR_RESULT_S = 90
WORKERS = 3  # browsers running at once

Rendered = tuple[str, str, list[str]]  # final address, HTML after JavaScript ran, addresses the page requested

_ready: bool | None = None
_jobs: queue.Queue[tuple[str, Future]] = queue.Queue()
_workers: list[threading.Thread] = []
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


def _read(browser: object, url: str) -> Rendered | None:
    from playwright.sync_api import Error as PlaywrightError

    ctx = browser.new_context(user_agent=USER_AGENT)  # type: ignore[attr-defined]
    requested: list[str] = []
    try:
        ctx.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "font", "media", "stylesheet") else r.continue_())
        page = ctx.new_page()
        page.on("request", lambda r: requested.append(r.url) if len(requested) < 600 else None)
        page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
        try:
            page.wait_for_load_state("networkidle", timeout=IDLE_MS)
        except PlaywrightError:
            pass  # some pages never go quiet; read what is there
        page.wait_for_timeout(SETTLE_MS)
        return page.url, page.content()[:3_000_000], requested
    finally:
        ctx.close()


def _run() -> None:
    """A thread that owns one browser (Playwright's sync API must stay on the thread that started it)."""
    from playwright.sync_api import sync_playwright

    env = dict(os.environ)
    if (tmp := _temp_dir()):
        env["TEMP"] = env["TMP"] = tmp
    me = threading.current_thread()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, env=env)
            try:
                while True:
                    try:
                        url, fut = _jobs.get(timeout=IDLE_CLOSE_S)
                    except queue.Empty:
                        return
                    try:
                        fut.set_result(_read(browser, url))
                    except Exception as exc:  # a page problem must never break the search
                        logger.info("Headless browser could not read %s: %s", url, type(exc).__name__)
                        fut.set_result(None)
            finally:
                browser.close()
    except Exception as exc:
        logger.info("Headless browser could not start: %s", type(exc).__name__)
        while not _jobs.empty():  # nobody is going to read these
            try:
                _jobs.get_nowait()[1].set_result(None)
            except Exception:
                break
    finally:
        with _worker_lock:
            if me in _workers:
                _workers.remove(me)


def render_page(url: str) -> Rendered | None:
    """The page after its JavaScript ran, or None when the browser is unavailable or fails."""
    if not available():
        return None
    fut: Future = Future()
    with _worker_lock:
        _jobs.put((url, fut))
        while len(_workers) < min(WORKERS, _jobs.qsize() + len(_workers)):
            t = threading.Thread(target=_run, daemon=True, name="headless-browser")
            _workers.append(t)
            t.start()
    try:
        return fut.result(timeout=WAIT_FOR_RESULT_S)
    except Exception:
        return None
