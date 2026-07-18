"""Pardus — a no-prompt, multi-agent data-science engine.

Drop a CSV in, get a 14-chapter, d3.js-visualized, self-contained
HTML + PDF analysis report out. No prompt required.

    from pardus import run_pardus
    run_pardus("data/churn_data.csv", out_dir="pardus_output")

Or from the shell:

    pardus run data/churn_data.csv
"""

__version__ = "0.1.0"

from pardus.config import PardusConfig  # noqa: F401


def run_pardus(path, **cfg_kwargs):
    """Convenience API: run the full Pardus pipeline on a data file.

    Returns the PardusState dict produced by the pipeline (paths of the
    rendered HTML/PDF are under ``state["outputs"]``).
    """
    from pardus.engine import run_pipeline

    cfg = PardusConfig(**cfg_kwargs)
    return run_pipeline(path, cfg)
