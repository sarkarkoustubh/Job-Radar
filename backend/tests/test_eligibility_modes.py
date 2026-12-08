"""Tests for 3-mode eligibility engine (cv_only, manual_only, hybrid), CV parsing, multi-post extraction, and AI Role Overview."""

from __future__ import annotations

from datetime import date

from app.ai.cv_parser import parse_cv_bytes
from app.ai.post_extractor import extract_posts
from app.ai.summariser import generate_role_overview
from app.eligibility.engine import evaluate_post
from app.schemas import (
    ExtractedPost,
    MatchMode,
    ProfileWhatIWant,
    ProfileWhoIAm,
    Verdict,
)

from tests.fixtures import (
    AMBIGUOUS_SUBJECT_SCIENTIST_TEXT,
    CU_ASSISTANT_PROFESSOR_TEXT,
    MANIT_BHOPAL_MULTI_POST_TEXT,
    NCRTC_DATA_SCIENTIST_TEXT,
    SAMPLE_CV_TEXT,
    make_text_pdf_bytes,
)

REF_DATE = date(2026, 11, 25)


def _msc_maths_profile() -> ProfileWhoIAm:
    return ProfileWhoIAm(
        highest_degree="M.Sc.",
        degrees=["B.Sc.", "M.Sc."],
        subjects=["Mathematics"],
        marks_percent=68.5,
        exams=["NET", "GATE"],
        has_phd=False,
        experience_years=0.0,
        age_years=25,
        category="UR",
        is_pwbd=False,
        skills=["Python", "MATLAB"],
    )


def test_cv_upload_parsing_txt_and_pdf() -> None:
    """CV parser extracts M.Sc. Mathematics, marks %, NET/GATE, 0 yrs exp, no Ph.D. from .txt and .pdf."""
    txt_profile = parse_cv_bytes("resume.txt", SAMPLE_CV_TEXT.encode("utf-8"), api_key=None)
    assert any("M.Sc" in d for d in txt_profile.degrees)
    assert any("Mathematics" in s for s in txt_profile.subjects)
    assert any(e.upper() == "NET" for e in txt_profile.exams)
    assert any(e.upper() == "GATE" for e in txt_profile.exams)
    assert txt_profile.has_phd is False
    assert txt_profile.experience_years == 0.0
    assert txt_profile.marks_percent is not None and txt_profile.marks_percent >= 65.0

    pdf_bytes = make_text_pdf_bytes(SAMPLE_CV_TEXT, "Curriculum Vitae")
    pdf_profile = parse_cv_bytes("resume.pdf", pdf_bytes, api_key=None)
    assert any("M.Sc" in d for d in pdf_profile.degrees)
    assert any("Mathematics" in s for s in pdf_profile.subjects)
    assert any(e.upper() == "NET" for e in pdf_profile.exams)
    assert pdf_profile.has_phd is False


def test_multi_post_extraction_and_verdicts() -> None:
    """MANIT Rectt/NT/2026/07 splits into multiple posts; Superintendent -> ELIGIBLE, NCRTC -> NOT_ELIGIBLE, ambiguous -> NEEDS_CHECK."""
    candidate = _msc_maths_profile()

    # 1. MANIT Bhopal multi-post split
    manit_posts = extract_posts(
        MANIT_BHOPAL_MULTI_POST_TEXT,
        source_title="MANIT Bhopal Non-Teaching Rectt/NT/2026/07",
        url="https://www.manit.ac.in/recruitment/Rectt_NT_2026_07.pdf",
        api_key=None,
    )
    assert len(manit_posts) >= 2
    titles_lower = [p.post_title.lower() for p in manit_posts]
    assert any("superintendent" in t for t in titles_lower)

    superintendent = next(p for p in manit_posts if "superintendent" in p.post_title.lower())
    assert superintendent.advt_no is not None and "2026/07" in superintendent.advt_no
    assert superintendent.start_date is not None
    assert superintendent.last_date is not None

    sup_eval = evaluate_post(
        superintendent,
        who_i_am=candidate,
        mode=MatchMode.cv_only,
        reference_date=REF_DATE,
    )
    assert sup_eval.verdict == Verdict.ELIGIBLE
    assert len(sup_eval.checklist) >= 5

    # 2. NCRTC Data Scientist requiring 2 years experience -> NOT_ELIGIBLE with quoted evidence
    ncrtc_posts = extract_posts(
        NCRTC_DATA_SCIENTIST_TEXT,
        source_title="NCRTC Data Scientist",
        url="https://ncrtc.gov.in/careers/NCRTC_HR_2026_19.pdf",
        api_key=None,
    )
    assert len(ncrtc_posts) >= 1
    ncrtc_post = ncrtc_posts[0]
    assert ncrtc_post.min_experience_years >= 2.0

    ncrtc_eval = evaluate_post(
        ncrtc_post,
        who_i_am=candidate,
        mode=MatchMode.cv_only,
        reference_date=REF_DATE,
    )
    assert ncrtc_eval.verdict == Verdict.NOT_ELIGIBLE
    exp_checks = [c for c in ncrtc_eval.checklist if c.criterion == "experience"]
    assert len(exp_checks) == 1
    assert exp_checks[0].status == "fail"
    assert exp_checks[0].evidence_quote.strip() != ""
    assert "2" in exp_checks[0].evidence_quote or "experience" in exp_checks[0].evidence_quote.lower()

    # 3. Ambiguous "relevant subject" -> NEEDS_CHECK (never silent NOT_ELIGIBLE)
    amb_posts = extract_posts(
        AMBIGUOUS_SUBJECT_SCIENTIST_TEXT,
        source_title="NIAR Project Scientist - I",
        url="https://niar.res.in/notice.pdf",
        api_key=None,
    )
    assert len(amb_posts) >= 1
    amb_eval = evaluate_post(
        amb_posts[0],
        who_i_am=candidate,
        mode=MatchMode.cv_only,
        reference_date=REF_DATE,
    )
    assert amb_eval.verdict == Verdict.NEEDS_CHECK
    assert any(c.status == "check" for c in amb_eval.checklist)

    # 4. Central University Assistant Professor (Ph.D. exempted by NET) -> ELIGIBLE
    cu_posts = extract_posts(
        CU_ASSISTANT_PROFESSOR_TEXT,
        source_title="CURAJ Assistant Professor Mathematics",
        url="https://www.curaj.ac.in/advt.pdf",
        api_key=None,
    )
    assert len(cu_posts) >= 1
    cu_eval = evaluate_post(
        cu_posts[0],
        who_i_am=candidate,
        mode=MatchMode.cv_only,
        reference_date=REF_DATE,
    )
    assert cu_eval.verdict == Verdict.ELIGIBLE


