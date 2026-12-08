"""Data-driven 3-mode Eligibility Engine package."""

from app.eligibility.engine import (
    EligibilityEngine,
    evaluate_post,
    merge_who_i_am,
    resolve_effective_profile,
)
from app.eligibility.rules import (
    DEFAULT_ELIGIBILITY_RULES,
    DEFAULT_PREFERENCE_RULES,
    DEGREE_RANK,
    RuleDefinition,
    build_declarative_rule,
    canonicalize_degree,
    canonicalize_exam,
    compute_age_relaxation_years,
)

__all__ = [
    "DEFAULT_ELIGIBILITY_RULES",
    "DEFAULT_PREFERENCE_RULES",
    "DEGREE_RANK",
    "EligibilityEngine",
    "RuleDefinition",
    "build_declarative_rule",
    "canonicalize_degree",
    "canonicalize_exam",
    "compute_age_relaxation_years",
    "evaluate_post",
    "merge_who_i_am",
    "resolve_effective_profile",
]
