"""BaseConnector: the interface every site connector implements, plus polite fetching (allow-list, robots.txt, throttle)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
import re
import time
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import httpx

from app.config import settings
from app.connectors.parsing import clean_html_text, detect_anti_bot, parse_rss_feed, parse_sitemap_xml
from app.connectors.urls import (
    canonicalize_url,
    DomainNotAllowedError,
    is_host_exact_allowed,
    is_official_domain,
    NON_OFFICIAL_HOSTS,
    normalize_host,
    strip_www,
)
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting
from app.utils.dates import parse_date_flexible

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


_PLAIN_URL_RE = re.compile(r"(?:https?://|www\.)[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+", re.I)


class BaseConnector(ABC):
    """Abstract base class for all Job Radar website and local PDF connectors."""

    source_key: str = ""
    source_name: str = ""
    base_url: str = ""
    default_allowed_domains: tuple[str, ...] = ()

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.config: dict[str, Any] = dict(config or {})
        self.source_key = str(self.config.get("source_key") or self.source_key)
        self.source_name = str(self.config.get("source_name") or self.source_name or self.source_key)
        self.base_url = str(self.config.get("base_url") or self.base_url)

        configured_domains = self.config.get("allowed_domains")
        if configured_domains is not None and len(configured_domains) > 0:
            self.allowed_domains: set[str] = {
                str(d).lower().strip(".") for d in configured_domains if str(d).strip()
            }
        else:
            self.allowed_domains = {d.lower().strip(".") for d in self.default_allowed_domains if d}
            if not self.allowed_domains and self.base_url:
                host = normalize_host(self.base_url)
                if host:
                    self.allowed_domains.add(host)
                    bare = strip_www(host)
                    self.allowed_domains.add(bare)
                    if bare not in ("localhost", "127.0.0.1"):
                        self.allowed_domains.add(f"www.{bare}")

        self.min_delay_seconds: float = float(
            self.config.get("rate_limit_delay_seconds", settings.rate_limit_delay_seconds)
        )
        self.timeout_seconds: float = float(
            self.config.get("http_timeout_seconds", settings.http_timeout_seconds)
        )
        self.respect_robots: bool = bool(self.config.get("respect_robots", True))
        self.user_agent: str = str(self.config.get("user_agent") or BROWSER_USER_AGENT)

        self._external_client = http_client is not None
        self._client: httpx.Client = http_client or httpx.Client(
            follow_redirects=True,
            timeout=self.timeout_seconds,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        self._last_request_ts: float = 0.0
        self._robots_cache: dict[str, RobotFileParser | None] = {}

    def close(self) -> None:
        if not self._external_client:
            self._client.close()

    def __enter__(self) -> BaseConnector:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Domain allowlist, rate-limiting, robots.txt, and polite HTTP GET
    # ------------------------------------------------------------------

    def is_url_allowed(self, url: str) -> bool:
        """Strictly verify URL hostname is in this connector's allowed_domains."""
        return is_host_exact_allowed(url, self.allowed_domains)

    def validate_url(self, url: str) -> str:
        """Validate URL against strict domain allowlist; raises DomainNotAllowedError if disallowed."""
        if not self.is_url_allowed(url):
            raise DomainNotAllowedError(
                f"URL '{url}' rejected by strict allowlist for source '{self.source_key}' "
                f"(allowed: {sorted(self.allowed_domains)})"
            )
        return url

    def _throttle(self) -> None:
        if self.min_delay_seconds <= 0:
            return
        now = time.monotonic()
        elapsed = now - self._last_request_ts
        if self._last_request_ts > 0 and elapsed < self.min_delay_seconds:
            time.sleep(self.min_delay_seconds - elapsed)
        self._last_request_ts = time.monotonic()

    def is_robots_allowed(self, url: str) -> bool:
        """Check robots.txt for the target URL origin (cached per origin)."""
        if not self.respect_robots:
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots_cache:
            robots_url = f"{origin}/robots.txt"
            parser: RobotFileParser | None = None
            try:
                resp = self._client.get(robots_url, timeout=min(self.timeout_seconds, 10.0))
                if resp.status_code == 200 and resp.text:
                    rp = RobotFileParser()
                    rp.set_url(robots_url)
                    rp.parse(resp.text.splitlines())
                    parser = rp
            except Exception:
                parser = None
            self._robots_cache[origin] = parser

        rp = self._robots_cache[origin]
        if rp is None:
            return True
        return rp.can_fetch(self.user_agent, url) and rp.can_fetch("*", url)

    def fetch_url(
        self,
        url: str,
        *,
        enforce_allowlist: bool = True,
        check_robots: bool = True,
        params: dict[str, Any] | None = None,
    ) -> tuple[httpx.Response | None, str | None]:
        """Perform a polite, allowlist-checked, robots-checked HTTP GET.

        Returns `(response, error_message)`. Never suppresses or bypasses errors.
        """
        if enforce_allowlist:
            try:
                self.validate_url(url)
            except DomainNotAllowedError as exc:
                return None, str(exc)

        if check_robots and not self.is_robots_allowed(url):
            return None, f"Disallowed by robots.txt: {url}"

        self._throttle()
        try:
            resp = self._client.get(url, params=params)
        except httpx.HTTPError as exc:
            return None, f"HTTP request failed for {url}: {type(exc).__name__}: {exc}"
        except Exception as exc:
            return None, f"Unexpected fetch error for {url}: {type(exc).__name__}: {exc}"

        # Verify redirect target did not escape the strict domain allowlist
        final_url = str(resp.url)
        if enforce_allowlist and not self.is_url_allowed(final_url):
            return None, (
                f"Redirect target '{final_url}' escaped strict allowlist for '{self.source_key}'"
            )

        anti_bot_err = detect_anti_bot(resp.status_code, resp.headers, resp.text)
        if anti_bot_err:
            return resp, f"{anti_bot_err} at {final_url}"

        if resp.status_code >= 400:
            return resp, f"HTTP {resp.status_code} for {final_url}"

        return resp, None

    # ------------------------------------------------------------------
    # Official link extraction from a listing detail page
    # ------------------------------------------------------------------

    def extract_candidate_official_links(self, listing_html: str, listing_url: str) -> list[str]:
        """Extract ranked candidate official notification URLs from a listing page HTML."""
        if not listing_html:
            return []

        listing_host = strip_www(normalize_host(listing_url))
        soup = BeautifulSoup(listing_html, "lxml")

        scored: dict[str, int] = {}

        def _consider(raw_href: str, anchor_text: str = "", context_text: str = "") -> None:
            href = (raw_href or "").strip()
            if not href or href.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
                return
            if href.lower().startswith("www."):
                href = f"https://{href}"
            full_url = urljoin(listing_url, href)
            parsed = urlparse(full_url)
            if parsed.scheme.lower() not in ("http", "https"):
                return
            norm_url = parsed._replace(fragment="").geturl()
            host = strip_www(parsed.hostname or "")
            if not host:
                return

            # Skip same aggregator domain (including subdomains like slate.freejobalert.com)
            if listing_host and (host == listing_host or host.endswith(f".{listing_host}")):
                return
            for blocked in NON_OFFICIAL_HOSTS:
                if host == blocked or host.endswith(f".{blocked}"):
                    return

            official = is_official_domain(norm_url)
            url_l = norm_url.lower()
            ctx_l = f"{anchor_text} {context_text}".lower()
            is_pdf = ".pdf" in (parsed.path or "").lower() or ".pdf" in (parsed.query or "").lower()

            # Accept if official domain OR explicitly labeled official/notification PDF
            if not official and not (
                is_pdf
                and any(
                    k in ctx_l or k in url_l
                    for k in ("notification", "advertisement", "advt", "official", "recruit", "vacancy")
                )
            ):
                return

            score = 0
            if official:
                score += 60
            if is_pdf:
                score += 100
            if any(
                k in ctx_l
                for k in ("notification", "advertisement", "advt", "official pdf", "download pdf", "detailed")
            ):
                score += 55
            if any(k in ctx_l for k in ("official website", "official link", "apply online", "recruitment")):
                score += 25
            if any(tok in url_l for tok in ("advt", "advert", "notif", "recruit", "vacancy", "career", "notice")):
                score += 30
            if any(neg in url_l or neg in ctx_l for neg in ("admit", "answer-key", "syllabus", "tender", "rti")):
                score -= 70

            prev = scored.get(norm_url)
            if prev is None or score > prev:
                scored[norm_url] = score

        for a_tag in soup.find_all("a", href=True):
            href = str(a_tag.get("href", ""))
            anchor = a_tag.get_text(" ", strip=True)
            parent = a_tag.find_parent(["tr", "li", "p", "div"])
            ctx = parent.get_text(" ", strip=True)[:220] if parent else ""
            _consider(href, anchor, ctx)

        # Also check plain-text printed official URLs in body text
        body_text = soup.get_text(" ", strip=True)
        for m in _PLAIN_URL_RE.findall(body_text):
            _consider(m.rstrip(".,;:!?)"), "plain_text_url", "")

        return [url for url, _ in sorted(scored.items(), key=lambda kv: kv[1], reverse=True)]

    # ------------------------------------------------------------------
    # Shared WordPress REST API date-bounded enumerator
    # ------------------------------------------------------------------

    def _enumerate_wp_json(
        self,
        endpoint_url: str,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
        per_page: int = 100,
        extract_direct_link: bool = True,
        cross_check_urls: list[tuple[str, str]] | None = None,
    ) -> ConnectorEnumerationResult:
        """Walk a WordPress REST API endpoint newest-to-oldest until `date < date_from`."""
        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None
        boundary_reached = False
        stop_reason = "not_started"
        total_pages_header: int | None = None

        for page in range(1, max_pages + 1):
            resp, err = self.fetch_url(
                endpoint_url,
                params={"per_page": per_page, "page": page, "orderby": "date", "order": "desc"},
            )
            if err is not None or resp is None:
                # WordPress returns HTTP 400 rest_post_invalid_page_number past last page
                if resp is not None and resp.status_code == 400 and "rest_post_invalid_page_number" in resp.text:
                    boundary_reached = len(page_gaps) == 0
                    stop_reason = f"exhausted_all_pages_before_page_{page}"
                    break
                page_gaps.append(page)
                errors.append(f"Page {page}: {err}")
                if page == 1:
                    stop_reason = f"page_1_failed: {err}"
                    break
                continue

            pages_walked += 1
            if "x-wp-totalpages" in {k.lower() for k in resp.headers.keys()}:
                try:
                    total_pages_header = int(resp.headers.get("X-WP-TotalPages", "0"))
                except ValueError:
                    total_pages_header = None

            try:
                posts = resp.json()
            except ValueError as exc:
                page_gaps.append(page)
                errors.append(f"Page {page}: invalid JSON ({exc})")
                continue

            if not isinstance(posts, list) or len(posts) == 0:
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"empty_page_{page}"
                break

            for post in posts:
                if not isinstance(post, dict):
                    continue
                link = str(post.get("link") or "").strip()
                if not link or not self.is_url_allowed(link):
                    continue
                title_obj = post.get("title")
                title_raw = title_obj.get("rendered", "") if isinstance(title_obj, dict) else str(title_obj or "")
                title = clean_html_text(title_raw)
                if not title:
                    continue

                item_date = parse_date_flexible(post.get("date")) or parse_date_flexible(post.get("date_gmt"))
                if item_date:
                    if newest_seen is None or item_date > newest_seen:
                        newest_seen = item_date
                    if oldest_seen is None or item_date < oldest_seen:
                        oldest_seen = item_date

                if item_date and item_date < date_from:
                    boundary_reached = True
                    stop_reason = f"reached_date_boundary_on_page_{page} (item_date={item_date} < {date_from})"
                    continue

                if item_date and item_date > date_to:
                    continue

                content_obj = post.get("content")
                content_html = content_obj.get("rendered", "") if isinstance(content_obj, dict) else ""
                excerpt_obj = post.get("excerpt")
                excerpt_html = excerpt_obj.get("rendered", "") if isinstance(excerpt_obj, dict) else ""
                snippet = clean_html_text(excerpt_html or content_html)[:600]

                direct_official: str | None = None
                if extract_direct_link and content_html:
                    cands = self.extract_candidate_official_links(content_html, link)
                    if cands:
                        direct_official = cands[0]

                ckey = canonicalize_url(link)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = Sighting(
                        source_key=self.source_key,
                        source_name=self.source_name,
                        listing_url=link,
                        title=title,
                        listed_date=item_date,
                        page_number=page,
                        raw_snippet=snippet,
                        direct_official_url=direct_official,
                    )

            if boundary_reached:
                break
            if total_pages_header is not None and page >= total_pages_header:
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"reached_last_wp_page_{page}_of_{total_pages_header}"
                break
            if len(posts) < per_page:
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"short_page_{page}_end_of_archive"
                break
        else:
            stop_reason = f"max_pages_reached ({max_pages}) without seeing item older than {date_from}"

        # Optional secondary cross-check (RSS / XML sitemap)
        cross_checked_labels: list[str] = []
        for kind, url in cross_check_urls or []:
            xresp, xerr = self.fetch_url(url)
            if xerr or xresp is None:
                continue
            cross_checked_labels.append(url)
            if kind == "rss":
                xsightings = parse_rss_feed(xresp.text, self.source_key, self.source_name, self.allowed_domains)
            else:
                xsightings = parse_sitemap_xml(xresp.text, self.source_key, self.source_name, self.allowed_domains)
            for s in xsightings:
                if s.listed_date and (s.listed_date < date_from or s.listed_date > date_to):
                    continue
                ckey = canonicalize_url(s.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = s

        proof = BoundaryProof(
            reached=boundary_reached and len(page_gaps) == 0,
            stop_reason=stop_reason,
            last_page=pages_walked,
            oldest_item_date=oldest_seen,
            newest_item_date=newest_seen,
            cross_checked_source=", ".join(cross_checked_labels) if cross_checked_labels else None,
            page_gaps=page_gaps,
        )
        return ConnectorEnumerationResult(
            source_key=self.source_key,
            pages_walked=pages_walked,
            sightings=list(sightings_by_url.values()),
            boundary_proof=proof,
            errors=errors,
        )

    @abstractmethod
    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        """Enumerate every listing in `[date_from, date_to]` with boundary proof."""
