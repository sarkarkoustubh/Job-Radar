"""3-Mode Eligibility Engine (`cv_only`, `manual_only`, `hybrid`) for Job Radar."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.ai.cv_parser import choose_highest_degree
from app.eligibility.rules import (
    DEFAULT_ELIGIBILITY_RULES,
    DEFAULT_PREFERENCE_RULES,
    RuleDefinition,
)
from app.eligibility.taxonomy import canonicalize_degree
from app.schemas import (
    CriterionCheck,
    EvaluationResult,
    ExtractedPost,
    MatchMode,
    ProfileWhatIWant,
    ProfileWhoIAm,
    Verdict,
)


def _coerce_mode(mode: MatchMode | str | None) -> MatchMode:
    if isinstance(mode, MatchMode):
        return mode
    raw = str(mode or "hybrid").strip().lower()
    if raw == "cv_only":
        return MatchMode.cv_only
    if raw == "manual_only":
        return MatchMode.manual_only
    return MatchMode.hybrid


def _coerce_who_i_am(
    data: ProfileWhoIAm | dict[str, Any] | None,
    *,
    strict_manual_defaults: bool = False,
) -> ProfileWhoIAm | None:
    if data is None:
        return None
    if isinstance(data, ProfileWhoIAm):
        return data.model_copy(deep=True)
    if isinstance(data, dict):
        payload = dict(data)
        if strict_manual_defaults:
            # In manual_only mode from a partial filter dict, don't invent CV defaults
            # (like NET/GATE or 65% marks or age 25) for fields the user did not supply.
            payload.setdefault("degrees", [])
            payload.setdefault("subjects", [])
            payload.setdefault("exams", [])
            payload.setdefault("marks_percent", None)
            payload.setdefault("age_years", None)
            payload.setdefault("has_phd", False)
            payload.setdefault("experience_years", 0.0)
            payload.setdefault("category", "UR")
            payload.setdefault("is_pwbd", False)
            if "highest_degree" not in payload:
                norm_degs = [canonicalize_degree(d) for d in (payload.get("degrees") or []) if canonicalize_degree(d)]
                payload["highest_degree"] = choose_highest_degree(norm_degs, fallback="") if norm_degs else ""
        prof = ProfileWhoIAm.model_validate(payload)
        if prof.degrees and (not prof.highest_degree or "highest_degree" not in data):
            norm_degs = [canonicalize_degree(d) for d in prof.degrees if canonicalize_degree(d)]
            if norm_degs:
                prof.highest_degree = choose_highest_degree(norm_degs, fallback=prof.highest_degree)
        return prof
    return ProfileWhoIAm.model_validate(data)


def _coerce_what_i_want(data: ProfileWhatIWant | dict[str, Any] | None) -> ProfileWhatIWant | None:
    if data is None:
        return None
    if isinstance(data, ProfileWhatIWant):
        return data.model_copy(deep=True)
    if isinstance(data, dict):
        return ProfileWhatIWant.model_validate(data)
    return ProfileWhatIWant.model_validate(data)


def merge_who_i_am(
    cv_profile: ProfileWhoIAm | dict[str, Any] | None,
    manual_overrides: ProfileWhoIAm | dict[str, Any] | None,
) -> ProfileWhoIAm:
    """Merge CV-derived ``ProfileWhoIAm`` with manual override fields for ``hybrid`` mode."""
    base = _coerce_who_i_am(cv_profile)
    if base is None and manual_overrides is None:
        return ProfileWhoIAm()
    if base is None:
        coerced = _coerce_who_i_am(manual_overrides)
        return coerced if coerced is not None else ProfileWhoIAm()
    if manual_overrides is None:
        return base

    merged_dict = base.model_dump()
    if isinstance(manual_overrides, dict):
        override_items = {k: v for k, v in manual_overrides.items() if v is not None}
    elif isinstance(manual_overrides, ProfileWhoIAm):
        # Respect explicitly set fields on the Pydantic override object; if created from
        # full DB JSON (all fields set), overlay non-None fields cleanly.
        fields_to_use = manual_overrides.model_fields_set or set(ProfileWhoIAm.model_fields.keys())
        override_items = {
            k: getattr(manual_overrides, k)
            for k in fields_to_use
            if getattr(manual_overrides, k) is not None
        }
    else:
        override_items = {}

    merged_dict.update(override_items)

    # Keep highest_degree consistent when degrees were overridden without highest_degree
    if "degrees" in override_items and "highest_degree" not in override_items:
        norm_degs = [canonicalize_degree(d) for d in (merged_dict.get("degrees") or []) if canonicalize_degree(d)]
        if norm_degs:
            merged_dict["highest_degree"] = choose_highest_degree(norm_degs)

    return ProfileWhoIAm.model_validate(merged_dict)


def resolve_effective_profile(
    mode: MatchMode | str = MatchMode.hybrid,
    cv_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    manual_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    what_i_want: ProfileWhatIWant | dict[str, Any] | None = None,
) -> tuple[ProfileWhoIAm, ProfileWhatIWant | None]:
    """Resolve effective ``(ProfileWhoIAm, ProfileWhatIWant | None)`` for any of the 3 modes.

    - ``cv_only``: Evaluates solely against CV-derived ``ProfileWhoIAm`` (ignores manual
      overrides and preference filters).
    - ``manual_only``: Evaluates solely against manual filter inputs without needing any CV
      (ignores ``cv_who_i_am``; applies ``what_i_want`` preferences if provided).
    - ``hybrid``: Merges CV ``ProfileWhoIAm`` + manual overrides + ``ProfileWhatIWant``
      preference filters (``job_types``, ``preferred_states``, ``min_pay_level``, ``keywords``).
    """
    resolved_mode = _coerce_mode(mode)
    prefs = _coerce_what_i_want(what_i_want)

    if resolved_mode == MatchMode.cv_only:
        effective_who = _coerce_who_i_am(cv_who_i_am)
        if effective_who is None:
            # Fallback if caller passed CV profile in the single `who_i_am` slot
            effective_who = _coerce_who_i_am(manual_who_i_am)
        if effective_who is None:
            # Empty CV profile -> criteria requiring candidate facts yield 'check'
            effective_who = _coerce_who_i_am({}, strict_manual_defaults=True) or ProfileWhoIAm()
        return effective_who, None

    if resolved_mode == MatchMode.manual_only:
        effective_who = _coerce_who_i_am(
            manual_who_i_am if manual_who_i_am is not None else {},
            strict_manual_defaults=isinstance(manual_who_i_am, dict) or manual_who_i_am is None,
        )
        return effective_who or ProfileWhoIAm(), prefs

    # MatchMode.hybrid
    effective_who = merge_who_i_am(cv_who_i_am, manual_who_i_am)
    return effective_who, prefs


def _build_verdict_summary(verdict: Verdict, checklist: list[CriterionCheck]) -> str:
    failed = [c for c in checklist if c.status == "fail"]
    checks = [c for c in checklist if c.status == "check"]
    passed = [c for c in checklist if c.status == "pass"]

    if verdict == Verdict.NOT_ELIGIBLE:
        reasons = "; ".join(f"{c.label} ({c.requirement})" for c in failed[:3])
        return f"Not Eligible — fails {len(failed)} criterion/criteria: {reasons}"
    if verdict == Verdict.NEEDS_CHECK:
        items = "; ".join(c.label for c in checks[:3])
        return f"Needs Check — manual verification needed for: {items}"
    return f"Eligible — satisfies all {len(passed)} evaluated criteria"


class EligibilityEngine:
    """Data-driven 3-mode eligibility evaluation engine."""

    def __init__(
        self,
        eligibility_rules: list[RuleDefinition] | tuple[RuleDefinition, ...] = DEFAULT_ELIGIBILITY_RULES,
        preference_rules: list[RuleDefinition] | tuple[RuleDefinition, ...] = DEFAULT_PREFERENCE_RULES,
    ) -> None:
        self.eligibility_rules: list[RuleDefinition] = list(eligibility_rules)
        self.preference_rules: list[RuleDefinition] = list(preference_rules)

    def register_rule(self, rule: RuleDefinition) -> None:
        """Append or replace a custom data-driven ``RuleDefinition`` at runtime."""
        target = self.preference_rules if rule.category == "preference" else self.eligibility_rules
        for idx, existing in enumerate(target):
            if existing.criterion == rule.criterion:
                target[idx] = rule
                return
        target.append(rule)

    def evaluate(
        self,
        post: ExtractedPost,
        who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
        what_i_want: ProfileWhatIWant | dict[str, Any] | None = None,
        mode: MatchMode | str = MatchMode.hybrid,
        *,
        cv_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
        manual_overrides: ProfileWhoIAm | dict[str, Any] | None = None,
        profile: Any | None = None,
        reference_date: date | None = None,
    ) -> EvaluationResult:
        """Evaluate ``post`` under ``cv_only``, ``manual_only``, or ``hybrid`` mode."""
        eff_mode = mode
        eff_cv = cv_who_i_am
        eff_manual = manual_overrides
        eff_prefs = what_i_want

        # Extract fields automatically if an ORM Profile model was supplied
        if profile is not None:
            if mode is None or (isinstance(mode, MatchMode) and hasattr(profile, "mode") and cv_who_i_am is None and who_i_am is None and manual_overrides is None):
                eff_mode = getattr(profile, "mode", MatchMode.hybrid)
            if eff_cv is None and hasattr(profile, "get_cv_who_i_am"):
                eff_cv = profile.get_cv_who_i_am()
            if eff_manual is None and who_i_am is None and hasattr(profile, "get_who_i_am"):
                eff_manual = profile.get_who_i_am()
            if eff_prefs is None and hasattr(profile, "get_what_i_want"):
                eff_prefs = profile.get_what_i_want()

        resolved_mode = _coerce_mode(eff_mode)

        # Map positional `who_i_am` sensibly into the chosen mode when explicit kwargs aren't split
        if who_i_am is not None:
            if resolved_mode == MatchMode.cv_only and eff_cv is None:
                eff_cv = who_i_am
            elif resolved_mode == MatchMode.manual_only and eff_manual is None:
                eff_manual = who_i_am
            elif resolved_mode == MatchMode.hybrid:
                if eff_cv is None:
                    eff_cv = who_i_am
                elif eff_manual is None:
                    eff_manual = who_i_am

        effective_who, effective_prefs = resolve_effective_profile(
            mode=resolved_mode,
            cv_who_i_am=eff_cv,
            manual_who_i_am=eff_manual,
            what_i_want=eff_prefs,
        )

        ref_dt = reference_date or date.today()
        checklist: list[CriterionCheck] = []

        for rule in self.eligibility_rules:
            if not rule.enabled:
                continue
            item = rule.evaluator(post, effective_who, effective_prefs, ref_dt)
            if item is not None:
                checklist.append(item)

        if effective_prefs is not None and resolved_mode in {MatchMode.hybrid, MatchMode.manual_only}:
            for rule in self.preference_rules:
                if not rule.enabled:
                    continue
                item = rule.evaluator(post, effective_who, effective_prefs, ref_dt)
                if item is not None:
                    checklist.append(item)

        if any(c.status == "fail" for c in checklist):
            verdict = Verdict.NOT_ELIGIBLE
        elif any(c.status == "check" for c in checklist):
            verdict = Verdict.NEEDS_CHECK
        else:
            verdict = Verdict.ELIGIBLE

        summary = _build_verdict_summary(verdict, checklist)
        return EvaluationResult(verdict=verdict, summary=summary, checklist=checklist)


_DEFAULT_ENGINE = EligibilityEngine()


def evaluate_post(
    post: ExtractedPost,
    who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    what_i_want: ProfileWhatIWant | dict[str, Any] | None = None,
    mode: MatchMode | str = MatchMode.hybrid,
    *,
    cv_who_i_am: ProfileWhoIAm | dict[str, Any] | None = None,
    manual_overrides: ProfileWhoIAm | dict[str, Any] | None = None,
    profile: Any | None = None,
    reference_date: date | None = None,
    extra_rules: list[RuleDefinition] | None = None,
) -> EvaluationResult:
    """Convenience function evaluating a single ``ExtractedPost`` in any of the 3 modes."""
    if extra_rules:
        custom_engine = EligibilityEngine()
        for r in extra_rules:
            custom_engine.register_rule(r)
        return custom_engine.evaluate(
            post=post,
            who_i_am=who_i_am,
            what_i_want=what_i_want,
            mode=mode,
            cv_who_i_am=cv_who_i_am,
            manual_overrides=manual_overrides,
            profile=profile,
            reference_date=reference_date,
        )

    return _DEFAULT_ENGINE.evaluate(
        post=post,
        who_i_am=who_i_am,
        what_i_want=what_i_want,
        mode=mode,
        cv_who_i_am=cv_who_i_am,
        manual_overrides=manual_overrides,
        profile=profile,
        reference_date=reference_date,
    )
