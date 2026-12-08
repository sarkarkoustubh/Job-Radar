"""Data-driven eligibility & preference rule definitions for Job Radar."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Literal

from app.eligibility.criteria import (
    eval_age_limit,
    eval_category_vacancy,
    eval_deadline_open,
    eval_degree_and_subject,
    eval_experience,
    eval_min_marks,
    eval_phd_requirement,
    eval_qualifying_exam,
)
from app.eligibility.evidence import pick_evidence_quote
from app.eligibility.preferences import (
    eval_pref_job_types,
    eval_pref_keywords,
    eval_pref_min_pay_level,
    eval_pref_states,
)
from app.schemas import (
    CriterionCheck,
    ExtractedPost,
    ProfileWhatIWant,
    ProfileWhoIAm,
)

RuleStatus = Literal["pass", "fail", "check"]
RuleEvaluator = Callable[
    [ExtractedPost, ProfileWhoIAm, ProfileWhatIWant | None, date],
    CriterionCheck | None,
]


@dataclass(frozen=True)
class RuleDefinition:
    """Data-driven rule specification producing a ``CriterionCheck`` line item."""

    criterion: str
    label: str
    category: Literal["eligibility", "preference"]
    evidence_key: str
    evaluator: RuleEvaluator
    enabled: bool = True


# ---------------------------------------------------------------------------
# Declarative Rule Builder (add future criteria like domicile / language as data)
# ---------------------------------------------------------------------------


def build_declarative_rule(spec: dict[str, Any]) -> RuleDefinition:
    """Create a ``RuleDefinition`` from a plain dictionary specification.

    Allows adding custom criteria later (e.g., domicile, language, gender) without
    rewriting engine logic. Supported ``op`` values: ``contains_any``, ``regex_absent``,
    ``field_equals``.
    """
    criterion = str(spec["criterion"])
    label = str(spec.get("label", criterion.replace("_", " ").title()))
    op = str(spec.get("op", "contains_any"))
    values = [str(v) for v in spec.get("values", [])]
    on_mismatch: RuleStatus = spec.get("on_mismatch", "check")
    evidence_key = str(spec.get("evidence_key", "degree"))

    def _eval(
        post: ExtractedPost,
        _who: ProfileWhoIAm,
        _prefs: ProfileWhatIWant | None,
        _ref: date,
    ) -> CriterionCheck:
        blob = f"{post.post_title} {post.location or ''} {post.raw_eligibility_text}".lower()
        quote = pick_evidence_quote(post, evidence_key)
        if op == "regex_absent":
            pat = "|".join(values)
            ok = not bool(pat and re.search(pat, blob, re.IGNORECASE))
        else:
            ok = any(v.lower() in blob for v in values) if values else True
        return CriterionCheck(
            criterion=criterion,
            label=label,
            status="pass" if ok else on_mismatch,
            requirement=str(spec.get("requirement", f"{label}: {', '.join(values)}")),
            candidate_value=str(spec.get("candidate_value", "Configured rule")),
            evidence_quote=quote,
        )

    return RuleDefinition(
        criterion=criterion,
        label=label,
        category=spec.get("category", "eligibility"),
        evidence_key=evidence_key,
        evaluator=_eval,
        enabled=bool(spec.get("enabled", True)),
    )


DEFAULT_ELIGIBILITY_RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition("degree_subject", "Degree & Subject", "eligibility", "degree", eval_degree_and_subject),
    RuleDefinition("min_marks", "Minimum Marks %", "eligibility", "marks", eval_min_marks),
    RuleDefinition("qualifying_exam", "Qualifying Exam (NET / GATE / SET)", "eligibility", "exams", eval_qualifying_exam),
    RuleDefinition("phd_requirement", "Ph.D. Requirement", "eligibility", "phd", eval_phd_requirement),
    RuleDefinition("experience", "Experience Requirement", "eligibility", "experience", eval_experience),
    RuleDefinition("age_limit", "Age Limit", "eligibility", "age", eval_age_limit),
    RuleDefinition("category_vacancy", "Category Vacancy Available", "eligibility", "vacancies", eval_category_vacancy),
    RuleDefinition("deadline_open", "Application Deadline Open", "eligibility", "dates", eval_deadline_open),
)

DEFAULT_PREFERENCE_RULES: tuple[RuleDefinition, ...] = (
    RuleDefinition("pref_job_types", "Preference: Job Type", "preference", "degree", eval_pref_job_types),
    RuleDefinition("pref_states", "Preference: State / Location", "preference", "degree", eval_pref_states),
    RuleDefinition("pref_min_pay_level", "Preference: Min Pay Level", "preference", "degree", eval_pref_min_pay_level),
    RuleDefinition("pref_keywords", "Preference: Keywords", "preference", "degree", eval_pref_keywords),
)
