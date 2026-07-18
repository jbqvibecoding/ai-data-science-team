"""Pardus run configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class PardusConfig:
    out_dir: str = "pardus_output"
    max_workers: int | None = None       # physical processes; None -> cpu_count
    lang: str = "auto"                   # "auto" | "en" | "zh"
    model: str | None = None             # LangChain model id for the optional LLM layer
    seed: int = 42
    make_pdf: bool = True
    debug: bool = False                  # keep the run workdir with intermediate JSON
    timeout_per_task: int = 90           # seconds, per analyzer
    global_deadline: int = 900           # seconds, whole dispatch stage
    chromium_path: str | None = None     # override; else auto-discovered
    extra: dict = field(default_factory=dict)

    def resolved_max_workers(self, n_tasks: int) -> int:
        n = self.max_workers or os.cpu_count() or 4
        return max(1, min(n, os.cpu_count() or 4, n_tasks))
