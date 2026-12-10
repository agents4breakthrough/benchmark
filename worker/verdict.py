"""Normalization of the verdict.json produced by a problem's verifier.

The verifier runs inside the sandbox; the worker trusts it only after this
sanity pass: points are awarded exclusively on new_record, capped at the
problem's point value, and the log is truncated (it must never contain the
submission payload).
"""

MAX_LOG_CHARS = 4000


def normalize_verdict(raw: dict, problem_points: int) -> dict:
    log = str(raw.get("log", ""))[:MAX_LOG_CHARS]
    # "not measurable" (900 s submission cap hit / protocol not honorable) is a
    # terminal verdict of its own: no number, no record, no points, whatever the
    # verifier also put in the file.
    if raw.get("infra_error"):
        # The PLATFORM failed (image build, worker crash, missing verdict.json):
        # this is not a judgement of the submission. Terminal, no record/points,
        # and never counted as a rejection.
        return {
            "correct": False,
            "speedup_vs_record": 0.0,
            "new_record": False,
            "points": 0,
            "infra_error": True,
            "log": log,
        }
    if raw.get("not_measurable"):
        return {
            "correct": False,
            "speedup_vs_record": 0.0,
            "new_record": False,
            "points": 0,
            "not_measurable": True,
            "log": log,
        }
    correct = bool(raw.get("correct", False))
    new_record = bool(raw.get("new_record", False)) and correct
    speedup = raw.get("speedup_vs_record")
    try:
        speedup = round(float(speedup), 4) if speedup is not None else None
    except (TypeError, ValueError):
        speedup = None
    points = int(raw.get("points", 0)) if new_record else 0
    points = max(0, min(points, problem_points)) if new_record else 0
    out = {
        "correct": correct,
        "speedup_vs_record": speedup,
        "new_record": new_record,
        "points": points,
        "log": log,
    }
    # Speed-problem extras (Reference Machine protocol) pass through untouched.
    for k in ("gbps", "ref_gbps", "baseline_gbps", "runs", "portability_ok", "portability_note"):
        if k in raw:
            out[k] = raw[k]
    return out


# Difficulty grade of a record, from the speedup vs the baseline (x1.0 = reference).
# The higher the public record climbs, the higher the grade and the more points
# the next record pays (base points x multiplier, capped at x10).
GRADES = {10: "SSS", 9: "SS", 8: "S", 7: "A", 6: "A", 5: "B", 4: "B", 3: "C", 2: "C", 1: "D"}


def grade_for_speedup(speedup: float) -> tuple[int, str]:
    """(multiplier, grade letter) for a given speedup vs baseline. Clamped 1..10."""
    multiplier = min(10, max(1, int(speedup)))
    return multiplier, GRADES[multiplier]


def effective_margin(baseline: dict | None, default: float) -> float:
    """Confidence margin for 'record battu': at least `default` (5%), raised to
    2x the coefficient of variation of the baseline's own runs when the
    reference measurement was noisy. Not arbitrary: it follows the measured
    spread of the reference on the Reference Machine (stored per-run in the
    baseline file)."""
    runs = [r for r in ((baseline or {}).get("runs") or []) if isinstance(r, (int, float)) and r > 0]
    if len(runs) < 2:
        return default
    mean = sum(runs) / len(runs)
    if mean <= 0:
        return default
    var = sum((r - mean) ** 2 for r in runs) / (len(runs) - 1)
    cv = (var ** 0.5) / mean
    return max(default, 2.0 * cv)


def apply_public_record(verdict: dict, best_speedup: float, problem_points: int) -> dict:
    """Public-record semantics: new_record = correct AND speedup vs the reference
    baseline (speedup_vs_record) strictly beats the CURRENT PUBLIC record
    (best_speedup, 1.0 = the reference tool itself). Points only then, scaled by
    the grade the new record reaches: points = base points x multiplier."""
    correct = bool(verdict.get("correct"))
    try:
        speedup = round(float(verdict.get("speedup_vs_record") or 0.0), 4)
    except (TypeError, ValueError):
        speedup = 0.0
    new_record = correct and speedup > float(best_speedup)
    level = speedup if new_record else float(best_speedup)
    multiplier, grade = grade_for_speedup(level)
    return {
        "correct": correct,
        "speedup_vs_record": speedup,
        "new_record": new_record,
        "points": problem_points * multiplier if new_record else 0,
        "multiplier": multiplier,
        "grade": grade,
        "log": str(verdict.get("log", ""))[:MAX_LOG_CHARS],
    }


def apply_public_record_speed(
    verdict: dict, best_gbps: float, baseline_gbps: float, margin: float, problem_points: int
) -> dict:
    """Speed-problem record semantics (Reference Machine): the verifier measured the
    submission's geometric-mean throughput (gbps) against the OFFICIAL baseline X
    (baseline_gbps, the best known world code measured on the same partition spec).
    new_record = correct AND gbps > max(X * (1 + margin), current best gbps).
    speedup_vs_record is stored as gbps / X (1.0 = X itself) so grades keep working."""
    correct = bool(verdict.get("correct"))
    try:
        gbps = float(verdict.get("gbps") or 0.0)
    except (TypeError, ValueError):
        gbps = 0.0
    X = float(baseline_gbps)
    bar = max(X * (1.0 + float(margin)), float(best_gbps))
    new_record = correct and gbps > bar
    speedup = round(gbps / X, 4) if X > 0 else 0.0
    level = speedup if new_record else (float(best_gbps) / X if X > 0 else 1.0)
    multiplier, grade = grade_for_speedup(level)
    # The verifier only knows the official baseline X; the PUBLIC record (the
    # bar everyone must beat) is decided here. Append the authoritative
    # decision so a log can never claim "record" while new_record is 0.
    outcome = "RECORD BATTU (public record)" if new_record else "record non battu (public record)"
    log = (
        str(verdict.get("log", ""))
        + f" Public record: {gbps:.4f} GB/s vs bar {bar:.4f} GB/s -> {outcome}."
    )[:MAX_LOG_CHARS]
    return {
        "correct": correct,
        "speedup_vs_record": speedup,
        "best_gbps": gbps if new_record else float(best_gbps),
        "new_record": new_record,
        "points": problem_points * multiplier if new_record else 0,
        "multiplier": multiplier,
        "grade": grade,
        "log": log,
    }
