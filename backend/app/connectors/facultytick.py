"""FacultyTick (facultytick.com) Indian academic job board connector.

Primary enumeration uses WordPress REST API (`/wp-json/wp/v2/posts`) newest-to-oldest
(which includes exact dates and full post HTML for immediate official-link extraction),
cross-checked against `/feed/` RSS.
"""

from __future__ import annotations

from datetime import date

from app.connectors.base import BaseConnector
from app.connectors.registry import register_connector
from app.schemas import ConnectorEnumerationResult


@register_connector("facultytick")
class FacultyTickConnector(BaseConnector):
    """Connector for FacultyTick.com (WordPress REST API + RSS cross-check)."""

    source_key = "facultytick"
    source_name = "FacultyTick"
    base_url = "https://facultytick.com"
    default_allowed_domains = ("facultytick.com", "www.facultytick.com")

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        # Canonical host redirects www -> apex facultytick.com
        base = self.base_url.rstrip("/").replace("://www.facultytick.com", "://facultytick.com")
        return self._enumerate_wp_json(
            endpoint_url=f"{base}/wp-json/wp/v2/posts",
            date_from=date_from,
            date_to=date_to,
            max_pages=max_pages,
            per_page=100,
            extract_direct_link=True,
            cross_check_urls=[("rss", f"{base}/feed/")],
        )
