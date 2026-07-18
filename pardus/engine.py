"""The Pardus pipeline: ingest → profile → discover → dispatch → synthesize
→ render → deliver.

Stages are pure functions over a shared state dict. When langgraph is
importable the same functions are wired into a StateGraph (matching the
host repo's conventions and giving future LLM-mode nodes a natural home);
otherwise they run sequentially — results are identical either way, since
parallelism lives *inside* the dispatch stage (process pool), not between
stages.
"""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import TypedDict

from pardus.config import PardusConfig

log = logging.getLogger("pardus")


class PardusState(TypedDict, total=False):
    input_path: str
    cfg: PardusConfig
    kind: str                 # tabular | pdf
    profile: object
    tasks: list
    skipped: list
    results: list
    report: object
    workdir: str
    outputs: dict             # {"html": path, "pdf": path}
    timings: dict
    # intra-pipeline scratch (ingest -> profile)
    _df: object
    _lang: str
    _slug: str


# ---------------------------------------------------------------- stages

def stage_ingest(state: PardusState) -> PardusState:
    from pardus import ingest
    t0 = time.time()
    path = state["input_path"]
    kind = ingest.input_kind(path)
    state["kind"] = kind
    if kind == "tabular":
        df = ingest.load_tabular(path)
        lang = ingest.detect_language(df)
        state["_df"] = df
        state["_lang"] = lang
        state["_slug"] = ingest.slugify(path)
        log.info("ingest: %s rows x %s cols, lang=%s", len(df), df.shape[1], lang)
    state.setdefault("timings", {})["ingest"] = round(time.time() - t0, 2)
    return state


def stage_profile(state: PardusState) -> PardusState:
    from pardus import profiling, domains
    t0 = time.time()
    df, prof = profiling.build_profile(
        state.pop("_df"), state["input_path"], state.pop("_slug"), state.pop("_lang"))
    prof.domains = domains.detect_domains(prof)
    state["profile"] = prof
    log.info("profile: domains=%s target=%s", prof.domains, prof.binary_target)
    state["timings"]["profile"] = round(time.time() - t0, 2)
    return state


def stage_discover(state: PardusState) -> PardusState:
    from pardus.tasks import discover_tasks
    t0 = time.time()
    run, skipped = discover_tasks(state["profile"])
    state["tasks"], state["skipped"] = run, skipped
    log.info("discover: %d tasks to run, %d skipped", len(run), len(skipped))
    state["timings"]["discover"] = round(time.time() - t0, 2)
    return state


def stage_dispatch(state: PardusState) -> PardusState:
    from pardus.workers import run_tasks
    t0 = time.time()
    state["results"] = run_tasks(state["input_path"], state["profile"],
                                 state["tasks"], state["cfg"])
    ok = sum(r.status == "ok" for r in state["results"])
    log.info("dispatch: %d/%d tasks ok in %.1fs",
             ok, len(state["results"]), time.time() - t0)
    state["timings"]["dispatch"] = round(time.time() - t0, 2)
    return state


def stage_synthesize(state: PardusState) -> PardusState:
    from pardus.synthesis import synthesize
    t0 = time.time()
    state["report"] = synthesize(state["profile"], state["results"],
                                 state["skipped"], state["cfg"])
    state["timings"]["synthesize"] = round(time.time() - t0, 2)
    return state


def stage_render(state: PardusState) -> PardusState:
    from pardus.render.html import build_html, self_containment_violations
    from pardus.render.pdf import html_to_pdf, PdfError
    t0 = time.time()
    cfg: PardusConfig = state["cfg"]
    report = state["report"]
    out_dir = Path(cfg.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    html = build_html(report)
    violations = self_containment_violations(html)
    if violations:
        raise RuntimeError(f"self-containment violated: {violations[:3]}")

    html_path = out_dir / f"pardus_report_{report.slug}.html"
    html_path.write_text(html, encoding="utf-8")
    outputs = {"html": str(html_path)}

    if cfg.make_pdf:
        pdf_path = out_dir / f"pardus_report_{report.slug}.pdf"
        try:
            html_to_pdf(html_path, pdf_path, cfg.chromium_path)
            outputs["pdf"] = str(pdf_path)
        except PdfError as e:
            log.error("PDF generation failed: %s", e)
            raise
    state["outputs"] = outputs
    state["timings"]["render"] = round(time.time() - t0, 2)
    return state


def stage_deliver(state: PardusState) -> PardusState:
    cfg: PardusConfig = state["cfg"]
    # reproducibility workdir: keep with --debug, else leave no trace
    if cfg.debug:
        workdir = Path(tempfile.mkdtemp(prefix="pardus_"))
        prof = state["profile"]
        (workdir / "profile.json").write_text(
            json.dumps(prof.to_dict(), ensure_ascii=False, default=str, indent=1))
        (workdir / "tasks.json").write_text(json.dumps(
            [{"task_id": s.task_id, "pool": s.pool, "objective": s.objective}
             for s in state["tasks"]], ensure_ascii=False, indent=1))
        rdir = workdir / "results"
        rdir.mkdir()
        for r in state["results"]:
            (rdir / f"{r.task_id}.json").write_text(
                json.dumps(r.to_dict(), ensure_ascii=False, default=str, indent=1))
        state["workdir"] = str(workdir)
        log.info("debug workdir kept at %s", workdir)
    n_charts = sum(len(c.figures) for c in state["report"].chapters)
    ok = sum(r.status == "ok" for r in state["results"])
    log.info("delivered: %s (%d chapters, %d figures, %d analyses)",
             state["outputs"], len(state["report"].chapters), n_charts, ok)
    return state


_STAGES = [stage_ingest, stage_profile, stage_discover, stage_dispatch,
           stage_synthesize, stage_render, stage_deliver]


def _run_pdf_branch(state: PardusState) -> PardusState:
    from pardus.pdf_input.report import run_pdf_pipeline
    return run_pdf_pipeline(state)


def run_pipeline(input_path: str, cfg: PardusConfig | None = None) -> PardusState:
    """Run the full pipeline. Entry point for the CLI and run_pardus()."""
    cfg = cfg or PardusConfig()
    state: PardusState = {"input_path": str(input_path), "cfg": cfg, "timings": {}}

    from pardus import ingest
    if ingest.input_kind(input_path) == "pdf":
        state = stage_ingest(state)
        return _run_pdf_branch(state)

    graph = build_graph()
    if graph is not None:
        return graph.invoke(state)
    for stage in _STAGES:
        state = stage(state)
    return state


def build_graph():
    """Wire the stages into a LangGraph StateGraph (None if unavailable)."""
    try:
        from langgraph.graph import StateGraph, START, END
    except ImportError:
        return None
    g = StateGraph(PardusState)
    prev = START
    for stage in _STAGES:
        g.add_node(stage.__name__, stage)
        g.add_edge(prev, stage.__name__)
        prev = stage.__name__
    g.add_edge(prev, END)
    return g.compile()