def test_three_eligibility_modes_cv_manual_hybrid() -> None:
    """Verify cv_only, manual_only (without CV), and hybrid (CV + manual override + preferences)."""
    ncrtc_post = ExtractedPost(
        post_title="Data Scientist",
        organization="NCRTC",
        advt_no="NCRTC/HR/2026/19",
        vacancies_total=3,
        vacancies_breakdown={"UR": 2, "OBC": 1},
        pay_level="Level-10",
        start_date="2026-11-20",
        last_date="2026-12-20",
        location="New Delhi",
        raw_eligibility_text="M.Sc. Mathematics with 60% marks and minimum 2 years experience.",
        required_degrees=["M.Sc."],
        required_subjects=["Mathematics"],
        any_discipline=False,
        min_marks_percent=60.0,
        required_exams=[],
        phd_required=False,
        phd_exempted_by_net=False,
        min_experience_years=2.0,
        max_age_years=35,
        evidence_quotes={
            "degree": "M.Sc. Mathematics with 60% marks",
            "experience": "minimum 2 years experience",
        },
    )

    cv_fresher = _msc_maths_profile()  # 0 yrs experience

    # Mode 1: cv_only -> ignores manual_overrides & what_i_want; fails on 0 yrs exp
    res_cv = evaluate_post(
        ncrtc_post,
        mode=MatchMode.cv_only,
        cv_who_i_am=cv_fresher,
        manual_overrides={"experience_years": 3.0},
        what_i_want=ProfileWhatIWant(preferred_states=["Kerala"]),
        reference_date=REF_DATE,
    )
    assert res_cv.verdict == Verdict.NOT_ELIGIBLE

    # Mode 2: manual_only -> works completely without CV; 3 yrs experience passes
    res_manual = evaluate_post(
        ncrtc_post,
        mode=MatchMode.manual_only,
        cv_who_i_am=None,
        manual_overrides={
            "degrees": ["M.Sc."],
            "subjects": ["Mathematics"],
            "marks_percent": 70.0,
            "experience_years": 3.0,
            "age_years": 28,
            "category": "UR",
        },
        reference_date=REF_DATE,
    )
    assert res_manual.verdict == Verdict.ELIGIBLE

    # Mode 3: hybrid -> merges CV (M.Sc. Maths, 68.5%) + manual override (experience_years=3.0) + preferences
    res_hybrid_pass = evaluate_post(
        ncrtc_post,
        mode=MatchMode.hybrid,
        cv_who_i_am=cv_fresher,
        manual_overrides={"experience_years": 3.0},
        what_i_want=ProfileWhatIWant(min_pay_level=6, keywords=["Data Scientist"]),
        reference_date=REF_DATE,
    )
    assert res_hybrid_pass.verdict == Verdict.ELIGIBLE

    # Hybrid with non-matching preference filter (e.g., min_pay_level=14 > Level-10) narrows result
    res_hybrid_pref_fail = evaluate_post(
        ncrtc_post,
        mode=MatchMode.hybrid,
        cv_who_i_am=cv_fresher,
        manual_overrides={"experience_years": 3.0},
        what_i_want=ProfileWhatIWant(min_pay_level=14),
        reference_date=REF_DATE,
    )
    assert res_hybrid_pref_fail.verdict == Verdict.NOT_ELIGIBLE


def test_role_overview_summariser_offline_fallback() -> None:
    """summariser.py generates clear plain-English RoleOverview with is_ai_generated=True."""
    post = ExtractedPost(
        post_title="Superintendent",
        organization="MANIT Bhopal",
        advt_no="Rectt/NT/2026/07",
        pay_level="Level-6",
        location="Bhopal, Madhya Pradesh",
        raw_eligibility_text="First Class Bachelor's Degree or Master's Degree in any discipline.",
    )
    overview = generate_role_overview(post, api_key=None)
    assert overview.is_ai_generated is True
    assert len(overview.summary.strip()) >= 20
    assert len(overview.day_to_day) >= 2
    assert len(overview.career_path.strip()) >= 10
