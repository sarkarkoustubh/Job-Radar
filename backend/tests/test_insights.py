"""Phase 3: key points of a job description, personal advice, the optional Gemini pass, and caching."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.ai.provider import AIProvider
from app.jobs import insights, service
from app.jobs.insights import build_insights, key_points, profile_snapshot, rule_advice
from app.jobs.matching import candidate_from_profile, job_features, match
from app.jobs.models import FetchResult, JobItem
from tests.test_matching import BACKEND_JD, _profile, api  # noqa: F401  (api is a fixture)

LONG_JD = """Razorpay builds payment infrastructure for millions of Indian businesses. Our platform team keeps it fast and reliable.

What you'll do:
• Design and build payment APIs used by thousands of merchants
• Own services end to end, from design to on-call
• Work with product managers on the roadmap

Requirements
• 3+ years of experience building backend services
• Strong Python and SQL
• AWS and Docker

Preferred qualifications
• Kafka
• Experience in fintech

Benefits
• Health insurance for your family
• Learning budget
"""


def test_key_points_split_into_sections() -> None:
    kp = key_points(LONG_JD)
    assert kp["overview"].startswith("Razorpay builds payment infrastructure")
    by_key = {s["key"]: s["points"] for s in kp["sections"]}
    assert by_key["responsibilities"][0] == "Design and build payment APIs used by thousands of merchants"
    assert "Strong Python and SQL" in by_key["requirements"]
    assert by_key["niceToHave"] == ["Kafka", "Experience in fintech"]  # "preferred" is not a requirement
    assert "Learning budget" in by_key["perks"]
    assert [s["key"] for s in kp["sections"]] == ["responsibilities", "requirements", "niceToHave", "perks"]


def test_key_points_without_headings_or_text() -> None:
    assert key_points(None) == {"overview": "", "sections": []}
    kp = key_points("We are hiring a data analyst to build dashboards for the sales team. You will work with SQL every day.")
    assert kp["overview"].startswith("We are hiring a data analyst") and kp["sections"] == []


def _fit(skills: list[str], years: float) -> tuple[dict[str, Any], dict[str, Any]]:
    feat = job_features("Senior Backend Engineer", BACKEND_JD, "Full-time")
    cand = candidate_from_profile(_profile(skills, years))
    fit = match(feat, cand, title="Senior Backend Engineer", description=BACKEND_JD, location="Bengaluru", is_remote=False)
    assert fit is not None
    return feat, fit


def test_rule_advice_names_strengths_gaps_and_keywords() -> None:
    feat, fit = _fit(["Python", "SQL"], 1)
    adv = rule_advice(fit, feat)
    assert "Python" in adv["strengths"][0]
    gap_text = " ".join(g["point"] for g in adv["gaps"])
    assert "AWS" in gap_text and "3+ years" in gap_text
    assert "AWS" in adv["keywords"] and "Kafka" in adv["keywords"]
    assert any("projects" in t for t in adv["resumeTips"])  # fewer years than asked
    assert rule_advice(None, feat) == {"strengths": [], "gaps": [], "resumeTips": [], "keywords": []}


def test_profile_snapshot_leaves_out_personal_details() -> None:
    form = _profile(["Python"], 2)
    form["personalInfo"].update({"fullName": "Asha Rao", "email": "asha@example.com", "phoneNumber": "9876543210"})
    text = profile_snapshot(form, 2)
    assert "Software Engineer at Acme" in text and "Skills: Python" in text
    for private in ("Asha", "asha@example.com", "9876543210", "Bengaluru"):
        assert private not in text


class _FakeProvider:
    is_configured = True

    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.calls = 0

    def generate_json(self, prompt: str, **_: Any) -> Any:
        self.calls += 1
        assert "asha@example.com" not in prompt
        return self.reply


def _use_provider(monkeypatch: pytest.MonkeyPatch, fake: _FakeProvider) -> None:
    monkeypatch.setattr("app.ai.provider.get_provider", lambda *a, **k: fake)
    monkeypatch.setattr(insights, "_ai_failed_at", 0.0)
    monkeypatch.setattr(insights, "AI_RETRY_DELAY", 0)


def test_gemini_insights_are_checked_and_merged(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProvider({
        "summary": "A backend role building payment APIs.",
        "responsibilities": ["Build payment APIs", "Build payment APIs", "Own services"],
        "requirements": ["3+ years backend"],
        "strengths": ["Python matches your 1 year at Acme"],
        "gaps": [{"point": "No AWS shown", "suggestion": "Add AWS projects if any"}, "No Docker"],
        "resumeTips": ["Add a line about API work"],
        "keywords": ["payment APIs", "blockchain", "AWS"],  # "blockchain" is not in the job: dropped
    })
    _use_provider(monkeypatch, fake)
    feat, fit = _fit(["Python", "SQL"], 1)
    out = build_insights(title="Backend Engineer", company="Razorpay", description=LONG_JD, feat=feat, fit=fit,
                         details=_profile(["Python"], 1), years=1)
    assert out["enhanced"] is True and out["summary"] == "A backend role building payment APIs."
    assert out["sections"][0]["points"] == ["Build payment APIs", "Own services"]  # duplicates removed
    assert out["keywords"] == ["payment APIs", "AWS"]
    assert out["gaps"][1] == {"point": "No Docker", "suggestion": ""}
    assert out["strengths"] == ["Python matches your 1 year at Acme"]


def test_gemini_failure_falls_back_to_rules_and_pauses(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeProvider(None)
    _use_provider(monkeypatch, fake)
    feat, fit = _fit(["Python"], 1)
    kw = {"title": "Backend Engineer", "company": "Razorpay", "description": LONG_JD, "feat": feat, "fit": fit,
          "details": None, "years": 1}
    out = build_insights(**kw)
    assert out["enhanced"] is False and out["summary"].startswith("Razorpay builds") and out["strengths"]
    build_insights(**kw)
    assert fake.calls == 2  # one retry, then rules only until the cooldown ends


def test_insights_endpoint_caches_until_the_profile_changes(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    items = [JobItem(source="greenhouse", external_id="g:1", title="Backend Engineer", location="Bengaluru, India",
                     url="https://x/1", description=LONG_JD, employment_type="Full-time")]
    monkeypatch.setattr(service, "_run_company_fetch", lambda p, params, q: FetchResult(items=items, complete=True))
    groww = next(c for c in api.get("/api/companies", params={"q": "groww"}).json() if c["name"] == "Groww")
    api.post("/api/companies/selected", json={"companyIds": [groww["id"]]})
    job_id = api.post("/api/jobs/search", json={}).json()["jobs"][0]["id"]

    # no profile yet, no key: key points only
    out = api.get(f"/api/jobs/{job_id}/insights").json()
    assert out["enhanced"] is False and out["strengths"] == [] and out["sections"]

    from app.resume.form import ProfileForm

    pid = api.get("/api/profiles").json()[0]["id"]
    form = ProfileForm.model_validate(_profile(["Python", "SQL"], 4)).model_dump(by_alias=True)
    api.put(f"/api/resume/profiles/{pid}/form", json=form)
    out = api.get(f"/api/jobs/{job_id}/insights").json()
    assert "Python" in out["strengths"][0] and "AWS" in out["keywords"]

    # with a key, the better version replaces the cached rules once, then is served from the cache
    fake = _FakeProvider({"summary": "Payments backend role.", "strengths": ["Python and SQL"]})
    _use_provider(monkeypatch, fake)
    assert api.get(f"/api/jobs/{job_id}/insights").json()["summary"] == "Payments backend role."
    assert api.get(f"/api/jobs/{job_id}/insights").json()["strengths"] == ["Python and SQL"]
    assert fake.calls == 1
    assert api.get("/api/jobs/999999/insights").status_code == 404


def test_provider_is_off_in_tests() -> None:
    assert AIProvider().is_configured is False


def test_legal_boilerplate_is_not_read_as_skills_or_points() -> None:
    jd = BACKEND_JD + (
        "\nPreferred qualifications\n- Kafka\n"
        "If you would like to request an accommodation during the hiring process, including support for the "
        "interview or onboarding process, please visit our page.\n"
        "We are an equal opportunity employer and value diversity.\n"
    )
    feat = job_features("Backend Engineer", jd)
    assert "HR Operations" not in feat["skills"] + feat["niceSkills"]
    points = [p for s in key_points(jd)["sections"] for p in s["points"]]
    assert not any("accommodation" in p or "equal opportunity" in p for p in points)
