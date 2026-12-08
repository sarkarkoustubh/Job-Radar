"""Config-driven CSS-selector website connector ("Add Website" without coding)."""

from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import httpx

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text, parse_rss_feed
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url, normalize_host, strip_www
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting


def _extract_items_from_html(
    html: str,
    page_url: str,
    config: dict[str, Any],
    source_key: str,
    source_name: str,
    page_number: int,
    allowed_domains: set[str],
) -> tuple[list[Sighting], str | None, list[str]]:
    """Extract Sighting items and optional next-page URL from listing HTML using CSS selectors."""
    soup = BeautifulSoup(html, "lxml")
    warnings: list[str] = []

    item_selector = str(config.get("item_selector") or "").strip()
    title_selector = str(config.get("title_selector") or "").strip()
    link_selector = str(config.get("link_selector") or "").strip()
    date_selector = str(config.get("date_selector") or "").strip()
    date_format = str(config.get("date_format") or "").strip() or None
    next_page_selector = str(config.get("next_page_selector") or "").strip()

    containers = []
    if item_selector:
        containers = soup.select(item_selector)
        if not containers:
            warnings.append(f"item_selector '{item_selector}' matched 0 elements on page {page_number}")
    else:
        # Sensible automatic fallback when user leaves item_selector blank
        for auto_sel in ("article", "tr", "li"):
            cand = [el for el in soup.select(auto_sel) if el.find("a", href=True)]
            if len(cand) >= 3:
                containers = cand
                warnings.append(f"No item_selector configured; auto-detected '{auto_sel}' ({len(cand)} items)")
                break

    sightings: list[Sighting] = []
    seen_urls: set[str] = set()

    for container in containers:
        # Locate link element
        link_el = None
        if link_selector:
            link_el = container.select_one(link_selector)
        if link_el is None:
            if container.name == "a" and container.get("href"):
                link_el = container
            else:
                link_el = container.find("a", href=True)

        if link_el is None or not link_el.get("href"):
            continue

        raw_href = str(link_el.get("href", "")).strip()
        if not raw_href or raw_href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full_url = urljoin(page_url, raw_href)

        # Enforce allowed domains on discovered links when configured
        if allowed_domains:
            host = normalize_host(full_url)
            if host not in allowed_domains:
                continue

        # Locate title text
        title = ""
        if title_selector:
            title_el = container.select_one(title_selector)
            if title_el is not None:
                title = clean_html_text(title_el.get_text(" ", strip=True))
        if not title:
            title = clean_html_text(link_el.get_text(" ", strip=True))
        if not title:
            title = clean_html_text(str(link_el.get("title") or ""))
        if not title or len(title) < 3:
            continue

        # Locate date
        listed_date: date | None = None
        if date_selector:
            date_el = container.select_one(date_selector)
            if date_el is not None:
                raw_date = str(date_el.get("datetime") or date_el.get_text(" ", strip=True))
                listed_date = parse_date_flexible(raw_date, explicit_format=date_format)
        else:
            time_el = container.find("time")
            if time_el is not None:
                listed_date = parse_date_flexible(
                    str(time_el.get("datetime") or time_el.get_text(" ", strip=True)),
                    explicit_format=date_format,
                )
            if listed_date is None:
                listed_date = parse_date_flexible(container.get_text(" ", strip=True), explicit_format=date_format)

        if listed_date is None:
            listed_date = parse_date_flexible(full_url)

        snippet = clean_html_text(container.get_text(" ", strip=True))[:500]
        ckey = canonicalize_url(full_url)
        if ckey in seen_urls:
            continue
        seen_urls.add(ckey)

        sightings.append(
            Sighting(
                source_key=source_key,
                source_name=source_name,
                listing_url=full_url,
                title=title,
                listed_date=listed_date,
                page_number=page_number,
                raw_snippet=snippet,
            )
        )

    # Next page URL
    next_page_url: str | None = None
    if next_page_selector:
        next_el = soup.select_one(next_page_selector)
        if next_el is not None and next_el.get("href"):
            next_page_url = urljoin(page_url, str(next_el.get("href")).strip())
    else:
        rel_next = soup.find("a", rel=lambda v: v and "next" in (v if isinstance(v, list) else [v]))
        if rel_next is not None and rel_next.get("href"):
            next_page_url = urljoin(page_url, str(rel_next.get("href")).strip())

    return sightings, next_page_url, warnings


