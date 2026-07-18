"""Parallel worker fan-out.

Analyzers are CPU-bound pandas/sklearn, so the pool is a
ProcessPoolExecutor. Each pool process loads the DataFrame exactly once
(initializer); tasks are dispatched by task_id. A failing or timed-out
task yields a failed TaskResult and one log line — it never kills the
report or poisons the pool.
"""

from __future__ import annotations

import logging
import os
import signal
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from multiprocessing import get_context

import pandas as pd

from pardus.config import PardusConfig
from pardus.profiling import Profile
from pardus.tasks.spec import REGISTRY, TaskSpec, TaskResult

log = logging.getLogger("pardus")

# Per-process globals, set once by the initializer.
_DF: pd.DataFrame | None = None
_PROFILE: Profile | None = None


def _init_worker(data_path: str, profile: Profile, seed: int) -> None:
    global _DF, _PROFILE
    # one thread per worker process — 4 workers × all-core OpenMP thrashes
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"
    import numpy as np
    np.random.seed(seed)
    from pardus import ingest, profiling
    df = ingest.load_tabular(data_path)
    # re-apply the same coercions the orchestrator profiled with
    df, _ = profiling.coerce_numeric_objects(df)
    for c in profile.datetime_cols:
        if c in df.columns and not pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = pd.to_datetime(df[c], errors="coerce", format="mixed")
    _DF, _PROFILE = df, profile


class _TaskTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise _TaskTimeout()


def _run_one(task_id: str, params: dict, timeout_s: int) -> TaskResult:
    spec = REGISTRY[task_id]
    t0 = time.time()
    old = signal.signal(signal.SIGALRM, _alarm_handler)
    signal.alarm(timeout_s)
    try:
        res = spec.analyzer(_DF, _PROFILE, params)
        res.elapsed_s = round(time.time() - t0, 2)
        return res
    except _TaskTimeout:
        return TaskResult(task_id=task_id, status="failed",
                          error=f"timeout after {timeout_s}s",
                          elapsed_s=round(time.time() - t0, 2))
    except Exception:
        tb = traceback.format_exc().strip().splitlines()
        return TaskResult(task_id=task_id, status="failed",
                          error=" | ".join(tb[-5:]),
                          elapsed_s=round(time.time() - t0, 2))
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def run_tasks(data_path: str, profile: Profile, specs: list[TaskSpec],
              cfg: PardusConfig) -> list[TaskResult]:
    """Fan the dispatch list out over the process pool; gather results."""
    if not specs:
        return []
    n_proc = cfg.resolved_max_workers(len(specs))
    log.info("dispatching %d tasks over %d worker processes", len(specs), n_proc)
    results: list[TaskResult] = []
    t_start = time.time()
    ctx = get_context("spawn") if os.name != "posix" else get_context("fork")
    with ProcessPoolExecutor(max_workers=n_proc, mp_context=ctx,
                             initializer=_init_worker,
                             initargs=(data_path, profile, cfg.seed)) as ex:
        futs = {
            ex.submit(_run_one, s.task_id,
                      s.params_builder(profile),
                      min(s.timeout_s, cfg.timeout_per_task
                          if cfg.timeout_per_task else s.timeout_s)): s
            for s in specs
        }
        try:
            for fut in as_completed(futs, timeout=cfg.global_deadline):
                spec = futs[fut]
                try:
                    res = fut.result()
                except Exception as e:   # pool-level failure for this future
                    res = TaskResult(task_id=spec.task_id, status="failed",
                                     error=f"worker crashed: {e}")
                if res.status == "failed":
                    log.warning("[pardus] task %s dropped: %s", res.task_id, res.error)
                elif res.status == "skipped":
                    log.info("[pardus] task %s skipped: %s", res.task_id, res.error)
                else:
                    log.info("[pardus] task %s ok (%.1fs) — %s",
                             res.task_id, res.elapsed_s, res.headline[:80])
                results.append(res)
        except TimeoutError:
            done_ids = {r.task_id for r in results}
            for fut, spec in futs.items():
                if spec.task_id not in done_ids:
                    fut.cancel()
                    results.append(TaskResult(
                        task_id=spec.task_id, status="failed",
                        error=f"global deadline {cfg.global_deadline}s exceeded"))
            log.warning("[pardus] global deadline hit after %.0fs", time.time() - t_start)
    results.sort(key=lambda r: r.task_id)   # determinism
    return results
