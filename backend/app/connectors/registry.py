"""Connector plugin registry: `@register_connector` and lookup by source key."""

from __future__ import annotations

from typing import Any, Callable

import httpx

from app.connectors.base import BaseConnector

CONNECTOR_REGISTRY: dict[str, type[BaseConnector]] = {}


def register_connector(source_key: str) -> Callable[[type[BaseConnector]], type[BaseConnector]]:
    """Class decorator registering a connector plugin under `source_key`."""

    def _decorator(cls: type[BaseConnector]) -> type[BaseConnector]:
        CONNECTOR_REGISTRY[source_key] = cls
        if not cls.source_key:
            cls.source_key = source_key
        return cls

    return _decorator


def list_connectors() -> list[str]:
    """Return sorted registered connector keys."""
    return sorted(CONNECTOR_REGISTRY.keys())


def get_connector(
    source_key: str,
    config_dict: dict[str, Any] | None = None,
    http_client: httpx.Client | None = None,
) -> BaseConnector:
    """Instantiate a registered connector by `source_key`, or GenericConfigConnector for custom sites."""
    cfg = dict(config_dict or {})
    cfg.setdefault("source_key", source_key)

    cls = CONNECTOR_REGISTRY.get(source_key)
    if cls is not None:
        return cls(config=cfg, http_client=http_client)

    # Support user-added config-driven websites cleanly
    generic_cls = CONNECTOR_REGISTRY.get("generic_config")
    if generic_cls is not None and (
        source_key in ("generic", "generic_config", "config", "custom")
        or bool(cfg.get("listing_url"))
    ):
        return generic_cls(config=cfg, http_client=http_client)

    raise KeyError(
        f"Unknown connector source_key '{source_key}'. "
        f"Registered keys: {sorted(CONNECTOR_REGISTRY.keys())}"
    )
