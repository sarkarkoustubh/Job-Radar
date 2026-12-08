"""Listing parsers shared by connectors: HTML cleanup, RSS/Atom feeds, sitemaps, anti-bot detection."""

from __future__ import annotations

import html as html_lib
import re
from typing import Any
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from app.connectors.urls import is_host_exact_allowed
from app.schemas import Sighting
from app.utils.dates import parse_date_flexible

def detect_anti_bot(status_code: int, headers: Any, text: str) -> str | None:
    """Detect genuine CAPTCHA / Cloudflare Turnstile / anti-bot interstitial walls.

    Returns a descriptive error message when blocked, or None when response is normal.
    Never attempts to solve or bypass any anti-bot challenge.
    """
    hdrs = {str(k).lower(): str(v).lower() for k, v in (headers or {}).items()}
    if hdrs.get("cf-mitigated") == "challenge":
        return f"Blocked by Cloudflare challenge (HTTP {status_code}, cf-mitigated=challenge)"

    sample = (text or "")[:12000].lower()
    title_m = re.search(r"<title[^>]*>(.*?)</title>", sample, re.S)
    title = title_m.group(1).strip() if title_m else ""

    if "just a moment" in title or "attention required! | cloudflare" in title:
        return f"Blocked by Cloudflare anti-bot interstitial (HTTP {status_code}, title='{title}')"
    if "/cdn-cgi/challenge-platform/" in sample and ("cf-turnstile" in sample or status_code in (403, 429, 503)):
        return f"Blocked by Cloudflare Turnstile / JS challenge (HTTP {status_code})"
    if status_code in (403, 429, 503):
        if any(tok in sample for tok in ("captcha", "verify you are human", "access denied", "bot protection")):
            return f"Blocked by anti-bot / CAPTCHA wall (HTTP {status_code})"
    return None


def clean_html_text(raw: str) -> str:
    """Strip HTML tags, unescape entities, and normalize whitespace."""
    if not raw:
        return ""
    if "<" in raw and ">" in raw:
        text = BeautifulSoup(raw, "lxml").get_text(" ", strip=True)
    else:
        text = html_lib.unescape(raw)
    return re.sub(r"\s+", " ", text).strip()


def parse_rss_feed(
    xml_text: str,
    source_key: str,
    source_name: str,
    allowed_domains: set[str] | None = None,
) -> list[Sighting]:
    """Parse an RSS 2.0 or Atom XML feed into Sighting objects."""
    if not xml_text or not xml_text.strip():
        return []
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return []

    sightings: list[Sighting] = []

    def _local(tag: str) -> str:
        return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()

    # RSS 2.0 <item>
    items = [el for el in root.iter() if _local(el.tag) == "item"]
    if items:
        for item in items:
            title = ""
            link = ""
            pub = ""
            desc = ""
            for child in item:
                lname = _local(child.tag)
                txt = (child.text or "").strip()
                if lname == "title" and not title:
                    title = clean_html_text(txt)
                elif lname == "link" and not link and txt:
                    link = txt
                elif lname == "guid" and not link and txt.startswith("http"):
                    link = txt
                elif lname in ("pubdate", "date", "published", "updated") and not pub:
                    pub = txt
                elif lname in ("description", "encoded") and not desc and txt:
                    desc = txt
            if not link or not title:
                continue
            if allowed_domains and not is_host_exact_allowed(link, allowed_domains):
                continue
            listed_dt = parse_date_flexible(pub) or parse_date_flexible(link)
            sightings.append(
                Sighting(
                    source_key=source_key,
                    source_name=source_name,
                    listing_url=link,
                    title=title,
                    listed_date=listed_dt,
                    page_number=1,
                    raw_snippet=clean_html_text(desc)[:600],
                )
            )
        return sightings

    # Atom <entry>
    entries = [el for el in root.iter() if _local(el.tag) == "entry"]
    for entry in entries:
        title = ""
        link = ""
        pub = ""
        summary = ""
        for child in entry:
            lname = _local(child.tag)
            txt = (child.text or "").strip()
            if lname == "title" and not title:
                title = clean_html_text(txt)
            elif lname == "link":
                rel = (child.attrib.get("rel") or "alternate").lower()
                href = (child.attrib.get("href") or "").strip()
                if href and (rel == "alternate" or not link):
                    link = href
            elif lname in ("published", "updated") and not pub:
                pub = txt
            elif lname in ("summary", "content") and not summary and txt:
                summary = txt
        if not link or not title:
            continue
        if allowed_domains and not is_host_exact_allowed(link, allowed_domains):
            continue
        listed_dt = parse_date_flexible(pub) or parse_date_flexible(link)
        sightings.append(
            Sighting(
                source_key=source_key,
                source_name=source_name,
                listing_url=link,
                title=title,
                listed_date=listed_dt,
                page_number=1,
                raw_snippet=clean_html_text(summary)[:600],
            )
        )
    return sightings


def parse_sitemap_xml(
    xml_text: str,
    source_key: str,
    source_name: str,
    allowed_domains: set[str] | None = None,
) -> list[Sighting]:
    """Parse standard or Google News XML <urlset> sitemap into Sighting objects."""
    if not xml_text or not xml_text.strip():
        return []
    try:
        root = ET.fromstring(xml_text.strip())
    except ET.ParseError:
        return []

    def _local(tag: str) -> str:
        return tag.split("}", 1)[-1].lower() if "}" in tag else tag.lower()

    sightings: list[Sighting] = []
    for url_el in root.iter():
        if _local(url_el.tag) != "url":
            continue
        loc = ""
        lastmod = ""
        news_title = ""
        news_date = ""
        for el in url_el.iter():
            lname = _local(el.tag)
            txt = (el.text or "").strip()
            if lname == "loc" and not loc:
                loc = txt
            elif lname == "lastmod" and not lastmod:
                lastmod = txt
            elif lname == "title" and not news_title:
                news_title = clean_html_text(txt)
            elif lname == "publication_date" and not news_date:
                news_date = txt
        if not loc:
            continue
        if allowed_domains and not is_host_exact_allowed(loc, allowed_domains):
            continue
        listed_dt = parse_date_flexible(news_date) or parse_date_flexible(lastmod) or parse_date_flexible(loc)
        if not news_title:
            slug = urlparse(loc).path.rstrip("/").split("/")[-1]
            slug = re.sub(r"\.html?$", "", slug, flags=re.I)
            slug = re.sub(r"-\d{5,}$", "", slug)
            news_title = slug.replace("-", " ").replace("_", " ").strip().title() or loc
        sightings.append(
            Sighting(
                source_key=source_key,
                source_name=source_name,
                listing_url=loc,
                title=news_title,
                listed_date=listed_dt,
                page_number=1,
                raw_snippet="",
            )
        )
    return sightings
