"""Resume parser: accuracy on the sample resumes, form mapping, AI merge (mocked) and the API."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.main import app
from app.resume import parse_resume
from app.resume.form import (
    build_form,
    degree_option,
    duration_years,
    employment_type_for,
    institute_category,
    phone_10,
    sector_for,
    split_specialization,
    stream_option,
)
from app.resume.merge import merge_profiles
from app.resume.models import EducationEntry, ExperienceEntry, PersonalInfo, ResumeProfile
from app.resume.rules import parse_resume_text_rules
from tests.resume_eval import evaluate

# --- accuracy ---------------------------------------------------------------------


def test_rule_parser_accuracy_on_sample_resumes() -> None:
    """The offline parser must fill at least 95% of fields correctly overall and 85% per resume
    across 14 resumes from different fields and layouts (PDF, two-column PDF, DOCX tables, TXT)."""
    total, per_sample = evaluate(api_key="", verbose=False)
    assert total.accuracy >= 0.95, f"overall accuracy {total.accuracy:.1%}"
    for sample_id, score in per_sample.items():
        assert score.accuracy >= 0.85, f"{sample_id}: {score.accuracy:.1%} {score.misses}"


# --- form mapping -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "degree", "expected"),
    [
        ("Bachelor's", "B.E.", "B.Tech"),
        ("Bachelor's", "Bachelor of Technology", "B.Tech"),
        ("Bachelor's", "B.Sc. Nursing", "B.Sc"),
        ("Bachelor's", "BA LLB", "B.A"),
        ("Bachelor's", "MBBS", "Other"),
        ("Master's", "M.E.", "M.Tech"),
        ("Master's", "PGDM", "MBA"),
        ("Master's", "M.Sc.", "M.Sc"),
        ("PhD", "Ph.D.", "PhD"),
        ("12th", "Class XII", "12th"),
    ],
)
def test_degree_dropdown(level: str, degree: str, expected: str) -> None:
    assert degree_option(EducationEntry(level=level, degree=degree)) == expected  # type: ignore[arg-type]


def test_stream_and_specialization() -> None:
    assert stream_option("Computer Science and Engineering") == ("Computer Science", None)
    assert stream_option("Electronics and Communication Engineering") == ("Electronics Engineering", None)
    assert stream_option("Mathematics") == ("Mathematics", None)
    assert stream_option("Pediatrics") == ("Other", "Pediatrics")
    assert split_specialization("Computer Science (Artificial Intelligence)") == (
        "Computer Science", "Artificial Intelligence")


def test_institute_category_sector_and_employment_type() -> None:
    assert institute_category("Indian Institute of Technology Kharagpur") == "IIT"
    assert institute_category("NIT Tiruchirappalli") == "NIT"
    assert institute_category("Indian Institute of Science") == "IISC"
    assert institute_category("St. Xavier's College", "University of Calcutta") == "State University"
    assert institute_category("Some Unknown College") is None

    assert sector_for(ExperienceEntry(title="Software Engineer", organization="Infosys Limited")) == "IT"
    assert sector_for(ExperienceEntry(title="Staff Nurse", organization="Apollo Hospitals")) == "Healthcare"
    assert sector_for(ExperienceEntry(title="Assistant Professor", organization="Sri Ramachandra Medical College")) == "Academia"
    assert sector_for(ExperienceEntry(title="Engineer", organization="BHEL")) == "PSU"

    assert employment_type_for(ExperienceEntry(title="Research Intern", organization="IIT Bombay"))[0] == "Internship"
    assert employment_type_for(ExperienceEntry(title="Junior Research Fellow", organization="IISc"))[0] == "Project-based"
    assert employment_type_for(ExperienceEntry(title="Guest Lecturer", organization="X College"))[0] == "Part-time"
    assert employment_type_for(ExperienceEntry(title="Analyst", organization="Y Ltd")) == ("Full-time", "low")


def test_phone_and_duration() -> None:
    assert phone_10("+91 98765 43210") == "9876543210"
    assert phone_10("09876543210") == "9876543210"
    today = date(2026, 12, 1)
    assert duration_years(ExperienceEntry(start_date="2020-01", end_date="2021-12"), today) == 2.0
    assert duration_years(ExperienceEntry(start_date="2025-12", is_current=True), today) == 1.0


def test_build_form_shape_and_checks() -> None:
    profile = ResumeProfile(
        personal=PersonalInfo(full_name="Asha Rao", email="asha@example.com", phone="+919876543210",
                              dob="1996-04-02", gender="Female", category="OBC"),
        education=[
            EducationEntry(level="Master's", degree="M.Sc.", field="Physics", institution="University of Hyderabad",
                           end_year=2020, score=8.1, score_type="cgpa", score_scale=10, status="completed"),
            EducationEntry(level="Bachelor's", degree="B.Sc.", field="Physics", institution="Loyola College",
                           end_year=2018, score=78, score_type="percent", status="completed"),
        ],
        experience=[ExperienceEntry(title="Project Associate", organization="IISER Pune", start_date="2021-01",
                                    end_date="2022-12")],
        total_experience_years=2.0,
    )
    fill = build_form(profile, today=date(2026, 12, 1))
    form = fill.form
    assert form.personal_info.phone_number == "9876543210"
    assert [e.degree for e in form.education] == ["B.Sc", "M.Sc"]  # lowest first
    assert form.education[1].university_category == "Central University"
    assert form.education[1].marks_or_cgpa is not None and form.education[1].marks_or_cgpa.scale == "10"
    assert form.experience[0].employment_type == "Project-based"
    assert form.experience[0].sector == "Academia"
    assert form.computed.highest_qualification == "M.Sc"
    assert form.computed.age == 30
    # Tier 4: category is never filled, only suggested
    assert form.eligibility.category is None
    assert fill.suggestions["eligibility.category"] == "OBC"
    assert "eligibility.category" in fill.missing_required
    assert fill.confidence["personalInfo.fullName"] == "high"
    assert "experience.0.sector" in fill.needs_verification
    dumped = fill.model_dump(mode="json")
    assert "personalInfo" in dumped["form"] and "graduationYear" in dumped["form"]["education"][0]


def test_form_warnings() -> None:
    profile = ResumeProfile(
        personal=PersonalInfo(full_name="X Y", phone="12345", dob="2015-01-01"),
        education=[EducationEntry(level="Bachelor's", degree="B.A.", end_year=2031, status="completed")],
    )
    warnings = " ".join(build_form(profile, today=date(2026, 12, 1)).warnings)
    assert "10 digits" in warnings
    assert "age of 11" in warnings
    assert "in the future" in warnings


def test_section7_and_language_proficiency() -> None:
    text = """Priya Das
