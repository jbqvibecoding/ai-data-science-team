# Pardus — No-Prompt Multi-Agent Data-Science Engine

> The boss does not write prompts. The boss uploads a file and expects a deck.

Pardus turns any CSV/XLSX/Parquet (or a research-style PDF) into a
14-chapter, d3.js-visualized, self-contained HTML + PDF analysis report —
**with zero prompt input**. Drop the file in; a swarm of parallel
data-scientist workers profiles it, auto-discovers 10–100 analysis tasks,
runs regressions / clustering / threshold scans / scenario analysis, and a
synthesizer assembles the report.

## Quick start

```bash
pip install -e ".[pardus]"
pardus run data/churn_data.csv
# → pardus_output/pardus_report_churn_data_<date>.html  (+ .pdf)
```

No prompt. No flags needed. The report language matches the source language
(Chinese data → Chinese report).

Useful options:

```
pardus run <file> [--out DIR] [--max-workers N] [--lang auto|en|zh]
                  [--no-pdf] [--seed 42] [--debug] [--model <langchain-model-id>]
```

`--debug` keeps the run's `profile.json` / `tasks.json` / per-task
`result.json` workdir for reproducibility auditing.

## How it works

```
ingest → profile → discover → dispatch → synthesize → render → deliver
```

1. **Ingest/Profile** — schema, roles (time/id/target/monetary), global
   correlations. The only serial analysis step.
2. **Discover** — rule-based task discovery from three pools: the universal
   pool (T01–T08: distributions, correlations, missingness, outliers, top-k,
   clustering, PCA, pairwise), the structural pool (T10–T19: time series,
   cohort, survival, regression, classification, threshold scan, flow,
   outcome heatmap — trigger-gated on data structure), and seven domain
   pools (real estate, healthcare diagnostic/lab, finance, box office,
   e-commerce, sports) detected from column signals. Skipped tasks are
   ledgered explicitly in the report appendix.
3. **Dispatch** — a `ProcessPoolExecutor` fans the tasks out across CPU
   cores; every analyzer computes real numbers with
   pandas/scipy/sklearn/statsmodels. A failing task is dropped with a log
   line — it never kills the report.
4. **Synthesize** — worker results map into the canonical 14-chapter
   skeleton; Exhibit A (the money chart) is selected by ★-score with a
   numeric non-linearity tiebreak; Chapter 7 walks the Chapter-6 curve as
   six named scenarios (probabilities only when derivable — otherwise
   explicitly deferred).
5. **Render** — one self-contained HTML (d3 v7 + d3-sankey + the Pardus
   component library + fonts + data all inlined; zero network access) and a
   PDF printed via headless Chromium.

## Dual-mode design

The compute core is fully deterministic and offline — every number in the
report is computed from the input data. An optional LLM layer
(`--model`, any LangChain model id) polishes narrative prose (with a
numbers-must-survive diff check) and can generate code for novel tasks in a
sandboxed generate→execute→fix loop that reuses
`ai_data_science_team.utils.sandbox`.

## Authoritative specs

The engine implements the specifications in `pardus/references/`:

- `pardus-prompt.md` — orchestration topology, worker contract, 14-chapter skeleton
- `pardus-skill.md` — product rules and the output contract
- `domain_recipes.md` — the per-domain task library (92 registered tasks)
- `scenario_grammar.md` — the Chapter-7 six-scenario grammar
- `d3_components.md` — the d3 component library (heatmap, threshold curve,
  sankey, bubble scatter, ranked table)

## Tests

```bash
python -m pytest tests/pardus/ -q
```
