"""Task discovery: assemble the dispatch list from the registered pools."""

from __future__ import annotations

import importlib

from pardus.profiling import Profile
from pardus.tasks.spec import REGISTRY, TaskSpec, SkipRecord

# Importing a pool module registers its tasks (via @task / stub decorators).
_POOL_MODULES = [
    "pardus.tasks.universal",
    "pardus.tasks.structural",
    "pardus.tasks.d_ec",
    "pardus.tasks.d_gen",
    "pardus.tasks.d_hc_dx",
    "pardus.tasks.d_re",
    "pardus.tasks.d_fi",
    "pardus.tasks.d_bo",
    "pardus.tasks.d_sp",
    "pardus.tasks.d_hc_lab",
]

for _m in _POOL_MODULES:
    importlib.import_module(_m)


def discover_tasks(profile: Profile) -> tuple[list[TaskSpec], list[SkipRecord]]:
    """Build the dispatch list.

    - Universal pool: always evaluated.
    - Structural pool: evaluated, trigger-gated.
    - Domain pools: evaluated when the domain is detected.
    - D_GEN: always evaluated ("run more, prune later" — domain_recipes
      cross-domain notes); its triggers keep it cheap on unsuitable data.

    Returns (specs_to_run, skip_records). Every registered task in an
    active pool appears in exactly one of the two lists — skipped tasks
    are explicit, feeding the reproducibility appendix.
    """
    active_pools = {"universal", "structural", "D_GEN", *profile.domains}
    run: list[TaskSpec] = []
    skipped: list[SkipRecord] = []

    for tid in sorted(REGISTRY):
        spec = REGISTRY[tid]
        if spec.pool not in active_pools:
            continue
        if spec.analyzer is None:
            skipped.append(SkipRecord(tid, spec.pool, spec.objective,
                                      "declared, analyzer pending"))
            continue
        try:
            ok = bool(spec.trigger(profile))
        except Exception as e:  # a broken trigger must not kill discovery
            ok = False
            skipped.append(SkipRecord(tid, spec.pool, spec.objective,
                                      f"trigger error: {e}"))
            continue
        if ok:
            run.append(spec)
        else:
            skipped.append(SkipRecord(tid, spec.pool, spec.objective,
                                      "inputs not present in this dataset"))

    # Dispatch self-check (domain_recipes appendix). No ★★★ in the list is
    # tolerated: exhibit_a falls back to the best ★★ result at synthesis.
    return run, skipped
