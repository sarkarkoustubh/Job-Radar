"""Pytest configuration and isolated database/artifact fixtures for Job Radar."""

from __future__ import annotations

import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

# Ensure backend/ is importable as top-level `app.*` regardless of cwd
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config as app_config
from app.db import database as db_module
from app.db.database import Base, create_sqlite_engine
from app.db.seed import seed_db
from app.storage import files as storage_files


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, object], None, None]:
    """Provide an isolated SQLite database and SHA-256 artifact directory per test."""
    data_dir = tmp_path / "data"
    artifacts_dir = data_dir / "artifacts"
    data_dir.mkdir(parents=True, exist_ok=True)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "test_job_radar.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    test_engine = create_sqlite_engine(db_url)
    TestSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    # Patch config, storage, and DB module globals so all code uses the temp sandbox
    monkeypatch.setattr(app_config, "DATA_DIR", data_dir)
    monkeypatch.setattr(app_config, "DB_PATH", db_path)
    monkeypatch.setattr(app_config, "ARTIFACTS_DIR", artifacts_dir)
    monkeypatch.setattr(app_config, "DATABASE_URL", db_url)
    monkeypatch.setattr(app_config.settings, "data_dir", data_dir)
    monkeypatch.setattr(app_config.settings, "db_path", db_path)
    monkeypatch.setattr(app_config.settings, "artifacts_dir", artifacts_dir)
    monkeypatch.setattr(app_config.settings, "database_url", db_url)
    monkeypatch.setattr(app_config.settings, "gemini_api_key", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    monkeypatch.setattr(storage_files, "ARTIFACTS_DIR", artifacts_dir)
    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "SessionLocal", TestSessionLocal)

    import app.db.models as models_module

    monkeypatch.setattr(models_module, "engine", test_engine)
    monkeypatch.setattr(models_module, "SessionLocal", TestSessionLocal)

    Base.metadata.create_all(bind=test_engine)

    with TestSessionLocal() as db:
        seed_db(db)

    try:
        yield {
            "engine": test_engine,
            "SessionLocal": TestSessionLocal,
            "data_dir": data_dir,
            "artifacts_dir": artifacts_dir,
            "db_path": db_path,
        }
    finally:
        test_engine.dispose()


@pytest.fixture()
def db_session(isolated_env: dict[str, object]) -> Generator[Session, None, None]:
    """Yield an isolated seeded SQLAlchemy Session."""
    SessionCls = isolated_env["SessionLocal"]
    with SessionCls() as session:  # type: ignore[operator]
        yield session
