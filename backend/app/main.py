"""FastAPI application entrypoint: resume parsing, the candidate profile form, and job search."""

from __future__ import annotations

import sys
import threading
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.api.account import router as account_router
from app.auth import bind_user
from app.ai.provider import get_configured_api_key, get_provider
from app.api import alerts_router, companies_router, jobs_router, profiles_router, resume_router
from app.api.alerts import start_alert_checker
from app.config import FRONTEND_DIST_DIR, ensure_data_dirs
from app.db import database
from app.db.database import get_db, init_db
from app.jobs.logos import warm_logo_cache
from app.jobs.service import load_directory, seed_directory


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_data_dirs()
    init_db()
    with database.SessionLocal() as db:
        seed_directory(db)
    if "pytest" not in sys.modules:  # fetch company logos in the background (tests stay offline)
        domains = [(row["domain"], row["name"]) for row in load_directory() if row.get("domain")]
        threading.Thread(target=warm_logo_cache, args=(domains,), daemon=True, name="logo-cache").start()
    stop = threading.Event()
    if "pytest" not in sys.modules:  # re-run saved searches (job alerts) every hour while the app is open
        start_alert_checker(stop)
        # check each job against the official advertisement on the organisation's own website
        from app.jobs.verify import start_verifier

        start_verifier()
    yield
    stop.set()


app = FastAPI(
    title="Job Radar API",
    description="Build a candidate profile from a resume or by hand, then search jobs across companies and job boards.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["health"])
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    provider = get_provider(api_key=get_configured_api_key(db))
    return {"status": "ok", "ai_configured": provider.is_configured}


# with sign-in on (SUPABASE_URL set), each request's token decides whose profile is used (app/auth.py)
_signed_in = [Depends(bind_user)]
app.include_router(account_router, dependencies=_signed_in)
app.include_router(resume_router, dependencies=_signed_in)
app.include_router(profiles_router, dependencies=_signed_in)
app.include_router(companies_router, dependencies=_signed_in)
app.include_router(jobs_router, dependencies=_signed_in)
app.include_router(alerts_router, dependencies=_signed_in)


# Serve built React SPA (`frontend/dist`) when present, with SPA client-side route fallback
if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").is_file():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (FRONTEND_DIST_DIR / full_path).resolve()
            if (
                str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve()))
                and candidate.is_file()
            ):
                return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