@register_connector("generic_config")
class GenericConfigConnector(BaseConnector):
    """Config-driven CSS-selector connector for user-added recruitment websites."""

    source_key = "generic_config"
    source_name = "Custom Website"

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        cfg = dict(config or {})
        listing_url = str(cfg.get("listing_url") or cfg.get("base_url") or "").strip()
        if listing_url and not cfg.get("base_url"):
            parsed = urlparse(listing_url)
            cfg["base_url"] = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else listing_url

        if not cfg.get("allowed_domains") and listing_url:
            host = normalize_host(listing_url)
            if host:
                domains = [host]
                bare = strip_www(host)
                if bare and bare != host:
                    domains.append(bare)
                if bare and bare not in ("localhost", "127.0.0.1") and f"www.{bare}" not in domains:
                    domains.append(f"www.{bare}")
                cfg["allowed_domains"] = domains

        super().__init__(config=cfg, http_client=http_client)
        self.listing_url: str = listing_url

    def _page_url(self, page: int, current_next_url: str | None) -> str | None:
        if page == 1:
            return self.listing_url
        template = str(self.config.get("page_url_template") or "").strip()
        if template:
            return template.replace("{page}", str(page))
        return current_next_url

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        if not self.listing_url:
            return ConnectorEnumerationResult(
                source_key=self.source_key,
                pages_walked=0,
                sightings=[],
                boundary_proof=BoundaryProof(
                    reached=False,
                    stop_reason="missing_listing_url",
                    last_page=0,
                    page_gaps=[1],
                ),
                errors=["GenericConfigConnector requires 'listing_url' in config."],
            )

        effective_max = int(self.config.get("max_pages") or max_pages)
        effective_max = max(1, min(effective_max, max_pages))

        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None
        boundary_reached = False
        stop_reason = "not_started"

        visited_page_urls: set[str] = set()
        next_url_from_dom: str | None = None
        has_template = bool(str(self.config.get("page_url_template") or "").strip())

        for page in range(1, effective_max + 1):
            url = self._page_url(page, next_url_from_dom)
            if not url:
                boundary_reached = len(page_gaps) == 0 and pages_walked > 0
                stop_reason = f"no_next_page_after_page_{pages_walked}"
                break

            canon_page = canonicalize_url(url)
            if canon_page in visited_page_urls:
                boundary_reached = len(page_gaps) == 0 and pages_walked > 0
                stop_reason = f"pagination_loop_detected_at_page_{page}"
                break
            visited_page_urls.add(canon_page)

            resp, err = self.fetch_url(url)
            if err is not None or resp is None:
                page_gaps.append(page)
                errors.append(f"Page {page} ({url}): {err}")
                if not has_template:
                    stop_reason = f"page_{page}_failed: {err}"
                    break
                continue

            pages_walked += 1
            page_items, next_url_from_dom, _warnings = _extract_items_from_html(
                html=resp.text,
                page_url=str(resp.url),
                config=self.config,
                source_key=self.source_key,
                source_name=self.source_name,
                page_number=page,
                allowed_domains=self.allowed_domains,
            )

            if not page_items:
                boundary_reached = len(page_gaps) == 0 and (pages_walked > 1 or page == 1)
                stop_reason = f"empty_page_{page}"
                break

            new_on_page = 0
            for item in page_items:
                if item.listed_date:
                    if newest_seen is None or item.listed_date > newest_seen:
                        newest_seen = item.listed_date
                    if oldest_seen is None or item.listed_date < oldest_seen:
                        oldest_seen = item.listed_date

                    if item.listed_date < date_from:
                        boundary_reached = True
                        stop_reason = (
                            f"reached_date_boundary_on_page_{page} "
                            f"(item_date={item.listed_date} < {date_from})"
                        )
                        continue
                    if item.listed_date > date_to:
                        continue

                ckey = canonicalize_url(item.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = item
                    new_on_page += 1

            if boundary_reached:
                break

            if not has_template and not next_url_from_dom:
                boundary_reached = len(page_gaps) == 0
                stop_reason = (
                    f"exhausted_all_listing_pages (last_page={page}, no next_page link)"
                    if oldest_seen is not None
                    else f"enumerated_all_active_index_items_without_dates (last_page={page})"
                )
                break

            if page > 1 and new_on_page == 0 and not any(it.listed_date and it.listed_date > date_to for it in page_items):
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"no_new_items_on_page_{page}"
                break
        else:
            stop_reason = f"max_pages_reached ({effective_max}) without seeing item older than {date_from}"

        # Optional RSS cross-check
        cross_checked_source: str | None = None
        rss_url = str(self.config.get("rss_url") or "").strip()
        if rss_url:
            xresp, xerr = self.fetch_url(rss_url)
            if xerr:
                errors.append(f"RSS cross-check ({rss_url}): {xerr}")
            elif xresp is not None:
                cross_checked_source = rss_url
                for s in parse_rss_feed(xresp.text, self.source_key, self.source_name, self.allowed_domains):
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
            cross_checked_source=cross_checked_source,
            page_gaps=page_gaps,
        )
        return ConnectorEnumerationResult(
            source_key=self.source_key,
            pages_walked=pages_walked,
            sightings=list(sightings_by_url.values()),
            boundary_proof=proof,
            errors=errors,
        )


