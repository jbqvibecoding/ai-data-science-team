"""Report data model shared by synthesis and render."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Figure:
    id: str
    component: str          # pardus* component name or "table"
    title: str
    takeaway: str
    source: str
    data: dict = field(default_factory=dict)
    options: dict = field(default_factory=dict)
    money_chart: bool = False


@dataclass
class Chapter:
    num: int
    title: str
    body_md: str = ""
    figures: list = field(default_factory=list)     # list[Figure]
    html_extra: str = ""                            # pre-rendered chapter HTML (grids etc.)


@dataclass
class Report:
    lang: str
    title: str
    subtitle: str
    slug: str
    chapters: list = field(default_factory=list)    # list[Chapter]
    exhibit_a_id: str | None = None
    kpis: list = field(default_factory=list)        # [{label, value}]
    data_sources_md: str = ""
    appendix_rows: list = field(default_factory=list)
    assumptions: list = field(default_factory=list)

    def all_figures(self):
        for ch in self.chapters:
            for f in ch.figures:
                yield f
