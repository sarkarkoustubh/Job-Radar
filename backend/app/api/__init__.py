"""FastAPI routers."""

from app.api.profiles import router as profiles_router
from app.api.resume import router as resume_router

__all__ = ["profiles_router", "resume_router"]
