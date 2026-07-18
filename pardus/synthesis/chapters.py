"""The 14-chapter synthesizer.

Maps worker results into the canonical skeleton (pardus-prompt.md §4),
picks Exhibit A, builds the scenario chapter along the Chapter-6 curve,
and assembles the appendix ledger. It orders and narrates — it does not
re-analyze.
"""

from __future__ import annotations

import html as _html
from datetime import date
from pathlib import Path

from pardus.config import PardusConfig
from pardus.profiling import Profile
from pardus.tasks.spec import TaskResult, SkipRecord
from pardus.synthesis.model import Figure, Chapter, Report
from pardus.synthesis.exhibit_a import select_exhibit_a
from pardus.synthesis.risk import tier_of, composite_scores
from pardus.synthesis import scenarios as scn
from pardus.synthesis.strings import (
    CHAPTER_TITLES, TIER_NAMES, RISK_BOX_TITLES, UI,
    HISTORICAL_ANALOGS, RECO_HEADERS,
)


def _esc(s) -> str:
    return _html.escape(str(s), quote=False)


class _Ctx:
    def __init__(self, profile: Profile, results: list[TaskResult],
                 skipped: list[SkipRecord], cfg: PardusConfig):
        self.profile = profile
        self.cfg = cfg
        self.results = results
        self.skipped = skipped
        self.ok = {r.task_id: r for r in results if r.status == "ok"}
        self.lang = profile.lang if cfg.lang == "auto" else cfg.lang
        self.ui = UI[self.lang]
        self.titles = CHAPTER_TITLES[self.lang]
        self.src = Path(profile.source_path).name
        self.exhibit_a = select_exhibit_a(results)
        self.scenario_chapter: scn.ScenarioChapter | None = None
        self._fig_n = 0
        self._exhibit_used = False

    def pick(self, *task_ids) -> TaskResult | None:
        for tid in task_ids:
            if tid in self.ok:
                return self.ok[tid]
        return None

    def figure(self, r: TaskResult, component: str | None = None,
               title: str = "", data: dict | None = None,
               options: dict | None = None, takeaway: str | None = None) -> Figure:
        self._fig_n += 1
        comp = component or r.component
        money = (r.task_id == self.exhibit_a) and not self._exhibit_used
        if money:
            self._exhibit_used = True   # exactly one Exhibit A per report
        return Figure(
            id=f"fig-{self._fig_n}-{r.task_id}",
            component=comp,
            title=title or r.task_id,
            takeaway=takeaway if takeaway is not None else r.headline,
            source=f"{self.src} · Pardus {r.task_id}",
            data=data if data is not None else r.data_for_d3,
            options=options or {},
            money_chart=money,
        )

    def table_figure(self, r: TaskResult, table: dict, title: str = "") -> Figure:
        self._fig_n += 1
        return Figure(
            id=f"tbl-{self._fig_n}-{r.task_id}",
            component="pardusRankedTable",
            title=title or table.get("title", r.task_id),
            takeaway=r.headline,
            source=f"{self.src} · Pardus {r.task_id}",
            data={"rows": table.get("rows", [])},
            options={"autoColumns": True},
            money_chart=False,
        )


# ---------------------------------------------------------------- chapter builders

def _ch1_exec_summary(ctx: _Ctx) -> Chapter:
    ranked = sorted(ctx.ok.values(),
                    key=lambda r: (-r.money_score, -r.nonlinearity, r.task_id))
    findings = [r for r in ranked if r.headline][:5]
    lines = [f"{i + 1}. **{_strip_md(r.headline)}** "
             f"(→ {ctx.titles.get(r.chapters[0], '')}, {r.task_id})"
             if r.chapters else f"{i + 1}. **{_strip_md(r.headline)}**"
             for i, r in enumerate(findings)]
    body = "\n".join(lines)

    # three-tier risk box from the scenario chapter (base / risk / extreme)
    extra = ""
    sc = ctx.scenario_chapter
    if sc and len(sc.blocks) == 6:
        rb = RISK_BOX_TITLES[ctx.lang]
        rows = [("base", sc.blocks[1]), ("risk", sc.blocks[3]), ("extreme", sc.blocks[5])]
        cells = "".join(
            f'<div class="risk-cell risk-{k}"><div class="risk-tier">{rb[k]}'
            f'{" ★" if b.starred else ""}</div>'
            f'<div class="risk-name">{_esc(b.name)} · {_esc(b.tag)}</div>'
            f'<div class="risk-outcome">{_esc(b.outcome)}</div></div>'
            for k, b in rows)
        extra = (f'<div class="risk-box"><div class="risk-box-title">'
                 f'{ctx.ui["risk_box"]}</div><div class="risk-grid">{cells}</div></div>')
    return Chapter(1, ctx.titles[1], body_md=f"**{ctx.ui['key_findings']}**\n\n{body}",
                   html_extra=extra)


