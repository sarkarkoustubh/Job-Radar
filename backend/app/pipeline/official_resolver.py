"""Official notification link and PDF resolver for Job Radar.

Follows aggregator listing HTML to reach a verified official recruitment webpage
or official advertisement PDF (.gov.in, .nic.in, .ac.in, .res.in, .edu.in, .org.in,
.ernet.in, or verified public/academic institution domain). When an official webpage
links 1 hop deeper to a detailed advertisement PDF, resolves and downloads that PDF.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Iterable
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.config import OFFICIAL_DOMAIN_SUFFIXES
from app.pipeline.fetcher import FetchResponse, Fetcher

# Known aggregator, social, and ad domains that must NEVER be accepted as official sources.
BLOCKED_NON_OFFICIAL_DOMAINS: frozenset[str] = frozenset(
    {
        "freejobalert.com",
        "sarkariresult.com",
        "indgovtjobs.in",
        "facultytick.com",
        "scifellow.com",
        "jagranjosh.com",
        "adda247.com",
        "testbook.com",
        "careerpower.in",
        "freshersnow.com",
        "sarkariexam.com",
        "rojgarresult.com",
        "naukri.com",
        "linkedin.com",
        "indeed.com",
        "glassdoor.com",
        "t.me",
        "telegram.me",
        "telegram.org",
        "whatsapp.com",
        "youtube.com",
        "youtu.be",
        "facebook.com",
        "twitter.com",
        "x.com",
        "instagram.com",
        "blogspot.com",
        "wordpress.com",
        "medium.com",
        "google.com",
        "goo.gl",
        "bit.ly",
        "tinyurl.com",
        "play.google.com",
        "apps.apple.com",
        "doubleclick.net",
        "googlesyndication.com",
    }
)

# Verified public-sector, autonomous, research, banking, and exam portals outside standard .gov.in/.ac.in TLDs.
VERIFIED_INSTITUTION_DOMAINS: frozenset[str] = frozenset(
    {
        "ibps.in",
        "sbi.co.in",
        "nabard.org",
        "ncrtc.in",
        "iocl.com",
        "ongcindia.com",
        "ntpc.co.in",
        "bhel.com",
        "gailonline.com",
        "sail.co.in",
        "hal-india.co.in",
        "bel-india.in",
        "coalindia.in",
        "powergrid.in",
        "npcilcareers.co.in",
        "barconlineexam.com",
        "hpclcareers.com",
        "bharatpetroleum.in",
        "digialm.com",
        "ntaonline.in",
        "aiims.edu",
        "tiss.edu",
        "isical.ac.in",
        "cmi.ac.in",
        "bits-pilani.ac.in",
        "iisc.ernet.in",
    }
)

_PLAIN_URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+", re.IGNORECASE)

_NOTIFICATION_KEYWORDS = (
    "notification",
    "advertisement",
    "advt",
    "detailed",
    "official pdf",
    "download pdf",
    "recruitment notice",
    "vacancy notice",
    "brochure",
    "information bulletin",
)

_APPLY_KEYWORDS = (
    "apply online",
    "online application",
    "registration",
    "click here to apply",
    "apply link",
    "application portal",
)

_NEGATIVE_DOC_KEYWORDS = (
    "admit-card",
    "admitcard",
    "admit_card",
    "answer-key",
    "answerkey",
    "syllabus",
    "merit-list",
    "annual-report",
    "annual_report",
    "holiday",
    "tender",
    "quotation",
    "rti",
    "telephone",
)


def normalize_hostname(url: str) -> str:
    """Extract lowercase hostname without port or leading www."""
    try:
        host = (urlparse(url).hostname or "").lower().strip(".")
    except ValueError:
        return ""
    if host.startswith("www."):
        host = host[4:]
    return host


def is_official_url(
    url: str,
    extra_verified_domains: Iterable[str] | None = None,
) -> bool:
    """Return True iff `url` belongs to an official government/academic/verified institution domain."""
    if not url:
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ("http", "https"):
        return False

    host = normalize_hostname(url)
    if not host:
        return False

    # Reject blocked aggregators/social sites (and their subdomains)
    for blocked in BLOCKED_NON_OFFICIAL_DOMAINS:
        if host == blocked or host.endswith(f".{blocked}"):
            return False

    # Official Indian & government TLD suffixes
    for suffix in OFFICIAL_DOMAIN_SUFFIXES:
        clean_suffix = suffix.lower()
        if host.endswith(clean_suffix):
            return True
    if host.endswith(".gov") or host.endswith(".mil.in"):
        return True

    # Verified institution allowlist + runtime extra domains
    allowed = set(VERIFIED_INSTITUTION_DOMAINS)
    if extra_verified_domains:
        for dom in extra_verified_domains:
            clean = dom.lower().strip().lstrip(".")
            if clean.startswith("www."):
                clean = clean[4:]
            if clean:
                allowed.add(clean)

    for dom in allowed:
        if host == dom or host.endswith(f".{dom}"):
            return True

    return False


def _looks_like_pdf_url(url: str) -> bool:
    parsed = urlparse(url)
    path_lower = (parsed.path or "").lower()
    query_lower = (parsed.query or "").lower()
    return path_lower.endswith(".pdf") or ".pdf" in path_lower or ".pdf" in query_lower


def _score_candidate(url: str, anchor_text: str, context_text: str = "") -> int:
    """Score an official URL candidate so notification PDFs rank above generic homepages."""
    score = 0
    url_lower = url.lower()
    anchor_lower = (anchor_text or "").lower()
    ctx_lower = f"{anchor_lower} {(context_text or '').lower()}"

    if _looks_like_pdf_url(url):
        score += 100

    if any(k in ctx_lower for k in _NOTIFICATION_KEYWORDS):
        score += 65
    elif "corrigendum" in ctx_lower:
        score += 15

    if any(
        tok in url_lower
        for tok in ("advt", "advert", "notif", "recruit", "vacancy", "career", "notice", "job")
    ):
        score += 35

    if any(k in ctx_lower for k in ("official website", "official notification", "official link")):
        score += 25

    if any(k in anchor_lower for k in _APPLY_KEYWORDS) and not _looks_like_pdf_url(url):
        score -= 25

    if any(neg in url_lower or neg in anchor_lower for neg in _NEGATIVE_DOC_KEYWORDS):
        score -= 80

    # Slightly prefer deeper paths over bare domain root
    path = (urlparse(url).path or "").strip("/")
    if path:
        score += 10

    return score


@dataclass
class _CandidateLink:
    url: str
    anchor_text: str = ""
    context_text: str = ""
    score: int = 0


@dataclass
class OfficialResolutionResult:
    """Result of resolving and downloading the official notification page/PDF."""

    link_found: bool
    doc_downloaded: bool
    official_page_url: str | None = None
    official_pdf_url: str | None = None
    apply_url: str | None = None
    candidate_official_url: str | None = None
    doc_response: FetchResponse | None = None
    hop_count: int = 0
    failure_reason: str | None = None
    attempted_urls: list[str] = field(default_factory=list)


class OfficialLinkResolver:
    """Resolves aggregator or portal listings to verified official notification PDFs/pages."""

    FAILURE_PREFIX = "FAILED: Official notification link/PDF could not be verified or reached"

    def __init__(
        self,
        fetcher: Fetcher | None = None,
        extra_verified_domains: Iterable[str] | None = None,
        max_candidates_to_try: int = 5,
        max_second_hop_pdfs: int = 3,
    ) -> None:
        self.fetcher = fetcher or Fetcher()
        self.extra_verified_domains: set[str] = set(extra_verified_domains or ())
        self.max_candidates_to_try = max_candidates_to_try
        self.max_second_hop_pdfs = max_second_hop_pdfs

    def is_official(self, url: str) -> bool:
        return is_official_url(url, self.extra_verified_domains)

    def extract_official_candidates(
        self,
        html: str,
        base_url: str,
        direct_official_url: str | None = None,
        connector_candidates: list[str] | None = None,
    ) -> tuple[list[_CandidateLink], str | None]:
        """Extract and score all official links from listing HTML, plus best apply_url."""
        by_url: dict[str, _CandidateLink] = {}
        best_apply_url: str | None = None

        def _register(raw_url: str, anchor: str = "", ctx: str = "", bonus: int = 0) -> None:
            nonlocal best_apply_url
            cleaned = (raw_url or "").strip()
            if not cleaned or cleaned.lower().startswith(("javascript:", "mailto:", "tel:", "#")):
                return
            resolved = urljoin(base_url, cleaned) if base_url else cleaned
            # Drop fragments for HTTP fetching deduplication
            parsed = urlparse(resolved)
            norm = parsed._replace(fragment="").geturl()
            if not self.is_official(norm):
                return

            combined_lower = f"{anchor} {ctx} {norm}".lower()
            if best_apply_url is None and any(
                k in combined_lower for k in (*_APPLY_KEYWORDS, "/apply", "registration", "samarth")
            ):
                if not _looks_like_pdf_url(norm):
                    best_apply_url = norm

            sc = _score_candidate(norm, anchor, ctx) + bonus
            existing = by_url.get(norm)
            if existing is None or sc > existing.score:
                by_url[norm] = _CandidateLink(
                    url=norm,
                    anchor_text=anchor[:200],
                    context_text=ctx[:250],
                    score=sc,
                )

        if direct_official_url:
            _register(direct_official_url, anchor="direct_official_url", bonus=50)

        for cand in connector_candidates or []:
            _register(cand, anchor="connector_candidate", bonus=30)

        if html:
            soup = BeautifulSoup(html, "html.parser")
            for a_tag in soup.find_all("a", href=True):
                href = a_tag.get("href", "")
                anchor = a_tag.get_text(" ", strip=True)
                parent_text = ""
                parent = a_tag.find_parent(["tr", "li", "p", "div"])
                if parent is not None:
                    parent_text = parent.get_text(" ", strip=True)[:240]
                _register(href, anchor=anchor, ctx=parent_text)

            # Also scan plain-text printed official URLs (common in Employment News / IndGovtJobs)
            text_content = soup.get_text(" ", strip=True)
            for match in _PLAIN_URL_RE.findall(text_content):
                trimmed = match.rstrip(".,;:!?)")
                _register(trimmed, anchor="plain_text_url")

        ranked = sorted(by_url.values(), key=lambda c: c.score, reverse=True)
        return ranked, best_apply_url

    def resolve(
        self,
        listing_url: str,
        listing_fetch: FetchResponse,
        direct_official_url: str | None = None,
        connector_candidates: list[str] | None = None,
        source_key: str = "",
    ) -> OfficialResolutionResult:
        """Resolve an official page/PDF from a fetched listing response."""
        attempted: list[str] = []

        # Case 1: Local official PDF from pdf_watch (Employment News e-paper) or direct PDF upload
        if (
            listing_fetch.is_local
            and listing_fetch.is_pdf
            and source_key in ("pdf_watch", "pdf_upload", "employment_news")
        ):
            off_page = (
                direct_official_url
                if (direct_official_url and self.is_official(direct_official_url))
                else "https://employmentnews.gov.in"
            )
            # Best-effort check if direct_official_url itself points directly to a reachable PDF
            if direct_official_url and self.is_official(direct_official_url) and _looks_like_pdf_url(direct_official_url):
                attempted.append(direct_official_url)
                remote_resp = self.fetcher.fetch(direct_official_url)
                if remote_resp.ok and remote_resp.is_pdf:
                    return OfficialResolutionResult(
                        link_found=True,
                        doc_downloaded=True,
                        official_page_url=off_page,
                        official_pdf_url=remote_resp.final_url,
                        candidate_official_url=direct_official_url,
                        doc_response=remote_resp,
                        hop_count=1,
                        attempted_urls=attempted,
                    )

            return OfficialResolutionResult(
                link_found=True,
                doc_downloaded=True,
                official_page_url=off_page,
                official_pdf_url=listing_url,
                candidate_official_url=off_page,
                doc_response=listing_fetch,
                hop_count=0,
                attempted_urls=attempted,
            )

        # Case 2: The listing URL itself is already an official PDF
        if self.is_official(listing_fetch.final_url) and listing_fetch.is_pdf:
            return OfficialResolutionResult(
                link_found=True,
                doc_downloaded=True,
                official_page_url=direct_official_url or listing_fetch.final_url,
                official_pdf_url=listing_fetch.final_url,
                candidate_official_url=listing_fetch.final_url,
                doc_response=listing_fetch,
                hop_count=0,
                attempted_urls=[listing_fetch.final_url],
            )

        # Case 3: Extract official candidates from listing HTML
        listing_html = listing_fetch.text
        candidates, apply_url = self.extract_official_candidates(
            html=listing_html,
            base_url=listing_fetch.final_url or listing_url,
            direct_official_url=direct_official_url,
            connector_candidates=connector_candidates,
        )

        listing_itself_official = self.is_official(listing_fetch.final_url or listing_url)

        if not candidates and not listing_itself_official:
            return OfficialResolutionResult(
                link_found=False,
                doc_downloaded=False,
                failure_reason=f"{self.FAILURE_PREFIX} (no official domain link found on listing page)",
                attempted_urls=attempted,
            )

        top_candidate_url = (
            candidates[0].url if candidates else (listing_fetch.final_url or listing_url)
        )
        last_err = "no reachable official document"
        official_webpage_seen: str | None = (
            (listing_fetch.final_url or listing_url) if listing_itself_official else None
        )

        # If listing itself is an official HTML page (e.g. curec.samarth.ac.in), try 1-hop PDF links on it first!
        if listing_itself_official and not listing_fetch.is_pdf:
            pdf_cands = [c for c in candidates if _looks_like_pdf_url(c.url)]
            for pdf_cand in pdf_cands[: self.max_second_hop_pdfs]:
                attempted.append(pdf_cand.url)
                pdf_resp = self.fetcher.fetch(pdf_cand.url)
                if pdf_resp.ok and pdf_resp.is_pdf and self.is_official(pdf_resp.final_url):
                    return OfficialResolutionResult(
                        link_found=True,
                        doc_downloaded=True,
                        official_page_url=listing_fetch.final_url,
                        official_pdf_url=pdf_resp.final_url,
                        apply_url=apply_url or listing_fetch.final_url,
                        candidate_official_url=pdf_cand.url,
                        doc_response=pdf_resp,
                        hop_count=1,
                        attempted_urls=attempted,
                    )
                last_err = pdf_resp.error or f"HTTP {pdf_resp.status_code}"

            # If an explicit PDF link was present on a tiny stub page and failed, fail loudly;
            # otherwise use the official webpage HTML itself.
            visible_chars = len(BeautifulSoup(listing_html, "html.parser").get_text(" ", strip=True))
            if pdf_cands and visible_chars < 220:
                return OfficialResolutionResult(
                    link_found=True,
                    doc_downloaded=False,
                    official_page_url=listing_fetch.final_url,
                    candidate_official_url=pdf_cands[0].url,
                    failure_reason=f"{self.FAILURE_PREFIX} ({last_err})",
                    attempted_urls=attempted,
                )

            return OfficialResolutionResult(
                link_found=True,
                doc_downloaded=True,
                official_page_url=listing_fetch.final_url,
                official_pdf_url=None,
                apply_url=apply_url or listing_fetch.final_url,
                candidate_official_url=listing_fetch.final_url,
                doc_response=listing_fetch,
                hop_count=0,
                attempted_urls=attempted,
            )

        # Try top official candidates discovered on aggregator listing HTML
        for cand in candidates[: self.max_candidates_to_try]:
            attempted.append(cand.url)
            resp = self.fetcher.fetch(cand.url)
            if not resp.ok:
                last_err = resp.error or f"HTTP {resp.status_code}"
                continue

            if not self.is_official(resp.final_url):
                last_err = f"Redirected to non-official domain ({resp.final_url})"
                continue

            if resp.is_pdf:
                return OfficialResolutionResult(
                    link_found=True,
                    doc_downloaded=True,
                    official_page_url=official_webpage_seen or resp.final_url,
                    official_pdf_url=resp.final_url,
                    apply_url=apply_url,
                    candidate_official_url=cand.url,
                    doc_response=resp,
                    hop_count=1,
                    attempted_urls=attempted,
                )

            # Official HTML page reached -> inspect 1 hop deeper for detailed advertisement PDF!
            official_webpage_seen = official_webpage_seen or resp.final_url
            hop_cands, hop_apply = self.extract_official_candidates(
                html=resp.text,
                base_url=resp.final_url,
            )
            if hop_apply and not apply_url:
                apply_url = hop_apply

            hop_pdfs = [
                hc
                for hc in hop_cands
                if (_looks_like_pdf_url(hc.url) or hc.score >= 85) and hc.url not in attempted
            ]
            hop_pdf_failed = False
            for hc in hop_pdfs[: self.max_second_hop_pdfs]:
                attempted.append(hc.url)
                hop_resp = self.fetcher.fetch(hc.url)
                if hop_resp.ok and hop_resp.is_pdf and self.is_official(hop_resp.final_url):
                    return OfficialResolutionResult(
                        link_found=True,
                        doc_downloaded=True,
                        official_page_url=resp.final_url,
                        official_pdf_url=hop_resp.final_url,
                        apply_url=apply_url or resp.final_url,
                        candidate_official_url=cand.url,
                        doc_response=hop_resp,
                        hop_count=2,
                        attempted_urls=attempted,
                    )
                hop_pdf_failed = True
                last_err = hop_resp.error or f"HTTP {hop_resp.status_code}"

            visible_text = BeautifulSoup(resp.text, "html.parser").get_text(" ", strip=True)
            if hop_pdf_failed and len(visible_text) < 220:
                # Official page was only a thin landing wrapper around a dead PDF link
                continue

            return OfficialResolutionResult(
                link_found=True,
                doc_downloaded=True,
                official_page_url=resp.final_url,
                official_pdf_url=None,
                apply_url=apply_url or resp.final_url,
                candidate_official_url=cand.url,
                doc_response=resp,
                hop_count=1,
                attempted_urls=attempted,
            )

        return OfficialResolutionResult(
            link_found=True,
            doc_downloaded=False,
            official_page_url=official_webpage_seen,
            apply_url=apply_url,
            candidate_official_url=top_candidate_url,
            failure_reason=f"{self.FAILURE_PREFIX} ({last_err})",
            attempted_urls=attempted,
        )
