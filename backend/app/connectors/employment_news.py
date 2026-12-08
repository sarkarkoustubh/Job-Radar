"""Employment News (employmentnews.gov.in) web portal connector.

Note from Phase 0 probe:
- `https://employmentnews.gov.in` exhibited an expired TLS certificate and port 80 timed out.
- This connector NEVER bypasses TLS verification or CAPTCHA/login walls (eneversion.nic.in).
- When TLS/network fails, it reports explicit errors and `boundary_proof.reached=False`
  so the auditor marks the run INCOMPLETE loudly; paid e-paper editions enter via `pdf_watch`.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting


@register_connector("employment_news")
class EmploymentNewsConnector(BaseConnector):
    """Connector for the public listing pages of employmentnews.gov.in."""

    source_key = "employment_news"
    source_name = "Employment News"
    base_url = "https://employmentnews.gov.in"
    default_allowed_domains = (
        "employmentnews.gov.in",
        "www.employmentnews.gov.in",
        "eneversion.nic.in",
    )

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        configured = str(self.config.get("listing_url") or "").strip()
        target_urls: list[str] = []
        if configured and configured.rstrip("/") != self.base_url.rstrip("/"):
            target_urls.append(configured)
        else:
            target_urls.extend(
                [
                    f"{self.base_url.rstrip('/')}/NewEmp/Home.aspx",
                    f"{self.base_url.rstrip('/')}/NewEmp/MoreContentNew.aspx?n=InFocus&k=1",
                ]
            )

        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None

        for page_idx, url in enumerate(target_urls[:max_pages], start=1):
            resp, err = self.fetch_url(url)
            if err is not None or resp is None:
                page_gaps.append(page_idx)
                hint = ""
                if err and ("certificate" in err.lower() or "ssl" in err.lower()):
                    hint = (
                        " (employmentnews.gov.in TLS certificate failed strict verification; "
                        "use PDF Watch Folder for downloaded eneversion.nic.in e-paper issues)"
                    )
                errors.append(f"Page {page_idx} ({url}): {err}{hint}")
                continue

            pages_walked += 1
            soup = BeautifulSoup(resp.text, "lxml")
            page_url = str(resp.url)

            # Parse announcement / InFocus / WhatsNew / table links
            for a_tag in soup.find_all("a", href=True):
                href = str(a_tag.get("href", "")).strip()
                if not href or href.startswith(("#", "javascript:", "mailto:")):
                    continue
                title = clean_html_text(a_tag.get_text(" ", strip=True))
                if len(title) < 12:
                    continue
                full_url = urljoin(page_url, href)
                if not self.is_url_allowed(full_url):
                    continue

                # Skip generic navigation links
                lower_title = title.lower()
                if lower_title in (
                    "home",
                    "about us",
                    "contact us",
                    "subscribe",
                    "e-version",
                    "employment news",
                    "more...",
                    "skip to main content",
                ):
                    continue

                parent = a_tag.find_parent(["tr", "li", "div", "p"])
                ctx_text = clean_html_text(parent.get_text(" ", strip=True)) if parent else title
                item_date = parse_date_flexible(ctx_text)

                if item_date:
                    if newest_seen is None or item_date > newest_seen:
                        newest_seen = item_date
                    if oldest_seen is None or item_date < oldest_seen:
                        oldest_seen = item_date
                    if item_date < date_from or item_date > date_to:
                        continue

                ckey = canonicalize_url(full_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = Sighting(
                        source_key=self.source_key,
                        source_name=self.source_name,
                        listing_url=full_url,
                        title=title,
                        listed_date=item_date,
                        page_number=page_idx,
                        raw_snippet=ctx_text[:500],
                        direct_official_url=full_url,
                    )

        reached = pages_walked > 0 and len(page_gaps) == 0
        if reached:
            stop_reason = f"enumerated_employment_news_public_pages (pages={pages_walked})"
        else:
            stop_reason = f"failed_to_fetch_employment_news_portal (page_gaps={page_gaps})"

        proof = BoundaryProof(
            reached=reached,
            stop_reason=stop_reason,
            last_page=pages_walked,
            oldest_item_date=oldest_seen,
            newest_item_date=newest_seen,
            page_gaps=page_gaps,
        )
        return ConnectorEnumerationResult(
            source_key=self.source_key,
            pages_walked=pages_walked,
            sightings=list(sightings_by_url.values()),
            boundary_proof=proof,
            errors=errors,
        )