def _strip_md(s: str) -> str:
    return s.replace("**", "").replace("“", "“").strip()


def _ch2_methods(ctx: _Ctx) -> Chapter:
    p = ctx.profile
    ok_n = len(ctx.ok)
    failed = [r for r in ctx.results if r.status == "failed"]
    dom = ", ".join(p.domains)
    if ctx.lang == "zh":
        body = (
            f"数据源 `{ctx.src}`：{p.n_rows:,} 行 × {p.n_cols} 列；检测语言 {p.lang}；"
            f"触发领域 **{dom}**。\n\n"
            f"管线：ingest → profile →任务发现 → 并行 worker → synthesis → render。"
            f"共评估 {ok_n + len(failed) + len(ctx.skipped)} 个任务：{ok_n} 个完成，"
            f"{len(failed)} 个失败被丢弃，{len(ctx.skipped)} 个因输入缺失显式跳过"
            f"（完整台账见附录）。\n\n**局限。** 所有结论仅由本数据集推导；"
            f"外部对照均已标注。缺失值按任务级删除处理。")
    else:
        body = (
            f"Source `{ctx.src}`: {p.n_rows:,} rows × {p.n_cols} columns; detected "
            f"language *{p.lang}*; triggered domain(s) **{dom}**.\n\n"
            f"Pipeline: ingest → profile → task discovery → parallel workers → "
            f"synthesis → render. {ok_n + len(failed) + len(ctx.skipped)} tasks were "
            f"evaluated: {ok_n} completed, {len(failed)} failed and were dropped, "
            f"{len(ctx.skipped)} were skipped explicitly for missing inputs "
            f"(full ledger in the appendix).\n\n"
            f"**Limitations.** Every number derives from this dataset alone; external "
            f"references are labeled. Missing values are handled per task by listwise "
            f"deletion. " + " ".join(p.coercion_notes))
    ch = Chapter(2, ctx.titles[2], body_md=body)
    r03 = ctx.pick("T03_missingness")
    if r03 and r03.tables:
        ch.figures.append(ctx.table_figure(r03, r03.tables[0]))
    r01b = ctx.pick("D_HC_DX_01_class_balance")
    if r01b and r01b.tables:
        ch.body_md += "\n\n" + r01b.narrative_md
        ch.figures.append(ctx.table_figure(r01b, r01b.tables[0]))
    return ch


def _ch3_entities(ctx: _Ctx) -> Chapter:
    ch = Chapter(3, ctx.titles[3])
    parts = []
    r = ctx.pick("D_GEN_04_cluster_personas")
    if r:
        parts.append(r.narrative_md)
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
    r = ctx.pick("D_GEN_06_segment_revenue")
    if r:
        parts.append(r.narrative_md)
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
    r = ctx.pick("D_HC_DX_02_univariate_features")
    if r and r.tables:
        parts.append(r.narrative_md)
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
    r = ctx.pick("T05_topk_per_metric")
    if r and r.tables:
        parts.append(r.narrative_md)
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
    r = ctx.pick("T01_dist_per_col")
    if r and r.data_for_d3.get("histograms"):
        parts.append(r.narrative_md)
        ch.figures.append(ctx.figure(r, component="pardusSmallMultiples",
                                     title=ctx.titles[3]))
    ch.body_md = "\n\n".join(parts)
    return ch


