"""Cross-website advertisement de-duplication for Job Radar.

De-duplicates official advertisements across overlapping websites by:
1. Official document SHA-256 (`doc_sha256`) for standalone official PDFs/webpages, OR
2. Normalized `(organization, advt_no)` key across websites and e-paper segments.

Attaches all `AdSighting` rows to the canonical `Advertisement` so each official
notification is parsed once while tracking every website where it was seen.
"""

from __future__ import annotations

import re
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AdSighting, Advertisement, Post
from app.schemas import AdState, Sighting

_ORG_STOPWORDS = frozenset(
    {
        "of",
        "the",
        "and",
        "for",
        "in",
        "at",
        "india",
        "indian",
        "government",
        "govt",
        "ministry",
        "department",
        "dept",
        "limited",
        "ltd",
        "autonomous",
    }
)

_INVALID_ADVT_VALUES = frozenset(
    {
        "",
        "na",
        "n/a",
        "nil",
        "none",
        "null",
        "unknown",
        "notmentioned",
        "notavailable",
    }
)

_ADVT_PREFIX_RE = re.compile(
    r"^(?:advertisement|advt\.?|notification|ref\.?|reference|notice)\s*(?:no\.?|number)?\s*[:.\-]?\s*",
    re.IGNORECASE,
)


def normalize_advt_no(advt_no: str | None) -> str:
    """Return canonical alphanumeric advertisement number token, or '' if unusable."""
    if not advt_no:
        return ""
    cleaned = _ADVT_PREFIX_RE.sub("", advt_no.strip())
    compact = re.sub(r"[^a-z0-9]+", "", cleaned.lower())
    if compact in _INVALID_ADVT_VALUES or len(compact) < 3:
        return ""
    # Reject bare 4-digit year alone (e.g. "2026")
    if re.fullmatch(r"20\d{2}", compact):
        return ""
    return compact


def normalize_organization(org: str | None) -> tuple[str, set[str], str]:
    """Return (canonical_org, significant_tokens, acronym) for flexible org matching."""
    if not org:
        return "", set(), ""
    lowered = org.lower()
    # Check parenthetical acronym first, e.g. "Maulana Azad National Institute of Technology (MANIT)"
    paren_acronyms = re.findall(r"\(([a-z]{3,10})\)", lowered)
    words = [w for w in re.findall(r"[a-z0-9]+", lowered) if len(w) > 1]
    sig_tokens = {w for w in words if w not in _ORG_STOPWORDS}
    canonical = " ".join(sorted(sig_tokens)) if sig_tokens else " ".join(words)

    if paren_acronyms:
        acronym = paren_acronyms[0]
    else:
        initial_letters = [w[0] for w in words if w not in _ORG_STOPWORDS and w[0].isalpha()]
        acronym = "".join(initial_letters) if len(initial_letters) >= 3 else ""
    return canonical, sig_tokens, acronym


def build_org_advt_dedupe_key(organization: str | None, advt_no: str | None) -> str | None:
    """Build canonical dedupe key `org_advt:<org>:<advt>` when both org and advt_no are meaningful."""
    norm_advt = normalize_advt_no(advt_no)
    if not norm_advt:
        return None
    canonical_org, sig_tokens, _ = normalize_organization(organization)
    if not canonical_org and not sig_tokens:
        return None
    return f"org_advt:{canonical_org}:{norm_advt}"


def organizations_match(org_a: str | None, org_b: str | None) -> bool:
    """Return True if two organization strings refer to the same institution."""
    can_a, tok_a, acr_a = normalize_organization(org_a)
    can_b, tok_b, acr_b = normalize_organization(org_b)
    if not can_a or not can_b:
        return False
    if can_a == can_b:
        return True
    # Acronym match: e.g. "MANIT Bhopal" (`tok_b={'manit','bhopal'}`) vs full MANIT name (`acr_a='manitb'` / `'manit'`)
    if acr_a and (acr_a in tok_b or any(acr_a.startswith(t) and len(t) >= 4 for t in tok_b)):
        return True
    if acr_b and (acr_b in tok_a or any(acr_b.startswith(t) and len(t) >= 4 for t in tok_a)):
        return True
    if tok_a and tok_b:
        overlap = len(tok_a & tok_b) / min(len(tok_a), len(tok_b))
        if overlap >= 0.65:
            return True
    return False


def is_epaper_multi_segment(sighting: Sighting) -> bool:
    """Return True when a sighting is one segment carved out of a multi-ad newspaper/e-paper PDF."""
    url_lower = (sighting.listing_url or "").lower()
    snippet = (sighting.raw_snippet or "").strip()
    if snippet.startswith("SCANNED_PDF_REQUIRES_OCR:"):
        return False
    if any(tok in url_lower for tok in ("#seg=", "segment=", "#ad=", "&ad=", "#ocr_ad=")):
        return True
    if sighting.source_key == "pdf_watch" and snippet and "eneversion" in url_lower:
        return True
    return False


def find_existing_by_listing_url(db: Session, listing_url: str) -> Advertisement | None:
    """Locate an Advertisement that already recorded this exact listing_url sighting."""
    if not listing_url:
        return None
    sighting_row = db.scalars(
        select(AdSighting).where(AdSighting.listing_url == listing_url).limit(1)
    ).first()
    if sighting_row is not None:
        return db.get(Advertisement, sighting_row.advertisement_id)
    return None


