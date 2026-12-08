"""The core eligibility evaluators (degree, marks, exam, Ph.D., experience, age, category vacancy, deadline)."""

from __future__ import annotations

from datetime import date
import re

from app.schemas import CriterionCheck, ExtractedPost, ProfileWhatIWant, ProfileWhoIAm
from app.eligibility.evidence import pick_evidence_quote
from app.eligibility.taxonomy import (
    AMBIGUOUS_SUBJECT_PHRASE,
    canonicalize_degree,
    canonicalize_exam,
    expand_subject_family,
    normalize_subject,
    STREAM_SATISFIERS,
)
from app.utils.dates import normalize_date_str

def eval_degree_and_subject(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "degree")
    cand_degrees = [
        canonicalize_degree(d)
        for d in ([*(who.degrees or []), who.highest_degree] if who.highest_degree else (who.degrees or []))
        if canonicalize_degree(d)
    ]
    # Deduplicate while preserving order
    cand_deg_set: list[str] = list(dict.fromkeys(cand_degrees))
    cand_subj_list = [s.strip() for s in (who.subjects or []) if s and s.strip()]
    cand_summary = (
        f"{', '.join(cand_deg_set) or 'No degree specified'}"
        + (f" ({', '.join(cand_subj_list)})" if cand_subj_list else "")
    )

    req_degrees = [canonicalize_degree(d) for d in (post.required_degrees or []) if canonicalize_degree(d)]
    req_subjects = [s.strip() for s in (post.required_subjects or []) if s and s.strip()]

    req_desc_parts: list[str] = []
    if req_degrees:
        req_desc_parts.append(" / ".join(req_degrees))
    if post.any_discipline:
        req_desc_parts.append("(Any discipline)")
    elif req_subjects:
        req_desc_parts.append(f"in {', '.join(req_subjects)}")
    req_summary = " ".join(req_desc_parts) or "See official advertisement qualification clause"

    if not req_degrees:
        if post.any_discipline and cand_deg_set:
            return CriterionCheck(
                criterion="degree_subject",
                label="Degree & Subject",
                status="pass",
                requirement=req_summary,
                candidate_value=cand_summary,
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    if not cand_deg_set:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    degree_ok = False
    for req_d in req_degrees:
        allowed = STREAM_SATISFIERS.get(req_d, {req_d})
        if any(cd in allowed for cd in cand_deg_set):
            degree_ok = True
            break

    if not degree_ok:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="fail",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    # Degree matched; now verify discipline / subject
    if post.any_discipline:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="pass",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    concrete_req_subjects = [s for s in req_subjects if not AMBIGUOUS_SUBJECT_PHRASE.search(s)]
    has_ambiguous_subject = any(AMBIGUOUS_SUBJECT_PHRASE.search(s) for s in req_subjects) or bool(
        AMBIGUOUS_SUBJECT_PHRASE.search(post.raw_eligibility_text or "")
    )

    if not concrete_req_subjects:
        # Either "Relevant Subject" or unspecified discipline -> NEEDS_CHECK (never silent reject!)
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary if req_subjects else f"{req_summary} (verify subject eligibility)",
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    if not cand_subj_list:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    cand_expanded: set[str] = set()
    for cs in cand_subj_list:
        cand_expanded |= expand_subject_family(normalize_subject(cs))

    for rs in concrete_req_subjects:
        norm_rs = normalize_subject(rs)
        req_expanded = expand_subject_family(norm_rs)
        if cand_expanded & req_expanded or any(norm_rs in ce or ce in norm_rs for ce in cand_expanded if len(ce) >= 4):
            return CriterionCheck(
                criterion="degree_subject",
                label="Degree & Subject",
                status="pass",
                requirement=req_summary,
                candidate_value=cand_summary,
                evidence_quote=quote,
            )

    # Concrete required subjects did not match candidate's subject; if ad also permits
    # "or relevant/allied subject", route to NEEDS_CHECK instead of silent reject.
    if has_ambiguous_subject:
        return CriterionCheck(
            criterion="degree_subject",
            label="Degree & Subject",
            status="check",
            requirement=req_summary,
            candidate_value=cand_summary,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="degree_subject",
        label="Degree & Subject",
        status="fail",
        requirement=req_summary,
        candidate_value=cand_summary,
        evidence_quote=quote,
    )


def eval_min_marks(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "marks", "degree")
    cand_val = f"{who.marks_percent:g}%" if who.marks_percent is not None else "Not specified"

    if post.min_marks_percent is None or post.min_marks_percent <= 0:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="pass",
            requirement="No minimum % threshold specified",
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    req_str = f"At least {post.min_marks_percent:g}% marks"
    if who.marks_percent is None or who.marks_percent <= 0:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="check",
            requirement=req_str,
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    if who.marks_percent >= post.min_marks_percent:
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="pass",
            requirement=req_str,
            candidate_value=cand_val,
            evidence_quote=quote,
        )

    # Check standard 5% SC/ST/OBC/PwBD marks relaxation if mentioned or applicable
    cat = (who.category or "UR").upper().strip()
    if (cat in {"SC", "ST", "OBC"} or who.is_pwbd) and who.marks_percent >= (post.min_marks_percent - 5.0):
        if re.search(r"5\s*%\s*relaxation|relaxation\s+of\s+5\s*%", post.raw_eligibility_text or "", re.IGNORECASE):
            return CriterionCheck(
                criterion="min_marks",
                label="Minimum Marks %",
                status="pass",
                requirement=f"{req_str} (5% relaxation applicable)",
                candidate_value=f"{cand_val} ({cat})",
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="min_marks",
            label="Minimum Marks %",
            status="check",
            requirement=f"{req_str} (verify 5% category relaxation)",
            candidate_value=f"{cand_val} ({cat})",
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="min_marks",
        label="Minimum Marks %",
        status="fail",
        requirement=req_str,
        candidate_value=cand_val,
        evidence_quote=quote,
    )


