"""CU-Chayan (curec.samarth.ac.in) UGC Central Universities faculty recruitment connector."""

from __future__ import annotations

from datetime import date
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.connectors.base import BaseConnector
from app.connectors.parsing import clean_html_text
from app.connectors.registry import register_connector
from app.connectors.urls import canonicalize_url
from app.utils.dates import parse_date_flexible
from app.schemas import BoundaryProof, ConnectorEnumerationResult, Sighting

_ADVT_RE = re.compile(r"Advertisement\s*No\s*[:\-–]+\s*([^\n]+)", re.I)
_DEPT_RE = re.compile(r"Department\s*:\s*([^\n]+)", re.I)
_POSTED_RE = re.compile(r"Posted\s+([^\n]+)", re.I)


@register_connector("cu_chayan")
class CUChayanConnector(BaseConnector):
    """Connector for UGC CU-Chayan (`curec.samarth.ac.in/index.php/search/site/search`)."""

    source_key = "cu_chayan"
    source_name = "CU-Chayan"
    base_url = "https://curec.samarth.ac.in"
    default_allowed_domains = ("curec.samarth.ac.in",)

    def enumerate(
        self,
        date_from: date,
        date_to: date,
        max_pages: int = 25,
    ) -> ConnectorEnumerationResult:
        configured = str(self.config.get("listing_url") or "").strip()
        if configured and "/search/site/search" in configured:
            search_url = configured
        else:
            search_url = f"{self.base_url.rstrip('/')}/index.php/search/site/search"

        sightings_by_url: dict[str, Sighting] = {}
        errors: list[str] = []
        page_gaps: list[int] = []
        pages_walked = 0
        oldest_seen: date | None = None
        newest_seen: date | None = None
        boundary_reached = False
        stop_reason = "not_started"
        seen_card_ids: set[str] = set()

        for page in range(1, max_pages + 1):
            url = search_url if page == 1 else f"{search_url}?page={page}"
            resp, err = self.fetch_url(url)
            if err is not None or resp is None:
                page_gaps.append(page)
                errors.append(f"Page {page} ({url}): {err}")
                stop_reason = f"page_{page}_failed: {err}"
                break

            pages_walked += 1
            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("div.card.border.p-3[data-id]")
            if not cards:
                cards = soup.select("div.card.border.p-3")

            if not cards:
                boundary_reached = len(page_gaps) == 0 and pages_walked >= 1
                stop_reason = f"no_vacancy_cards_on_page_{page}"
                break

            new_cards_this_page = 0
            for card in cards:
                card_id = str(card.get("data-id") or "").strip()
                apply_btn = card.select_one("button.apply_to_this_job_button[data-id]")
                apply_hash = str(apply_btn.get("data-id") or "").strip() if apply_btn else ""

                dedupe_key = apply_hash or card_id
                if dedupe_key and dedupe_key in seen_card_ids:
                    continue
                if dedupe_key:
                    seen_card_ids.add(dedupe_key)
                new_cards_this_page += 1

                uni_el = card.select_one("h5")
                university = clean_html_text(uni_el.get_text(" ", strip=True)) if uni_el else ""

                smalls = [clean_html_text(s.get_text(" ", strip=True)) for s in card.select("small")]
                smalls = [s for s in smalls if s and s.lower() not in ("apply to this job", "save job")]
                post_name = smalls[0] if smalls else "Faculty Position"

                full_card_text = "\n".join(smalls)
                dept_m = _DEPT_RE.search(full_card_text)
                advt_m = _ADVT_RE.search(full_card_text)
                posted_m = _POSTED_RE.search(full_card_text)

                dept = dept_m.group(1).strip() if dept_m else ""
                advt_no = advt_m.group(1).strip() if advt_m else ""
                posted_raw = f"Posted {posted_m.group(1).strip()}" if posted_m else ""
                listed_dt = parse_date_flexible(posted_raw) or parse_date_flexible(full_card_text)

                if listed_dt:
                    if newest_seen is None or listed_dt > newest_seen:
                        newest_seen = listed_dt
                    if oldest_seen is None or listed_dt < oldest_seen:
                        oldest_seen = listed_dt
                    if listed_dt < date_from:
                        boundary_reached = True
                        stop_reason = (
                            f"reached_date_boundary_on_page_{page} (item_date={listed_dt} < {date_from})"
                        )
                        continue
                    if listed_dt > date_to:
                        continue

                if apply_hash:
                    listing_url = urljoin(
                        str(resp.url),
                        f"/index.php/form/site/apply?id={apply_hash}",
                    )
                else:
                    link_el = card.find("a", href=True)
                    if link_el:
                        listing_url = urljoin(str(resp.url), str(link_el.get("href")))
                    else:
                        listing_url = f"{search_url}#job-{card_id or new_cards_this_page}"

                parts = [p for p in (university, post_name, dept) if p]
                title = " — ".join(parts) if parts else f"CU-Chayan Vacancy #{card_id}"
                if advt_no and advt_no.lower() not in title.lower():
                    title = f"{title} ({advt_no})"

                snippet = " | ".join([university, *smalls])[:600]
                ckey = canonicalize_url(listing_url)
                if ckey not in sightings_by_url:
                    sightings_by_url[ckey] = Sighting(
                        source_key=self.source_key,
                        source_name=self.source_name,
                        listing_url=listing_url,
                        title=title,
                        listed_date=listed_dt,
                        page_number=page,
                        raw_snippet=snippet,
                        direct_official_url=listing_url,
                    )

            if boundary_reached:
                break

            # CU-Chayan often serves all active vacancies on page 1 (so page 2 repeats the same cards)
            has_next_pager = soup.select_one(f"ul.pagination a[href*='page={page + 1}']") is not None
            if new_cards_this_page == 0 or not has_next_pager:
                boundary_reached = len(page_gaps) == 0
                stop_reason = (
                    f"exhausted_all_active_cu_chayan_vacancies "
                    f"(pages={pages_walked}, cards_seen={len(seen_card_ids)})"
                )
                break
        else:
            stop_reason = f"max_pages_reached ({max_pages}) without seeing item older than {date_from}"

        proof = BoundaryProof(
            reached=boundary_reached and len(page_gaps) == 0,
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
