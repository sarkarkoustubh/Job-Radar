"""Swappable AI provider abstraction supporting Gemini API + deterministic offline fallback."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from app.config import DEFAULT_GEMINI_MODEL, settings

logger = logging.getLogger(__name__)

try:
    from google import genai
    from google.genai import types as genai_types

    _HAS_GENAI_SDK = True
except Exception:  # pragma: no cover - graceful when package unavailable
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]
    _HAS_GENAI_SDK = False


def _strip_json_fences(raw: str) -> str:
    """Remove optional markdown ```json ... ``` fences around JSON text."""
    cleaned = raw.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def resolve_api_key(explicit_key: str | None = None) -> str:
    """Resolve Gemini API key from explicit arg, environment, app settings, or DB Setting."""
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()
    env_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    if env_key.strip():
        return env_key.strip()
    cfg_key = getattr(settings, "gemini_api_key", "") or ""
    if cfg_key.strip():
        return cfg_key.strip()
    try:
        from app.config import DB_PATH

        if DB_PATH.exists():
            from app.db.database import SessionLocal
            from app.db.models import Setting

            with SessionLocal() as db:
                row = db.query(Setting).filter(Setting.key == "gemini_api_key").first()
                if row:
                    val = row.get_value()
                    if isinstance(val, str) and val.strip():
                        return val.strip()
    except Exception:
        pass
    return ""


class AIProvider:
    """Swappable LLM/Vision provider with automatic offline fallback detection.

    When a Gemini API key is configured, uses ``google-genai`` (default model
    ``gemini-3.1-flash-lite``, free tier) for structured JSON extraction, CV parsing, role
    summarisation, and Vision OCR. When no API key is set (or on transient API
    failures), methods return ``None`` cleanly so callers seamlessly execute
    their deterministic heuristic/rule-based fallback without crashing.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key: str = resolve_api_key(api_key)
        self.model: str = (
            (model or "").strip()
            or os.environ.get("GEMINI_MODEL", "").strip()
            or getattr(settings, "gemini_model", "")
            or DEFAULT_GEMINI_MODEL
        )
        self._client: Any | None = None

    @property
    def is_configured(self) -> bool:
        """True when a non-empty Gemini API key and the google-genai SDK are available."""
        return bool(self.api_key and _HAS_GENAI_SDK)

    @property
    def mode(self) -> str:
        """Return active provider mode ('gemini' or 'deterministic_fallback')."""
        return "gemini" if self.is_configured else "deterministic_fallback"

    def _get_client(self) -> Any | None:
        if not self.is_configured:
            return None
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate_json(
        self,
        prompt: str,
        response_schema: Any = None,
        system_instruction: str | None = None,
        temperature: float = 0.1,
        attachments: list[tuple[bytes, str]] | None = None,
    ) -> Any | None:
        """Generate structured JSON using Gemini, or return None if unconfigured/failed.

        If ``response_schema`` is a Pydantic BaseModel subclass, returns either
        the parsed Pydantic instance (when populated by SDK) or parsed JSON dict/list.
        ``attachments`` are (bytes, mime_type) pairs, e.g. a PDF or image the model should read.
        """
        client = self._get_client()
        if client is None or genai_types is None:
            return None

        try:
            cfg_kwargs: dict[str, Any] = {
                "temperature": temperature,
                "response_mime_type": "application/json",
            }
            if response_schema is not None:
                cfg_kwargs["response_schema"] = response_schema
            if system_instruction:
                cfg_kwargs["system_instruction"] = system_instruction

            config = genai_types.GenerateContentConfig(**cfg_kwargs)
            contents: Any = prompt
            if attachments:
                contents = [genai_types.Part.from_bytes(data=data, mime_type=mime) for data, mime in attachments]
                contents.append(prompt)
            response = client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )

            parsed = getattr(response, "parsed", None)
            if parsed is not None:
                return parsed

            raw_text = getattr(response, "text", None) or ""
            if not raw_text.strip():
                return None
            data = json.loads(_strip_json_fences(raw_text))
            if (
                response_schema is not None
                and hasattr(response_schema, "model_validate")
                and isinstance(data, dict)
            ):
                return response_schema.model_validate(data)
            return data
        except Exception as exc:
            logger.warning("Gemini generate_json failed (%s); falling back to deterministic logic.", exc)
            return None

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        temperature: float = 0.2,
    ) -> str | None:
        """Generate plain text using Gemini, or return None if unconfigured/failed."""
        client = self._get_client()
        if client is None or genai_types is None:
            return None

        try:
            cfg_kwargs: dict[str, Any] = {"temperature": temperature}
            if system_instruction:
                cfg_kwargs["system_instruction"] = system_instruction
            config = genai_types.GenerateContentConfig(**cfg_kwargs)
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )
            raw_text = getattr(response, "text", None) or ""
            return raw_text.strip() or None
        except Exception as exc:
            logger.warning("Gemini generate_text failed (%s); falling back to deterministic logic.", exc)
            return None

    def ocr_image_bytes(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        prompt: str | None = None,
    ) -> str | None:
        """Extract verbatim text from a scanned document image using Gemini Vision."""
        client = self._get_client()
        if client is None or genai_types is None or not image_bytes:
            return None

        ocr_prompt = prompt or (
            "Extract all text verbatim from this official recruitment advertisement page. "
            "Preserve headings, advertisement numbers, post titles, tables, vacancy counts, "
            "pay levels, eligibility criteria, dates, and URLs accurately."
        )
        try:
            part = genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
            config = genai_types.GenerateContentConfig(temperature=0.0)
            response = client.models.generate_content(
                model=self.model,
                contents=[part, ocr_prompt],
                config=config,
            )
            text = getattr(response, "text", None) or ""
            return text.strip() or None
        except Exception as exc:
            logger.warning("Gemini Vision OCR failed (%s).", exc)
            return None

    def ocr_pdf_bytes(self, pdf_bytes: bytes, max_pages: int = 25) -> str | None:
        """Render scanned PDF pages via PyMuPDF and run Gemini Vision OCR per page."""
        if not self.is_configured or not pdf_bytes:
            return None
        try:
            try:
                import pymupdf as fitz
            except ImportError:  # pragma: no cover
                import fitz  # type: ignore[no-redef]

            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            page_texts: list[str] = []
            try:
                total = min(len(doc), max_pages)
                for idx in range(total):
                    page = doc[idx]
                    pix = page.get_pixmap(dpi=200)
                    png_bytes = pix.tobytes("png")
                    extracted = self.ocr_image_bytes(png_bytes, mime_type="image/png")
                    if extracted:
                        page_texts.append(extracted)
            finally:
                doc.close()
            combined = "\n\n".join(page_texts).strip()
            return combined or None
        except Exception as exc:
            logger.warning("Gemini PDF OCR failed (%s).", exc)
            return None


def get_provider(api_key: str | None = None, model: str | None = None) -> AIProvider:
    """Instantiate an AIProvider with optional explicit API key and model override."""
    return AIProvider(api_key=api_key, model=model)


def get_configured_api_key(db: Any) -> str | None:
    """The Gemini key for this server: one saved in the settings table (older versions), else
    GEMINI_API_KEY from the environment or the git-ignored .env. It is never exposed through the API."""
    from app.db.models import Setting

    row = db.get(Setting, "gemini_api_key")
    if row is not None:
        val = row.get_value()
        if isinstance(val, str) and val.strip():
            return val.strip()
    return resolve_api_key(None) or None
