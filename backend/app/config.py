"""Central configuration and path constants for Job Radar."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR: Path = Path(__file__).resolve().parents[1]
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from a git-ignored .env file into os.environ.

    Real environment variables win over the file. Skipped under pytest so tests
    stay key-free and network-free (CLAUDE.md invariant 6).
    """
    if "pytest" in sys.modules or not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(PROJECT_ROOT / ".env")

DATA_DIR: Path = Path(os.environ.get("JOB_RADAR_DATA_DIR", str(PROJECT_ROOT / "data")))
DB_PATH: Path = Path(os.environ.get("JOB_RADAR_DB_PATH", str(DATA_DIR / "job_radar.db")))
FRONTEND_DIST_DIR: Path = PROJECT_ROOT / "frontend" / "dist"



def normalize_database_url(url: str) -> str:
    """Use the psycopg 3 driver for Postgres addresses (Supabase gives ``postgres://`` or ``postgresql://``)."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


# A Postgres address (e.g. Supabase's pooler) when one is set; otherwise the local SQLite file.
DATABASE_URL: str = normalize_database_url(
    os.environ.get("JOB_RADAR_DATABASE_URL") or os.environ.get("DATABASE_URL") or f"sqlite:///{DB_PATH.as_posix()}"
)

# Free-tier model (no charge while the Google project has no billing account linked).
DEFAULT_GEMINI_MODEL: str = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")


def ensure_data_dirs(data_dir: Path | None = None) -> Path:
    """Create the local data directory if it does not exist."""
    d_dir = data_dir or DATA_DIR
    d_dir.mkdir(parents=True, exist_ok=True)
    return d_dir


@dataclass
class AppConfig:
    """Runtime configuration settings helper."""

    project_root: Path = PROJECT_ROOT
    backend_dir: Path = BACKEND_DIR
    data_dir: Path = DATA_DIR
    db_path: Path = DB_PATH
    frontend_dist_dir: Path = FRONTEND_DIST_DIR
    database_url: str = DATABASE_URL
    gemini_api_key: str = field(
        default_factory=lambda: os.environ.get("GEMINI_API_KEY", "")
    )
    gemini_model: str = DEFAULT_GEMINI_MODEL


settings = AppConfig()