priya.das@example.com | 9876501234
Education
M.A. in English, Jadavpur University, 2019, 65%
Languages
English (Fluent), Bengali - Native, Hindi: basic
Publications
1. Das, P. Voices of the delta. Indian Literature, 2021.
2. Das, P. Partition memory,
   Journal of Bengal Studies, 2020.
Awards
- UGC JRF Fellowship, 2019
Professional Memberships
- Modern Language Association
"""
    p = parse_resume_text_rules(text)
    assert {(ls.name, ls.proficiency) for ls in p.language_skills} == {
        ("English", "Fluent"), ("Bengali", "Native"), ("Hindi", "Basic")}
    assert len(p.publications) == 2 and p.publications[1].endswith("Journal of Bengal Studies, 2020.")
    assert p.awards == ["UGC JRF Fellowship, 2019"]
    assert p.affiliations == ["Modern Language Association"]


# --- AI merge (Gemini mocked: no network) -----------------------------------------------


def test_ai_values_are_checked_against_the_resume_text() -> None:
    text = "Rahul Sen\nrahul.sen@example.com\n9876543210\nEducation\nB.Tech in Civil Engineering, NIT Durgapur, 2019"
    rules = parse_resume_text_rules(text)
    ai = ResumeProfile(
        personal=PersonalInfo(full_name="Rahul Kumar Sen Invented", email="rahul.sen@example.com", gender="Male"),
        education=[EducationEntry(level="Bachelor's", degree="B.Tech", field="Civil Engineering",
                                  institution="IIT Madras", end_year=2019)],
        skills=["AutoCAD"],
    )
    merged, sources = merge_profiles(ai, rules, text)
    assert merged.personal.full_name == "Rahul Sen"  # invented AI name rejected, rules value used
    assert merged.personal.gender == "Male"  # AI-only field kept
    assert merged.education[0].institution == "NIT Durgapur"  # AI institution not in the text: replaced
    assert sources["personal"] == "ai+rules"


def test_parse_resume_uses_mocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeProvider:
        is_configured = True

        def generate_json(self, **kwargs: Any) -> dict[str, Any]:
            return {
                "personal": {"full_name": "Neha Joshi", "email": "neha@example.com"},
                "education": [{"level": "Master's", "degree": "MBA", "field": "Finance",
                               "institution": "Symbiosis Institute", "end_year": "2021"}],
                "experience": [{"title": "Credit Analyst", "organization": "HDFC Bank",
                                "start_date": "2021-07", "is_current": True, "employment_type": "Full-time"}],
                "language_skills": [{"name": "Marathi", "proficiency": "mother tongue"}],
                "skills": ["Financial Modelling"],
            }

    monkeypatch.setattr("app.resume.parser.get_provider", lambda api_key=None: FakeProvider())
    text = ("Neha Joshi\nneha@example.com\nExperience\nCredit Analyst, HDFC Bank, Jul 2021 - Present\n"
            "Education\nMBA (Finance), Symbiosis Institute, 2021\n")
    result = parse_resume("neha.txt", text.encode(), api_key="fake")
    assert result.method == "ai+rules"
    form = result.fill.form
    assert form.education[0].degree == "MBA" and form.education[0].graduation_year == 2021
    assert form.experience[0].sector == "Banking & Finance"
    assert form.experience[0].employment_type == "Full-time"
    assert form.languages_and_skills.languages[0].proficiency == "Native"
    assert result.fill.confidence["experience.0.employmentType"] == "high"


# --- API ----------------------------------------------------------------------------------


@pytest.fixture()
def api_client(isolated_env: dict[str, Any]) -> Generator[TestClient, None, None]:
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


def test_api_parse_edit_and_save(api_client: TestClient) -> None:
    resume = (
        "Kavya Nair\nkavya.nair@example.com | +91 94470 12345\nDate of Birth: 12/08/1997\n"
        "Education\nM.Sc. Chemistry, University of Kerala, 2021, 82%\nB.Sc. Chemistry, St. Teresa's College, 2019, 85%\n"
        "Competitive Exams\nCSIR NET JRF (Chemical Sciences) 2022\n"
        "Experience\nJunior Research Fellow, CSIR-NIIST, Jan 2023 - Present\n"
    )
    res = api_client.post("/api/resume/parse", files={"file": ("kavya.txt", resume.encode(), "text/plain")})
    assert res.status_code == 200, res.text
    body = res.json()
    form = body["fill"]["form"]
    assert form["personalInfo"]["fullName"] == "Kavya Nair"
    assert form["personalInfo"]["phoneNumber"] == "9447012345"
    assert [e["degree"] for e in form["education"]] == ["B.Sc", "M.Sc"]
    assert form["additionalQualifications"]["competitiveExams"][0]["name"]

    # The user edits the form (manual values win), then saves it to a profile.
    form["eligibility"]["category"] = "OBC"
    form["personalInfo"]["gender"] = "Female"
    profile_id = api_client.get("/api/profiles").json()[0]["id"]
    saved = api_client.put(f"/api/resume/profiles/{profile_id}/form", json=form)
    assert saved.status_code == 200, saved.text
    who = saved.json()["who_i_am"]
    assert who["category"] == "OBC"
    assert "M.Sc." in who["degrees"] and who["highest_degree"] == "M.Sc."
    assert "Chemistry" in who["subjects"]
    assert "NET" in who["exams"]
    assert who["details"]["personalInfo"]["gender"] == "Female"

    reloaded = api_client.get(f"/api/resume/profiles/{profile_id}/form")
    assert reloaded.status_code == 200
    assert reloaded.json()["eligibility"]["category"] == "OBC"


def test_api_parse_rejects_bad_files(api_client: TestClient) -> None:
    empty = api_client.post("/api/resume/parse", files={"file": ("cv.pdf", b"", "application/pdf")})
    assert empty.status_code == 400
    legacy = api_client.post("/api/resume/parse", files={"file": ("cv.doc", b"\xd0\xcf\x11\xe0junk", "application/msword")})
    assert legacy.status_code == 400
    options = api_client.get("/api/resume/options").json()
    assert "B.Tech" in options["degrees"] and "Academia" in options["sectors"]


# ---------------------------------------------------------------------------
# Real-world formats for date of birth, gender and date ranges
# ---------------------------------------------------------------------------

_HEAD = "Rahul Sharma\nrahul@example.com | 9876543210\n"


@pytest.mark.parametrize(
    "line",
    [
        "Date of Birth: 12/03/1998", "DOB 12.03.1998", "D.O.B : 12th March, 1998", "Date of Birth\n12-03-1998",
        "Date of Birth | 12 March 1998", "Date of Birth: 12-Mar-98", "Born on 12 March 1998",
        "Birthday: March 12, 1998", "Date of Birth : 12 / 03 / 1998", "DOB: 1998-03-12", "DOB: 12.3.98",
    ],
)
def test_dob_formats(line: str) -> None:
    assert parse_resume_text_rules(_HEAD + "Personal Details\n" + line + "\n").personal.dob == "1998-03-12"


@pytest.mark.parametrize(
    ("line", "want"),
    [
        ("Gender: Male", "Male"), ("Sex : F", "Female"), ("Gender\nFemale", "Female"), ("Gender | Male", "Male"),
        ("Gender Male", "Male"), ("Male | 25 years | Indian", "Male"), ("Nationality: Indian, Gender: Female", "Female"),
        ("Female, Unmarried", "Female"),
    ],
)
def test_gender_formats(line: str, want: str) -> None:
    assert parse_resume_text_rules(_HEAD + "Personal Details\n" + line + "\n").personal.gender == want


def test_dob_and_gender_not_invented() -> None:
    text = _HEAD + (
        "Summary\nBorn and raised in Pune.\nProjects\nBuilt a male/female voice classifier\n"
        "Mentored a team of male and female students\nPersonal Details\nFather's DOB: 01/01/1960\n"
    )
    p = parse_resume_text_rules(text).personal
    assert p.dob is None and p.gender is None


@pytest.mark.parametrize(
    ("dates", "start", "end"),
    [
        ("Jan-2020 to Mar-2022", "2020-01", "2022-03"), ("01/20 - 03/22", "2020-01", "2022-03"),
        ("Jan 2020 → Present", "2020-01", None), ("January'2020 - March'2022", "2020-01", "2022-03"),
        ("Jan 2020 ~ Mar 2022", "2020-01", "2022-03"), ("Jun'21 – Till Date", "2021-06", None),
        ("Jun 19 - Jul 21", "2019-06", "2021-07"), ("2019 - 21", "2019", "2021"),
        ("15/06/2019 to 30/07/2021", "2019-06", "2021-07"), ("Since Aug 2020", "2020-08", None),
    ],
)
def test_experience_date_formats(dates: str, start: str, end: str | None) -> None:
    exp = parse_resume_text_rules(_HEAD + f"Experience\nSoftware Engineer, Infosys, {dates}\n").experience
    assert exp and (exp[0].start_date, exp[0].end_date) == (start, end)


def test_education_short_year_range() -> None:
    edu = parse_resume_text_rules(_HEAD + "Education\nB.Tech in Computer Science\nIIT Delhi, Aug'18 - May'22\n").education
    assert edu and (edu[0].start_year, edu[0].end_year) == (2018, 2022)
