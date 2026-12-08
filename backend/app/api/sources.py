"""Recruitment website sources & 'Add Website' test-preview REST endpoints (`/api/sources`)."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.generic_config import test_preview
from app.db.database import get_db
from app.db.models import Source, SourceRun, utcnow
from app.db.seed import seed_db

router = APIRouter(prefix="/api/sources", tags=["sources"])


class SourceCreatePayload(BaseModel):
    name: str
    key: str | None = None
    base_url: str | None = None
    source_type: str = "generic_config"
    category: str = "custom"
    enabled: bool = True
    allowed_domains: list[str] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class SourceUpdatePayload(BaseModel):
    name: str | None = None
    base_url: str | None = None
    source_type: str | None = None
    enabled: bool | None = None
    allowed_domains: list[str] | None = None
    config: dict[str, Any] | None = None
    notes: str | None = None


def _slugify_key(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug[:60] or "custom_site"


def _collect_domains_for_config(
    base_url: str,
    cfg: dict[str, Any],
    existing: list[str] | None = None,
) -> list[str]:
    """Collect allowed hostnames from base_url, listing_url, ajax_url, json_api_url, rss_url, etc."""
    domains: list[str] = []
    for d in existing or []:
        clean = str(d).lower().strip().strip(".")
        if clean and clean not in domains:
            domains.append(clean)

    candidate_urls = [
        base_url,
        str(cfg.get("listing_url") or ""),
        str(cfg.get("ajax_url") or ""),
        str(cfg.get("json_api_url") or ""),
        str(cfg.get("api_url") or ""),
        str(cfg.get("rss_url") or ""),
        str(cfg.get("page_url_template") or ""),
    ]
    for raw_u in candidate_urls:
        u = raw_u.strip()
        if not u:
            continue
        host = (urlparse(u).hostname or "").lower().strip(".")
        if not host:
            continue
        if host not in domains:
            domains.append(host)
        bare = host[4:] if host.startswith("www.") else host
        if bare and bare not in domains:
            domains.append(bare)
        if bare and bare not in ("localhost", "127.0.0.1") and f"www.{bare}" not in domains:
            domains.append(f"www.{bare}")
    return domains


def serialize_source(db: Session, src: Source) -> dict[str, Any]:
    last_sr = db.scalars(
        select(SourceRun)
        .where(SourceRun.source_id == src.id)
        .order_by(SourceRun.id.desc())
        .limit(1)
    ).first()

    if src.health_alert:
        health_status = "alert"
    elif src.last_status == "COMPLETE":
        health_status = "healthy"
    elif src.last_status in ("INCOMPLETE", "FAILED"):
        health_status = "warning"
    else:
        health_status = "untested"

    return {
        "id": src.id,
        "key": src.key,
        "name": src.name,
        "source_type": src.source_type,
        "category": src.category,
        "base_url": src.base_url,
        "allowed_domains": src.get_allowed_domains(),
        "enabled": src.enabled,
        "is_builtin": src.is_builtin,
        "tier": 1 if src.is_builtin else 2,
        "config": src.get_config(),
        "notes": src.notes,
        "baseline_count": src.baseline_count,
        "health_status": health_status,
        "health_alert": src.health_alert,
        "last_status": src.last_status,
        "last_run_at": src.last_run_at.isoformat() if src.last_run_at else None,
        "last_discovered_count": last_sr.discovered_count if last_sr is not None else None,
        "created_at": src.created_at.isoformat() if src.created_at else None,
        "updated_at": src.updated_at.isoformat() if src.updated_at else None,
    }


@router.get("")
def list_sources(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    sources = list(db.scalars(select(Source).order_by(Source.id.asc())).all())
    if not sources:
        seed_db(db)
        sources = list(db.scalars(select(Source).order_by(Source.id.asc())).all())
    return [serialize_source(db, s) for s in sources]


@router.post("/test")
def test_source_preview(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """Run live CSS-selector & load-more pagination preview via `generic_config.test_preview`.

    Accepts either a flat config dict or `{ "config": { ... }, ... }` and forwards
    every pagination/load-more key unchanged (`pagination_mode`, `ajax_url`, `ajax_method`,
    `ajax_params_template`, `ajax_response_type`, `json_items_path`, `json_html_field`, etc.).
    """
    nested = payload.get("config")
    if isinstance(nested, dict):
        cfg = dict(nested)
        for k, v in payload.items():
            if k not in ("config", "id") and k not in cfg and v is not None:
                cfg[k] = v
    else:
        cfg = {k: v for k, v in payload.items() if k != "id"}

    result = test_preview(cfg)
    err = result.get("error")
    return {
        **result,
        "page_url": result.get("listing_url") or cfg.get("listing_url") or "",
        "errors": result.get("errors") if isinstance(result.get("errors"), list) else ([err] if err else []),
    }


@router.post("")
def create_source(
    payload: SourceCreatePayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cfg = dict(payload.config or {})
    listing_url = str(cfg.get("listing_url") or payload.base_url or "").strip()
    base_url = (payload.base_url or "").strip()
    if not base_url and listing_url:
        parsed = urlparse(listing_url)
        base_url = (
            f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else listing_url
        )
    if not base_url:
        raise HTTPException(status_code=400, detail="Either base_url or config.listing_url is required")

    if "listing_url" not in cfg:
        cfg["listing_url"] = base_url

    base_key = _slugify_key(payload.key or payload.name)
    unique_key = base_key
    suffix = 2
    while db.scalars(select(Source).where(Source.key == unique_key).limit(1)).first() is not None:
        unique_key = f"{base_key}_{suffix}"
        suffix += 1

    allowed = (
        list(payload.allowed_domains)
        if payload.allowed_domains
        else _collect_domains_for_config(base_url, cfg)
    )

    src = Source(
        key=unique_key,
        name=payload.name.strip() or unique_key,
        source_type=payload.source_type or "generic_config",
        category=payload.category or "custom",
        base_url=base_url,
        allowed_domains_json=json.dumps(allowed, ensure_ascii=False),
        config_json=json.dumps(cfg, ensure_ascii=False),
        enabled=payload.enabled,
        is_builtin=False,
        notes=payload.notes,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return serialize_source(db, src)


@router.patch("/{source_id}")
@router.put("/{source_id}")
def update_source(
    source_id: int,
    payload: SourceUpdatePayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    src = db.get(Source, source_id)
    if src is None:
        raise HTTPException(status_code=404, detail=f"Source {source_id} not found")

    if payload.name is not None and payload.name.strip():
        src.name = payload.name.strip()
    if payload.base_url is not None and payload.base_url.strip():
        src.base_url = payload.base_url.strip()
    if payload.source_type is not None and payload.source_type.strip():
        src.source_type = payload.source_type.strip()
    if payload.enabled is not None:
        src.enabled = payload.enabled
    if payload.config is not None:
        merged_cfg = {**src.get_config(), **payload.config}
        src.set_config(merged_cfg)
        if payload.allowed_domains is None and not src.is_builtin:
            updated_domains = _collect_domains_for_config(
                src.base_url,
                merged_cfg,
                existing=src.get_allowed_domains(),
            )
            src.allowed_domains_json = json.dumps(updated_domains, ensure_ascii=False)
    if payload.allowed_domains is not None:
        src.allowed_domains_json = json.dumps(payload.allowed_domains, ensure_ascii=False)
    if payload.notes is not None:
        src.notes = payload.notes

    src.updated_at = utcnow()
    db.commit()
    db.refresh(src)
    return serialize_source(db, src)


@router.delete("/{source_id}")
def delete_source(source_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    src = db.get(Source, source_id)
    if src is None:
        raise HTTPException(status_code=404, detail=f"Source {source_id} not found")
    if src.is_builtin:
        raise HTTPException(status_code=400, detail="Built-in sources cannot be deleted; disable them instead")
    db.delete(src)
    db.commit()
    return {"deleted": True, "id": source_id}
