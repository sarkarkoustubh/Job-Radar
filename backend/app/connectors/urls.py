"""Host/URL helpers: exact domain allow-listing, official-domain detection, URL canonicalisation."""

from __future__ import annotations

from urllib.parse import urlparse

from app.config import OFFICIAL_DOMAIN_SUFFIXES

# Aggregator, ad, and social domains excluded when extracting official links from listings
NON_OFFICIAL_HOSTS: frozenset[str] = frozenset(
    {
        "freejobalert.com",
        "sarkariresult.com",
        "indgovtjobs.in",
        "facultytick.com",
        "scifellow.com",
        "facebook.com",
        "fb.com",
        "twitter.com",
        "x.com",
        "instagram.com",
        "youtube.com",
        "youtu.be",
        "t.me",
        "telegram.me",
        "telegram.org",
        "wa.me",
        "whatsapp.com",
        "api.whatsapp.com",
        "play.google.com",
        "apps.apple.com",
        "itunes.apple.com",
        "linkedin.com",
        "pinterest.com",
        "google.com",
        "blogger.com",
        "wordpress.org",
        "wordpress.com",
        "doubleclick.net",
        "googlesyndication.com",
        "addtoany.com",
        "gravatar.com",
        "w3.org",
        "schema.org",
    }
)


# Verified non-.gov.in/.ac.in Indian public-sector / research / banking institution domains
VERIFIED_PUBLIC_INSTITUTIONS: frozenset[str] = frozenset(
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
        "rbi.org.in",
        "sebi.gov.in",
    }
)


class DomainNotAllowedError(ValueError):
    """Raised when a connector attempts to access a URL outside its strict domain allowlist."""


def normalize_host(url: str) -> str:
    """Return lowercase hostname without trailing dot."""
    try:
        return (urlparse(url).hostname or "").lower().strip(".")
    except ValueError:
        return ""


def strip_www(host: str) -> str:
    host = host.lower().strip(".")
    return host[4:] if host.startswith("www.") else host


def is_host_exact_allowed(url: str, allowed_domains: set[str] | list[str] | tuple[str, ...]) -> bool:
    """Strictly check that URL hostname matches one of allowed_domains exactly.

    Rejects lookalike/clone domains such as `sarkariresult.com.cm`,
    `freejobalert.com.in`, or `fake-sarkariresult.com`.
    """
    if not allowed_domains:
        return True
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower().strip(".")
    if not host:
        return False
    normalized = {d.lower().strip(".") for d in allowed_domains if d and d.strip()}
    return host in normalized


def is_official_domain(url: str) -> bool:
    """Return True if URL belongs to a government, academic, or verified public institution domain."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    host = strip_www(parsed.hostname or "")
    if not host:
        return False
    for blocked in NON_OFFICIAL_HOSTS:
        if host == blocked or host.endswith(f".{blocked}"):
            return False
    for suffix in OFFICIAL_DOMAIN_SUFFIXES:
        if host.endswith(suffix.lower()):
            return True
    if host.endswith(".gov") or host.endswith(".mil.in") or host.endswith(".edu"):
        return True
    for inst in VERIFIED_PUBLIC_INSTITUTIONS:
        if host == inst or host.endswith(f".{inst}"):
            return True
    return False


def canonicalize_url(url: str) -> str:
    """Normalize URL for deduplication across listing & RSS/sitemap sources."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    return parsed._replace(scheme=scheme, netloc=netloc, path=path, fragment="").geturl()
