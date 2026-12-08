"""Gemini provider (optional: everything works without an API key)."""

from app.ai.provider import AIProvider, get_provider, resolve_api_key

__all__ = ["AIProvider", "get_provider", "resolve_api_key"]
