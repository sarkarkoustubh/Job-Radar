"""Central configuration and path constants for Job Radar."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR: Path = Path(__file__).resolve().parents[1]
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DATA_DIR: Path = Path(os.environ.get("JOB_RADAR_DATA_DIR", str(PROJECT_ROOT / "data")))
DB_PATH: Path = Path(os.environ.get("JOB_RADAR_DB_PATH", str(DATA_DIR / "job_radar.db")))
ARTIFACTS_DIR: Path = Path(
    os.environ.get("JOB_RADAR_ARTIFACTS_DIR", str(DATA_DIR / "artifacts"))
)
FRONTEND_DIST_DIR: Path = PROJECT_ROOT / "frontend" / "dist"

DATABASE_URL: str = os.environ.get(
    "JOB_RADAR_DATABASE_URL", f"sqlite:///{DB_PATH.as_posix()}"
)

DEFAULT_WATCH_DIR: str = os.environ.get("JOB_RADAR_WATCH_DIR", r"d:\Downloads")
DEFAULT_GEMINI_MODEL: str = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

OFFICIAL_DOMAIN_SUFFIXES: tuple[str, ...] = (
    ".gov.in",
    ".nic.in",
    ".ac.in",
    ".res.in",
    ".edu.in",
    ".org.in",
    ".ernet.in",
)

DEFAULT_USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "JobRadar/1.0 (+local-personal-recruitment-scanner)"
)


def ensure_data_dirs(
    data_dir: Path | None = None, artifacts_dir: Path | None = None
) -> tuple[Path, Path]:
    """Create local data and artifacts directories if they do not exist."""
    d_dir = data_dir or DATA_DIR
    a_dir = artifacts_dir or ARTIFACTS_DIR
    d_dir.mkdir(parents=True, exist_ok=True)
    a_dir.mkdir(parents=True, exist_ok=True)
    return d_dir, a_dir


@dataclass
class AppConfig:
    """Runtime configuration settings helper."""

    project_root: Path = PROJECT_ROOT
    backend_dir: Path = BACKEND_DIR
    data_dir: Path = DATA_DIR
    db_path: Path = DB_PATH
    artifacts_dir: Path = ARTIFACTS_DIR
    frontend_dist_dir: Path = FRONTEND_DIST_DIR
    database_url: str = DATABASE_URL
    default_watch_dir: str = DEFAULT_WATCH_DIR
    gemini_api_key: str = field(
        default_factory=lambda: os.environ.get("GEMINI_API_KEY", "")
    )
    gemini_model: str = DEFAULT_GEMINI_MODEL
    user_agent: str = DEFAULT_USER_AGENT
    http_timeout_seconds: float = 25.0
    rate_limit_delay_seconds: float = 0.5
    official_domain_suffixes: tuple[str, ...] = OFFICIAL_DOMAIN_SUFFIXES


settings = AppConfig()
