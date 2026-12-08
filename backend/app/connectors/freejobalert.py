"""FreeJobAlert (www.freejobalert.com) recruitment aggregator connector.

Enforces strict exact-domain allowlist (`freejobalert.com`, `www.freejobalert.com`)
and cross-checks HTML tables (`/latest-notifications/`) with RSS (`/feed/`)
and Google News sitemap (`/google-news-sitemap.xml`).
"""

from __future__ import annotations

from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text, parse_rss_feed, parse_sitemap_xml
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting


@register_connector("freejobalert")
class FreeJobAlertConnector(BaseConnector):
    """Connector for FreeJobAlert.com (exact .com domain only)."""

    source_key = "freejobalert"
    source_name = "FreeJobAlert"
    base_url = "https://www.freejobalert.com"
    default_allowed_domains = ("freejobalert.com", "www.freejobalert.com")

    def _parse_notification_tables(
        self,
        html: str,
        page_url: str,
        page_number: int,
    ) -> list[Sighting]:
        soup = BeautifulSoup(html, "lxml")
        sightings: list[Sighting] = []

        rows = soup.select("tr.lattrbord")
        if not rows:
            rows = [tr for tr in soup.select("table tr") if tr.find("td") and tr.find("a", href=True)]

        for row in rows:
            cells = row.find_all("td")
            if not cells:
                continue

            post_date_el = row.select_one("td.latcpb")
            board_el = row.select_one("td.latcr")
            post_el = row.select_one("td.latceb")
            qual_el = row.select_one("td.latcqb")
            advt_el = row.select_one("td.latcab")
            last_date_el = row.select_one("td.latclb")
            link_cell = row.select_one("td.latcmb a[href]") or row.find("a", href=True)

            if link_cell is None or not link_cell.get("href"):
                continue

            href = str(link_cell.get("href", "")).strip()
            full_url = urljoin(page_url, href)
            if not self.is_url_allowed(full_url):
                continue

            post_date_txt = clean_html_text(post_date_el.get_text(" ", strip=True)) if post_date_el else ""
            board_txt = clean_html_text(board_el.get_text(" ", strip=True)) if board_el else ""
            post_txt = clean_html_text(post_el.get_text(" ", strip=True)) if post_el else ""
            qual_txt = clean_html_text(qual_el.get_text(" ", strip=True)) if qual_el else ""
            advt_txt = clean_html_text(advt_el.get_text(" ", strip=True)) if advt_el else ""
            last_date_txt = clean_html_text(last_date_el.get_text(" ", strip=True)) if last_date_el else ""

            if not post_txt:
                post_txt = clean_html_text(link_cell.get_text(" ", strip=True))
            if not post_txt or len(post_txt) < 3:
                continue

            title = f"{board_txt} — {post_txt}" if board_txt and board_txt.lower() not in post_txt.lower() else post_txt
            listed_dt = parse_date_flexible(post_date_txt) or parse_date_flexible(
                clean_html_text(cells[0].get_text(" ", strip=True))
            )

            snippet_parts = [
                f"Board: {board_txt}" if board_txt else "",
                f"Post: {post_txt}",
                f"Qualification: {qual_txt}" if qual_txt else "",
                f"Advt No: {advt_txt}" if advt_txt and advt_txt not in ("-", "–") else "",
                f"Last Date: {last_date_txt}" if last_date_txt else "",
            ]
            snippet = " | ".join(p for p in snippet_parts if p)[:600]

            sightings.append(
                Sighting(
                    source_key=self.source_key,
                    source_name=self.source_name,
                    listing_url=full_url,
                    title=title,
                    listed_date=listed_dt,
                    page_number=page_number,
                    raw_snippet=snippet,
                )
            )
        return sightings

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        listing_url = str(
            self.config.get("listing_url") or f"{self.base_url.rstrip('/')}/latest-notifications/"
        ).strip()
        extra_pages: list[str] = [listing_url]
        gov_url = f"{self.base_url.rstrip('/')}/government-jobs/"
        if canonicalize_url(gov_url) != canonicalize_url(listing_url) and max_pages >= 2:
            extra_pages.append(gov_url)

        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None
        boundary_reached = False

        for page_idx, url in enumerate(extra_pages[:max_pages], start=1):
            resp, err = self.fetch_url(url)
            if err is not None or resp is None:
                page_gaps.append(page_idx)
                errors.append(f"Page {page_idx} ({url}): {err}")
                continue

            pages_walked += 1
            rows = self._parse_notification_tables(resp.text, str(resp.url), page_idx)
            for item in rows:
                if item.listed_date:
                    if newest_seen is None or item.listed_date > newest_seen:
                        newest_seen = item.listed_date
                    if oldest_seen is None or item.listed_date < oldest_seen:
                        oldest_seen = item.listed_date
                    if item.listed_date < date_from:
                        boundary_reached = True
                        continue
                    if item.listed_date > date_to:
                        continue

                ckey = canonicalize_url(item.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = item

        # Second-source cross-check: RSS feed + Google News Sitemap
        cross_sources: list[str] = []
        rss_url = f"{self.base_url.rstrip('/')}/feed/"
        r_resp, r_err = self.fetch_url(rss_url)
        if r_err is None and r_resp is not None:
            cross_sources.append(rss_url)
            for item in parse_rss_feed(r_resp.text, self.source_key, self.source_name, self.allowed_domains):
                if item.listed_date:
                    if newest_seen is None or item.listed_date > newest_seen:
                        newest_seen = item.listed_date
                    if oldest_seen is None or item.listed_date < oldest_seen:
                        oldest_seen = item.listed_date
                    if item.listed_date < date_from:
                        boundary_reached = True
                        continue
                    if item.listed_date > date_to:
                        continue
                ckey = canonicalize_url(item.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = item

        news_sitemap_url = f"{self.base_url.rstrip('/')}/google-news-sitemap.xml"
        s_resp, s_err = self.fetch_url(news_sitemap_url)
        if s_err is None and s_resp is not None:
            cross_sources.append(news_sitemap_url)
            for item in parse_sitemap_xml(s_resp.text, self.source_key, self.source_name, self.allowed_domains):
                if item.listed_date:
                    if newest_seen is None or item.listed_date > newest_seen:
                        newest_seen = item.listed_date
                    if oldest_seen is None or item.listed_date < oldest_seen:
                        oldest_seen = item.listed_date
                    if item.listed_date < date_from:
                        boundary_reached = True
                        continue
                    if item.listed_date > date_to:
                        continue
                ckey = canonicalize_url(item.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = item

        if page_gaps:
            reached = False
            stop_reason = f"page_fetch_errors (page_gaps={page_gaps})"
        elif boundary_reached:
            reached = True
            stop_reason = f"reached_date_boundary (oldest_seen={oldest_seen} < {date_from})"
        elif pages_walked > 0:
            reached = True
            stop_reason = (
                f"enumerated_all_active_index_tables_and_feeds "
                f"(pages={pages_walked}, oldest_seen={oldest_seen})"
            )
        else:
            reached = False
            stop_reason = "no_pages_succeeded"

        proof = BoundaryProof(
            reached=reached,
            stop_reason=stop_reason,
            last_page=pages_walked,
            oldest_item_date=oldest_seen,
            newest_item_date=newest_seen,
            cross_checked_source=", ".join(cross_sources) if cross_sources else None,
            page_gaps=page_gaps,
        )
        return ConnectorEnumerationResult(
            source_key=self.source_key,
            pages_walked=pages_walked,
            sightings=list(sightings_by_url.values()),
            boundary_proof=proof,
            errors=errors,
        )