def _ch4_trajectory(ctx: _Ctx) -> Chapter:
    ch = Chapter(4, ctx.titles[4])
    parts = []
    r = ctx.pick("T10_timeseries", "D_EC_08_seasonality", "D_FI_03_drawdown")
    if r:
        parts.append(r.narrative_md)
        ch.figures.append(ctx.figure(r, component="pardusLineChart",
                                     title=ctx.titles[4]))
    else:
        r = ctx.pick("T13_survival")
        if r:
            note = ("（无日历时间列 — 以 '" + r.facts.get("duration_col", "duration") +
                    "' 为伪时间轴。）" if ctx.lang == "zh" else
                    f" (No calendar time column — '"
                    f"{r.facts.get('duration_col', 'duration')}' serves as the "
                    f"pseudo-time axis.)")
            parts.append(r.narrative_md + "\n\n*" + note.strip("（）() ") + "*")
            ch.figures.append(ctx.figure(r, component="pardusLineChart",
                                         title=ctx.titles[4],
                                         options=r.data_for_d3))
    r = ctx.pick("D_GEN_05_temporal_drift")
    if r:
        parts.append(r.narrative_md)
    if not ch.figures:
        # chapter variant: no temporal dimension at all — show the data's
        # principal-structure map instead, explicitly labeled as such.
        r = ctx.pick("T07_dim_reduction")
        if r:
            note = ("（本数据无时间维度 — 以 PCA 结构图替代轨迹章。）"
                    if ctx.lang == "zh" else
                    "(This dataset has no temporal dimension — the trajectory slot "
                    "is filled by the PCA structure map, per the chapter-variant rule.)")
            parts.append(r.narrative_md + f"\n\n*{note}*")
            ch.figures.append(ctx.figure(r, component="pardusScatter",
                                         title=ctx.titles[4],
                                         options={"xLabel": "PC1", "yLabel": "PC2"}))
    ch.body_md = "\n\n".join(parts)
    return ch


_HEATMAP_PRIORITY = ("D_EC_07_repeat_purchase_curve", "D_RE_03_negative_equity_matrix",
                     "D_BO_01_genre_era_matrix", "T19_target_heatmap",
                     "D_EC_01_rfm", "D_EC_10_cohort_revenue", "T11_cohort",
                     "T02_corr_matrix")


def _ch5_heatmap(ctx: _Ctx) -> Chapter:
    ch = Chapter(5, ctx.titles[5])
    r = ctx.pick(*_HEATMAP_PRIORITY)
    if not r:
        return ch
    d = r.data_for_d3
    opts = {"thresholds": d.get("thresholds", [0.6, 0.3, 0.1]),
            "higherIsWorse": bool(d.get("higher_is_worse")),
            "rowOrder": d.get("rowOrder"), "colOrder": d.get("colOrder"),
            "tierNames": TIER_NAMES[ctx.lang]}
    if r.task_id == "T02_corr_matrix":
        opts["valueFormat"] = "+.2f"
        opts["absTier"] = True   # tier by |r|
    ch.body_md = r.narrative_md
    ch.figures.append(ctx.figure(r, component="pardusHeatmap",
                                 title=ctx.titles[5],
                                 data={"matrix": d.get("matrix", [])}, options=opts))
    return ch


_CURVE_PRIORITY = ("D_RE_04_threshold_curve", "D_HC_DX_08_optimal_cutoff",
                   "T17_threshold_scan", "T13_survival", "T08_pairwise_2d")


def _curve_points(r: TaskResult) -> tuple[list[dict], float | None, str, str]:
    """Extract (points, threshold_x, x_label, y_label) from a curve-capable result."""
    d = r.data_for_d3
    if "scan" in d:
        pts = [{"x": s["cutoff"], "y": s["recall"]} for s in d["scan"]]
        return pts, d.get("threshold"), d.get("xLabel", "cutoff"), d.get("yLabel", "recall")
    if "series" in d and d["series"]:
        pts = [{"x": i, "y": p["y"]} for i, p in enumerate(d["series"][0]["points"])]
        return pts, None, d.get("xLabel", "t"), d.get("yLabel", "value")
    if "pairs" in d and d["pairs"]:
        best = max(d["pairs"], key=lambda p: p.get("quad_gain", 0))
        pts = sorted(best["points"], key=lambda p: p["x"])
        return pts, None, best["a"], best["b"]
    return [], None, "x", "y"


