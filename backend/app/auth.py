"""Sign-in with Supabase Auth (Google or email): each signed-in user has their own profile.

Login is on only when ``SUPABASE_URL`` is set. Without it the app works as before: one local profile, no
sign-in (local use and the tests).

With it, every API request must carry the user's Supabase access token (``Authorization: Bearer ...``). The
token is checked here: with the project's public signing keys (JWKS, the default for new Supabase projects),
or with ``SUPABASE_JWT_SECRET`` for projects that still use the older shared secret. The user's profile is then
taken from the token, never from the request, so nobody can open another user's profile by sending its id.
"""

from __future__ import annotations

import os
from contextvars import ContextVar
from functools import lru_cache
from typing import Any

import jwt
from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select

from app.db import database
from app.db.models import Profile
from app.schemas import MatchMode, ProfileWhatIWant, ProfileWhoIAm

AUDIENCE = "authenticated"

# the signed-in user's profile id for the current request (set by ``bind_user``)
_current_profile: ContextVar[int | None] = ContextVar("current_profile", default=None)


def supabase_url() -> str:
    return os.environ.get("SUPABASE_URL", "").strip().rstrip("/")


def auth_enabled() -> bool:
    return bool(supabase_url())


@lru_cache(maxsize=4)
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{url}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600, timeout=10)


def verify_token(token: str) -> dict[str, Any]:
    """The token's claims when it is a valid, unexpired Supabase access token; otherwise ``HTTPException(401)``."""
    try:
        header = jwt.get_unverified_header(token)
        secret = os.environ.get("SUPABASE_JWT_SECRET", "").strip()
        if header.get("alg") == "HS256":
            if not secret:
                raise HTTPException(status_code=401, detail="Sign-in could not be checked. Please sign in again.")
            claims = jwt.decode(token, secret, algorithms=["HS256"], audience=AUDIENCE)
        else:
            key = _jwks_client(supabase_url()).get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key.key, algorithms=["RS256", "ES256"], audience=AUDIENCE)
    except HTTPException:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=401, detail="Your sign-in has expired. Please sign in again.") from exc
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Please sign in again.") from exc
    if not claims.get("sub"):
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return claims


def profile_for_user(db: Any, claims: dict[str, Any]) -> Profile:
    """The user's own profile, created (empty) at their first sign-in."""
    user_id = str(claims["sub"])
    prof = db.scalars(select(Profile).where(Profile.auth_user_id == user_id).limit(1)).first()
    if prof is not None:
        return prof
    meta = claims.get("user_metadata") or {}
    name = (meta.get("full_name") or meta.get("name") or claims.get("email") or "My Profile")[:200]
    prof = Profile(name=name, mode=MatchMode.hybrid.value, is_active=True, is_default=False, auth_user_id=user_id)
    prof.set_who_i_am(ProfileWhoIAm())
    prof.set_what_i_want(ProfileWhatIWant())
    db.add(prof)
    db.commit()
    db.refresh(prof)
    return prof


def _resolve(token: str) -> int:
    claims = verify_token(token)
    db = database.SessionLocal()
    try:
        return profile_for_user(db, claims).id
    finally:
        db.close()


async def bind_user(request: Request) -> None:
    """Router dependency: remember the signed-in user's profile for this request.

    A request without a token is let through here, so public routes (logos, health) keep working; routes that
    need a profile then answer 401 through ``require_profile``. It is ``async`` on purpose: the value set here
    is seen by the (thread-pool) endpoint that runs next.
    """
    if not auth_enabled():
        return
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        _current_profile.set(None)
        return
    _current_profile.set(await run_in_threadpool(_resolve, header[7:].strip()))


def require_profile(requested: int | None = None) -> int | None:
    """With sign-in on: the signed-in user's profile id (401 without one; 404 for anyone else's profile).

    With sign-in off: ``None``, and the caller keeps its old behaviour (the default or the requested profile).
    """
    if not auth_enabled():
        return None
    own = _current_profile.get()
    if own is None:
        raise HTTPException(status_code=401, detail="Please sign in.")
    if requested is not None and requested != own:
        raise HTTPException(status_code=404, detail=f"Profile {requested} not found")
    return own
