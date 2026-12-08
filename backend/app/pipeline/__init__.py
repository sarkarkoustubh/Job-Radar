"""Strict state-machine pipeline package for Job Radar."""

from app.pipeline.auditor import CompletenessAuditor, SourceAuditReport
from app.pipeline.dedupe import (
    attach_sighting_idempotent,
    build_org_advt_dedupe_key,
    find_duplicate_by_org_advt,
    find_duplicate_by_sha256,
    merge_into_canonical_ad,
    normalize_advt_no,
    normalize_organization,
    organizations_match,
)
from app.pipeline.extractor import DocumentExtractor, ExtractionResult
from app.pipeline.fetcher import FetchResponse, Fetcher
from app.pipeline.official_resolver import (
    OfficialLinkResolver,
    OfficialResolutionResult,
    is_official_url,
)
from app.pipeline.runner import (
    PipelineRunner,
    evaluate_post_for_profile,
    get_active_or_default_profile,
    get_configured_api_key,
    persist_or_update_evaluation,
)

__all__ = [
    "CompletenessAuditor",
    "DocumentExtractor",
    "ExtractionResult",
    "FetchResponse",
    "Fetcher",
    "OfficialLinkResolver",
    "OfficialResolutionResult",
    "PipelineRunner",
    "SourceAuditReport",
    "attach_sighting_idempotent",
    "build_org_advt_dedupe_key",
    "evaluate_post_for_profile",
    "find_duplicate_by_org_advt",
    "find_duplicate_by_sha256",
    "get_active_or_default_profile",
    "get_configured_api_key",
    "is_official_url",
    "merge_into_canonical_ad",
    "normalize_advt_no",
    "normalize_organization",
    "organizations_match",
    "persist_or_update_evaluation",
]