def _ch6_threshold(ctx: _Ctx) -> Chapter:
    ch = Chapter(6, ctx.titles[6])
    r = ctx.pick(*_CURVE_PRIORITY)
    if not r:
        return ch
    pts, thr, xl, yl = _curve_points(r)
    ch.body_md = r.narrative_md
    ch.figures.append(ctx.figure(
        r, component="pardusThresholdCurve", title=ctx.titles[6],
        data={"points": pts},
        options={"threshold": thr, "xLabel": xl, "yLabel": yl,
                 "thresholdLabel": (f"拐点 {thr}" if ctx.lang == "zh"
                                    else f"Inflection at {thr}") if thr is not None else None,
                 "xFormat": ".2f", "yFormat": ".0%"}))
    r7 = ctx.pick("D_HC_DX_07_roc_pr_curves")
    if r7:
        ch.body_md += "\n\n" + r7.narrative_md
        ch.figures.append(ctx.figure(r7, component="pardusLineChart",
                                     title="ROC / PR"))
    if r.tables and r.task_id == "D_HC_DX_08_optimal_cutoff":
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
    return ch


# Decision/trigger templates per domain for the scenario chapter (slot order:
# tailwind, base, soft patch, inflection, stress, tail). Subject+verb+bound.
_SCN_TEMPLATES = {
    "en": {
        "D_EC": {
            "trigger": [
                "Retention budget expands enough to cover {flagged_share} of the base.",
                "Budget stays at current levels; the default cutoff holds.",
                "Budget tightens one notch; the program shrinks below its current reach.",
                "The program is pinned at the efficiency knee of the curve.",
                "Capacity is cut to a skeleton program.",
                "The program is reduced to manual, high-touch saves only.",
            ],
            "decision": [
                "Ops team: extend retention offers to the flagged {flagged_share} of actives within 30 days.",
                "Ops team: hold the cutoff at {x} and re-score the base weekly.",
                "Ops team: restrict offers to the flagged {flagged_share}; drop the lowest-precision tier.",
                "Ops team: fix the cutoff at {x} — {y} of expected churn covered at {flagged_share} reach; revisit only on model refresh.",
                "Ops team: raise the cutoff to {x} and route the freed budget to win-back.",
                "Ops team: suspend broad outreach; handle only the {flagged_share} highest-probability accounts by hand.",
            ],
        },
        "GEN": {"trigger": None, "decision": None},
    },
    "zh": {
        "D_EC": {
            "trigger": [
                "预算扩张至可覆盖 {flagged_share} 的存量用户。",
                "预算维持现状；默认 cutoff 不变。",
                "预算收紧一档；项目覆盖面缩小。",
                "项目钉在曲线效率拐点上。",
                "容量削减至最小规模。",
                "仅保留人工高触达挽留。",
            ],
            "decision": [
                "运营团队：30 天内向被标记的 {flagged_share} 活跃用户发放挽留权益。",
                "运营团队：cutoff 保持 {x}，每周重打分。",
                "运营团队：仅覆盖被标记的 {flagged_share}，砍掉精确率最低一档。",
                "运营团队：cutoff 定在 {x} — 以 {flagged_share} 覆盖捕获 {y} 预期流失；仅在模型更新时复审。",
                "运营团队：cutoff 上调至 {x}，释放预算转投召回。",
                "运营团队：暂停广撒网，仅人工处理概率最高的 {flagged_share}。",
            ],
        },
    },
}