def test_preview(
    config_dict: dict[str, Any],
    http_client: httpx.Client | None = None,
    sample_limit: int = 10,
) -> dict[str, Any]:
    """Preview page 1 of a config-driven website for the UI 'Add Website' Test button."""
    cfg = dict(config_dict or {})
    listing_url = str(cfg.get("listing_url") or cfg.get("base_url") or "").strip()
    if not listing_url:
        return {
            "ok": False,
            "listing_url": "",
            "items_found": 0,
            "detected_dates": 0,
            "sample_items": [],
            "next_page_url": None,
            "warnings": [],
            "error": "listing_url is required",
        }

    cfg.setdefault("rate_limit_delay_seconds", 0.0)
    connector = GenericConfigConnector(config=cfg, http_client=http_client)
    try:
        resp, err = connector.fetch_url(listing_url)
        if err is not None or resp is None:
            return {
                "ok": False,
                "listing_url": listing_url,
                "items_found": 0,
                "detected_dates": 0,
                "sample_items": [],
                "next_page_url": None,
                "warnings": [],
                "error": err or "Failed to fetch listing_url",
            }

        items, next_url, warnings = _extract_items_from_html(
            html=resp.text,
            page_url=str(resp.url),
            config=cfg,
            source_key=connector.source_key,
            source_name=connector.source_name,
            page_number=1,
            allowed_domains=connector.allowed_domains,
        )
        detected_dates = sum(1 for it in items if it.listed_date is not None)
        sample_items = [
            {
                "title": it.title,
                "listing_url": it.listing_url,
                "listed_date": it.listed_date.isoformat() if it.listed_date else None,
                "raw_snippet": it.raw_snippet[:200],
            }
            for it in items[:sample_limit]
        ]
        if not items:
            warnings.append("No listing items matched; refine item_selector / link_selector.")

        return {
            "ok": len(items) > 0,
            "listing_url": str(resp.url),
            "items_found": len(items),
            "detected_dates": detected_dates,
            "sample_items": sample_items,
            "next_page_url": next_url,
            "warnings": warnings,
            "error": None if items else "Page fetched (HTTP 200), but 0 items matched selectors.",
        }
    finally:
        connector.close()
