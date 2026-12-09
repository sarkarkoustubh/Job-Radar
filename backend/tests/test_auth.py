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


DETAILS = {"fullName": "Asha Kumari", "phoneNumber": "+91 98765 43210", "dateOfBirth": "2000-05-17", "gender": "Female",
           "state": "Bihar", "city": "Patna", "highestQualification": "Graduate", "acceptedTerms": True}


def finish_account(api: TestClient, headers: dict[str, str], **change: Any) -> None:
    res = api.put("/api/account", headers=headers, json={**DETAILS, **change})
    assert res.status_code == 200, res.text


def test_each_user_has_only_their_own_profile(api: TestClient) -> None:
    a, b = auth(token("user-a", email="asha@example.com")), auth(token("user-b", email="bikram@example.com"))
    finish_account(api, a)
    finish_account(api, b, fullName="Bikram Das")

    mine = api.get("/api/profiles", headers=a).json()
    assert len(mine) == 1 and mine[0]["name"] == "Asha Kumari"
    a_id = mine[0]["id"]
    assert api.get("/api/profiles", headers=a).json()[0]["id"] == a_id  # same profile on the next sign-in

    theirs = api.get("/api/profiles", headers=b).json()
    assert len(theirs) == 1 and theirs[0]["id"] != a_id

    # B cannot open, change or delete A's profile, nor read A's form
    assert api.get(f"/api/profiles/{a_id}", headers=b).status_code == 404
    assert api.put(f"/api/profiles/{a_id}", headers=b, json={"name": "Hacked"}).status_code == 404
    assert api.delete(f"/api/profiles/{a_id}", headers=b).status_code == 404
    assert api.get(f"/api/resume/profiles/{a_id}/form", headers=b).status_code == 404
    assert api.get(f"/api/profiles/{a_id}", headers=a).json()["name"] == "Asha Kumari"

    # a profile id sent with a request is ignored unless it is the user's own
    assert api.post("/api/jobs/search", headers=b, json={"profileId": a_id}).status_code == 404
    assert api.post("/api/jobs/search", headers=b, json={}).status_code == 200

    # one profile per account
    assert api.post("/api/profiles", headers=a, json={"name": "Second"}).status_code == 403


def test_account_details_are_required_before_anything_else(api: TestClient) -> None:
    g = auth(token("google-user", email="ravi@gmail.com"))  # e.g. a first sign-in with Google

    status = api.get("/api/account", headers=g).json()
    assert status["enabled"] and not status["complete"]
    assert status["email"] == "ravi@gmail.com" and status["suggestedName"] == "Ravi"  # from Google
    assert "Bihar" in status["options"]["states"]

    # nothing else opens until the account is created
    for res in (api.get("/api/profiles", headers=g), api.get("/api/jobs/meta", headers=g),
                api.post("/api/jobs/search", headers=g, json={})):
        assert res.status_code == 403 and res.headers.get("X-Account") == "incomplete"

    # each detail is checked
    bad = [{"phoneNumber": "12345"}, {"phoneNumber": "5876543210"}, {"dateOfBirth": "2020-01-01"}, {"state": "Atlantis"},
           {"highestQualification": "Wizard"}, {"acceptedTerms": False}, {"fullName": "A1"}, {"gender": "X"}]
    for change in bad:
        assert api.put("/api/account", headers=g, json={**DETAILS, **change}).status_code == 422, change
    assert api.get("/api/account", headers=g).json()["complete"] is False

    finish_account(api, g, fullName="Ravi Shankar", phoneNumber="09876543210")
    status = api.get("/api/account", headers=g).json()
    assert status["complete"] and status["account"]["phoneNumber"] == "9876543210"
    assert status["account"]["fullName"] == "Ravi Shankar"
    assert api.get("/api/profiles", headers=g).json()[0]["name"] == "Ravi Shankar"
    assert api.get("/api/jobs/meta", headers=g).status_code == 200

    assert api.get("/api/account").status_code == 401  # not signed in


def test_no_account_step_without_sign_in(isolated_env: dict[str, Any]) -> None:
    with TestClient(app) as client:
        assert client.get("/api/account").json()["complete"] is True
        assert client.get("/api/jobs/meta").status_code == 200
