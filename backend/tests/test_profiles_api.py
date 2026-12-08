"""Profile endpoints: the manual-entry form round-trips and partial updates merge."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.main import app


@pytest.fixture()
def client(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


MANUAL = {"version": 1, "education": [{"degree": {"value": "M.Sc (Master of Science)"}}]}


def test_manual_details_round_trip_and_partial_update(client: TestClient) -> None:
    created = client.post(
        "/api/profiles",
        json={
            "name": "Manual",
            "mode": "manual_only",
            "who_i_am": {"highest_degree": "Master's", "subjects": ["Physics"], "manual_details": MANUAL},
            "what_i_want": {"preferred_states": ["Kerala"]},
        },
    )
    assert created.status_code == 200, created.text
    pid = created.json()["id"]
    assert created.json()["who_i_am"]["manual_details"] == MANUAL

    # A partial update must merge with stored values, not reset them.
    updated = client.put(f"/api/profiles/{pid}", json={"who_i_am": {"experience_years": 2.5}})
    who = updated.json()["who_i_am"]
    assert who["experience_years"] == 2.5
    assert who["subjects"] == ["Physics"]
    assert who["manual_details"] == MANUAL

    updated = client.put(f"/api/profiles/{pid}", json={"what_i_want": {"min_pay_level": 10}})
    assert updated.json()["what_i_want"]["preferred_states"] == ["Kerala"]


def test_saving_the_resume_form_keeps_manual_details(client: TestClient) -> None:
    pid = client.post("/api/profiles", json={"name": "P", "who_i_am": {"manual_details": MANUAL}}).json()["id"]
    saved = client.put(f"/api/resume/profiles/{pid}/form", json={})
    assert saved.status_code == 200, saved.text
    assert saved.json()["who_i_am"]["manual_details"] == MANUAL
