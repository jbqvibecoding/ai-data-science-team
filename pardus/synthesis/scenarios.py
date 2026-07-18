"""Chapter 7 — six scenarios along the Chapter-6 anchor axis.

Grammar (scenario_grammar.md): six fixed slots, slot 4 pinned to the
algorithmic inflection and marked ★; each block is exactly four lines
(name+tag / trigger / outcome with ≥3 numbers / verb-led decision);
probabilities appear only when derivable from data — otherwise the
sanctioned deferred line replaces the ribbon.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from pardus.synthesis.strings import SCENARIO_SLOTS, UI

BANNED = ("may", "could", "various", "implications", "stakeholders", "consider")

# slot positions along the anchor axis (fractions of the x-range);
# slot index 3 is replaced by the true inflection.
_SLOT_POS = [0.05, 0.30, 0.45, None, 0.75, 0.95]


@dataclass
class ScenarioBlock:
    name: str
    tag: str                 # e.g. "cutoff 0.35"
    trigger: str
    outcome: str
    decision: str
    starred: bool = False
    probability: int | None = None


@dataclass
class ScenarioChapter:
    header: str
    blocks: list = field(default_factory=list)
    ribbon: list | None = None      # [{name, pct}] or None -> deferred
    deferred_line: str | None = None
    closing: str = ""
    anchor_label: str = ""


def _num_count(s: str) -> int:
    return len(re.findall(r"\d", s))


def _fmt(v: float) -> str:
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def build_scenarios(curve: list[dict], inflection_x: float, lang: str,
                    axis_label: str, outcome_label: str,
                    scan_rows: list[dict] | None = None,
                    decision_templates: list[str] | None = None,
                    trigger_templates: list[str] | None = None,
                    extra_metrics: dict | None = None) -> ScenarioChapter | None:
    """Build the 6-slot chapter from a monotone-ish (x, y) curve.

    curve: [{x, y}] sorted by x. scan_rows: optional richer per-x dicts
    (flagged_share / precision / value_captured ...) aligned by "cutoff"
    or "x" key. Templates are per-slot lists of format strings with
    {x}/{y}/{extra...} placeholders — subject+verb+bound lives there.
    """
    if not curve or len(curve) < 4:
        return None
    xs = [p["x"] for p in curve]
    ys = [p["y"] for p in curve]
    lo, hi = min(xs), max(xs)
    slots = SCENARIO_SLOTS[lang]
    ui = UI[lang]

    def nearest(x0: float) -> dict:
        i = int(np.argmin([abs(x - x0) for x in xs]))
        row = dict(curve[i])
        if scan_rows:
            key = "cutoff" if "cutoff" in scan_rows[0] else "x"
            j = int(np.argmin([abs(r[key] - x0) for r in scan_rows]))
            row.update(scan_rows[j])
        return row

    blocks: list[ScenarioBlock] = []
    used_x: set = set()
    for i, frac in enumerate(_SLOT_POS):
        x0 = inflection_x if frac is None else lo + frac * (hi - lo)
        row = nearest(x0)
        if row["x"] in used_x:      # dedupe collisions by nudging outward
            alt = [r for r in (nearest(x0 - (hi - lo) * 0.07),
                               nearest(x0 + (hi - lo) * 0.07))
                   if r["x"] not in used_x]
            if alt:
                row = alt[0]
        used_x.add(row["x"])

        extras = {k: v for k, v in row.items()
                  if k not in ("x", "y", "cutoff", "recall") and v is not None}
        outcome_bits = [f"{axis_label} = {_fmt(row['x'])}",
                        f"{outcome_label} = {row['y']:.0%}" if 0 <= row["y"] <= 1
                        else f"{outcome_label} = {_fmt(row['y'])}"]
        for k, v in list(extras.items())[:2]:
            if isinstance(v, (int, float)):
                outcome_bits.append(
                    f"{k.replace('_', ' ')} = {v:.0%}" if 0 < abs(v) <= 1
                    else f"{k.replace('_', ' ')} = {_fmt(v)}")
        outcome = ". ".join(outcome_bits) + "."

        fmt_args = {"x": _fmt(row["x"]),
                    "y": f"{row['y']:.0%}" if 0 <= row["y"] <= 1 else _fmt(row["y"]),
                    **{k: (f"{v:.0%}" if isinstance(v, float) and 0 < abs(v) <= 1
                           else _fmt(v) if isinstance(v, (int, float)) else v)
                       for k, v in extras.items()},
                    **(extra_metrics or {})}

        def _render(tpls, default):
            if not tpls:
                return default
            try:
                return tpls[i].format(**fmt_args)
            except (KeyError, IndexError):
                return default

        trigger = _render(trigger_templates,
                          f"{axis_label} reaches {_fmt(row['x'])}.")
        decision = _render(decision_templates,
                           f"Set the operating {axis_label} at {_fmt(row['x'])} "
                           f"and hold until the next data refresh.")

        block = ScenarioBlock(
            name=slots[i], tag=f"{axis_label} {_fmt(row['x'])}",
            trigger=trigger, outcome=outcome, decision=decision,
            starred=(frac is None))
        # grammar self-checks: >=3 numbers in the outcome, no banned words
        if _num_count(block.outcome) < 3:
            block.outcome += f" Span observed: {_fmt(lo)}–{_fmt(hi)}."
        text = " ".join([block.trigger, block.outcome, block.decision]).lower()
        if any(re.search(rf"\b{b}\b", text) for b in BANNED):
            block.trigger = f"{axis_label} reaches {_fmt(row['x'])}."
            block.decision = (f"Set the operating {axis_label} at {_fmt(row['x'])} "
                              f"and hold until the next data refresh.")
        blocks.append(block)

    header = (f"One variable moves across all six scenarios: {axis_label}. "
              f"Everything else is held at observed levels. Slot 4 — marked ★ — "
              f"is where the curve's regime changes."
              if lang == "en" else
              f"六个情景中只移动一个变量：{axis_label}，其余全部保持观测水平。"
              f"标 ★ 的第 4 槽位是曲线机制切换之处。")
    closing = ("Chapter 8 traces how a shock at the starred point propagates."
               if lang == "en" else "第 8 章追踪 ★ 点冲击如何传导。")
    return ScenarioChapter(header=header, blocks=blocks, ribbon=None,
                           deferred_line=ui["prob_deferred"], closing=closing,
                           anchor_label=axis_label)


def derive_probabilities(chapter: ScenarioChapter,
                         historical_moves: list[float] | None,
                         slot_edges: list[float] | None) -> None:
    """Attach probabilities only when a historical base-rate is available.

    historical_moves: observed per-period changes of the anchor variable.
    slot_edges: 5 boundaries partitioning the axis into the 6 slots.
    Rules enforced: sum == 100 (largest remainder), tail in [3, 8], base <= 40.
    """
    if not historical_moves or not slot_edges or len(historical_moves) < 24:
        return  # stay deferred — inventing 30/40/30 is not honest
    arr = np.asarray(historical_moves, dtype=float)
    raw = []
    edges = [-np.inf, *slot_edges, np.inf]
    for i in range(6):
        raw.append(float(((arr >= edges[i]) & (arr < edges[i + 1])).mean()))
    raw = np.clip(np.array(raw), 0.01, None)
    pct = raw / raw.sum() * 100
    pct[5] = float(np.clip(pct[5], 3, 8))       # tail in [3, 8]
    pct[1] = float(np.clip(pct[1], None, 40))   # base <= 40
    pct = pct / pct.sum() * 100
    floors = np.floor(pct).astype(int)
    rem = 100 - int(floors.sum())
    order = np.argsort(-(pct - floors))
    for j in order[:rem]:
        floors[j] += 1
    chapter.ribbon = [{"name": b.name, "pct": int(p)}
                      for b, p in zip(chapter.blocks, floors)]
    chapter.deferred_line = None
    for b, p in zip(chapter.blocks, floors):
        b.probability = int(p)
