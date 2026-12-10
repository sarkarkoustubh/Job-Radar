"""Work out where a careers page's jobs come from.

Most company careers pages run on a hiring platform (Workday, Greenhouse, Lever, ...). When the link is
on one, or the page embeds one, the platform's public job feed is used: fast and exact. Anything else is
read as a plain careers page.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from app.jobs.models import SourceSpec

_TOKEN = r"[A-Za-z0-9][A-Za-z0-9_.\-]*"

# Links to hiring platforms, as they appear in a careers page's address or inside its HTML
_EMBEDDED_RE = re.compile(
    r"https?://(?:"
    r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/[^\s\"'<>]+"
    r"|boards-api\.greenhouse\.io/v1/boards/[^\s\"'<>]+"
    r"|jobs(?:\.eu)?\.lever\.co/[^\s\"'<>]+"
    r"|jobs\.ashbyhq\.com/[^\s\"'<>]+"
    r"|(?:jobs|careers)\.smartrecruiters\.com/[^\s\"'<>]+"
    r"|[a-z0-9\-]+\.wd\d+\.myworkdayjobs\.com/[^\s\"'<>]+"
    r"|wd\d+\.myworkdaysite\.com/[^\s\"'<>]+"
    r"|[a-z0-9.\-]+/api/pcsx/[^\s\"'<>]*[?&]domain=[^&\s\"'<>]+"
    r"|[a-z0-9.\-]+/hcmUI/CandidateExperience/[a-z_\-]+/sites/[^\s\"'<>]+"
    r"|[a-z0-9.\-]+/hcmRestApi/resources/[^\s\"'<>]*siteNumber(?:=|%3D)[A-Za-z0-9_]+"
    r")",
    re.IGNORECASE,
)

_SKIP_WORKDAY_SITES = {"wday", "en-us", "en-gb", "en-in", "fr-fr", "de-de", "es-es", "ja-jp", "zh-cn", "pt-br"}


def detect_source(url: str) -> SourceSpec | None:
    """The hiring platform behind a URL, or None when the URL is not on a known platform."""
    url = url.strip()
    if not re.match(r"https?://", url, re.IGNORECASE):
        url = "https://" + url
    p = urlparse(url)
    host = (p.hostname or "").lower()
    parts = [unquote(x) for x in p.path.split("/") if x]
    query = parse_qs(p.query)

    if host.endswith("greenhouse.io"):
        board = (query.get("for") or [None])[0]
        if board is None and host == "boards-api.greenhouse.io" and len(parts) >= 3 and parts[:2] == ["v1", "boards"]:
            board = parts[2]
        if board is None and parts and parts[0] not in ("embed", "v1"):
            board = parts[0]
        if board and re.fullmatch(_TOKEN, board):
            return SourceSpec(platform="greenhouse", params={"board": board})
        return None
    if host in ("jobs.lever.co", "jobs.eu.lever.co") and parts and re.fullmatch(_TOKEN, parts[0]):
        params = {"site": parts[0]}
        if host == "jobs.eu.lever.co":
            params["region"] = "eu"
        return SourceSpec(platform="lever", params=params)
    if host == "jobs.ashbyhq.com" and parts and re.fullmatch(_TOKEN, parts[0]):
        return SourceSpec(platform="ashby", params={"org": parts[0]})
    if host in ("jobs.smartrecruiters.com", "careers.smartrecruiters.com") and parts and re.fullmatch(_TOKEN, parts[0]):
        return SourceSpec(platform="smartrecruiters", params={"company": parts[0]})
    m = re.fullmatch(r"([a-z0-9\-]+)\.(wd\d+)\.myworkdayjobs\.com", host)
    if m:
        # a link found inside HTML can carry trailing junk ("External_Careers&", "SPGI_Careers\\"): keep the name only
        site_parts = [re.sub(r"[^A-Za-z0-9_.\-].*$", "", x) for x in parts if x.lower() not in _SKIP_WORKDAY_SITES]
        site_parts = [x for x in site_parts if x]
        if site_parts and site_parts[0].lower() not in ("job", "details"):
            return SourceSpec(platform="workday", params={"host": host, "tenant": m.group(1), "site": site_parts[0]})
        return None
    if re.fullmatch(r"wd\d+\.myworkdaysite\.com", host) and len(parts) >= 3 and parts[0] == "recruiting":
        return SourceSpec(platform="workday", params={"host": host, "tenant": parts[1], "site": parts[2]})
    if parts[:2] == ["api", "pcsx"] and (query.get("domain") or [""])[0]:  # an Eightfold careers site's own search
        return SourceSpec(platform="eightfold", params={"host": host, "domain": query["domain"][0]})
    if host.endswith(".eightfold.ai") and (query.get("domain") or [""])[0]:
        return SourceSpec(platform="eightfold", params={"host": host, "domain": query["domain"][0]})
    if "CandidateExperience" in parts and "sites" in parts:  # an Oracle Recruiting Cloud careers site
        i = parts.index("sites")
        site = re.sub(r"[^A-Za-z0-9_].*$", "", parts[i + 1]) if i + 1 < len(parts) else ""
        if site:
            return SourceSpec(platform="oracle", params={"host": host, "site": site})
    if "hcmRestApi" in parts:
        m = re.search(r"siteNumber=([A-Za-z0-9_]+)", unquote(p.query) + unquote(p.path))
        if m:
            return SourceSpec(platform="oracle", params={"host": host, "site": m.group(1)})
    if host in ("amazon.jobs", "www.amazon.jobs"):
        return SourceSpec(platform="amazon", params={})
    return None


def find_embedded_source(html: str) -> SourceSpec | None:
    """A hiring platform linked or embedded in a careers page's HTML (the most common one wins)."""
    counts: dict[str, tuple[int, SourceSpec]] = {}
    for m in _EMBEDDED_RE.finditer(html.replace("\\/", "/")):
        spec = detect_source(m.group(0))
        if spec is not None:
            n, _ = counts.get(spec.key, (0, spec))
            counts[spec.key] = (n + 1, spec)
    if not counts:
        return None
    return max(counts.values(), key=lambda x: x[0])[1]


