"""HTTP helpers for job sources: one honest user agent, retries on rate limits, and URL safety checks."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import ssl
import sys
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator
from urllib.parse import urlparse

import httpx

USER_AGENT = "JobRadar/0.1 (job search app; reads public job listings)"
TIMEOUT = httpx.Timeout(25.0, connect=10.0)


class FetchError(Exception):
    """A job source could not be read. The message is safe to show to the user.

    ``temporary`` is True when trying again later may work (no answer, a timeout, a busy or failing
    server); False when the site answered with a refusal or a missing page."""

    def __init__(self, message: str = "", *, temporary: bool = False) -> None:
        super().__init__(message)
        self.temporary = temporary


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        timeout=TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9, */*;q=0.5"},
        transport=transport,
    )


def _env_number(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


# Politeness per site, shared by every thread: many companies use the same hiring platform (all Greenhouse
# boards are one site), so a search that reads companies in parallel must still treat each site gently.
PER_SITE_LIMIT = max(1, int(_env_number("JOB_RADAR_PER_SITE_LIMIT", 2)))  # requests open at once to one site
# pause between two requests to one site; none under pytest, where every "site" is a fake transport
SITE_GAP_S = 0.0 if "pytest" in sys.modules else _env_number("JOB_RADAR_SITE_GAP_S", 0.3)
BUSY_PAUSE_MAX_S = 30.0  # longest a site's "busy, retry after" is honoured for every thread

_TWO_PART_SUFFIXES = {"co", "com", "gov", "ac", "nic", "org", "net", "edu", "res", "ernet"}


def site_of(url: str) -> str:
    """The site a URL belongs to: its registered domain (tenant.wd5.myworkdayjobs.com → myworkdayjobs.com,
    www.iitb.ac.in → iitb.ac.in), so sub-domains on the same servers share one limit."""
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    parts = host.split(".")
    if len(parts) <= 2 or _is_ip(host):
        return host
    if len(parts[-1]) == 2 and parts[-2] in _TWO_PART_SUFFIXES:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class _SiteGate:
    """At most PER_SITE_LIMIT requests at once to one site, SITE_GAP_S apart, and a shared pause when the
    site says it is busy."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._slots: dict[str, threading.BoundedSemaphore] = {}
        self._next_start: dict[str, float] = {}

    def _slot(self, site: str) -> threading.BoundedSemaphore:
        with self._lock:
            sem = self._slots.get(site)
            if sem is None:
                sem = self._slots[site] = threading.BoundedSemaphore(PER_SITE_LIMIT)
            return sem

    def _wait_turn(self, site: str) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_start.get(site, 0.0))
            self._next_start[site] = start + SITE_GAP_S
        if start > now:
            time.sleep(start - now)

    def pause(self, site: str, seconds: float) -> None:
        """The site asked us to slow down: no thread starts a request to it for this long."""
        with self._lock:
            until = time.monotonic() + min(max(seconds, 0.0), BUSY_PAUSE_MAX_S)
            self._next_start[site] = max(self._next_start.get(site, 0.0), until)

    @contextmanager
    def turn(self, url: str) -> Iterator[None]:
        site = site_of(url)
        sem = self._slot(site)
        with sem:
            self._wait_turn(site)
            yield


site_gate = _SiteGate()


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("Retry-After", "")
    try:
        return float(value)
    except ValueError:
        return None


def request(client: httpx.Client, method: str, url: str, *, retries: int = 2, **kwargs: Any) -> httpx.Response:
    """Send a request, waiting and retrying when the site says it is busy (429) or has a server error.

    Every request waits its turn for the site (see ``_SiteGate``), so parallel searches stay polite."""
    last: str = ""
    for attempt in range(retries + 1):
        try:
            with site_gate.turn(url):
                resp = client.request(method, url, **kwargs)
        except httpx.TimeoutException:
            last = "The site took too long to answer."
        except httpx.HTTPError as exc:
            last = f"Could not connect ({type(exc).__name__})."
        else:
            if resp.status_code == 429 or resp.status_code >= 500:
                if resp.status_code == 429:
                    site_gate.pause(site_of(url), _retry_after(resp) or min(2.0 * 2**attempt, 8.0))
                last = "The site is busy right now." if resp.status_code == 429 else f"The site returned an error ({resp.status_code})."
            elif resp.status_code == 404:
                raise FetchError("This job board was not found. Check the careers page link.")
            elif resp.status_code in (401, 403):
                raise FetchError("This site does not allow automated access to its job list.")
            elif resp.status_code >= 400:
                raise FetchError(f"The site returned an error ({resp.status_code}).")
            else:
                return resp
        if attempt < retries:
            time.sleep(min(2.0 * 2**attempt, 8.0))
    raise FetchError(last or "The site could not be reached.", temporary=True)


def _lenient_ssl_context() -> ssl.SSLContext:
    """TLS settings for older government sites: an incomplete certificate chain or legacy renegotiation.

    Used only to *read* public notices after the normal, strict connection failed; nothing is sent.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    try:
        ctx.set_ciphers("DEFAULT@SECLEVEL=1")
    except ssl.SSLError:
        pass
    return ctx


def get_public_document(client: httpx.Client, url: str, *, retries: int = 1) -> tuple[httpx.Response, bool]:
    """GET a public page or PDF. Returns (response, strict) where ``strict`` is False when the site's
    security certificate could not be checked (many government sites serve an incomplete chain)."""
    try:
        return request(client, "GET", url, retries=retries), True
    except FetchError as exc:
        if "connect" not in str(exc).lower():
            raise
    # the strict connection failed: try once more without checking the certificate (read-only)
    with httpx.Client(timeout=TIMEOUT, follow_redirects=True, verify=_lenient_ssl_context(),
                      headers={"User-Agent": USER_AGENT}) as lenient:
        return request(lenient, "GET", url, retries=0), False


def get_json(client: httpx.Client, url: str, **kwargs: Any) -> Any:
    resp = request(client, "GET", url, **kwargs)
    try:
        return resp.json()
    except ValueError as exc:
        raise FetchError("The site did not return job data.") from exc


def post_json(client: httpx.Client, url: str, body: Any, **kwargs: Any) -> Any:
    resp = request(client, "POST", url, json=body, **kwargs)
    try:
        return resp.json()
    except ValueError as exc:
        raise FetchError("The site did not return job data.") from exc


def _resolve(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def check_public_url(url: str) -> str:
    """Return the URL if it is an http(s) address on the public internet; raise ValueError otherwise.

    Custom careers pages are user-supplied, so local and private network addresses are refused.
    """
    url = url.strip()
    if "://" in url and not url.lower().startswith(("http://", "https://")):
        raise ValueError("Please enter a web address starting with https://.")
    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Please enter a full web address, like https://careers.example.com.")
    host = parsed.hostname
    if host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError("That address is not a public website.")
    try:
        addresses = [host] if _is_ip(host) else _resolve(host)
    except OSError as exc:
        raise ValueError("That website could not be found. Check the address.") from exc
    for addr in addresses:
        ip = ipaddress.ip_address(addr.split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise ValueError("That address is not a public website.")
    return url


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _robots_allow(text: str, url: str, agent: str = "jobradar") -> bool:
    """robots.txt as the standard (RFC 9309) defines it: the rules of our own group, else of "*"; of the rules
    that match the address the longest one wins, and Allow wins a tie. (Python's ``RobotFileParser`` takes the
    first match in file order and mangles "Disallow: /?", which wrongly blocked sites such as google.com and
    microsoft.com.)"""
    parsed = urlparse(url)
    target = (parsed.path or "/") + (("?" + parsed.query) if parsed.query else "")
    groups: list[tuple[list[str], list[tuple[bool, str]]]] = []
    agents: list[str] = []
    in_rules = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        field, _, value = line.partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value.lower())
            if not groups or groups[-1][0] is not agents:
                groups.append((agents, []))
        elif field in ("allow", "disallow") and groups:
            in_rules = True
            if value:  # an empty Disallow allows everything
                groups[-1][1].append((field == "allow", value))
    own = [r for names, rules in groups if agent in names for r in rules]
    rules = own or [r for names, rs in groups if "*" in names for r in rs]
    best_len, allowed = -1, True
    for allow, pattern in rules:
        anchored = pattern.endswith("$")
        body = pattern[:-1] if anchored else pattern
        regex = "^" + ".*".join(re.escape(part) for part in body.split("*")) + ("$" if anchored else "")
        try:
            hit = re.match(regex, target) is not None
        except re.error:
            continue
        length = len(pattern)
        if hit and (length > best_len or (length == best_len and allow)):
            best_len, allowed = length, allow
    return allowed


_ROBOTS_TTL_S = 0.0 if "pytest" in sys.modules else 900.0
_robots_cache: dict[str, tuple[float, str | None]] = {}  # robots.txt address -> (when read, text or None)


def _robots_text(client: httpx.Client, url: str) -> str | None:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    hit = _robots_cache.get(robots_url)
    if hit and time.monotonic() - hit[0] < _ROBOTS_TTL_S:
        return hit[1]
    try:
        resp = client.get(robots_url, timeout=10.0)
        text = resp.text if resp.status_code < 400 else None
    except httpx.HTTPError:
        text = None
    _robots_cache[robots_url] = (time.monotonic(), text)
    return text


def robots_allowed(client: httpx.Client, url: str) -> bool:
    """Respect the site's robots.txt for pages we read directly (and for job APIs that have a rule)."""
    text = _robots_text(client, url)
    return True if text is None else _robots_allow(text, url)


def robots_sitemaps(client: httpx.Client, url: str) -> list[str]:
    """The sitemaps a site's robots.txt points to."""
    text = _robots_text(client, url) or ""
    return [m.strip() for m in re.findall(r"(?im)^\s*sitemap\s*:\s*(\S+)", text)]
