"""HTTP helpers for job sources: one honest user agent, retries on rate limits, and URL safety checks."""

from __future__ import annotations

import ipaddress
import socket
import ssl
import time
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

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


def request(client: httpx.Client, method: str, url: str, *, retries: int = 2, **kwargs: Any) -> httpx.Response:
    """Send a request, waiting and retrying when the site says it is busy (429) or has a server error."""
    last: str = ""
    for attempt in range(retries + 1):
        try:
            resp = client.request(method, url, **kwargs)
        except httpx.TimeoutException:
            last = "The site took too long to answer."
        except httpx.HTTPError as exc:
            last = f"Could not connect ({type(exc).__name__})."
        else:
            if resp.status_code == 429 or resp.status_code >= 500:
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


def robots_allowed(client: httpx.Client, url: str) -> bool:
    """Respect the site's robots.txt for pages we read directly (not for public job APIs)."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        resp = client.get(robots_url, timeout=10.0)
    except httpx.HTTPError:
        return True
    if resp.status_code >= 400:
        return True
    parser = RobotFileParser()
    # Python's parser drops the "?" of "Disallow: /?" (a rule for URLs that start with /?) and reads it as
    # "Disallow: /", which would block a whole site such as google.com. Leave those rules out.
    lines = [ln for ln in resp.text.splitlines() if ln.strip().lower().replace(" ", "") not in ("disallow:/?", "allow:/?")]
    parser.parse(lines)
    return parser.can_fetch(USER_AGENT, url)
