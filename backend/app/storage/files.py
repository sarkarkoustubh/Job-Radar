"""Content-addressed SHA-256 local artifact store (data/artifacts/<sha256>.<ext>)."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urlparse

from app.config import ARTIFACTS_DIR

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

_CONTENT_TYPE_MAP: dict[str, str] = {
    "application/pdf": "pdf",
    "text/html": "html",
    "application/xhtml+xml": "html",
    "text/plain": "txt",
    "application/json": "json",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/msword": "doc",
    "image/png": "png",
    "image/jpeg": "jpg",
}

_MEDIA_TYPE_MAP: dict[str, str] = {
    "pdf": "application/pdf",
    "html": "text/html; charset=utf-8",
    "htm": "text/html; charset=utf-8",
    "txt": "text/plain; charset=utf-8",
    "json": "application/json",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}


def compute_sha256(data: bytes) -> str:
    """Return lowercase 64-char hex SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def normalize_ext(
    ext: str | None = None,
    content_type: str | None = None,
    url: str | None = None,
    data: bytes | None = None,
) -> str:
    """Infer a safe, lowercase file extension without leading dot."""
    if ext:
        cleaned = re.sub(r"[^a-z0-9]", "", ext.strip().lower().lstrip("."))
        if cleaned:
            return "html" if cleaned == "htm" else cleaned

    if data:
        head = data[:64].lstrip()
        if data.startswith(b"%PDF-"):
            return "pdf"
        if head.lower().startswith((b"<!doctype html", b"<html")):
            return "html"

    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime in _CONTENT_TYPE_MAP:
            return _CONTENT_TYPE_MAP[mime]

    if url:
        parsed_path = urlparse(url).path
        suffix = Path(parsed_path).suffix.lower().lstrip(".")
        cleaned_suffix = re.sub(r"[^a-z0-9]", "", suffix)
        if cleaned_suffix in {"pdf", "html", "htm", "txt", "docx", "doc", "png", "jpg", "jpeg"}:
            return "html" if cleaned_suffix == "htm" else cleaned_suffix

    return "bin"


def _sanitize_sha256_and_ext(sha256_or_filename: str, ext: str | None = None) -> tuple[str, str | None]:
    """Validate SHA-256 hex token (preventing path traversal) and extract optional suffix."""
    token = sha256_or_filename.strip().lower()
    inferred_ext = ext
    if "." in token:
        stem, dot_ext = token.split(".", 1)
        token = stem
        if not inferred_ext and dot_ext:
            inferred_ext = re.sub(r"[^a-z0-9]", "", dot_ext)
    if not _SHA256_RE.match(token):
        raise ValueError(f"Invalid SHA-256 digest: {sha256_or_filename!r}")
    clean_ext = re.sub(r"[^a-z0-9]", "", inferred_ext.lower().lstrip(".")) if inferred_ext else None
    return token, (clean_ext or None)


def save_artifact(
    data: bytes,
    ext: str | None = None,
    content_type: str | None = None,
    url: str | None = None,
    artifacts_dir: Path | None = None,
) -> tuple[str, Path]:
    """Save raw bytes in content-addressed store data/artifacts/<sha256>.<ext>.

    Returns:
        (sha256_hex, stored_file_path)
    """
    target_dir = artifacts_dir or ARTIFACTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    sha256 = compute_sha256(data)
    resolved_ext = normalize_ext(ext=ext, content_type=content_type, url=url, data=data)
    target_path = target_dir / f"{sha256}.{resolved_ext}"

    if not target_path.exists():
        tmp_path = target_dir / f".{sha256}.{resolved_ext}.tmp"
        tmp_path.write_bytes(data)
        tmp_path.replace(target_path)

    return sha256, target_path


def get_artifact_path(
    sha256: str,
    ext: str | None = None,
    artifacts_dir: Path | None = None,
) -> Path | None:
    """Locate stored artifact path by SHA-256 (with or without extension)."""
    try:
        clean_sha, clean_ext = _sanitize_sha256_and_ext(sha256, ext)
    except ValueError:
        return None

    target_dir = artifacts_dir or ARTIFACTS_DIR
    if not target_dir.exists():
        return None

    if clean_ext:
        exact = target_dir / f"{clean_sha}.{clean_ext}"
        if exact.is_file():
            return exact

    # Fallback: locate any stored extension matching <sha256>.* (preferring .pdf then .html)
    matches = [p for p in target_dir.glob(f"{clean_sha}.*") if p.is_file() and not p.name.startswith(".")]
    if not matches:
        return None

    priority = {".pdf": 0, ".html": 1, ".txt": 2}
    matches.sort(key=lambda p: priority.get(p.suffix.lower(), 99))
    return matches[0]


def artifact_exists(
    sha256: str,
    ext: str | None = None,
    artifacts_dir: Path | None = None,
) -> bool:
    """Return True if an artifact with this SHA-256 exists on disk."""
    return get_artifact_path(sha256, ext=ext, artifacts_dir=artifacts_dir) is not None


def read_artifact(
    sha256: str,
    ext: str | None = None,
    artifacts_dir: Path | None = None,
) -> bytes:
    """Read raw bytes of a stored artifact by SHA-256, raising FileNotFoundError if absent."""
    path = get_artifact_path(sha256, ext=ext, artifacts_dir=artifacts_dir)
    if path is None:
        raise FileNotFoundError(f"Artifact not found for sha256={sha256!r}")
    return path.read_bytes()


def guess_media_type(path: Path | str) -> str:
    """Return HTTP Content-Type header string for a stored artifact path."""
    ext = Path(path).suffix.lower().lstrip(".")
    return _MEDIA_TYPE_MAP.get(ext, "application/octet-stream")
