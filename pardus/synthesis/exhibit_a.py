"""Exhibit A selection — the money chart (domain_recipes cross-domain rule).

1. All ★★★ (money_score 3) tasks that ran ok; if none, fall back to ★★.
2. Single candidate wins.
3. Tie → highest numeric ``nonlinearity`` (never eyeballed).
4. Still tied → prefer single-panel components.
"""

from __future__ import annotations

from pardus.tasks.spec import TaskResult

_PANEL_PREF = ["pardusThresholdCurve", "pardusHeatmap", "pardusLineChart",
               "pardusBubbleScatter", "pardusSankey", "pardusScatter",
               "pardusRankedTable", "pardusSmallMultiples", "table"]


def select_exhibit_a(results: list[TaskResult]) -> str | None:
    ok = [r for r in results if r.status == "ok" and r.component != "none"]
    if not ok:
        return None
    for score in (3, 2, 1):
        cands = [r for r in ok if r.money_score == score]
        if cands:
            cands.sort(key=lambda r: (
                -r.nonlinearity,
                _PANEL_PREF.index(r.component) if r.component in _PANEL_PREF else 99,
                r.task_id,
            ))
            return cands[0].task_id
    return None
