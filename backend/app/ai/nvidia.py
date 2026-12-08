"""NVIDIA NIM (build.nvidia.com) as the fallback when Gemini is not set up, busy or failing.

The API is OpenAI-compatible: POST {base}/chat/completions with a Bearer key. The key comes from
NVIDIA_API_KEY (environment or the git-ignored .env); like the Gemini key it is developer-only, never
shown, returned or logged. The default model reads text and images, so scanned resumes work too
(PDF pages are sent as images).
"""

from __future__ import annotations

import base64
import logging
import os
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)

BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"  # fast, reads text and images
TIMEOUT_SECONDS = 90.0
MAX_TOKENS = 8192
MAX_PDF_PAGES = 4
RETRY_DELAY_SECONDS = 2.0

# Tests set this to an httpx.MockTransport; in the app it stays None (a normal connection).
_TRANSPORT: httpx.BaseTransport | None = None


def api_key() -> str:
    return os.environ.get("NVIDIA_API_KEY", "").strip()


def model_name() -> str:
    return os.environ.get("NVIDIA_MODEL", "").strip() or DEFAULT_NVIDIA_MODEL


def is_configured() -> bool:
    return bool(api_key())


def _pdf_pages_as_png(pdf: bytes) -> list[bytes]:
    try:
        try:
            import pymupdf as fitz
        except ImportError:  # pragma: no cover
            import fitz  # type: ignore[no-redef]
        doc = fitz.open(stream=pdf, filetype="pdf")
        try:
            return [doc[i].get_pixmap(dpi=110).tobytes("png") for i in range(min(len(doc), MAX_PDF_PAGES))]
        finally:
            doc.close()
    except Exception as exc:
        logger.warning("Could not turn the PDF into page images for NVIDIA (%s).", type(exc).__name__)
        return []


def _image_parts(attachments: list[tuple[bytes, str]] | None) -> list[dict[str, Any]]:
    parts: list[dict[str, Any]] = []
    for data, mime in attachments or []:
        if mime == "application/pdf":
            images = [(png, "image/png") for png in _pdf_pages_as_png(data)]
        elif mime.startswith("image/"):
            images = [(data, mime)]
        else:
            images = []
        for img, img_mime in images:
            url = f"data:{img_mime};base64,{base64.b64encode(img).decode('ascii')}"
            parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def chat(
    prompt: str,
    *,
    system_instruction: str | None = None,
    temperature: float = 0.1,
    attachments: list[tuple[bytes, str]] | None = None,
    json_mode: bool = False,
) -> str | None:
    """The model's reply text, or None when no key is set or the call fails."""
    key = api_key()
    if not key:
        return None
    images = _image_parts(attachments)
    content: Any = [{"type": "text", "text": prompt}, *images] if images else prompt
    messages: list[dict[str, Any]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    messages.append({"role": "user", "content": content})
    body: dict[str, Any] = {
        "model": model_name(),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": MAX_TOKENS,
        "stream": False,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json"}
    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS, transport=_TRANSPORT) as client:
            resp = client.post(f"{BASE_URL}/chat/completions", json=body, headers=headers)
            if resp.status_code == 400 and json_mode:  # some models do not take response_format
                body.pop("response_format", None)
                resp = client.post(f"{BASE_URL}/chat/completions", json=body, headers=headers)
            if resp.status_code in (429, 503):  # free endpoints are sometimes overloaded for a moment
                time.sleep(RETRY_DELAY_SECONDS)
                resp = client.post(f"{BASE_URL}/chat/completions", json=body, headers=headers)
        if resp.status_code != 200:
            logger.warning("NVIDIA request failed: HTTP %s (%s).", resp.status_code, resp.text[:200])
            return None
        choice = (resp.json().get("choices") or [{}])[0]
        text = ((choice.get("message") or {}).get("content") or "").strip()
        return text or None
    except Exception as exc:
        logger.warning("NVIDIA request failed (%s).", type(exc).__name__)
        return None
