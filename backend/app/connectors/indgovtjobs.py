"""IndGovtJobs (www.indgovtjobs.in) Blogger recruitment aggregator connector.

Primary enumeration walks Blogger RSS feed (`/feeds/posts/default?alt=rss`)
newest-to-oldest using `start-index` pagination, and cross-checks against the
Blogger XML sitemap (`/sitemap.xml?page=1`).
"""

from __future__ import annotations

from datetime import date
import xml.etree.ElementTree as ET

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text, parse_sitemap_xml
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting


@register_connector("indgovtjobs")
class IndGovtJobsConnector(BaseConnector):
    """Connector for IndGovtJobs.in (Google Blogger RSS + Sitemap cross-check)."""

    source_key = "indgovtjobs"
    source_name = "IndGovtJobs"
    base_url = "https://www.indgovtjobs.in"
    default_allowed_domains = ("indgovtjobs.in", "www.indgovtjobs.in")

    def _parse_blogger_rss_page(
        self,
        xml_text: str,
        page_number: int,
    ) -> list[tuple[Sighting, str]]:
        """Parse Blogger RSS returning `(Sighting, raw_html_description)` pairs."""
        if not xml_text or not xml_text.strip():
            return []
        try:
            root = ET.fromstring(xml_text.strip())
        except ET.ParseError:
            return []

        def _local(tag: str) -> str:
            return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()

        out: list[tuple[Sighting, str]] = []
        for item in root.iter():
            if _local(item.tag) != "item":
                continue
            title = ""
            link = ""
            pub = ""
            desc_html = ""
            for child in item:
                lname = _local(child.tag)
                txt = (child.text or "").strip()
                if lname == "title" and not title:
                    title = clean_html_text(txt)
                elif lname == "link" and not link and txt:
                    link = txt
                elif lname in ("pubdate", "published", "updated") and not pub:
                    pub = txt
                elif lname in ("description", "encoded") and not desc_html and txt:
                    desc_html = txt
            if not link or not title or not self.is_url_allowed(link):
                continue
            listed_dt = parse_date_flexible(pub) or parse_date_flexible(link)
            direct_official: str | None = None
            if desc_html:
                cands = self.extract_candidate_official_links(desc_html, link)
                if cands:
                    direct_official = cands[0]
            out.append(
                (
                    Sighting(
                        source_key=self.source_key,
                        source_name=self.source_name,
                        listing_url=link,
                        title=title,
                        listed_date=listed_dt,
                        page_number=page_number,
                        raw_snippet=clean_html_text(desc_html)[:600],
                        direct_official_url=direct_official,
                    ),
                    desc_html,
                )
            )
        return out

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        base = self.base_url.rstrip("/")
        rss_base = f"{base}/feeds/posts/default"
        batch_size = 50

        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None
        boundary_reached = False
        stop_reason = "not_started"

        for page in range(1, max_pages + 1):
            start_index = (page - 1) * batch_size + 1
            resp, err = self.fetch_url(
                rss_base,
                params={"alt": "rss", "max-results": batch_size, "start-index": start_index},
            )
            if err is not None or resp is None:
                page_gaps.append(page)
                errors.append(f"RSS page {page} (start-index={start_index}): {err}")
                if page == 1:
                    stop_reason = f"page_1_failed: {err}"
                    break
                continue

            pages_walked += 1
            entries = self._parse_blogger_rss_page(resp.text, page)
            if not entries:
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"empty_rss_page_{page}"
                break

            for sighting, _raw_html in entries:
                if sighting.listed_date:
                    if newest_seen is None or sighting.listed_date > newest_seen:
                        newest_seen = sighting.listed_date
                    if oldest_seen is None or sighting.listed_date < oldest_seen:
                        oldest_seen = sighting.listed_date
                    if sighting.listed_date < date_from:
                        boundary_reached = True
                        stop_reason = (
                            f"reached_date_boundary_on_page_{page} "
                            f"(item_date={sighting.listed_date} < {date_from})"
                        )
                        continue
                    if sighting.listed_date > date_to:
                        continue

                ckey = canonicalize_url(sighting.listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = sighting

            if boundary_reached:
                break
            if len(entries) < batch_size:
                boundary_reached = len(page_gaps) == 0
                stop_reason = f"exhausted_rss_archive_at_page_{page}"
                break
        else:
            stop_reason = f"max_pages_reached ({max_pages}) without seeing item older than {date_from}"

        # Second-source cross-check: Blogger Sitemap page 1 (newest-to-oldest <lastmod>)
        cross_checked_source: str | None = None
        sitemap_url = f"{base}/sitemap.xml?page=1"
        s_resp, s_err = self.fetch_url(sitemap_url)
        if s_err is None and s_resp is not None:
            cross_checked_source = sitemap_url
            for s in parse_sitemap_xml(s_resp.text, self.source_key, self.source_name, self.allowed_domains):
                if s.listed_date:
                    if newest_seen is None or s.listed_date > newest_seen:
                        newest_seen = s.listed_date
                    if oldest_seen is None or s.listed_date < oldest_seen:
                        oldest_seen = s.listed_date
                    if s.listed_date < date_from or s.listed_date > date_to:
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
