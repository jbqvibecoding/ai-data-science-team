"""Risk tiers and composite ranking scores."""

from __future__ import annotations

import numpy as np


def tier_of(value: float, thresholds: list[float], higher_is_worse: bool = False) -> str:
    """Map a value to a named tier. thresholds = [t1, t2, t3] descending
    (heatmap contract: >= t1 safe ... < t3 critical); with
    higher_is_worse=True the order flips (>= t1 critical)."""
    t1, t2, t3 = thresholds
    if higher_is_worse:
        if value >= t1:
            return "critical"
        if value >= t2:
            return "elevated"
        if value >= t3:
            return "watch"
        return "safe"
    if value >= t1:
        return "safe"
    if value >= t2:
        return "watch"
    if value >= t3:
        return "elevated"
    return "critical"


def composite_scores(rows: list[dict], metrics: list[tuple[str, bool]]) -> list[dict]:
    """Normalized rank-mean composite. metrics = [(key, higher_is_riskier)].
    Adds 'score' in [0,1] to each row and sorts descending."""
    if not rows:
        return rows
    n = len(rows)
    ranks = np.zeros(n)
    used = 0
    for key, riskier_high in metrics:
        vals = [r.get(key) for r in rows]
        if any(v is None for v in vals):
            continue
        arr = np.asarray(vals, dtype=float)
        order = arr.argsort().argsort() / max(n - 1, 1)   # 0..1 ascending
        ranks += order if riskier_high else (1 - order)
        used += 1
    if used:
        for r, s in zip(rows, ranks / used):
            r["score"] = round(float(s), 3)
        rows.sort(key=lambda r: -r["score"])
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows
