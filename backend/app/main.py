"""FastAPI application entrypoint: resume parsing and the candidate profile form."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.ai.provider import get_configured_api_key, get_provider
from app.api import profiles_router, resume_router
from app.config import FRONTEND_DIST_DIR, ensure_data_dirs
from app.db.database import get_db, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_data_dirs()
    init_db()
    yield


app = FastAPI(
    title="Job Radar API",
    description="Resume parser and candidate profile form: upload a resume or fill the form by hand.",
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


app.include_router(resume_router)
app.include_router(profiles_router)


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
