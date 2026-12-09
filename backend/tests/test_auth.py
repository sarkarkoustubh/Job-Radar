"""Sign-in (Supabase Auth): each user sees only their own profile; bad or missing tokens are refused."""

from __future__ import annotations

import time
from collections.abc import Generator
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.main import app

SECRET = "test-secret-only-for-tests-0123456789abcdef"


def token(sub: str, *, email: str = "", exp: int | None = None, aud: str = "authenticated", key: str = SECRET) -> str:
    claims = {"sub": sub, "aud": aud, "exp": exp or int(time.time()) + 3600, "email": email,
              "user_metadata": {"full_name": email.split("@")[0].title()}}
    return jwt.encode(claims, key, algorithm="HS256")


def auth(t: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture()
def api(isolated_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", SECRET)
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_requests_without_a_valid_sign_in_are_refused(api: TestClient) -> None:
    assert api.get("/api/profiles").status_code == 401
    assert api.get("/api/jobs/meta").status_code == 401
    assert api.get("/api/profiles", headers=auth("not-a-token")).status_code == 401
    expired = token("u1", email="a@x.com", exp=int(time.time()) - 10)
    assert api.get("/api/profiles", headers=auth(expired)).status_code == 401
    assert api.get("/api/profiles", headers=auth(token("u1", aud="anon"))).status_code == 401
    assert api.get("/api/profiles", headers=auth(token("u1", key="someone-elses-secret-0123456789abcdef"))).status_code == 401
    assert api.get("/api/health").status_code == 200  # public


def test_each_user_has_only_their_own_profile(api: TestClient) -> None:
    a, b = auth(token("user-a", email="asha@example.com")), auth(token("user-b", email="bikram@example.com"))

    mine = api.get("/api/profiles", headers=a).json()
    assert len(mine) == 1 and mine[0]["name"] == "Asha"
    a_id = mine[0]["id"]
    assert api.get("/api/profiles", headers=a).json()[0]["id"] == a_id  # same profile on the next sign-in

    theirs = api.get("/api/profiles", headers=b).json()
    assert len(theirs) == 1 and theirs[0]["id"] != a_id

    # B cannot open, change or delete A's profile, nor read A's form
    assert api.get(f"/api/profiles/{a_id}", headers=b).status_code == 404
    assert api.put(f"/api/profiles/{a_id}", headers=b, json={"name": "Hacked"}).status_code == 404
    assert api.delete(f"/api/profiles/{a_id}", headers=b).status_code == 404
    assert api.get(f"/api/resume/profiles/{a_id}/form", headers=b).status_code == 404
    assert api.get(f"/api/profiles/{a_id}", headers=a).json()["name"] == "Asha"

    # a profile id sent with a request is ignored unless it is the user's own
    assert api.post("/api/jobs/search", headers=b, json={"profileId": a_id}).status_code == 404
    assert api.post("/api/jobs/search", headers=b, json={}).status_code == 200

    # one profile per account
    assert api.post("/api/profiles", headers=a, json={"name": "Second"}).status_code == 403
