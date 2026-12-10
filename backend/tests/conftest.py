"""Pytest configuration: no Gemini or job-board keys, no network, and an isolated temporary database per test."""

from __future__ import annotations

import sys
from collections.abc import Generator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session, sessionmaker

# Ensure backend/ is importable as top-level `app.*` regardless of cwd
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config as app_config
from app.db import database as db_module
from app.db.database import Base, create_sqlite_engine


@pytest.fixture(autouse=True)
def _no_gemini_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests run key-free and network-free (CLAUDE.md invariant 6): hide every Gemini key source,
    including the user's real database, so no test can reach the Gemini API."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(app_config.settings, "gemini_api_key", "")
    monkeypatch.setattr(app_config, "DB_PATH", tmp_path / "no-real-db" / "job_radar.db")
    for key in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "JOOBLE_API_KEY", "SERPAPI_KEY", "NVIDIA_API_KEY", "NVIDIA_MODEL",
                "SUPABASE_URL", "SUPABASE_JWT_SECRET", "DATABASE_URL", "JOB_RADAR_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture(autouse=True)
def _fresh_site_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test starts with no site marked busy by an earlier test."""
    from app.jobs import http as jobs_http

    monkeypatch.setattr(jobs_http, "site_gate", jobs_http._SiteGate())
    from app.api import jobs as jobs_api

    monkeypatch.setattr(jobs_api, "_logo_map", {})  # company ids mean other companies in each test database
    monkeypatch.setattr(jobs_api, "_logo_map_at", 0.0)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Real HTTP requests fail in tests; job-source tests use httpx.MockTransport with sample responses."""

    def _blocked(self: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        raise RuntimeError(f"Network access in tests is not allowed: {request.url}")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _blocked)


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, object], None, None]:
    """Provide an isolated SQLite database per test (the user's data/ folder is never touched)."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "test_job_radar.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    test_engine = create_sqlite_engine(db_url)
    TestSessionLocal = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session
    )

    monkeypatch.setattr(app_config, "DATA_DIR", data_dir)
    monkeypatch.setattr(app_config, "DB_PATH", db_path)
    monkeypatch.setattr(app_config, "DATABASE_URL", db_url)
    monkeypatch.setattr(app_config.settings, "data_dir", data_dir)
    monkeypatch.setattr(app_config.settings, "db_path", db_path)
    monkeypatch.setattr(app_config.settings, "database_url", db_url)
    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", TestSessionLocal)

    import app.db.models  # noqa: F401  (registers the tables)

    Base.metadata.create_all(bind=test_engine)
    try:
        yield {"engine": test_engine, "SessionLocal": TestSessionLocal, "data_dir": data_dir, "db_path": db_path}
    finally:
        test_engine.dispose()


@pytest.fixture()
def db_session(isolated_env: dict[str, object]) -> Generator[Session, None, None]:
    """Yield a session on the isolated database."""
    SessionCls = isolated_env["SessionLocal"]
    with SessionCls() as session:  # type: ignore[operator]
        yield session