def find_duplicate_by_sha256(
    db: Session,
    doc_sha256: str,
    exclude_ad_id: int | None = None,
    allow_evaluated_only: bool = True,
) -> Advertisement | None:
    """Find an existing Advertisement with identical official `doc_sha256`."""
    if not doc_sha256:
        return None
    stmt = select(Advertisement).where(Advertisement.doc_sha256 == doc_sha256)
    if exclude_ad_id is not None:
        stmt = stmt.where(Advertisement.id != exclude_ad_id)
    if allow_evaluated_only:
        stmt = stmt.where(
            Advertisement.state.in_(
                [AdState.POSTS_EXTRACTED.value, AdState.EVALUATED.value]
            )
        )
    candidates = list(db.scalars(stmt.order_by(Advertisement.id.asc())).all())
    for cand in candidates:
        # Do not merge unrelated segments of a multi-ad e-paper solely by shared newspaper SHA-256
        if cand.dedupe_key and cand.dedupe_key.startswith("epaper_seg:"):
            continue
        return cand
    return None


def find_duplicate_by_org_advt(
    db: Session,
    organization: str | None,
    advt_no: str | None,
    exclude_ad_id: int | None = None,
) -> Advertisement | None:
    """Find an existing canonical Advertisement matching normalized `(organization, advt_no)`."""
    norm_advt = normalize_advt_no(advt_no)
    if not norm_advt or not organization:
        return None

    exact_key = build_org_advt_dedupe_key(organization, advt_no)
    if exact_key:
        stmt = select(Advertisement).where(Advertisement.dedupe_key == exact_key)
        if exclude_ad_id is not None:
            stmt = stmt.where(Advertisement.id != exclude_ad_id)
        exact_match = db.scalars(stmt.order_by(Advertisement.id.asc()).limit(1)).first()
        if exact_match is not None:
            return exact_match

    # Secondary check across existing advertisements with matching normalized advt_no + org equivalence
    stmt_all = select(Advertisement).where(Advertisement.advt_no.is_not(None))
    if exclude_ad_id is not None:
        stmt_all = stmt_all.where(Advertisement.id != exclude_ad_id)

    for cand in db.scalars(stmt_all.order_by(Advertisement.id.asc())).all():
        if normalize_advt_no(cand.advt_no) == norm_advt and organizations_match(
            organization, cand.organization
        ):
            return cand
    return None


def attach_sighting_idempotent(
    db: Session,
    advertisement: Advertisement,
    sighting: Sighting,
    source_id: int | None = None,
    source_run_id: int | None = None,
    run_id: int | None = None,
) -> AdSighting:
    """Attach a Sighting to an Advertisement without creating duplicate (ad, source_key, listing_url) rows."""
    existing = db.scalars(
        select(AdSighting)
        .where(
            AdSighting.advertisement_id == advertisement.id,
            AdSighting.source_key == sighting.source_key,
            AdSighting.listing_url == sighting.listing_url,
        )
        .limit(1)
    ).first()

    if existing is not None:
        if source_run_id is not None:
            existing.source_run_id = source_run_id
        if run_id is not None:
            existing.run_id = run_id
        if source_id is not None and existing.source_id is None:
            existing.source_id = source_id
        return existing

    row = AdSighting(
        advertisement_id=advertisement.id,
        source_id=source_id,
        source_run_id=source_run_id,
        run_id=run_id,
        source_key=sighting.source_key,
        source_name=sighting.source_name,
        listing_url=sighting.listing_url,
        title=sighting.title,
        listed_date=sighting.listed_date,
        page_number=sighting.page_number,
        raw_snippet=sighting.raw_snippet or "",
        direct_official_url=sighting.direct_official_url,
    )
    db.add(row)
    db.flush()
    return row


def merge_into_canonical_ad(
    db: Session,
    duplicate_ad: Advertisement,
    canonical_ad: Advertisement,
) -> Advertisement:
    """Move all AdSighting rows from `duplicate_ad` onto `canonical_ad` and remove `duplicate_ad`."""
    if duplicate_ad.id == canonical_ad.id:
        return canonical_ad

    # Enrich canonical URLs if duplicate discovered a direct official PDF or apply link
    if not canonical_ad.official_pdf_url and duplicate_ad.official_pdf_url:
        canonical_ad.official_pdf_url = duplicate_ad.official_pdf_url
    if not canonical_ad.official_page_url and duplicate_ad.official_page_url:
        canonical_ad.official_page_url = duplicate_ad.official_page_url
    if not canonical_ad.apply_url and duplicate_ad.apply_url:
        canonical_ad.apply_url = duplicate_ad.apply_url

    dup_sightings = list(
        db.scalars(
            select(AdSighting).where(AdSighting.advertisement_id == duplicate_ad.id)
        ).all()
    )
    for s_row in dup_sightings:
        already_on_canonical = db.scalars(
            select(AdSighting)
            .where(
                AdSighting.advertisement_id == canonical_ad.id,
                AdSighting.source_key == s_row.source_key,
                AdSighting.listing_url == s_row.listing_url,
            )
            .limit(1)
        ).first()
        if already_on_canonical is not None:
            already_on_canonical.source_run_id = s_row.source_run_id or already_on_canonical.source_run_id
            already_on_canonical.run_id = s_row.run_id or already_on_canonical.run_id
            db.delete(s_row)
        else:
            s_row.advertisement_id = canonical_ad.id

    # Delete any newly created duplicate posts if duplicate_ad had begun extracting
    for p in list(db.scalars(select(Post).where(Post.advertisement_id == duplicate_ad.id)).all()):
        db.delete(p)

    db.flush()
    db.delete(duplicate_ad)
    db.flush()
    return canonical_ad
