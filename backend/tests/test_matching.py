"""Phase 2: job features, profile-to-job matching, and the search filters."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.jobs import service
from app.jobs.matching import Candidate, candidate_from_profile, experience_bucket, job_features, job_type_of, match
from app.jobs.models import FetchResult, JobItem
from app.jobs.skills import canonical_skill, find_skills
from app.main import app

BACKEND_JD = """About the role
You will build payment APIs.

Requirements
- 3+ years of experience building backend services
- Strong Python and SQL; experience with Django or FastAPI
- AWS, Docker and Kubernetes
- Bachelor's degree in Computer Science or a related field

Nice to have
- Kafka
- Go
"""


def test_find_skills_handles_lists_and_aliases() -> None:
    found = find_skills("Python, Go and C++; React.js, Node.js, AWS (EC2, S3), Docker/Kubernetes, .NET, CI/CD.")
    for s in ("Python", "Go", "C++", "React", "Node.js", "AWS", "Docker", "Kubernetes", ".NET", "CI/CD"):
        assert s in found
    assert "Sales" not in find_skills("You will work with the sales team on the rest of the roadmap.")
    assert "Go" not in find_skills("Go above and beyond for customers.")
    assert canonical_skill("reactjs") == "React" and canonical_skill("Basket weaving") == "Basket weaving"


def test_job_features_from_description() -> None:
    f = job_features("Senior Backend Engineer", BACKEND_JD, "Full-time")
    assert {"Python", "SQL", "Django", "FastAPI", "AWS", "Docker", "Kubernetes"} <= set(f["skills"])
    assert set(f["niceSkills"]) == {"Kafka", "Go"}
    assert ["Django", "FastAPI"] in f["skillGroups"]
    assert (f["minYears"], f["degreeLevel"], f["jobType"], f["seniority"]) == (3, 4, "full-time", "senior")
    assert experience_bucket(f) == "3-5"


@pytest.mark.parametrize(
    ("text", "lo", "hi"),
    [("2-4 years of experience", 2, 4), ("Minimum 5 years in sales", 5, None), ("1+ yrs", 1, None),
     ("We are hiring freshers", 0, 1), ("No numbers here", None, None)],
)
def test_years_required(text: str, lo: int | None, hi: int | None) -> None:
    f = job_features("Analyst", text)
    assert (f["minYears"], f["maxYears"]) == (lo, hi)


def test_job_type() -> None:
    assert job_type_of("Software Engineering Intern", None) == "internship"
    assert job_type_of("Data Analyst", "Contract") == "contract"
    assert job_type_of("Designer", "full time") == "full-time"
    assert job_type_of("Designer", None) is None


def _profile(skills: list[str], years: float, title: str = "Software Engineer", degree: str = "B.E./B.Tech.",
             city: str = "Bengaluru") -> dict[str, Any]:
    return {
        "personalInfo": {"currentCity": city, "state": "Karnataka", "willingToRelocate": False},
        "education": [{"id": "e1", "level": "UG", "degree": degree, "stream": "Computer Science"}],
        "experience": [{"id": "x1", "jobTitle": title, "organization": "Acme", "responsibilities": "Built REST APIs in Python"}],
        "languagesAndSkills": {"skills": skills, "languages": [], "certifications": []},
        "computed": {"totalExperience": years},
    }


def test_match_strong_vs_weak_candidate() -> None:
    feat = job_features("Senior Backend Engineer", BACKEND_JD, "Full-time")
    strong = candidate_from_profile(_profile(["Python", "SQL", "Django", "AWS", "Docker", "Kubernetes", "Kafka"], 4.5))
    weak = candidate_from_profile(_profile(["Photoshop", "Illustrator"], 1, title="Graphic Designer", degree="Diploma", city="Delhi"))
    kw = {"title": "Senior Backend Engineer", "description": BACKEND_JD, "location": "Bengaluru, India", "is_remote": False}
    good, bad = match(feat, strong, **kw), match(feat, weak, **kw)
    assert good is not None and bad is not None
    assert good["score"] >= 75 and good["label"] == "Strong match" and bad["score"] < 35
    assert {"Python", "Kafka"} <= set(good["matchedSkills"])
    assert good["missingSkills"] == []  # "Django or FastAPI": having Django is enough
    assert "Django / FastAPI" in bad["missingSkills"]  # having neither shows the alternatives together
    assert "Go" in good["niceToHaveMissing"]
    assert any("3+ years" in n for n in bad["notes"]) and any("bachelor" in n for n in bad["notes"])
    assert good["basis"] == "full"


def test_match_needs_a_profile() -> None:
    feat = job_features("Engineer", BACKEND_JD)
    assert match(feat, Candidate(), title="Engineer", description=BACKEND_JD, location="", is_remote=None) is None


# --------------------------------------------------------------------------- search API with filters


@pytest.fixture()
def api(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    TestSessionLocal = isolated_env["SessionLocal"]

    def _override_get_db() -> Generator[Session, None, None]:
        with TestSessionLocal() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    service._board_cache.clear()
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_search_filters_and_match_sorting(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    today = date.today()
    items = [
        JobItem(source="greenhouse", external_id="g:1", title="Senior Backend Engineer", location="Bengaluru, India",
                url="https://x/1", description=BACKEND_JD, employment_type="Full-time", posted_at=today.isoformat()),
        JobItem(source="greenhouse", external_id="g:2", title="Product Design Intern", location="Bengaluru, India",
                url="https://x/2", description="Internship. Figma and user research. Freshers welcome." * 5,
                posted_at=(today - timedelta(days=20)).isoformat()),
        JobItem(source="greenhouse", external_id="g:3", title="Data Analyst", location="Mumbai, India", url="https://x/3",
                description="2-4 years of experience with SQL, Excel and Tableau. " * 5, salary="INR 12,00,000",
                employment_type="Full-time", posted_at=(today - timedelta(days=3)).isoformat()),
    ]
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=items, complete=True))
    groww = next(c for c in api.get("/api/companies", params={"q": "groww"}).json() if c["name"] == "Groww")
    api.post("/api/companies/selected", json={"companyIds": [groww["id"]]})

    res = api.post("/api/jobs/search", json={}).json()
    assert res["total"] == 3 and res["profileReady"] is False and res["jobs"][0]["match"] is None
    assert res["facets"]["jobTypes"] == {"full-time": 2, "internship": 1}
    assert res["facets"]["posted"] == {"1": 1, "7": 2, "30": 3}
    assert res["facets"]["companies"] == [{"id": groww["id"], "name": "Groww", "count": 3}]
    assert res["facets"]["industries"] == {"Fintech": 3}

    def titles(**payload: Any) -> list[str]:
        return [j["title"] for j in api.post("/api/jobs/search", json=payload).json()["jobs"]]

    assert titles(jobTypes=["internship"]) == ["Product Design Intern"]
    assert titles(experience=["1-3"]) == ["Data Analyst"]
    assert titles(postedWithinDays=7, sort="newest") == ["Senior Backend Engineer", "Data Analyst"]
    assert titles(salaryOnly=True) == ["Data Analyst"]
    assert titles(industries=["Software"]) == []

    # with a saved profile, every job gets a match score and the list can be sorted by it
    form = _profile(["Python", "SQL", "Django", "AWS", "Docker", "Kubernetes"], 4)
    from app.resume.form import ProfileForm

    pid = api.get("/api/profiles").json()[0]["id"]
    assert api.put(f"/api/resume/profiles/{pid}/form", json=ProfileForm.model_validate(form).model_dump(by_alias=True)).status_code == 200
    res = api.post("/api/jobs/search", json={"sort": "match"}).json()
    assert res["profileReady"] is True
    assert res["jobs"][0]["title"] == "Senior Backend Engineer" and res["jobs"][0]["match"]["score"] >= 75
    assert all(j["match"] is not None for j in res["jobs"])
    assert titles(minMatch=75) == ["Senior Backend Engineer"]

    detail = api.get(f"/api/jobs/{res['jobs'][0]['id']}").json()
    assert "Python" in detail["skillsAsked"] and detail["match"]["score"] == res["jobs"][0]["match"]["score"]


def test_title_only_jobs_are_capped_and_team_names_ignored() -> None:
    from app.jobs.matching import TITLE_ONLY_CAP, title_head

    assert title_head("Software Dev Engineer II, 3P Pricing") == "Software Dev Engineer II"
    assert "Recruitment" not in job_features("SDE I, University Talent Acquisition", "")["skills"]
    cand = candidate_from_profile(_profile(["Python"], 6, title="Senior Software Engineer"))
    feat = job_features("Senior Software Engineer", None)
    fit = match(feat, cand, title="Senior Software Engineer", description=None, location="Bengaluru", is_remote=False)
    assert fit is not None and fit["basis"] == "title" and fit["score"] <= TITLE_ONLY_CAP
