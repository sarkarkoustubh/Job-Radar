"""Data-driven 3-mode Eligibility Engine package."""

from app.eligibility.engine import (
    EligibilityEngine,
    evaluate_post,
    merge_who_i_am,
    resolve_effective_profile,
)
from app.eligibility.criteria import compute_age_relaxation_years
from app.eligibility.rules import (
    build_declarative_rule,
    DEFAULT_ELIGIBILITY_RULES,
    DEFAULT_PREFERENCE_RULES,
    RuleDefinition,
)
from app.eligibility.taxonomy import canonicalize_degree, canonicalize_exam, DEGREE_RANK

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
