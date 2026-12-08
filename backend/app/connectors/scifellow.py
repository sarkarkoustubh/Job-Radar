"""SciFellow (scifellow.com) research & academic recruitment connector.

Primary enumeration uses WordPress custom post type REST API (`/wp-json/wp/v2/sf_position`)
newest-to-oldest, cross-checked against AIOSEO `sf_position-sitemap.xml` and `sitemap.rss`.
"""

from __future__ import annotations

from datetime import date

from app.connectors.base import BaseConnector
from app.connectors.registry import register_connector
from app.schemas import ConnectorEnumerationResult


@register_connector("scifellow")
class SciFellowConnector(BaseConnector):
    """Connector for SciFellow.com (`sf_position` WordPress REST API + sitemap/RSS cross-check)."""

    source_key = "scifellow"
    source_name = "SciFellow"
    base_url = "https://scifellow.com"
    default_allowed_domains = ("scifellow.com", "www.scifellow.com")

    def extract_candidate_official_links(self, listing_html: str, listing_url: str) -> list[str]:
        """Extract direct official PDF/website URLs, skipping internal `?sf_apply=` redirectors."""
        links = super().extract_candidate_official_links(listing_html, listing_url)
        return [u for u in links if "sf_apply=" not in u.lower()]

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        base = self.base_url.rstrip("/")
        return self._enumerate_wp_json(
            endpoint_url=f"{base}/wp-json/wp/v2/sf_position",
            date_from=date_from,
            date_to=date_to,
            max_pages=max_pages,
            per_page=100,
            extract_direct_link=True,
            cross_check_urls=[
                ("sitemap", f"{base}/sf_position-sitemap.xml"),
                ("rss", f"{base}/sitemap.rss"),
            ],
        )
