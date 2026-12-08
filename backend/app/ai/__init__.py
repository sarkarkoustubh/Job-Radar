"""AI extraction, CV parsing, role summarisation, and provider abstraction package."""

from app.ai.cv_parser import extract_text_from_cv_bytes, parse_cv_bytes, parse_cv_text
from app.ai.post_extractor import extract_posts
from app.utils.dates import normalize_date_str
from app.ai.provider import AIProvider, get_provider, resolve_api_key
from app.ai.summariser import generate_role_overview

__all__ = [
    "AIProvider",
    "extract_posts",
    "extract_text_from_cv_bytes",
    "generate_role_overview",
    "get_provider",
    "normalize_date_str",
    "parse_cv_bytes",
    "parse_cv_text",
    "resolve_api_key",
]
