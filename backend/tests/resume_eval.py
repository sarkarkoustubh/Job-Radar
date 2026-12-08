"""Field-level accuracy of the resume parser on the samples in ``resume_samples.py``.

Run the report:  .venv\\Scripts\\python.exe -m tests.resume_eval   (from backend/, or with pytest.ini's pythonpath)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
import re
import sys
from typing import Any

from app.resume import parse_resume
from app.resume.models import ResumeProfile


def _norm(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def _compact(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def _tokens(s: Any) -> set[str]:
    return {t for t in _norm(s).split() if t not in {"of", "the", "and", "in", "at"}}


def same_text(expected: Any, got: Any) -> bool:
    """Lenient text match: equal ignoring case/punctuation, or one contains the other, or 70% word overlap."""
    if expected is None:
        return got in (None, "", [])
    if got in (None, ""):
        return False
    e, g = _compact(expected), _compact(got)
    if e == g or (len(e) >= 3 and e in g and len(g) <= 2 * len(e)) or (len(g) >= 3 and g in e):
        return True
    te, tg = _tokens(expected), _tokens(got)
    return bool(te) and len(te & tg) / len(te | tg) >= 0.7


def same_value(key: str, expected: Any, got: Any) -> bool:
    if key == "phone":
        return expected is None and not got or (expected is not None and re.sub(r"\D", "", str(got or ""))[-10:] == expected[-10:])
    if isinstance(expected, bool) or expected is None:
        return got == expected or (expected is None and got in ("", []))
    if isinstance(expected, (int, float)):
        return isinstance(got, (int, float)) and abs(float(got) - float(expected)) < 0.051
    return same_text(expected, got)


@dataclass
class Score:
    checks: int = 0
    correct: int = 0
    by_area: dict[str, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))
    misses: list[str] = field(default_factory=list)

    def add(self, area: str, ok: bool, detail: str) -> None:
        self.checks += 1
        self.by_area[area][1] += 1
        if ok:
            self.correct += 1
            self.by_area[area][0] += 1
        else:
            self.misses.append(f"[{area}] {detail}")

    @property
    def accuracy(self) -> float:
        return self.correct / self.checks if self.checks else 1.0


def _months(start: str | None, end: str | None, current: bool, today: date) -> tuple[int, int] | None:
    def idx(v: str, is_end: bool) -> int:
        y, m = (int(x) for x in v.split("-"))
        return y * 12 + (m - 1) + (1 if is_end else 0)

    if not start:
        return None
    e = today.year * 12 + today.month if current else (idx(end, True) if end else None)
    return (idx(start, False), e) if e is not None else None


def expected_total_years(experience: list[dict[str, Any]], today: date | None = None) -> float | None:
    ref = today or date.today()
    spans = []
    for x in experience:
        if re.search(r"intern|trainee|apprentice", f"{x.get('title', '')}", re.I):
            continue
        sp = _months(x.get("start_date"), x.get("end_date"), bool(x.get("is_current")), ref)
        if sp:
            spans.append(sp)
    if not spans:
        return None
    spans.sort()
    merged: list[list[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return round(sum(e - s for s, e in merged) / 12.0, 1)


def _pair(expected: list[dict[str, Any]], got: list[Any], key) -> list[tuple[dict[str, Any], Any | None]]:  # noqa: ANN001
    """Greedy best-match pairing of expected entries to parsed entries."""
    remaining = list(got)
    pairs = []
    for exp in expected:
        best, best_score = None, 0.0
        for g in remaining:
            s = key(exp, g)
            if s > best_score:
                best, best_score = g, s
        if best is not None:
            remaining.remove(best)
        pairs.append((exp, best))
    return pairs


def score_profile(expected: dict[str, Any], got: ResumeProfile, score: Score | None = None) -> Score:
    sc = score or Score()

    for k, v in expected.get("personal", {}).items():
        g = getattr(got.personal, k)
        sc.add("personal", same_value(k, v, g), f"{k}: expected {v!r}, got {g!r}")

    # Education: pair by level, then degree/year
    exp_edu = expected.get("education", [])
    pairs = _pair(exp_edu, got.education, lambda e, g: (
        (2 if g.level == e["level"] else 0) + (1 if g.end_year == e.get("end_year") else 0)
        + (1 if same_text(e.get("degree"), g.degree) else 0)) if g.level == e["level"] else 0)
    for exp, g in pairs:
        label = f"{exp['level']} {exp.get('degree', '')}".strip()
        sc.add("education", g is not None, f"{label}: entry not found")
        if g is None:
            continue
        for k, v in exp.items():
            if k == "level" or (k == "degree" and exp["level"] in ("10th", "12th")):
                continue
            gv = getattr(g, k)
            sc.add("education", same_value(k, v, gv), f"{label}.{k}: expected {v!r}, got {gv!r}")
    n_extra = max(0, len(got.education) - sum(1 for _e, g in pairs if g is not None))
    for _ in range(n_extra):
        sc.add("education", False, "extra education entry")

    # Experience: pair by organisation/title
    exp_x = expected.get("experience", [])
    pairs_x = _pair(exp_x, got.experience, lambda e, g: (
        (1 if same_text(e.get("organization"), g.organization) and e.get("organization") else 0)
        + (1 if same_text(e.get("title"), g.title) else 0) + (0.5 if g.start_date == e.get("start_date") else 0)))
    for exp, g in pairs_x:
        label = exp.get("title", "?")
        sc.add("experience", g is not None, f"{label}: entry not found")
        if g is None:
            continue
        for k, v in exp.items():
            gv = getattr(g, k)
            sc.add("experience", same_value(k, v, gv), f"{label}.{k}: expected {v!r}, got {gv!r}")
    n_extra = max(0, len(got.experience) - sum(1 for _e, g in pairs_x if g is not None))
    for _ in range(n_extra):
        sc.add("experience", False, "extra experience entry")

    if "experience" in expected:
        want = expected.get("total_experience_years", expected_total_years(exp_x))
        got_total = got.total_experience_years
        ok = (want is None and got_total in (None, 0, 0.0)) or (
            want is not None and got_total is not None and abs(got_total - want) <= 0.2)
        sc.add("experience", ok, f"total_experience_years: expected {want!r}, got {got_total!r}")

    # Exams
    if "exams" in expected:
        got_names = [x.name for x in got.exams]
        for ex in expected["exams"]:
            match = next((x for x in got.exams if same_text(ex["name"], x.name)
                          or _compact(ex["name"]) in _compact(x.name) or _compact(x.name) in _compact(ex["name"])), None)
            sc.add("exams", match is not None, f"exam {ex['name']!r} not found in {got_names}")
            if match is not None and "year" in ex:
                sc.add("exams", match.year == ex["year"], f"exam {ex['name']}.year: expected {ex['year']}, got {match.year}")
        n_extra = max(0, len(got.exams) - len(expected["exams"]))
        for _ in range(n_extra):
            sc.add("exams", False, f"extra exam(s) in {got_names}")

    if "certifications" in expected:
        for c in expected["certifications"]:
            match = next((x for x in got.certifications if same_text(c["name"], x.name)), None)
            sc.add("certifications", match is not None, f"certification {c['name']!r} not found in {[x.name for x in got.certifications]}")
            if match is not None:
                for k in ("issuer", "year"):
                    if k in c:
                        sc.add("certifications", same_value(k, c[k], getattr(match, k)), f"{c['name']}.{k}: expected {c[k]!r}, got {getattr(match, k)!r}")

    for area in ("skills", "languages"):
        if area in expected:
            got_set = {_compact(s) for s in getattr(got, area)}
            for s in expected[area]:
                sc.add(area, _compact(s) in got_set, f"{area}: {s!r} missing (got {getattr(got, area)})")
    return sc


def evaluate(api_key: str | None = None, verbose: bool = True) -> tuple[Score, dict[str, Score]]:
    from tests.resume_samples import SAMPLES, render

    total = Score()
    per_sample: dict[str, Score] = {}
    for sample in SAMPLES:
        filename, content = render(sample)
        result = parse_resume(filename, content, api_key=api_key)
        sc = score_profile(sample["expected"], result.resume)
        per_sample[sample["id"]] = sc
        score_profile(sample["expected"], result.resume, total)
        if verbose:
            print(f"{sample['id']:<40} {sc.accuracy:6.1%}  ({sc.correct}/{sc.checks})  via {result.method}")
            for m in sc.misses:
                print(f"      - {m}")
    if verbose:
        print("-" * 72)
        for area, (ok, n) in sorted(total.by_area.items()):
            print(f"{area:<16} {ok / n:6.1%}  ({ok}/{n})")
        print(f"{'OVERALL':<16} {total.accuracy:6.1%}  ({total.correct}/{total.checks})")
    return total, per_sample


if __name__ == "__main__":
    key = sys.argv[1] if len(sys.argv) > 1 else None
    evaluate(api_key=key)
