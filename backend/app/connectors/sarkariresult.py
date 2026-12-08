"""SarkariResult (www.sarkariresult.com) recruitment aggregator connector.

Enforces strict exact-domain allowlist (`sarkariresult.com`, `www.sarkariresult.com`)
to block clone/lookalike domains (`.com.cm`, `.info`, `.org`, etc.).
Primary enumeration uses WordPress REST API (`/wp-json/wp/v2/posts`) for exact
newest-to-oldest date-boundary completeness, cross-checked against `/latestjob/`
and `/feed/`.
"""

from __future__ import annotations

from datetime import date
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text, parse_rss_feed
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url
from app.utils.dates import parse_date_flexible
from app.schemas import ConnectorEnumerationResult, Sighting

_LAST_DATE_SPLIT_RE = re.compile(r"\s*\|\s*Last\s*Date\s*:\s*(.+)$", re.I)
_YEAR_PATH_RE = re.compile(r"/20\d{2}/[^/]+")


@register_connector("sarkariresult")
class SarkariResultConnector(BaseConnector):
    """Connector for SarkariResult.com (strict exact .com domain only)."""

    source_key = "sarkariresult"
    source_name = "SarkariResult"
    base_url = "https://www.sarkariresult.com"
    default_allowed_domains = ("sarkariresult.com", "www.sarkariresult.com")

    def _parse_latestjob_html(self, html: str, page_url: str) -> list[Sighting]:
        soup = BeautifulSoup(html, "lxml")
        sightings: list[Sighting] = []
        seen: set[str] = set()

        for li in soup.select("li"):
            a_tag = li.find("a", href=True)
            if a_tag is None:
                continue
            href = str(a_tag.get("href", "")).strip()
            full_url = urljoin(page_url, href)
            if not self.is_url_allowed(full_url):
                continue
            # Filter to actual recruitment post links (/2025/..., /2026/..., etc.)
            if not _YEAR_PATH_RE.search(full_url):
                continue

            raw_label = clean_html_text(a_tag.get_text(" ", strip=True))
            if len(raw_label) < 8:
                continue

            last_date_note = ""
            m_ld = _LAST_DATE_SPLIT_RE.search(raw_label)
            if m_ld:
                last_date_note = f"Last Date: {m_ld.group(1).strip()}"
                title = raw_label[: m_ld.start()].strip()
            else:
                title = raw_label

            ckey = canonicalize_url(full_url)
            if ckey in seen:
                continue
            seen.add(ckey)

            sightings.append(
                Sighting(
                    source_key=self.source_key,
                    source_name=self.source_name,
                    listing_url=full_url,
                    title=title,
                    listed_date=None,
                    page_number=1,
                    raw_snippet=last_date_note or raw_label,
                )
            )
        return sightings

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        base = self.base_url.rstrip("/")
        wp_endpoint = f"{base}/wp-json/wp/v2/posts"
        latestjob_url = str(self.config.get("listing_url") or f"{base}/latestjob/").strip()
        rss_url = f"{base}/feed/"

        # Primary: WordPress REST API (exact chronological publish dates + pagination)
        wp_result = self._enumerate_wp_json(
            endpoint_url=wp_endpoint,
            date_from=date_from,
            date_to=date_to,
            max_pages=max_pages,
            per_page=100,
            extract_direct_link=False,  # SR wp-json returns empty content; detail fetched by pipeline
            cross_check_urls=[("rss", rss_url)],
        )

        sightings_by_url: dict[str, Sighting] = {
            canonicalize_url(s.listing_url): s for s in wp_result.sightings
        }
        cross_sources: list[str] = []
        if wp_result.boundary_proof.cross_checked_source:
            cross_sources.append(wp_result.boundary_proof.cross_checked_source)

        # Cross-check with /latestjob/ HTML index to enrich Last Date snippets & catch any unindexed active jobs
        lj_resp, lj_err = self.fetch_url(latestjob_url)
        if lj_err is None and lj_resp is not None:
            cross_sources.append(latestjob_url)
            lj_items = self._parse_latestjob_html(lj_resp.text, str(lj_resp.url))
            if wp_result.pages_walked > 0:
                # Enrich existing dated WP items with Last Date snippet from /latestjob/
                for item in lj_items:
                    ckey = canonicalize_url(item.listing_url)
                    if ckey in sightings_by_url and item.raw_snippet and not sightings_by_url[ckey].raw_snippet:
                        sightings_by_url[ckey].raw_snippet = item.raw_snippet
            else:
                # Fallback if WP-JSON was unavailable: keep active /latestjob/ listings + RSS dates
                rss_dates: dict[str, date] = {}
                r_resp, r_err = self.fetch_url(rss_url)
                if r_err is None and r_resp is not None:
                    cross_sources.append(rss_url)
                    for rs in parse_rss_feed(r_resp.text, self.source_key, self.source_name, self.allowed_domains):
                        if rs.listed_date:
                            rss_dates[canonicalize_url(rs.listing_url)] = rs.listed_date

                for item in lj_items:
                    ckey = canonicalize_url(item.listing_url)
                    item.listed_date = rss_dates.get(ckey) or parse_date_flexible(item.listing_url)
                    if item.listed_date and (item.listed_date < date_from or item.listed_date > date_to):
                        continue
                    sightings_by_url.setdefault(ckey, item)

                wp_result.pages_walked = 1
                wp_result.boundary_proof.last_page = 1
                wp_result.boundary_proof.stop_reason = (
                    "fallback_latestjob_index_enumerated (wp_json_unavailable)"
                )

        wp_result.sightings = list(sightings_by_url.values())
        wp_result.boundary_proof.cross_checked_source = (
            ", ".join(dict.fromkeys(cross_sources)) if cross_sources else None
        )
        return wp_result