def discover_source(client: httpx.Client, url: str) -> tuple[SourceSpec, str | None]:
    """The best source for a careers URL: a platform in the link, a platform embedded in the page, or
    the page itself. Also returns the page title when the page was read (used to name the company)."""
    spec = detect_source(url)
    if spec is not None:
        return spec, None
    from app.jobs.connectors.page import _PageParser, fetch_page_html

    final_url, html = fetch_page_html(client, url)
    spec = detect_source(final_url) or find_embedded_source(html)
    parser = _PageParser()
    try:
        parser.feed(html[:400_000])
    except Exception:
        pass
    title = re.sub(r"\s+", " ", parser.title).strip() or None
    if spec is not None:
        return spec, title
    return SourceSpec(platform="page", params={"url": final_url}), title


_NAME_SUFFIX_RE = re.compile(
    r"(software)?(private|pvt)?(limited|ltd)$|(careers?|jobs|external|externalcareers|group|inc|llc|corporation|corp|"
    r"technologies|tech)$",
    re.IGNORECASE,
)
_GENERIC_LABELS = {"www", "careers", "career", "jobs", "job", "apply", "join", "work", "hiring", "com", "co", "in",
                   "org", "net", "io", "ai", "uk", "us", "global"}


def _tidy(token: str) -> str:
    prev = None
    while prev != token:  # strip stacked suffixes: "razorpaysoftwareprivatelimited" -> "razorpay"
        prev = token
        token = _NAME_SUFFIX_RE.sub("", token).strip("-_. ") or prev
    return re.sub(r"[_\-.]+", " ", token).strip().title()


def guess_company_name(spec: SourceSpec, url: str, page_title: str | None = None) -> str:
    """A readable company name for a new custom source: from the company's own web address when the user
    pasted its website, else from the hiring platform's board name."""
    if spec.platform == "amazon":
        return "Amazon"
    host = (urlparse(url if "://" in url else "https://" + url).hostname or "").lower()
    on_platform = detect_source(url) is not None
    if not on_platform:
        labels = [x for x in host.split(".") if x not in _GENERIC_LABELS]
        if labels:
            return _tidy(labels[-1] if len(labels) > 1 and len(labels[-1]) > 2 else labels[0])
    token = spec.params.get("tenant") if spec.platform == "workday" else (
        spec.params.get("board") or spec.params.get("site") or spec.params.get("org") or spec.params.get("company")
    )
    if token:
        return _tidy(token)
    return page_title[:80] if page_title else host
