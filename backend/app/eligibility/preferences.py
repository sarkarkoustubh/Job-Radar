"""Optional 'What I Want' preference evaluators (job type, state, pay level, keywords)."""

from __future__ import annotations

from datetime import date
import re

from app.eligibility.evidence import pick_evidence_quote
from app.eligibility.taxonomy import CITY_TO_STATE
from app.schemas import CriterionCheck, ExtractedPost, ProfileWhatIWant, ProfileWhoIAm

def _infer_post_job_types(post: ExtractedPost) -> set[str]:
    blob = f"{post.post_title} {post.organization} {post.raw_eligibility_text}".lower()
    tags: set[str] = set()
    if re.search(r"\b(professor|faculty|lecturer|teaching)\b", blob):
        tags.update({"faculty", "teaching", "academic"})
    if re.search(r"\b(jrf|srf|fellow|project\s+associate|project\s+scientist|research\s+associate|scientist)\b", blob):
        tags.update({"research", "fellowship", "scientific", "r&d"})
    if re.search(r"\b(superintendent|registrar|assistant|clerk|ldc|udc|stenographer|attendant|mts|section\s+officer|non[\-\s]teaching)\b", blob):
        tags.update({"non-teaching", "administrative", "non_teaching", "admin"})
    if re.search(r"\b(technical|engineer|technician|data\s+scientist|analyst|programmer|developer)\b", blob):
        tags.update({"technical", "engineering", "it", "analytics"})
    if re.search(r"\b(corporation|limited|ltd|psu|ncrtc|ntpc|ongc|bhel|gail|iocl)\b", blob):
        tags.add("psu")
    return tags


def eval_pref_job_types(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.job_types:
        return None
    wanted = [jt.strip() for jt in prefs.job_types if jt and jt.strip()]
    if not wanted:
        return None

    inferred = _infer_post_job_types(post)
    blob = f"{post.post_title} {post.organization} {post.raw_eligibility_text}".lower()
    matched = any(w.lower() in inferred or w.lower() in blob for w in wanted)
    quote = pick_evidence_quote(post, "degree")
    return CriterionCheck(
        criterion="pref_job_types",
        label="Preference: Job Type",
        status="pass" if matched else "fail",
        requirement=f"Wanted job type(s): {', '.join(wanted)}",
        candidate_value=f"Post: {post.post_title} ({', '.join(sorted(inferred)) or 'general'})",
        evidence_quote=quote,
    )


def eval_pref_states(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.preferred_states:
        return None
    wanted = [st.strip() for st in prefs.preferred_states if st and st.strip()]
    if not wanted or any(w.lower() in {"all", "all india", "any", "anywhere"} for w in wanted):
        return None

    loc_blob = f"{post.location or ''} {post.organization or ''}".lower()
    quote = pick_evidence_quote(post, "degree")
    if not loc_blob.strip():
        return CriterionCheck(
            criterion="pref_states",
            label="Preference: State / Location",
            status="check",
            requirement=f"Preferred state(s): {', '.join(wanted)}",
            candidate_value="Post location not specified",
            evidence_quote=quote,
        )

    inferred_states: set[str] = set()
    for city, state_name in CITY_TO_STATE.items():
        if re.search(rf"\b{re.escape(city)}\b", loc_blob):
            inferred_states.add(state_name)

    matched = any(
        w.lower() in loc_blob or w.lower() in inferred_states
        for w in wanted
    )
    return CriterionCheck(
        criterion="pref_states",
        label="Preference: State / Location",
        status="pass" if matched else "fail",
        requirement=f"Preferred state(s): {', '.join(wanted)}",
        candidate_value=post.location or post.organization or "Unknown",
        evidence_quote=quote,
    )


def eval_pref_min_pay_level(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or prefs.min_pay_level is None:
        return None

    quote = pick_evidence_quote(post, "degree")
    if not post.pay_level:
        return CriterionCheck(
            criterion="pref_min_pay_level",
            label="Preference: Min Pay Level",
            status="check",
            requirement=f"Pay Level >= {prefs.min_pay_level}",
            candidate_value="Pay level not specified",
            evidence_quote=quote,
        )

    m_lvl = re.search(r"level\s*[\-:\s]?\s*(\d{1,2})", post.pay_level, flags=re.IGNORECASE)
    if not m_lvl:
        return CriterionCheck(
            criterion="pref_min_pay_level",
            label="Preference: Min Pay Level",
            status="check",
            requirement=f"Pay Level >= {prefs.min_pay_level}",
            candidate_value=post.pay_level,
            evidence_quote=quote,
        )

    lvl = int(m_lvl.group(1))
    return CriterionCheck(
        criterion="pref_min_pay_level",
        label="Preference: Min Pay Level",
        status="pass" if lvl >= prefs.min_pay_level else "fail",
        requirement=f"Pay Level >= {prefs.min_pay_level}",
        candidate_value=f"{post.pay_level} (Level {lvl})",
        evidence_quote=quote,
    )


def eval_pref_keywords(
    post: ExtractedPost,
    _who: ProfileWhoIAm,
    prefs: ProfileWhatIWant | None,
    _ref_date: date,
) -> CriterionCheck | None:
    if not prefs or not prefs.keywords:
        return None
    kws = [k.strip() for k in prefs.keywords if k and k.strip()]
    if not kws:
        return None

    haystack = " ".join(
        [
            post.post_title or "",
            post.organization or "",
            post.location or "",
            post.raw_eligibility_text or "",
            " ".join(post.required_subjects or []),
        ]
    ).lower()
    hits = [k for k in kws if k.lower() in haystack]
    quote = pick_evidence_quote(post, "degree")
    return CriterionCheck(
        criterion="pref_keywords",
        label="Preference: Keywords",
        status="pass" if hits else "fail",
        requirement=f"Matches keyword(s): {', '.join(kws)}",
        candidate_value=f"Matched: {', '.join(hits)}" if hits else "No keyword match",
        evidence_quote=quote,
    )
