"""Polite HTTP and local-file fetcher for the Job Radar state-machine pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import time
from urllib.parse import unquote, urlparse

import httpx

from app.config import settings


@dataclass
class FetchResponse:
    """Normalized response returned by Fetcher for HTTP(S) or local file URLs."""

    url: str
    final_url: str
    status_code: int
    content: bytes
    content_type: str = ""
    headers: dict[str, str] = field(default_factory=dict)
    error: str | None = None
    is_local: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None and 200 <= self.status_code < 300 and len(self.content) > 0

    @property
    def is_pdf(self) -> bool:
        stripped = self.content.lstrip()
        if stripped[:5] == b"%PDF-":
            return True
        ct = (self.content_type or "").lower()
        if "application/pdf" in ct:
            head_lower = stripped[:64].lower()
            if not (head_lower.startswith(b"<!doctype html") or head_lower.startswith(b"<html")):
                return True
        return False

    @property
    def text(self) -> str:
        if not self.content or self.is_pdf:
            return ""
        try:
            return self.content.decode("utf-8")
        except UnicodeDecodeError:
            return self.content.decode("latin-1", errors="replace")


def _resolve_local_path(url_or_path: str) -> Path | None:
    """Return a Path if url_or_path refers to a local filesystem path or file:// URI."""
    raw = (url_or_path or "").strip()
    if not raw:
        return None

    lower = raw.lower()
    if lower.startswith("http://") or lower.startswith("https://"):
        return None

    if lower.startswith("file://"):
        parsed = urlparse(raw)
        path_str = unquote(parsed.path or "")
        if parsed.netloc and parsed.netloc.lower() != "localhost":
            # Windows UNC or file://d:/...
            if len(parsed.netloc) == 2 and parsed.netloc[1] == ":":
                path_str = f"{parsed.netloc}{path_str}"
            else:
                path_str = f"//{parsed.netloc}{path_str}"
        elif len(path_str) >= 3 and path_str[0] == "/" and path_str[2] == ":":
            path_str = path_str[1:]
        return Path(path_str)

    # Strip #fragment or ?query for local Windows paths such as d:\Downloads\foo.pdf#seg=1
    base = raw.split("#", 1)[0].split("?", 1)[0]
    candidate = Path(base)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    return None


class Fetcher:
    """HTTP/local document fetcher with polite retries, redirect tracking, and test injection."""

    def __init__(
        self,
        client: httpx.Client | None = None,
        timeout_seconds: float | None = None,
        max_retries: int = 2,
        backoff_seconds: float = 0.35,
        user_agent: str | None = None,
    ) -> None:
        self._external_client = client
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.http_timeout_seconds
        )
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.user_agent = user_agent or settings.user_agent

    def fetch(self, url: str) -> FetchResponse:
        """Fetch an HTTP(S) URL or local file:// / disk path cleanly."""
        target = (url or "").strip()
        if not target:
            return FetchResponse(
                url=url,
                final_url=url,
                status_code=0,
                content=b"",
                error="Empty URL",
            )

        local_path = _resolve_local_path(target)
        if local_path is not None:
            return self._fetch_local(target, local_path)

        parsed = urlparse(target)
        if parsed.scheme.lower() not in ("http", "https"):
            return FetchResponse(
                url=target,
                final_url=target,
                status_code=0,
                content=b"",
                error=f"Unsupported URL scheme: {parsed.scheme or 'none'}",
            )

        return self._fetch_http(target)

    def _fetch_local(self, original_url: str, path: Path) -> FetchResponse:
        if not path.exists() or not path.is_file():
            return FetchResponse(
                url=original_url,
                final_url=original_url,
                status_code=404,
                content=b"",
                error=f"Local file not found: {path}",
                is_local=True,
            )
        try:
            data = path.read_bytes()
        except OSError as exc:
            return FetchResponse(
                url=original_url,
                final_url=original_url,
                status_code=500,
                content=b"",
                error=f"Failed reading local file {path}: {exc}",
                is_local=True,
            )

        suffix = path.suffix.lower()
        if suffix == ".pdf" or data.lstrip()[:5] == b"%PDF-":
            ctype = "application/pdf"
        elif suffix in (".html", ".htm"):
            ctype = "text/html; charset=utf-8"
        else:
            ctype = "text/plain; charset=utf-8"

        return FetchResponse(
            url=original_url,
            final_url=path.resolve().as_uri(),
            status_code=200,
            content=data,
            content_type=ctype,
            headers={"content-type": ctype},
            error=None,
            is_local=True,
        )

    def _fetch_http(self, url: str) -> FetchResponse:
        headers = {
            "User-Agent": self.user_agent,
            "Accept": (
                "text/html,application/xhtml+xml,application/pdf,"
                "application/xml;q=0.9,*/*;q=0.8"
            ),
            "Accept-Language": "en-IN,en-GB;q=0.9,en;q=0.8",
        }
        last_error: str | None = None
        attempts = max(1, self.max_retries + 1)

        if self._external_client is not None:
            return self._do_attempts(self._external_client, url, headers, attempts)

        with httpx.Client(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            headers=headers,
        ) as client:
            return self._do_attempts(client, url, headers, attempts)

    def _do_attempts(
        self,
        client: httpx.Client,
        url: str,
        headers: dict[str, str],
        attempts: int,
    ) -> FetchResponse:
        last_resp: FetchResponse | None = None
        for attempt in range(attempts):
            try:
                resp = client.get(url, headers=headers, follow_redirects=True)
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                ctype = hdrs.get("content-type", "")
                status = int(resp.status_code)
                err: str | None = None
                if status >= 400:
                    err = f"HTTP {status}"
                elif len(resp.content) == 0:
                    err = "Empty response body"

                result = FetchResponse(
                    url=url,
                    final_url=str(resp.url),
                    status_code=status,
                    content=resp.content,
                    content_type=ctype,
                    headers=hdrs,
                    error=err,
                    is_local=False,
                )
                # Do not retry deterministic 4xx (except 429)
                if result.ok or (400 <= status < 500 and status != 429):
                    return result
                last_resp = result
            except httpx.HTTPError as exc:
                last_resp = FetchResponse(
                    url=url,
                    final_url=url,
                    status_code=0,
                    content=b"",
                    error=f"{type(exc).__name__}: {exc}",
                    is_local=False,
                )
            except Exception as exc:  # pragma: no cover - defensive safety
                last_resp = FetchResponse(
                    url=url,
                    final_url=url,
                    status_code=0,
                    content=b"",
                    error=f"{type(exc).__name__}: {exc}",
                    is_local=False,
                )

            if attempt + 1 < attempts and self.backoff_seconds > 0:
                time.sleep(self.backoff_seconds * (attempt + 1))

        assert last_resp is not None
        return last_resp
