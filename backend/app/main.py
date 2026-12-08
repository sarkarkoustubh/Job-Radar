"""FastAPI application entrypoint for Job Radar."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.ai.provider import get_provider
from app.api import (
    jobs_router,
    profiles_router,
    runs_router,
    settings_router,
    sources_router,
    tracker_router,
)
from app.config import FRONTEND_DIST_DIR, ensure_data_dirs
from app.db.database import get_db, init_db
from app.pipeline.runner import get_configured_api_key
from app.scheduler import scan_scheduler
from app.storage.files import get_artifact_path, guess_media_type


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_data_dirs()
    init_db(seed=True)
    scan_scheduler.start()
    try:
        yield
    finally:
        scan_scheduler.shutdown()


app = FastAPI(
    title="Job Radar API",
    description=(
        "Strict completeness-audited government & academic recruitment scanner, "
        "official PDF extractor, and 3-mode eligibility engine."
    ),
    version="1.0.0",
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
    api_key = get_configured_api_key(db)
    provider = get_provider(api_key=api_key)
    return {
        "status": "ok",
        "ai_configured": provider.is_configured,
    }


@app.get("/api/artifacts/{sha256}", tags=["artifacts"])
def stream_artifact(sha256: str) -> FileResponse:
    path = get_artifact_path(sha256)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail=f"Artifact '{sha256}' not found")
    media_type = guess_media_type(path)
    return FileResponse(
        path=path,
        media_type=media_type,
        headers={"Content-Disposition": f'inline; filename="{path.name}"'},
    )


app.include_router(jobs_router)
app.include_router(runs_router)
app.include_router(profiles_router)
app.include_router(sources_router)
app.include_router(tracker_router)
app.include_router(settings_router)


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