def _ch7_scenarios(ctx: _Ctx) -> Chapter:
    ch = Chapter(7, ctx.titles[7])
    r = ctx.pick(*_CURVE_PRIORITY)
    if not r:
        ch.body_md = ctx.ui["prob_deferred"]
        return ch
    pts, thr, xl, yl = _curve_points(r)
    scan_rows = r.data_for_d3.get("scan")
    dom = next((d for d in ctx.profile.domains if d in _SCN_TEMPLATES.get(ctx.lang, {})),
               None)
    tpl = _SCN_TEMPLATES.get(ctx.lang, {}).get(dom, {}) if dom else {}
    sc = scn.build_scenarios(
        curve=pts, inflection_x=thr if thr is not None else pts[len(pts) // 2]["x"],
        lang=ctx.lang, axis_label=xl, outcome_label=yl, scan_rows=scan_rows,
        decision_templates=tpl.get("decision"), trigger_templates=tpl.get("trigger"))
    ctx.scenario_chapter = sc
    if not sc:
        ch.body_md = ctx.ui["prob_deferred"]
        return ch
    ch.body_md = sc.header
    blocks_html = []
    for b in sc.blocks:
        star = " ★" if b.starred else ""
        prob = (f'<span class="scn-prob">{b.probability}%</span>'
                if b.probability is not None else "")
        blocks_html.append(
            f'<div class="scn-block{" scn-star" if b.starred else ""}">'
            f'<div class="scn-name">{_esc(b.name)}{star} · '
            f'<span class="scn-tag">{_esc(b.tag)}</span>{prob}</div>'
            f'<div class="scn-line">{_esc(b.trigger)}</div>'
            f'<div class="scn-line scn-outcome">{_esc(b.outcome)}</div>'
            f'<div class="scn-line scn-decision">{_esc(b.decision)}</div></div>')
    ribbon = ""
    if sc.ribbon:
        cells = "".join(f'<div class="ribbon-cell" style="flex:{c["pct"]}">'
                        f'{_esc(c["name"])}<br>{c["pct"]}%</div>' for c in sc.ribbon)
        ribbon = (f'<div class="ribbon-title">{ctx.ui["prob_ribbon"]}</div>'
                  f'<div class="ribbon">{cells}</div>')
    else:
        ribbon = f'<div class="scn-deferred">{_esc(sc.deferred_line)}</div>'
    ch.html_extra = ('<div class="scn-wrap">' + "".join(blocks_html) + ribbon
                     + f'<div class="scn-closing">{_esc(sc.closing)}</div></div>')
    return ch


def _ch8_transmission(ctx: _Ctx) -> Chapter:
    ch = Chapter(8, ctx.titles[8])
    r = ctx.pick("T18_flow", "T14_funnel", "D_EC_05_funnel")
    if r and "nodes" in r.data_for_d3:
        ch.body_md = r.narrative_md
        ch.figures.append(ctx.figure(r, component="pardusSankey",
                                     title=ctx.titles[8],
                                     data={"nodes": r.data_for_d3["nodes"],
                                           "links": r.data_for_d3["links"]}))
    elif r:
        ch.body_md = r.narrative_md
        if r.tables:
            ch.figures.append(ctx.table_figure(r, r.tables[0]))
    else:
        # variant: no categorical flow — "which signals travel together"
        r = ctx.pick("D_HC_DX_03_correlation_clusters",
                     "D_EC_06_acquisition_attribution", "D_GEN_06_segment_revenue")
        if r:
            ch.body_md = r.narrative_md
            if r.tables:
                ch.figures.append(ctx.table_figure(r, r.tables[0]))
    return ch


def _cluster_bubbles(ctx: _Ctx) -> tuple[TaskResult | None, list[dict]]:
    r = ctx.pick("T06_clustering")
    if not r:
        return None, []
    return r, r.data_for_d3.get("clusters", [])


def _ch9_bubbles(ctx: _Ctx) -> Chapter:
    ch = Chapter(9, ctx.titles[9])
    r, clusters = _cluster_bubbles(ctx)
    if r and clusters:
        ch.body_md = r.narrative_md
        ch.figures.append(ctx.figure(
            r, component="pardusBubbleScatter", title=ctx.titles[9],
            data={"points": clusters},
            options={"xLabel": "PC1", "yLabel": "PC2",
                     "sizeLabel": "n", "colorLabel": "outcome rate",
                     "xFormat": ".2f", "yFormat": ".2f", "drawQuadrants": True}))
    else:
        r = ctx.pick("T04_outliers", "T07_dim_reduction", "T12_geo")
        if r:
            ch.body_md = r.narrative_md
            ch.figures.append(ctx.figure(r, component="pardusScatter",
                                         title=ctx.titles[9]))
    return ch


def _ch10_quadrants(ctx: _Ctx) -> Chapter:
    ch = Chapter(10, ctx.titles[10])
    r, clusters = _cluster_bubbles(ctx)
    if not clusters:
        return ch
    import statistics
    xm = statistics.median(c["x"] for c in clusters)
    ym = statistics.median(c["y"] for c in clusters)
    quads: dict[str, list] = {"Q1": [], "Q2": [], "Q3": [], "Q4": []}
    for c in clusters:
        q = ("Q1" if c["x"] >= xm and c["y"] >= ym else
             "Q2" if c["x"] < xm and c["y"] >= ym else
             "Q3" if c["x"] < xm else "Q4")
        quads[q].append(c)
    rows = []
    for q, cs in quads.items():
        if not cs:
            continue
        rate = sum(c["color"] * c["size"] for c in cs) / max(sum(c["size"] for c in cs), 1)
        rows.append({"quadrant": q,
                     "clusters": ", ".join(c["name"] for c in cs),
                     "population": int(sum(c["size"] for c in cs)),
                     "outcome_rate": round(rate, 3)})
    danger = max(rows, key=lambda r_: r_["outcome_rate"]) if rows else None
    if ctx.lang == "zh":
        body = (f"以第 9 章散点的中位数切分四象限。**危险象限是 {danger['quadrant']}**"
                f"（簇 {danger['clusters']}），结局率 {danger['outcome_rate']:.0%}，"
                f"覆盖 {danger['population']:,} 个样本。" if danger else "")
    else:
        body = (f"The Chapter-9 map is split at its medians. **The dangerous quadrant is "
                f"{danger['quadrant']}** (clusters {danger['clusters']}): outcome rate "
                f"{danger['outcome_rate']:.0%} across {danger['population']:,} entities."
                if danger else "")
    ch.body_md = body
    if r:
        ch.figures.append(ctx.table_figure(r, {"title": ctx.titles[10], "rows": rows}))
    return ch


def _ch11_ranking(ctx: _Ctx) -> Chapter:
    ch = Chapter(11, ctx.titles[11])
    r19 = ctx.pick("T19_target_heatmap")
    if r19 and r19.tables:
        cells = [dict(c) for c in r19.tables[0]["rows"]]
        for c in cells:
            c["segment"] = f"{c.pop('row')} × {c.pop('col')}"
        rows = composite_scores(cells, [("value", True), ("n", True)])[:12]
        base = r19.facts.get("base_rate", 0.5)
        for c in rows:
            c["tier"] = tier_of(c["value"], [base * 1.75, base * 1.15, base * 0.6],
                                higher_is_worse=True)
        ch.body_md = (r19.narrative_md if not ctx.lang == "zh" else r19.narrative_md)
        ch.figures.append(ctx.figure(
            r19, component="pardusRankedTable", title=ctx.titles[11],
            data={"rows": [{"rank": c["rank"], "segment": c["segment"],
                            "tier": c["tier"], "score": c["score"],
                            "rate": c["value"], "n": c["n"]} for c in rows]},
            options={"columns": [
                {"key": "rank", "label": "#", "type": "text"},
                {"key": "segment", "label": "Segment", "type": "text"},
                {"key": "tier", "label": "Tier", "type": "tier",
                 "tierNames": TIER_NAMES[ctx.lang]},
                {"key": "score", "label": "Composite", "type": "bar", "format": ".2f"},
                {"key": "rate", "label": "Outcome rate", "type": "num", "format": ".0%"},
                {"key": "n", "label": "n", "type": "num", "format": ",.0f"},
            ]}))
    r = ctx.pick("D_HC_DX_09_diagnostic_formula")
    if r:
        # the killer feature: the formula ships in full, with its verified
        # confusion matrix
        ch.body_md = (ch.body_md + "\n\n" + r.narrative_md).strip()
        for t in r.tables[:2]:
            ch.figures.append(ctx.table_figure(r, t))
    r = ctx.pick("D_EC_03_churn_model")
    if r and r.tables:
        ch.figures.append(ctx.table_figure(r, r.tables[0]))
        ch.body_md = (ch.body_md + "\n\n" + r.narrative_md).strip()
    if not ch.figures:
        r = ctx.pick("T05_topk_per_metric", "T15_regression")
        if r and r.tables:
            ch.body_md = r.narrative_md
            ch.figures.append(ctx.table_figure(r, r.tables[0]))
    return ch


def _ch12_recommendations(ctx: _Ctx) -> Chapter:
    ch = Chapter(12, ctx.titles[12])
    hd = RECO_HEADERS[ctx.lang]
    t17 = ctx.pick("T17_threshold_scan")
    t19 = ctx.pick("T19_target_heatmap")
    t18 = ctx.pick("T18_flow")
    g6 = ctx.pick("D_GEN_06_segment_revenue")
    infl = (t17.facts.get("inflection") if t17 else None) or {}
    worst_cell = (t19.facts.get("worst_cell") if t19 else None) or {}
    worst_path = (t18.facts.get("worst_state") if t18 else None)
    conc = (g6.facts.get("top") if g6 else None) or {}

    def _f(key, default=""):
        v = infl.get(key)
        return f"{v:.0%}" if isinstance(v, float) else (str(v) if v is not None else default)

    if ctx.lang == "zh":
        cells = [
            [f"采纳 cutoff {infl.get('cutoff', '—')} 的运营点：以 {_f('flagged_share')} 覆盖捕获 {_f('recall')} 目标事件。" if infl else "以第 6 章拐点为默认运营点。",
             f"对最热单元（{worst_cell.get('row', '—')} × {worst_cell.get('col', '—')}，{worst_cell.get('value', 0):.0%}）立即启动干预试点。" if worst_cell else "对第 5 章最热单元启动干预试点。",
             f"一线优先跟进 {worst_path} 路径上的对象。" if worst_path else "一线按第 11 章名单执行跟进。"],
            [f"按季度重跑 Pardus 校准 cutoff 与分层阈值。",
             f"针对 '{conc.get('dimension', '—')}' 维度的集中度（Gini {conc.get('gini', '—')}）设计再平衡方案。" if conc else "对集中度最高的维度设计再平衡方案。",
             "将第 12 章动作的响应率回填为下一轮特征。"],
            ["把阈值治理写入常规经营评审。",
             "沉淀本报告的分层与评分为线上服务。",
             "以第 13 章类比为参照设定长期风险偏好。"],
        ]
    else:
        cells = [
            [f"Adopt the cutoff-{infl.get('cutoff', '—')} operating point: {_f('flagged_share')} reach captures {_f('recall')} of target events." if infl else "Adopt Chapter 6's inflection as the default operating point.",
             f"Pilot an intervention on the hottest cell ({worst_cell.get('row', '—')} × {worst_cell.get('col', '—')}, {worst_cell.get('value', 0):.0%})." if worst_cell else "Pilot an intervention on Chapter 5's hottest cell.",
             f"Front line: prioritize entities on the '{worst_path}' path." if worst_path else "Front line: work Chapter 11's ranked list top-down."],
            ["Re-run Pardus quarterly; recalibrate the cutoff and tier thresholds.",
             (f"Design a rebalancing plan for the '{conc.get('dimension', '—')}' concentration "
              f"(Gini {conc.get('gini', '—')})." if conc else
              "Design a rebalancing plan for the most concentrated dimension."),
             "Feed intervention response rates back as features for the next cycle."],
            ["Make threshold governance part of the standing business review.",
             "Productionize this report's segmentation and scoring as a service.",
             "Set long-horizon risk appetite against the Chapter-13 analogs."],
        ]
    head = "".join(f"<th>{_esc(h)}</th>" for h in [""] + hd["roles"])
    rows_html = "".join(
        "<tr><th>" + _esc(hd["horizons"][i]) + "</th>" +
        "".join(f"<td>{_esc(c)}</td>" for c in row) + "</tr>"
        for i, row in enumerate(cells))
    ch.html_extra = (f'<table class="pardus-table reco-grid"><thead><tr>{head}</tr>'
                     f"</thead><tbody>{rows_html}</tbody></table>")
    return ch


def _ch13_historical(ctx: _Ctx) -> Chapter:
    ch = Chapter(13, ctx.titles[13])
    lib = HISTORICAL_ANALOGS[ctx.lang]
    key = next((d for d in ctx.profile.domains if d in lib), "D_GEN")
    entries = lib.get(key, lib["D_GEN"])
    parts = [f"**{name}.** {text}" for name, text in entries]
    parts.append(f"*{ctx.ui['external_ref_note']}*")
    ch.body_md = "\n\n".join(parts)
    return ch


def _ch14_conclusion(ctx: _Ctx) -> Chapter:
    ch = Chapter(14, ctx.titles[14])
    ranked = sorted(ctx.ok.values(),
                    key=lambda r: (-r.money_score, -r.nonlinearity))[:3]
    lines = [f"- **{_strip_md(r.headline)}**" for r in ranked if r.headline]
    sc = ctx.scenario_chapter
    prob_line = (ctx.ui["prob_deferred"] if not (sc and sc.ribbon) else
                 " · ".join(f"{c['name']} {c['pct']}%" for c in sc.ribbon))
    ch.body_md = "\n".join(lines) + f"\n\n{prob_line}\n\n**{ctx.ui['final_ask']}**"
    return ch


# ---------------------------------------------------------------- entry point

def synthesize(profile: Profile, results: list[TaskResult],
               skipped: list[SkipRecord], cfg: PardusConfig) -> Report:
    ctx = _Ctx(profile, results, skipped, cfg)
    ui = ctx.ui

    # optional LLM polish — numbers are diff-checked inside every hook
    if cfg.model:
        from pardus.llm import LLMLayer
        layer = LLMLayer.from_model_id(cfg.model)
        if layer.llm is not None:
            for r in ctx.ok.values():
                r.narrative_md = layer.polish_narrative(r.narrative_md, ctx.lang)

    # chapter 7 must be built before 1/14 (risk box + ribbon read it),
    # but numbered order is preserved in the report.
    ch7 = _ch7_scenarios(ctx)
    chapters = [
        _ch1_exec_summary(ctx), _ch2_methods(ctx), _ch3_entities(ctx),
        _ch4_trajectory(ctx), _ch5_heatmap(ctx), _ch6_threshold(ctx),
        ch7, _ch8_transmission(ctx), _ch9_bubbles(ctx), _ch10_quadrants(ctx),
        _ch11_ranking(ctx), _ch12_recommendations(ctx), _ch13_historical(ctx),
        _ch14_conclusion(ctx),
    ]

    n_charts = sum(len(c.figures) for c in chapters)
    title = (f"{Path(profile.source_path).stem} 深度数据分析报告" if ctx.lang == "zh"
             else f"{Path(profile.source_path).stem} — Deep Data Analysis")
    subtitle = (f"{date.today().isoformat()} · {ui['report_by']}")

    assumptions: list[str] = []
    for r in results:
        for a in r.assumptions:
            if a not in assumptions:
                assumptions.append(a)

    appendix_rows = (
        [{"task": r.task_id, "status": r.status,
          "objective": r.headline if r.status == "ok" else (r.error or "")[:120],
          "elapsed_s": r.elapsed_s} for r in results]
        + [{"task": s.task_id, "status": "skipped", "objective": s.reason,
            "elapsed_s": 0.0} for s in skipped])
    appendix_rows.sort(key=lambda r: r["task"])

    report = Report(
        lang=ctx.lang, title=title, subtitle=subtitle, slug=profile.slug,
        chapters=chapters, exhibit_a_id=ctx.exhibit_a,
        kpis=[
            {"label": ui["kpi_rows"], "value": f"{profile.n_rows:,}"},
            {"label": ui["kpi_cols"], "value": str(profile.n_cols)},
            {"label": ui["kpi_tasks"], "value": str(len(ctx.ok))},
            {"label": ui["kpi_charts"], "value": str(n_charts)},
            {"label": ui["kpi_domain"], "value": ", ".join(profile.domains)},
        ],
        data_sources_md=(f"`{ctx.src}` — {profile.n_rows:,} × {profile.n_cols}; "
                         f"{ui['source_line'].format(src=date.today().isoformat())}; "
                         f"engine pardus, seed {cfg.seed}."),
        appendix_rows=appendix_rows,
        assumptions=assumptions,
    )
    return report
