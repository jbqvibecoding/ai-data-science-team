"""TaskSpec / TaskResult / registry — the worker contract.

Every analysis task is registered with the @task decorator. A task's
analyzer is a pure function ``(df, profile, params) -> TaskResult`` that
computes real numbers from the data; narrative strings are assembled from
those numbers (never invented). Workers are stateless and independent —
no analyzer reads another analyzer's output.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Callable, Optional

import pandas as pd

from pardus.profiling import Profile

COMPONENTS = {
    "pardusHeatmap", "pardusThresholdCurve", "pardusSankey",
    "pardusBubbleScatter", "pardusRankedTable", "pardusLineChart",
    "pardusGroupedBar", "pardusSmallMultiples", "pardusScatter",
    "table", "none",
}


@dataclass
class TaskResult:
    """The canonical worker result (pardus-prompt.md §6) + engine metadata."""
    task_id: str
    headline: str = ""
    narrative_md: str = ""
    data_for_d3: dict = field(default_factory=dict)
    tables: list = field(default_factory=list)
    formulas: list = field(default_factory=list)
    assumptions: list = field(default_factory=list)
    facts: dict = field(default_factory=dict)   # structured numbers behind the narrative

    # engine metadata
    component: str = "table"
    money_score: int = 1
    nonlinearity: float = 0.0      # numerically computed; Exhibit-A tiebreak
    chapters: tuple = ()
    status: str = "ok"             # ok | failed | skipped
    error: Optional[str] = None
    elapsed_s: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    pool: str                      # universal | structural | D_RE | D_EC | ... | D_GEN
    objective: str
    component: str = "table"
    money_score: int = 1
    chapters: tuple = ()
    trigger: Callable[[Profile], bool] = lambda p: True
    analyzer: Optional[Callable[[pd.DataFrame, Profile, dict], TaskResult]] = None
    params_builder: Callable[[Profile], dict] = lambda p: {}
    timeout_s: int = 90


@dataclass
class SkipRecord:
    task_id: str
    pool: str
    objective: str
    reason: str


REGISTRY: dict[str, TaskSpec] = {}


def task(**meta):
    """Register an analyzer function as a TaskSpec."""
    def deco(fn):
        tid = meta["task_id"]
        if tid in REGISTRY:
            raise ValueError(f"duplicate task_id {tid}")
        REGISTRY[tid] = TaskSpec(analyzer=fn, **meta)
        return fn
    return deco


def stub(**meta):
    """Register a declared-but-unimplemented task (appendix ledger only)."""
    tid = meta["task_id"]
    if tid in REGISTRY:
        raise ValueError(f"duplicate task_id {tid}")
    REGISTRY[tid] = TaskSpec(analyzer=None, **meta)


def result(spec_or_id, **kwargs) -> TaskResult:
    """Build a TaskResult pre-filled with the spec's metadata."""
    spec = REGISTRY[spec_or_id] if isinstance(spec_or_id, str) else spec_or_id
    kwargs.setdefault("component", spec.component)
    kwargs.setdefault("money_score", spec.money_score)
    kwargs.setdefault("chapters", spec.chapters)
    return TaskResult(task_id=spec.task_id, **kwargs)


def second_diff_nonlinearity(ys: list[float]) -> float:
    """Max normalized |second difference| of a curve — the numeric
    nonlinearity score used for Exhibit-A tiebreaks (never eyeballed)."""
    if len(ys) < 3:
        return 0.0
    span = max(ys) - min(ys)
    if span <= 0:
        return 0.0
    d2 = [abs((ys[i + 1] - ys[i]) - (ys[i] - ys[i - 1])) for i in range(1, len(ys) - 1)]
    return round(max(d2) / span, 4)
