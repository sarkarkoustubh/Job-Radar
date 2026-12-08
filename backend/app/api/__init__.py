"""FastAPI routers."""

from app.api.alerts import router as alerts_router
from app.api.jobs import companies_router, jobs_router
from app.api.profiles import router as profiles_router
from app.api.resume import router as resume_router

__all__ = ["alerts_router", "companies_router", "jobs_router", "profiles_router", "resume_router"]