def eval_qualifying_exam(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "exams", "degree")
    cand_exams_raw = [e.strip() for e in (who.exams or []) if e and e.strip()]
    cand_exams_norm: set[str] = set()
    for e in cand_exams_raw:
        cand_exams_norm |= canonicalize_exam(e)
    cand_str = ", ".join(cand_exams_raw) if cand_exams_raw else "None"

    req_exams_raw = [e.strip() for e in (post.required_exams or []) if e and e.strip()]
    if not req_exams_raw:
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement="None mandatory",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    req_norm: set[str] = set()
    for e in req_exams_raw:
        req_norm |= canonicalize_exam(e)
    req_str = " / ".join(req_exams_raw)

    if cand_exams_norm & req_norm:
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement=f"Qualified {req_str}",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    # UGC Ph.D. exemption from NET/SET when candidate holds Ph.D.
    if who.has_phd and (post.phd_exempted_by_net or re.search(r"ph\.?\s*d[^\n.]{0,70}exempt", post.raw_eligibility_text or "", re.IGNORECASE)):
        return CriterionCheck(
            criterion="qualifying_exam",
            label="Qualifying Exam (NET / GATE / SET)",
            status="pass",
            requirement=f"Qualified {req_str} (or Ph.D. exemption)",
            candidate_value=f"Ph.D. holder ({cand_str})",
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="qualifying_exam",
        label="Qualifying Exam (NET / GATE / SET)",
        status="fail",
        requirement=f"Must qualify {req_str}",
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_phd_requirement(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "phd", "degree")
    cand_exams_norm: set[str] = set()
    for e in (who.exams or []):
        cand_exams_norm |= canonicalize_exam(e)

    cand_str = "Holds Ph.D." if who.has_phd else (
        f"No Ph.D. ({', '.join(sorted(cand_exams_norm))} qualified)" if cand_exams_norm else "No Ph.D."
    )

    if not post.phd_required:
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. not mandatory",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if who.has_phd:
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. required",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if post.phd_exempted_by_net and (cand_exams_norm & {"NET", "JRF", "SET", "GATE"}):
        return CriterionCheck(
            criterion="phd_requirement",
            label="Ph.D. Requirement",
            status="pass",
            requirement="Ph.D. or NET/SET/GATE exemption",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="phd_requirement",
        label="Ph.D. Requirement",
        status="fail",
        requirement="Mandatory Ph.D. required (no NET exemption)",
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_experience(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "experience", "degree")
    req_exp = float(post.min_experience_years or 0.0)
    cand_exp = float(who.experience_years or 0.0)
    cand_str = f"{cand_exp:g} year(s)"

    if req_exp <= 0.0:
        return CriterionCheck(
            criterion="experience",
            label="Experience Requirement",
            status="pass",
            requirement="0 years (Freshers eligible)",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    req_str = f"Minimum {req_exp:g} year(s) mandatory experience"
    if cand_exp >= req_exp:
        return CriterionCheck(
            criterion="experience",
            label="Experience Requirement",
            status="pass",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="experience",
        label="Experience Requirement",
        status="fail",
        requirement=req_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def _resolve_candidate_age(who: ProfileWhoIAm, crucial_date: date) -> int | None:
    if who.dob:
        norm_dob = normalize_date_str(who.dob)
        if norm_dob:
            try:
                dob_dt = date.fromisoformat(norm_dob)
                years = crucial_date.year - dob_dt.year - (
                    (crucial_date.month, crucial_date.day) < (dob_dt.month, dob_dt.day)
                )
                if 14 <= years <= 85:
                    return years
            except ValueError:
                pass
    return who.age_years


def compute_age_relaxation_years(category: str, is_pwbd: bool) -> int:
    """Standard Govt of India upper-age relaxations: OBC +3, SC/ST +5, PwBD +10."""
    cat = (category or "UR").upper().strip()
    relax = 0
    if cat.startswith("OBC"):
        relax += 3
    elif cat in {"SC", "ST"}:
        relax += 5
    if is_pwbd:
        relax += 10
    return relax


def eval_age_limit(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "age", "degree")

    crucial_date = ref_date
    if post.last_date:
        norm_last = normalize_date_str(post.last_date)
        if norm_last:
            try:
                crucial_date = date.fromisoformat(norm_last)
            except ValueError:
                pass

    cand_age = _resolve_candidate_age(who, crucial_date)
    cat = (who.category or "UR").upper().strip()
    relax = compute_age_relaxation_years(cat, who.is_pwbd)
    cand_str = f"{cand_age} years ({cat}{' + PwBD' if who.is_pwbd else ''})" if cand_age is not None else "Age / DOB not provided"

    if post.max_age_years is None:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="pass",
            requirement=post.age_limit or "No upper age cap specified",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    effective_max = post.max_age_years + relax
    relax_note = f" + {relax} yrs GoI relaxation = {effective_max} yrs" if relax > 0 else ""
    req_str = f"Max {post.max_age_years} yrs{relax_note}"

    if cand_age is None:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="check",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    if cand_age <= effective_max:
        return CriterionCheck(
            criterion="age_limit",
            label="Age Limit",
            status="pass",
            requirement=req_str,
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    return CriterionCheck(
        criterion="age_limit",
        label="Age Limit",
        status="fail",
        requirement=req_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_category_vacancy(
    post: ExtractedPost,
    who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "vacancies", "degree")
    cat = (who.category or "UR").upper().strip()
    if cat in {"GENERAL", "GEN", "UNRESERVED"}:
        cat = "UR"
    elif cat.startswith("OBC"):
        cat = "OBC"

    cand_str = f"Category: {cat}{' (PwBD)' if who.is_pwbd else ''}"
    raw_bd = post.vacancies_breakdown or {}

    norm_bd: dict[str, int] = {}
    for k, v in raw_bd.items():
        ku = str(k).upper().strip()
        if ku in {"UR", "GEN", "GENERAL", "UNRESERVED"}:
            ck = "UR"
        elif ku.startswith("OBC"):
            ck = "OBC"
        elif ku in {"PWBD", "PWD", "PH"}:
            ck = "PwBD"
        else:
            ck = ku
        try:
            norm_bd[ck] = norm_bd.get(ck, 0) + int(v)
        except (TypeError, ValueError):
            continue

    if norm_bd:
        bd_summary = ", ".join(f"{k}:{v}" for k, v in norm_bd.items())
        own_seats = norm_bd.get(cat, 0)
        ur_seats = norm_bd.get("UR", 0)
        pwbd_seats = norm_bd.get("PwBD", 0) if who.is_pwbd else 0
        eligible_seats = own_seats + (ur_seats if cat != "UR" else 0) + pwbd_seats

        if eligible_seats > 0:
            return CriterionCheck(
                criterion="category_vacancy",
                label="Category Vacancy Available",
                status="pass",
                requirement=f"Vacancies ({bd_summary})",
                candidate_value=f"{cand_str} — {eligible_seats} applicable seat(s)",
                evidence_quote=quote,
            )
        return CriterionCheck(
            criterion="category_vacancy",
            label="Category Vacancy Available",
            status="fail",
            requirement=f"Vacancies ({bd_summary})",
            candidate_value=f"{cand_str} — 0 seats available",
            evidence_quote=quote,
        )

    if post.vacancies_total is not None and post.vacancies_total == 0:
        return CriterionCheck(
            criterion="category_vacancy",
            label="Category Vacancy Available",
            status="fail",
            requirement="0 vacancies",
            candidate_value=cand_str,
            evidence_quote=quote,
        )

    total_str = f"{post.vacancies_total} total post(s)" if post.vacancies_total else "Open recruitment notification"
    return CriterionCheck(
        criterion="category_vacancy",
        label="Category Vacancy Available",
        status="pass",
        requirement=total_str,
        candidate_value=cand_str,
        evidence_quote=quote,
    )


def eval_deadline_open(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    _prefs: ProfileWhatIWant | None,
    ref_date: date,
) -> CriterionCheck:
    quote = pick_evidence_quote(post, "dates", "degree")

    if not post.last_date:
        return CriterionCheck(
            criterion="deadline_open",
            label="Application Deadline Open",
            status="pass",
            requirement="Open / No expired closing date stated",
            candidate_value=f"Evaluated on {ref_date.isoformat()}",
            evidence_quote=quote,
        )

    norm_last = normalize_date_str(post.last_date)
    if norm_last:
        try:
            last_dt = date.fromisoformat(norm_last)
            days_left = (last_dt - ref_date).days
            if days_left >= 0:
                return CriterionCheck(
                    criterion="deadline_open",
                    label="Application Deadline Open",
                    status="pass",
                    requirement=f"Last date: {norm_last}",
                    candidate_value=f"Open ({days_left} day(s) remaining as of {ref_date.isoformat()})",
                    evidence_quote=quote,
                )
            return CriterionCheck(
                criterion="deadline_open",
                label="Application Deadline Open",
                status="fail",
                requirement=f"Last date: {norm_last}",
                candidate_value=f"Closed ({abs(days_left)} day(s) ago as of {ref_date.isoformat()})",
                evidence_quote=quote,
            )
        except ValueError:
            pass

    # Relative or unparseable deadline string (e.g. "Within 30 days of publication")
    return CriterionCheck(
        criterion="deadline_open",
        label="Application Deadline Open",
        status="check",
        requirement=f"Last date: {post.last_date}",
        candidate_value=f"Verify exact closing date against {ref_date.isoformat()}",
        evidence_quote=quote,
    )
