"""FastAPI router package exports for Job Radar."""

from app.api.jobs import router as jobs_router
from app.api.profiles import router as profiles_router
from app.api.runs import router as runs_router
from app.api.settings import router as settings_router
from app.api.sources import router as sources_router
from app.api.tracker import router as tracker_router

__all__ = [
    "jobs_router",
    "profiles_router",
    "runs_router",
    "settings_router",
    "sources_router",
    "tracker_router",
]
