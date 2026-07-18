# Pardus Domain Recipes

> Each domain in this file is a self-contained task library. The orchestrator detects domain from `profile.json` (see SKILL.md §6) and reads only the relevant section plus `D_GEN`. Each task entry is a worker contract — the worker that owns the task ID gets exactly the information below, nothing more.

---

## 0. How a worker reads this file

Each task entry has seven fields:

| Field | Meaning |
|---|---|
| **Objective** | One-line decision-grade objective. Must be answerable from data. |
| **Inputs** | Required columns (or upstream task outputs). If inputs missing → skip task. |
| **Method** | Specific named algorithm or test. Worker chooses library. |
| **Output** | Exact structure of the worker's `result.json`. |
| **Component** | Which `pardus*` d3 component renders this (or "table only"). |
| **Money chart** | ★ low / ★★ plausible / ★★★ likely Exhibit A in this domain |
| **Pitfalls** | The 1–2 mistakes a junior DS would make on this task. |

Workers do **not** invent additional analyses. If the recipe says "Pearson correlation," do Pearson, not Spearman. If you think Spearman is better, file it as a complaint to the orchestrator after delivery — do not improvise.

---

## 1. Domain detection (reminder)

Domain is detected from column-name patterns in `profile.json`. Two strong signals trigger a domain. Two domains tying → run both. No domain detected → fall back to `D_GEN`.

| Domain code | Strong signals (any 2 trigger) |
|---|---|
| `D_RE` | price, sqm/sqft, units, rooms, address, zip, listing_date, price_per_sqm, hoa, bedrooms, bathrooms |
| `D_HC_DX` | diagnosis, malignant, benign, biopsy, ICD, patient_id, age, lab values, target = binary clinical |
| `D_HC_LAB` | hemoglobin, creatinine, ALT, AST, glucose, WBC, RBC, bilirubin, eGFR, HbA1c |
| `D_FI` | open, high, low, close, volume, ticker, return, ret_, vol, sigma, beta |
| `D_BO` | gross, budget, runtime, genre, release_date, rating, studio, opening_weekend |
| `D_EC` | order_id, customer_id, sku, basket, cart, gmv, ltv, churn, cohort_month |
| `D_SP` | team, player, goals, points, season, win, loss, elo, ppg, era, ops |
| `D_GEN` | (fallback when nothing above triggers) |

---

## 2. Universal task pool (always run, all domains)

These run regardless of domain detection. They produce the chapters that don't depend on subject matter — distribution audit, correlation map, missingness, outliers, top-k, clustering, dimensionality reduction. Listed for reference; full specs in `references/universal_pool.md` (not yet written; for now workers improvise within the SKILL.md §3.3 outline).

| Task ID | One-liner |
|---|---|
| `T01_dist_per_col` | Distribution + skew/kurtosis per column |
| `T02_corr_matrix` | Pearson + Spearman correlation matrices |
| `T03_missingness` | Missing pattern + MCAR/MAR/MNAR judgment |
| `T04_outliers` | IQR + Isolation Forest |
| `T05_topk_per_metric` | Top/bottom 10 entities per continuous column |
| `T06_clustering` | k-means + DBSCAN, k via elbow + silhouette |
| `T07_dim_reduction` | PCA + UMAP into 2D |
| `T08_pairwise_2d` | Scatter matrix for \| r \| > 0.4 column pairs |

---

# `D_RE` — Real Estate

**Domain inflection.** Almost always a price-decline threshold beyond which negative-equity / mortgage-distress non-linearly accelerates. Chapter 6 (threshold curve) is the Exhibit A 80% of the time.

**Required ancillary data.** If raw transactions only — synthesize price index by aggregating to month × city × property_type. If panel data exists — use it directly.

---

### `D_RE_01_price_to_income`

**Objective.** Quantify housing affordability by submarket; flag any submarket with ratio > 15.

**Inputs.** `price` (median or mean by submarket), `income` (median household, by same submarket), optional `household_size`.

**Method.** Compute `price-to-income = (price × avg_unit_size) / (income × household_size)`. If unit size missing, assume 100 sqm and 2.5 persons (per Goldman convention). Rank submarkets descending.

**Output.**
```json
{
  "task_id": "D_RE_01",
  "headline": "深圳与北京房价收入比双双 >16，仍居高位",
  "narrative_md": "...",
  "data_for_d3": { "rows": [{"submarket": "...", "ratio": 16.2, "income": 92500, ...}] },
  "tables": [...]
}
```

**Component.** `pardusRankedTable` with `type: "bar"` for ratio column.

**Money chart.** ★

**Pitfalls.** Don't compare ratios across countries without adjusting for typical mortgage-tenor differences. Don't conflate per-capita income with household income.

---

### `D_RE_02_peak_to_trough`

**Objective.** For each submarket, compute peak date, trough date, percent decline; visualize the dispersion.

**Inputs.** Time series of price index per submarket.

**Method.** For each series, identify max value (peak), then min value strictly after peak (trough). Decline = (peak − trough) / peak. Annotate with calendar dates.

**Output.** Per-submarket peak date, trough date, decline %, current-vs-trough recovery ratio.

**Component.** `pardusBubbleScatter` with x=peak year, y=decline %, size=submarket transaction volume, color=current price level. Or grouped bar.

**Money chart.** ★★

**Pitfalls.** Do not use rolling-window minima without dating discipline — a submarket whose trough is "last month" is still falling and should be flagged separately. Do not seasonally adjust without showing the unadjusted series alongside.

---

### `D_RE_03_negative_equity_matrix`

**Objective.** Build the cohort × current-period matrix of remaining home equity, expressed as % of original purchase price.

**Inputs.** Price index by submarket × month (from `D_RE_02`); minimum down-payment ratio per cohort year (table — see appendix to source data); prevailing mortgage rate per cohort year.

**Method.** Following Goldman's framework: for each (submarket, purchase year) cohort, simulate a 30-year ARM at the prevailing rate, applying ad-hoc rate cuts where they occurred. At each subsequent month, compute remaining mortgage balance from amortization schedule; compute home value from price index; equity = value − balance, expressed as % of purchase price.

**Output.** Matrix of (submarket, purchase_year) → equity_pct. One matrix per submarket plus a 6-city/N-city aggregate.

**Component.** `pardusHeatmap`, thresholds = [0.40, 0.20, 0.10] (safe / watch / elevated / critical).

**Money chart.** ★★

**Pitfalls.** Do not assume all buyers were owner-occupiers — caveat that all-cash and second-home transactions are excluded. Do not forget to fold in the central-bank existing-mortgage rate cuts when they exist; otherwise post-cut equity is understated by 50–100bps annually.

---

### `D_RE_04_threshold_curve` ★ EXHIBIT A CANDIDATE ★

**Objective.** Show the non-linear relationship between a hypothetical next-period price change and the resulting share of borrowers in negative equity.

**Inputs.** Output of `D_RE_03` (cohort equity matrix).

**Method.** For each scenario δ ∈ {+2%, 0%, -5%, -10%, -15%, -20%, -25%, -30%}, recompute equity = current_value × (1+δ) − balance for every (submarket, cohort) cell. Count cells where equity < 0. Aggregate to a single share at the 6-city / N-city level. Identify inflection point where second derivative of share-vs-δ exceeds 1 percentage-point per percentage-point.

**Output.** Series of (δ, share_negative). Identified inflection point (typically -10% in Chinese cities).

**Component.** `pardusThresholdCurve`, `moneyChart: true`. Threshold line at the identified inflection.

**Money chart.** ★★★

**Pitfalls.** Do not pick the inflection visually — compute it from the second derivative or the ratio of consecutive deltas. Do not extrapolate beyond the data's plausible range; if the analysis says "at -50% the share is 95%", note that mortgage walk-aways and forbearance regimes will distort that number.

---

### `D_RE_05_scenario_six`

**Objective.** Render Chapter 7's six-scenario block from the threshold curve.

**Inputs.** Output of `D_RE_04`.

**Method.** Pick six δ values: +2% / 0% / -5% / -10% / -15% / -20%. Map each to its negative-equity share, affected-borrower count (share × est. mortgage population in covered submarkets), and one second-order effect (bank loss provisions, household consumption hit, etc.). Apply the scenario grammar in `scenario_grammar.md`.

**Output.** Six scenario blocks, named, each with trigger + outcome (≥3 numbers) + decision line. Plus probability ribbon.

**Component.** Custom layout (no chart) + probability ribbon as a horizontal stacked bar.

**Money chart.** ★

**Pitfalls.** Do not skip the decision line. Do not let probabilities sum to ≠ 100. Do not let Slot 4 (Inflection) match the visual midpoint of the curve — it must match the algorithmic inflection from `D_RE_04`.

---

### `D_RE_06_inventory_to_sales`

**Objective.** Compute months-of-supply per submarket; flag oversupply (>12 months).

**Inputs.** `inventory` (active listings or unsold units) and `sales` (closed transactions per month) by submarket.

**Method.** MoS = active_listings_at_month_end / trailing_3_month_avg_sales. Plot trajectory over 24 months.

**Output.** Per-submarket MoS time series; flag for any submarket exceeding 12 months in the latest period.

**Component.** Multi-line time series + small-multiples by submarket.

**Money chart.** ★

**Pitfalls.** Do not compare MoS across drastically different submarket sizes without context — a 3-listing village always has volatile MoS. Filter to submarkets with ≥30 listings.

---

### `D_RE_07_price_per_sqm_distribution`

**Objective.** Show the distribution of price/sqm within each submarket and identify ultra-high outliers.

**Inputs.** `price`, `area_sqm` per transaction.

**Method.** Compute price/sqm per row. Per submarket, compute median, IQR, p95, p99. Flag p99 / p50 > 4× as a luxury-segment outlier signal.

**Output.** Per-submarket distribution summary + outlier listings table.

**Component.** Box plot or density ridges + ranked outlier table.

**Money chart.** ★

**Pitfalls.** Do not log-transform without showing the original. Do not exclude outliers before computing percentiles — they're the point.

---

### `D_RE_08_listing_velocity`

**Objective.** Measure days-on-market by price tier; identify slowing-velocity tiers.

**Inputs.** `listing_date`, `closing_date` (or `delisted_date`).

**Method.** DoM = closing_date − listing_date. Bin properties by price quintile per submarket. Compute median DoM per quintile per quarter. Identify quintiles with ≥30% DoM increase YoY.

**Output.** DoM matrix (quarter × price-quintile) per submarket.

**Component.** `pardusHeatmap` with thresholds based on DoM in days (e.g., <30 / 30–60 / 60–120 / >120).

**Money chart.** ★

**Pitfalls.** Do not include withdrawn listings as completed transactions. Do not aggregate before checking listing-data quality — many MLS feeds re-list properties under new IDs and will inflate DoM.

---

### `D_RE_09_buyer_segmentation`

**Objective.** Estimate the share of investor vs. owner-occupier buyers; track over time.

**Inputs.** Buyer-side proxies: `mortgage_type`, `down_payment_pct`, `cash_purchase_flag`, `same_address_as_other_property` (if available).

**Method.** Heuristic classifier: cash purchase OR down payment >50% OR multi-property buyer → investor. Else owner-occupier. Where data is insufficient, report coverage gap.

**Output.** Quarterly investor-share series per submarket.

**Component.** Stacked area chart + ranked submarket table.

**Money chart.** ★

**Pitfalls.** Heuristic is noisy — caveat. Do not extrapolate the investor share to non-covered submarkets.

---

### `D_RE_10_demographic_overlay`

**Objective.** Cross-reference price trends with population trends; identify submarkets where prices are rising despite population decline (canary).

**Inputs.** Population time series per submarket (external data).

**Method.** Compute 5-year price CAGR and 5-year population CAGR per submarket. Plot scatter; flag the (price↑, population↓) quadrant.

**Output.** Per-submarket pair of CAGRs + flag.

**Component.** `pardusBubbleScatter` x=pop CAGR, y=price CAGR, size=current population, color=price-to-income ratio.

**Money chart.** ★★

**Pitfalls.** Population data lags. Do not use household-formation as a substitute without disclosing — the two diverge in markets with rising vacancy.

---

### `D_RE_11_yield_analysis`

**Objective.** If rental data exists, compute gross and net rental yield per submarket; compare to risk-free rate.

**Inputs.** `rent` per unit (or per submarket), `price`, optional operating expenses.

**Method.** Gross yield = annual_rent / price. Net yield = (annual_rent − op_ex) / price. Rank submarkets. Compare to local 10y government bond yield.

**Output.** Per-submarket yield + spread vs risk-free.

**Component.** Ranked table with bar column for yield + comparison line for risk-free.

**Money chart.** ★

**Pitfalls.** Vacancy assumptions matter — state them. Do not use asking rent as actual rent without flagging.

---

### `D_RE_12_concentration_risk`

**Objective.** Identify submarkets where >40% of supply or sales is from a single developer / a single project.

**Inputs.** `developer_id` or `project_id` per transaction.

**Method.** Per submarket: HHI on developer share; flag submarkets with HHI > 2500 or top-1 share > 40%.

**Output.** Per-submarket concentration metrics + named developers driving them.

**Component.** Ranked table + small treemap per top-10 concentrated submarket.

**Money chart.** ★

**Pitfalls.** Concentration in supply ≠ concentration in risk if the developer is healthy. Cross-reference with developer-level credit metrics if available.

---

# `D_HC_DX` — Healthcare Diagnostic

**Domain inflection.** Almost always the ROC cutoff at which clinical utility (cost of false negative vs. false positive) tips. The "money chart" is the ROC + cutoff annotation, OR the diagnostic formula task — whichever the data better supports.

**Required ancillary data.** Outcome label is mandatory (`malignant`, `disease`, `mortality_30d`, etc.). If no label → skip `D_HC_DX`, fall back to `D_HC_LAB` or `D_GEN`.

---

### `D_HC_DX_01_class_balance`

**Objective.** Quantify positive class prevalence; recommend resampling strategy if needed.

**Inputs.** Label column.

**Method.** Compute positive rate. If <5% or >95% → flag as severely imbalanced; recommend SMOTE for training, but report all metrics on natural prevalence. Compute base-rate accuracy floor.

**Output.** Prevalence, severity flag, recommended sampling strategy.

**Component.** Single KPI tile + small bar.

**Money chart.** ★

**Pitfalls.** Do not silently rebalance for the headline AUC — report both natural-prevalence and balanced metrics.

---

### `D_HC_DX_02_univariate_features`

**Objective.** Rank features by univariate discriminative power.

**Inputs.** Feature columns + label.

**Method.** For continuous features: Mann-Whitney U test (Wilcoxon rank-sum), report effect size (rank-biserial correlation). For categorical: chi-squared. Bonferroni-correct for the feature count.

**Output.** Per-feature p-value, effect size, AUC of single-feature classifier; sorted.

**Component.** Ranked table with bar column for effect size.

**Money chart.** ★

**Pitfalls.** Do not interpret p-values as effect sizes. Do not skip Bonferroni — with 30 features you will have ~1.5 spurious p<0.05 hits by chance.

---

### `D_HC_DX_03_correlation_clusters`

**Objective.** Group highly correlated features so multivariable models don't double-count.

**Inputs.** Feature columns.

**Method.** Compute Spearman correlation matrix. Hierarchical clustering on |1 − ρ|; cut tree at threshold 0.3. For each cluster, designate one representative feature (highest univariate AUC).

**Output.** Cluster membership + representative feature per cluster.

**Component.** Heatmap of correlation matrix with dendrogram on one side.

**Money chart.** ★

**Pitfalls.** Do not blindly drop redundant features — sometimes two correlated features capture different signals at the tails. Inspect cluster representatives before reducing.

---

### `D_HC_DX_04_logistic_baseline`

**Objective.** Build an interpretable logistic regression baseline using cluster representatives from `D_HC_DX_03`.

**Inputs.** Cluster-representative features + label.

**Method.** L2-regularized logistic regression. 5-fold CV. Report coefficients with 95% CI, AUC, calibration. Use scikit-learn `LogisticRegressionCV` or statsmodels for proper CIs.

**Output.** Coefficients table, AUC ± CI, calibration intercept and slope.

**Component.** Coefficient plot with CI bars.

**Money chart.** ★★

**Pitfalls.** Do not standardize features without reporting both standardized and natural-units coefficients. Natural-units coefficients are what `D_HC_DX_09` will turn into a clinical formula.

---

### `D_HC_DX_05_random_forest`

**Objective.** Non-linear benchmark + feature importance ranking.

**Inputs.** All features (no need to dedupe — RF handles it) + label.

**Method.** Random forest, 500 trees, max_depth ≤ 10. Out-of-bag AUC. Permutation importance (not Gini — Gini is biased toward high-cardinality features).

**Output.** OOB AUC, permutation importance ranking, partial-dependence plots for top-5.

**Component.** Importance bar chart + partial dependence small multiples.

**Money chart.** ★★

**Pitfalls.** Use permutation importance, not Gini. Do not over-tune — depth>10 produces overconfident probabilities that wreck calibration.

---

### `D_HC_DX_06_xgboost_calibrated`

**Objective.** Best-achievable point performance, calibrated for clinical use.

**Inputs.** All features + label.

**Method.** XGBoost with early stopping on a held-out 20% set. Then fit Platt scaling (or isotonic for >5K samples) on the held-out set to calibrate predicted probabilities.

**Output.** AUC, Brier score before and after calibration, calibration plot.

**Component.** Calibration curve.

**Money chart.** ★

**Pitfalls.** Uncalibrated XGBoost is great for ranking, terrible for probability thresholds. Calibrate before reporting any cutoff-based metric.

---

### `D_HC_DX_07_roc_pr_curves`

**Objective.** Render the canonical ROC and PR curves with confidence bands.

**Inputs.** Predicted probabilities from `D_HC_DX_06` + true labels.

**Method.** Bootstrap (1000 iterations) for AUC CI. Plot ROC and PR side by side. Mark the no-information line.

**Output.** ROC curve data + PR curve data + AUC ± CI.

**Component.** Two side-by-side line plots; threshold dots colored by tier.

**Money chart.** ★★

**Pitfalls.** When prevalence is low, ROC looks great while PR looks terrible. Always show both. Quote PR-AUC as the primary metric for prevalence < 20%.

---

### `D_HC_DX_08_optimal_cutoff`

**Objective.** Identify clinically meaningful cutoffs.

**Inputs.** Predicted probabilities + labels + (optional) cost ratio of FN vs FP.

**Method.** Three cutoffs: (1) Youden's J = max(sensitivity + specificity − 1); (2) cost-weighted, using cost ratio if provided else 5:1 FN:FP for cancer-like settings; (3) high-sensitivity (90%+ sensitivity). Report all three.

**Output.** Three cutoffs, each with sensitivity, specificity, PPV, NPV, NNT/NNH at each.

**Component.** Inline table within the ROC chart annotation.

**Money chart.** ★★★ when paired with `D_HC_DX_09`.

**Pitfalls.** Youden assumes equal cost — almost never true clinically. State your cost assumption explicitly.

---

### `D_HC_DX_09_diagnostic_formula` ★ EXHIBIT A CANDIDATE ★

**Objective.** **Output a usable clinical formula.** A clinician can plug in values and get a risk score → diagnosis right there. This is Pardus's killer feature.

**Inputs.** Logistic baseline (`D_HC_DX_04`) coefficients, OR a small XGBoost (≤4 trees, ≤depth 3) translated into a scoring rubric.

**Method.** Prefer logistic regression for interpretability — produces the form:

```
Score = β₀ + β₁·x₁ + β₂·x₂ + … + βₖ·xₖ
P(disease) = 1 / (1 + exp(−Score))
Decision: P > 0.5 → flag for confirmatory test
```

If non-linearity matters materially (RF beats logistic by ≥0.05 AUC), build a points-based score from the top-5 features using the method of Sullivan / Massaro: bin each feature into 4–5 ranges, assign integer points proportional to logistic coefficient × bin midpoint, sum points, threshold on total.

For each cutoff from `D_HC_DX_08`, report sensitivity, specificity, PPV at the population's natural prevalence, NNT.

**Output.** The literal formula in markdown, plus a worked example with one positive and one negative case.

**Component.** Custom rendered formula block + 2×2 confusion matrix at chosen cutoff. No chart proper, but visually distinctive.

**Money chart.** ★★★

**Pitfalls.** Do not ship a formula that requires features unavailable at point of care. Do not ship a formula whose worked-example confusion matrix you haven't verified. Do not ship without natural-prevalence PPV — sensitivity/specificity alone mislead clinicians.

**Output template:**

```markdown
## Diagnostic Score (Pardus-derived)

**Formula:**
```
S = -3.42
  + 0.42 × radius_mean
  + 0.31 × texture_mean
  + 0.25 × concavity_mean
  + 0.18 × area_mean / 100
  + 0.14 × smoothness_mean × 10
```

**Decision rule.** Probability of malignancy = 1 / (1 + e^−S). Flag for biopsy if probability > 0.50.

**Performance at this cutoff** (natural prevalence 37%):
- Sensitivity: 94.2%
- Specificity: 91.7%
- PPV: 86.4%, NPV: 96.5%
- NNH: 14 biopsies per missed malignancy avoided

**Worked examples.**
- Patient A: radius_mean=18.2, texture_mean=24.1, … → S = 1.84 → P = 0.86 → **Flag.**
- Patient B: radius_mean=11.4, texture_mean=14.2, … → S = -2.31 → P = 0.09 → No flag.
```

---

### `D_HC_DX_10_subgroup_performance`

**Objective.** Verify the model performs comparably across protected subgroups.

**Inputs.** Predicted probabilities + label + subgroup columns (`age_group`, `sex`, `race` if present).

**Method.** Per subgroup: AUC, sensitivity at chosen cutoff, calibration intercept. Report disparities.

**Output.** Per-subgroup performance table with disparity flags (any subgroup AUC <0.05 below overall).

**Component.** Faceted ROC or grouped bar chart of subgroup AUCs.

**Money chart.** ★

**Pitfalls.** Some subgroups will be small. Report sample sizes alongside metrics; suppress metrics for n<30.

---

### `D_HC_DX_11_calibration_curve`

**Objective.** Verify predicted probabilities match observed outcomes across deciles.

**Inputs.** Predicted probabilities + labels.

**Method.** Bin predictions into deciles. For each, plot mean predicted vs. observed positive rate. Compute Hosmer-Lemeshow test as a sanity check.

**Output.** Calibration plot data + intercept + slope.

**Component.** Reliability diagram with diagonal reference.

**Money chart.** ★

**Pitfalls.** Do not use 10 bins if you have <500 samples — use 5. Hosmer-Lemeshow is sensitive to sample size; quote it but don't over-interpret.

---

### `D_HC_DX_12_decision_curve_analysis`

**Objective.** Quantify net clinical benefit of the model across threshold probabilities — does it actually beat "treat all" or "treat none"?

**Inputs.** Predicted probabilities + labels.

**Method.** For each threshold p ∈ [0, 1], compute net benefit = TP_rate − FP_rate × (p / (1−p)). Plot vs. threshold. Compare to "treat all" (NB = prevalence − (1−prevalence)·(p/(1−p))) and "treat none" (NB = 0).

**Output.** Net-benefit curve.

**Component.** Line plot, three lines: model / treat all / treat none.

**Money chart.** ★★

**Pitfalls.** A common modeling failure mode is a high-AUC model whose net benefit is below "treat all" at clinically relevant thresholds. Do not skip this just because AUC was good.

---

### `D_HC_DX_13_misclassification_audit`

**Objective.** Identify where the model fails systematically.

**Inputs.** Predicted probabilities + labels + all features.

**Method.** Compute residual (predicted − observed). Cluster the misclassified cases by feature similarity (UMAP + DBSCAN). Describe each error cluster qualitatively.

**Output.** Named error clusters with profiles + sample misclassified rows per cluster.

**Component.** UMAP scatter colored by error type + ranked table of clusters.

**Money chart.** ★

**Pitfalls.** Resist over-interpreting small clusters. Require ≥10 cases per named cluster.

---

# `D_HC_LAB` — Healthcare Lab Values

**Domain inflection.** Reference-range drift, panel inconsistency, or signature emergence in a sub-population. Often produces multiple smaller insights rather than a single Exhibit A.

---

### `D_HC_LAB_01_ref_range_compliance`

**Objective.** For each lab, compute share of values outside the reference range; flag systematic drift.

**Inputs.** Lab columns + (preferably) age/sex if reference ranges are stratified.

**Method.** For each lab × (age × sex strata): compute % below LLN, within range, above ULN. Compare to expected ~5% out-of-range under healthy assumption.

**Output.** Per-lab compliance table with flagged labs.

**Component.** Ranked table + small ridge plots per lab.

**Money chart.** ★

**Pitfalls.** Reference ranges vary by lab system — use the source's ranges, not generic textbook ranges.

---

### `D_HC_LAB_02_panel_correlations`

**Objective.** Verify intra-panel correlations match expected physiology (e.g., AST/ALT correlated; eGFR/creatinine inversely correlated).

**Inputs.** Lab columns grouped into panels (liver, kidney, lipid, hematology).

**Method.** Compute within-panel Spearman correlations. Compare to literature priors. Flag any pair where sign is inverted from expected.

**Output.** Per-panel correlation table with priors and deviations.

**Component.** Heatmap per panel.

**Money chart.** ★

**Pitfalls.** Don't expect literature priors to hold in disease cohorts — caveat the comparison.

---

### `D_HC_LAB_03_disease_signature`

**Objective.** If outcome column exists, identify multivariate lab signature distinguishing disease from non-disease.

**Inputs.** Lab columns + binary outcome.

**Method.** Pipeline: standardize → LASSO logistic → extract non-zero coefficients → build signature score.

**Output.** Signature formula (similar to `D_HC_DX_09` but typically smaller, ~3–5 labs).

**Component.** Coefficient plot + ROC of the signature.

**Money chart.** ★★

**Pitfalls.** LASSO is unstable across CV folds — bootstrap the variable selection and report stability (% of folds where each variable was selected).

---

### `D_HC_LAB_04_temporal_drift`

**Objective.** Detect calibration drift in labs over time (assay change, lab system change).

**Inputs.** Lab values + collection date + (preferably) lab_system_id.

**Method.** Per lab × (lab_system, year-month): compute median + IQR. Plot trajectories. Apply Pettitt change-point test.

**Output.** Per-lab change-point flags + change magnitudes.

**Component.** Multi-line trajectory + change-point markers.

**Money chart.** ★

**Pitfalls.** A drift signal can come from changing patient mix, not assay change. Stratify by demographics if possible.

---

### `D_HC_LAB_05_outlier_audit`

**Objective.** Identify physiologically implausible values (e.g., glucose = 5 g/dL — likely a unit error).

**Inputs.** Lab columns.

**Method.** Hard-coded plausibility ranges per lab (10× ULN, 0.1× LLN as sanity bounds). Flag.

**Output.** Outlier rows with the suspected error type (unit / decimal / typo).

**Component.** Ranked outlier table.

**Money chart.** ★

**Pitfalls.** Some "outliers" are real critical values. Cross-reference with mortality / ICU outcomes if available before recommending exclusion.

---

### `D_HC_LAB_06_imputation_quality`

**Objective.** If missing values must be imputed, characterize how good imputation is and which labs are unimputable.

**Inputs.** Lab columns with missingness.

**Method.** MICE imputation. Hold out 20% of observed values, impute, compute imputation error per lab. Flag labs where imputation error >25% of natural variation.

**Output.** Per-lab imputation-error table; recommendations for which labs to drop vs. impute vs. require complete-case.

**Component.** Ranked table.

**Money chart.** ★

**Pitfalls.** Don't impute without explicitly disclosing — propagated imputation noise is a frequent source of phantom signals.

---

### `D_HC_LAB_07_lab_to_outcome`

**Objective.** Identify single-lab predictive power for any available outcome.

**Inputs.** Lab columns + outcome (mortality, readmission, etc.).

**Method.** Univariate Cox (for time-to-event) or logistic (for binary). Adjust for age and sex if available.

**Output.** Per-lab hazard ratio / odds ratio with CI.

**Component.** Forest plot.

**Money chart.** ★★

**Pitfalls.** Multiplicity correction is critical; with 50 labs, ~2.5 will hit p<0.05 by chance.

---

### `D_HC_LAB_08_demographic_stratification`

**Objective.** Identify labs whose distribution differs materially across age × sex × race strata.

**Inputs.** Lab columns + demographics.

**Method.** Per lab: ANOVA across strata. Effect size via η². Flag labs with η² > 0.05.

**Output.** Per-lab strata effect table.

**Component.** Ranked table + small ridge plots for top flags.

**Money chart.** ★

**Pitfalls.** Do not interpret demographic differences as biology vs. healthcare-access without external evidence.

---

# `D_FI` — Finance / Markets

**Domain inflection.** Volatility regime shift, factor-loading break, or correlation breakdown. Exhibit A is usually the drawdown chart or factor decomposition.

---

### `D_FI_01_return_distribution`

**Objective.** Characterize daily/monthly return distributions; quantify fat-tailedness.

**Inputs.** `price` or `return` time series.

**Method.** Compute log returns. Per series: mean, std, skew, kurtosis, Jarque-Bera p-value. Compare empirical tail probability vs. normal distribution at ±3σ.

**Output.** Per-asset distribution summary.

**Component.** QQ plot vs. normal + density overlay.

**Money chart.** ★

**Pitfalls.** Don't truncate the tails before computing kurtosis — they're the point.

---

### `D_FI_02_volatility_regimes`

**Objective.** Identify volatility regime changes; estimate current regime.

**Inputs.** Return time series.

**Method.** Rolling 21-day std as a baseline. For >2 years of data, fit GARCH(1,1) and report conditional volatility. Identify regime breaks via Markov-switching model (2 states) or BCP change-point detection.

**Output.** Conditional volatility series + regime probability series.

**Component.** Two-panel chart: returns + regime probability shaded.

**Money chart.** ★★

**Pitfalls.** GARCH overfits short series — require ≥500 observations.

---

### `D_FI_03_drawdown` ★ EXHIBIT A CANDIDATE ★

**Objective.** Compute and visualize maximum drawdown trajectory.

**Inputs.** Price series.

**Method.** Cumulative max → drawdown = (price − running_max) / running_max. Identify all drawdowns >5% with start, trough, recovery dates and durations.

**Output.** Drawdown series + table of major drawdowns.

**Component.** Underwater chart (drawdown filled area below zero) + ranked drawdown table.

**Money chart.** ★★★

**Pitfalls.** Do not annualize drawdown — it is by definition a peak-to-trough number that doesn't scale with time.

---

### `D_FI_04_factor_decomposition`

**Objective.** Attribute returns to Fama-French factors; identify alpha and factor exposures.

**Inputs.** Return series + factor returns (Mkt-Rf, SMB, HML, RMW, CMA, MOM).

**Method.** OLS regression of excess returns on factors. Report betas with HAC standard errors. Compute factor-attributed return vs residual (alpha).

**Output.** Factor loadings + alpha + R² + per-period attribution.

**Component.** Coefficient bar chart + stacked attribution area chart.

**Money chart.** ★★★

**Pitfalls.** Use HAC standard errors (Newey-West); OLS standard errors mislead in financial time series.

---

### `D_FI_05_correlation_regimes`

**Objective.** Identify periods of correlation breakdown across assets.

**Inputs.** Multi-asset return panel.

**Method.** Rolling 60-day correlation matrix. Average pairwise correlation as a single time series. Flag breakdowns (sudden jumps).

**Output.** Average correlation series + flag dates.

**Component.** Line chart with shaded breakdown periods + small heatmap of recent correlation matrix.

**Money chart.** ★★

**Pitfalls.** Equal-weighted average correlation is biased toward small clusters; consider top-eigenvalue measures of "systemic correlation."

---

### `D_FI_06_tail_risk`

**Objective.** Quantify VaR, CVaR, and expected shortfall.

**Inputs.** Return series.

**Method.** Historical VaR/CVaR at 95% and 99% over rolling 252-day window. Also fit GPD to the lower tail for parametric ES.

**Output.** VaR series, CVaR series, GPD parameters.

**Component.** VaR over time + tail density plot with GPD fit.

**Money chart.** ★★

**Pitfalls.** Historical VaR underestimates tail in calm periods. Always show the rolling series, not a single number.

---

### `D_FI_07_lead_lag`

**Objective.** Identify lead-lag relationships across assets.

**Inputs.** Multi-asset return panel.

**Method.** Cross-correlation function up to ±10 lags. For each pair, identify peak lag and significance vs. shuffle null.

**Output.** Per-pair lead-lag table with peak lag and correlation.

**Component.** Network diagram (asset nodes, edges = lead-lag relationships colored by lag).

**Money chart.** ★

**Pitfalls.** Spurious lead-lag arises from non-stationarity; difference the series first.

---

### `D_FI_08_event_studies`

**Objective.** If event timestamps exist, measure abnormal returns around events.

**Inputs.** Returns + event dates.

**Method.** Standard event-study window (-5, +5 trading days). Compute cumulative abnormal returns vs market model. Bootstrap significance.

**Output.** CAR series with CI bands.

**Component.** Event-window line plot.

**Money chart.** ★

**Pitfalls.** With <30 events the bootstrap CI is too wide to be informative — report n.

---

### `D_FI_09_seasonality`

**Objective.** Test for day-of-week, month-of-year, or holiday effects.

**Inputs.** Return series with date index.

**Method.** Per calendar bucket: mean return, std, t-test vs. zero with multiplicity correction. Spectral analysis for hidden periodicities.

**Output.** Calendar-effect table + spectrum plot if significant frequencies found.

**Component.** Bar chart of mean returns by calendar bucket.

**Money chart.** ★

**Pitfalls.** Many "seasonalities" disappear out of sample. Quote the historical effect with a half-life caveat.

---

### `D_FI_10_pair_trade_candidates`

**Objective.** Identify cointegrated pairs suitable for statistical arbitrage.

**Inputs.** Multi-asset price panel.

**Method.** Engle-Granger test on all pairs (or top correlated pairs to keep tractable). For cointegrated pairs, estimate spread half-life via OU model.

**Output.** Per-pair cointegration p-value, hedge ratio, half-life.

**Component.** Ranked table + spread time series for top-3 pairs.

**Money chart.** ★

**Pitfalls.** Cointegration is unstable out of sample. Never recommend trading on lookback only — require walk-forward validation.

---

# `D_BO` — Box Office / Streaming

**Domain inflection.** The marketing-spend-to-budget ratio at which expected ROI inverts; or the genre-era cliff. Exhibit A is often the genre × era heatmap.

---

### `D_BO_01_genre_era_matrix`

**Objective.** Quantify genre profitability over time; identify dying and rising genres.

**Inputs.** `gross`, `budget`, `genre`, `release_date`.

**Method.** ROI = (gross − budget) / budget. Bin release year into 5-year eras. Compute median ROI per (genre × era). Flag genres with monotonic ROI decline.

**Output.** Genre × era ROI matrix.

**Component.** `pardusHeatmap`, thresholds based on ROI multiples.

**Money chart.** ★★★

**Pitfalls.** Inflation-adjust the gross. Big-budget bombs distort means — use median.

---

### `D_BO_02_marketing_elasticity`

**Objective.** Estimate elasticity of box office to marketing spend.

**Inputs.** `gross`, `marketing_spend`, plus controls (genre, star, release window).

**Method.** Log-log regression of gross on marketing, controlling for everything else. Report elasticity.

**Output.** Elasticity estimate with CI; identified diminishing-returns threshold.

**Component.** Scatter with fitted curve.

**Money chart.** ★★

**Pitfalls.** Endogeneity — marketing is endogenously chosen. Quote the estimate as an upper bound.

---

### `D_BO_03_release_window_survival`

**Objective.** Model how box office decays over weeks; identify titles with abnormal longevity or front-loading.

**Inputs.** Weekly gross per title.

**Method.** Per title: fit exponential or Pareto decay. Compute half-life. Cluster titles by decay shape.

**Output.** Per-title decay parameters + cluster assignments.

**Component.** Small-multiples decay curves colored by cluster.

**Money chart.** ★

**Pitfalls.** Theatrical patterns shift around streaming — caveat for post-2019 titles.

---

### `D_BO_04_franchise_lift`

**Objective.** Quantify the franchise premium (sequel gross / first-film gross).

**Inputs.** `franchise_id`, `gross`, `release_order`.

**Method.** Per franchise: ratio of each subsequent installment's gross to the first. Aggregate across franchises with ≥3 installments.

**Output.** Per-installment lift distribution.

**Component.** Box plot per installment number.

**Money chart.** ★

**Pitfalls.** Survivorship bias — only successful franchises get sequels. State this explicitly.

---

### `D_BO_05_runtime_optimization`

**Objective.** Identify whether runtime correlates with success after controlling for genre.

**Inputs.** `runtime`, `gross`, `budget`, `genre`.

**Method.** GAM of ROI vs. runtime stratified by genre.

**Output.** Per-genre optimal runtime range.

**Component.** Per-genre GAM curves.

**Money chart.** ★

**Pitfalls.** Don't extrapolate beyond observed runtime range.

---

### `D_BO_06_seasonality_window`

**Objective.** Quantify release-window quality.

**Inputs.** `release_date`, `gross`, `budget`.

**Method.** Compute average ROI per calendar week. Identify peaks (summer, Thanksgiving, Christmas) and valleys (early September).

**Output.** Calendar-week ROI table.

**Component.** Calendar heatmap.

**Money chart.** ★★

**Pitfalls.** Window quality interacts with genre — also report per-genre.

---

### `D_BO_07_critic_audience_gap`

**Objective.** Measure divergence between critic and audience scores; identify systematic gaps.

**Inputs.** `critic_score`, `audience_score`, optional `genre`.

**Method.** Per title: gap = audience − critic. Aggregate by genre. Identify genres with persistent gaps.

**Output.** Per-genre gap distribution.

**Component.** Scatter critic-vs-audience with diagonal + per-genre summary.

**Money chart.** ★

**Pitfalls.** Score scales differ across platforms — normalize to a common 0–100 scale first.

---

### `D_BO_08_breakeven_calculator`

**Objective.** Output a usable rule-of-thumb formula for theatrical breakeven.

**Inputs.** `gross`, `budget`.

**Method.** Linear regression: domestic_gross / budget vs. (genre, runtime, marketing, star_score). Identify the multiplier needed for breakeven (typically 2.5× budget given studio share + marketing).

**Output.** Per-genre breakeven multiplier.

**Component.** Ranked table.

**Money chart.** ★★

**Pitfalls.** Studio split varies by exhibitor and country — caveat heavily.

---

# `D_EC` — E-commerce

**Domain inflection.** CAC level at which LTV/CAC < 3, or churn-cliff at retention week N. Exhibit A is usually cohort revenue heatmap or LTV/CAC threshold curve.

---

### `D_EC_01_rfm`

**Objective.** Segment customers via RFM.

**Inputs.** `customer_id`, `order_date`, `order_value`.

**Method.** Recency = days since last order. Frequency = order count over window. Monetary = total spend over window. Quintile each, concatenate (e.g., "555" = champion, "111" = lost). Aggregate to ~9 named segments.

**Output.** Per-customer RFM scores + segment assignment.

**Component.** Heatmap of RF segments sized by population, colored by monetary.

**Money chart.** ★★

**Pitfalls.** Quintile boundaries are noisy in skewed distributions. Use rank-based binning.

---

### `D_EC_02_basket_affinity`

**Objective.** Identify SKU pairs frequently bought together.

**Inputs.** `order_id`, `sku`.

**Method.** Apriori or FP-growth. Report support, confidence, lift for top rules.

**Output.** Top-100 rules ranked by lift × support.

**Component.** Ranked table or chord diagram for top-20.

**Money chart.** ★

**Pitfalls.** Lift is unstable for low-support rules — require min support 0.5%.

---

### `D_EC_03_churn_model`

**Objective.** Predict churn at the 90-day horizon.

**Inputs.** Customer-level features + churn label (no purchase in 90 days).

**Method.** Same pipeline as `D_HC_DX_04`–`07`: logistic baseline + RF + XGBoost calibrated. Report top features.

**Output.** Per-customer churn probability + feature importance.

**Component.** ROC + feature importance + ranked at-risk customer list.

**Money chart.** ★★

**Pitfalls.** Define "churn" with the same window the business uses, not whatever's convenient.

---

### `D_EC_04_ltv_distribution`

**Objective.** Compute LTV distribution; identify the top-decile customers.

**Inputs.** Customer-level total spend over fixed window (e.g., 24 months).

**Method.** Empirical LTV. For active customers, project LTV via a BG/NBD or Pareto/NBD model.

**Output.** LTV distribution + decile cutoffs + top-decile customer list.

**Component.** Density plot + ranked top-decile table.

**Money chart.** ★

**Pitfalls.** Right-censoring — disclose how recent customers' projected LTV is computed.

---

### `D_EC_05_funnel`

**Objective.** Quantify conversion at each funnel stage.

**Inputs.** Sessionized event log with stage labels.

**Method.** Per stage, compute conversion to next stage. Per source/segment, repeat.

**Output.** Funnel rates + segment breakouts.

**Component.** Funnel chart + small-multiples by segment.

**Money chart.** ★

**Pitfalls.** Bot traffic inflates top-funnel — filter before measuring conversion.

---

### `D_EC_06_acquisition_attribution`

**Objective.** Attribute customer acquisition to channels; estimate channel CAC.

**Inputs.** First-touch (or multi-touch) channel + customer cost data.

**Method.** First-touch as baseline. Markov attribution if multi-touch data available.

**Output.** Per-channel CAC + customer-LTV/CAC ratio.

**Component.** Ranked table + channel × cohort heatmap.

**Money chart.** ★★

**Pitfalls.** Attribution is rife with assumption — quote both first-touch and last-touch as bookends.

---

### `D_EC_07_repeat_purchase_curve`

**Objective.** Visualize how cohorts return over time.

**Inputs.** `customer_id`, `order_date`, `cohort_month` (= first order month).

**Method.** Per cohort: % of cohort with ≥1 order in each subsequent month. Build retention curve.

**Output.** Cohort × month retention matrix.

**Component.** `pardusHeatmap` thresholds based on retention %.

**Money chart.** ★★★

**Pitfalls.** Late cohorts have shorter observation windows — gray out cells with insufficient data rather than showing 0.

---

### `D_EC_08_seasonality`

**Objective.** Decompose revenue into trend + seasonal + holiday components.

**Inputs.** Daily revenue.

**Method.** STL decomposition. Identify holiday spikes via dummy regression.

**Output.** Decomposed components.

**Component.** Three-panel chart: trend / seasonal / residual.

**Money chart.** ★

**Pitfalls.** Don't seasonally adjust the headline number — show both adjusted and raw.

---

### `D_EC_09_price_elasticity`

**Objective.** Estimate elasticity per SKU or category.

**Inputs.** Price + units sold per SKU per period.

**Method.** Log-log regression with SKU fixed effects. Per-SKU elasticity.

**Output.** Per-SKU elasticity with CI.

**Component.** Ranked elasticity table.

**Money chart.** ★

**Pitfalls.** Endogeneity — promotions move price and quantity simultaneously. Use IV if a clean instrument exists; otherwise quote elasticity as an upper bound.

---

### `D_EC_10_cohort_revenue`

**Objective.** Show cohort cumulative revenue heatmap.

**Inputs.** Customer cohort + monthly revenue.

**Method.** Per cohort × months-since-acquisition: cumulative revenue per acquired customer.

**Output.** Cohort × age matrix.

**Component.** `pardusHeatmap`.

**Money chart.** ★★

**Pitfalls.** Compare cohorts at the same age, not the same calendar month.

---

# `D_SP` — Sports / Competitive

**Domain inflection.** Roster age cliff, Elo regime change, or playoff-probability transition. Exhibit A is usually Elo trajectory or win-probability curve.

---

### `D_SP_01_elo`

**Objective.** Compute Elo rating history per team / player.

**Inputs.** Match results (date, home, away, score).

**Method.** Standard Elo with K=20–32 (calibrate against historical accuracy). Optional: add home advantage.

**Output.** Per-entity Elo time series.

**Component.** Multi-line chart with current top-10 highlighted.

**Money chart.** ★★

**Pitfalls.** Elo is path-dependent — early-season ratings are unreliable.

---

### `D_SP_02_winprob_curve`

**Objective.** Map score-state → win probability.

**Inputs.** Play-by-play data with score and time remaining.

**Method.** Logistic regression of final win on (score_diff, time_remaining, possession). Or non-parametric via XGBoost.

**Output.** Win probability surface.

**Component.** Heatmap (time × score-diff) → win probability.

**Money chart.** ★★

**Pitfalls.** Doesn't generalize across rule changes — fit per era.

---

### `D_SP_03_age_pipeline`

**Objective.** Visualize roster age distribution; flag thin pipelines.

**Inputs.** Player ages per team-season.

**Method.** Per team: histogram of ages. Flag teams with median age >30 or <23.

**Output.** Per-team age summary.

**Component.** Pyramid plot or violin per team.

**Money chart.** ★

**Pitfalls.** Different positions have different age curves — analyze by position when possible.

---

### `D_SP_04_home_advantage`

**Objective.** Quantify home advantage; trend over time.

**Inputs.** Match results with home/away flag.

**Method.** Logistic regression with home dummy + Elo controls. Per-season point estimate of home effect.

**Output.** Home advantage time series.

**Component.** Line chart with significance bands.

**Money chart.** ★

**Pitfalls.** Home advantage shifted dramatically post-COVID empty-stadium periods — segment.

---

### `D_SP_05_clutch_metrics`

**Objective.** Identify players whose performance differs in high-leverage situations.

**Inputs.** Play-level data with leverage index.

**Method.** Per player: avg performance in high-leverage vs. low-leverage; bootstrap significance.

**Output.** Per-player clutch differential.

**Component.** Ranked table + bootstrap CI.

**Money chart.** ★

**Pitfalls.** High-leverage samples are small per player — large CIs.

---

### `D_SP_06_injury_load`

**Objective.** If injury data exists, correlate workload with injury risk.

**Inputs.** Player-game minutes/touches + injury events.

**Method.** Cox PH on workload as time-varying covariate.

**Output.** Hazard ratio of workload bins.

**Component.** Forest plot.

**Money chart.** ★★

**Pitfalls.** Confounding by player quality — control for skill level.

---

### `D_SP_07_player_similarity`

**Objective.** Find statistical comps for any player.

**Inputs.** Per-player career stats.

**Method.** Standardize per-position. Cosine similarity. Output top-10 nearest.

**Output.** Per-player comp list.

**Component.** Interactive table.

**Money chart.** ★

**Pitfalls.** Era effects — adjust for league averages per season.

---

### `D_SP_08_draft_value`

**Objective.** Quantify expected production by draft slot.

**Inputs.** Draft slot + career production metric.

**Method.** Smoothed expectation curve via local regression. Identify discount slots (negative residuals).

**Output.** Per-slot expected production curve + ranked steal/reach players.

**Component.** Curve + scatter overlay.

**Money chart.** ★★

**Pitfalls.** Selection bias — only drafted players contribute, undrafted comps missing.

---

# `D_GEN` — Generic Fallback

When no domain triggers, run this set. Any of these tasks can be promoted to the money chart depending on what the data reveals.

---

### `D_GEN_01_target_hunt`

**Objective.** Identify the most predictable column in the dataset.

**Inputs.** All columns.

**Method.** For each column as candidate target: fit a quick gradient-boosted model on remaining features; report CV R² (regression) or AUC (classification). Rank columns by predictability.

**Output.** Ranked target candidates with predictability scores.

**Component.** Ranked table.

**Money chart.** ★

**Pitfalls.** A perfectly predictable target is suspicious — usually leakage. Spot-check the top candidate manually.

---

### `D_GEN_02_predictability_audit`

**Objective.** For the top-3 candidate targets from `D_GEN_01`, report a full predictability profile.

**Inputs.** Outputs of `D_GEN_01`.

**Method.** For each target: distribution, top features by importance, sample predictions vs. actuals.

**Output.** Per-target audit.

**Component.** Multi-panel chart per target.

**Money chart.** ★★

**Pitfalls.** Don't ship without disclosing what the "target" actually means in business terms — `D_GEN` necessarily uses heuristic naming.

---

### `D_GEN_03_anomaly_audit`

**Objective.** Global outlier scan across all numeric columns.

**Inputs.** All numeric columns.

**Method.** Isolation forest in full-dimensional space + per-column IQR. Take union.

**Output.** Top-100 anomalies with explanation (which features deviate).

**Component.** UMAP scatter colored by anomaly score + ranked table.

**Money chart.** ★

**Pitfalls.** Anomalies in a generic dataset may be data errors, true outliers, or distinct sub-populations — flag without categorizing.

---

### `D_GEN_04_cluster_personas`

**Objective.** Identify and name natural clusters in the data.

**Inputs.** All columns (categorical one-hot encoded).

**Method.** k-means with k from `T06_clustering`. For each cluster, identify defining features (highest standardized mean differences). Generate qualitative cluster name from defining features.

**Output.** Per-cluster size, profile, name.

**Component.** Cluster cards with profile bars.

**Money chart.** ★★

**Pitfalls.** Cluster naming is the most interpretable artifact for non-technical readers — invest in good names.

---

### `D_GEN_05_temporal_drift`

**Objective.** If a time column exists, detect distribution shift over time.

**Inputs.** All numeric columns + time column.

**Method.** Split data into N=4 equal time windows. For each numeric feature: KS test between earliest and latest window. Flag features with p < 0.001.

**Output.** Per-feature drift flags.

**Component.** Ranked table + density-by-window for top-3 drifting features.

**Money chart.** ★

**Pitfalls.** With many features and many time bins, multiplicity is severe — Bonferroni hard.

---

### `D_GEN_06_segment_revenue`

**Objective.** If a monetary column exists, identify which segments concentrate revenue.

**Inputs.** Monetary column + categorical columns.

**Method.** For each categorical column: per-level sum / mean of monetary. Compute Gini coefficient of concentration.

**Output.** Per-categorical-column concentration metric.

**Component.** Ranked table + Pareto curve for the most concentrated dimension.

**Money chart.** ★★

**Pitfalls.** Many categoricals are too high-cardinality to be useful — limit to columns with ≤30 distinct values.

---

### `D_GEN_07_pareto_audit`

**Objective.** Find every "80/20" pattern in the data.

**Inputs.** All numeric columns + meaningful grouping columns.

**Method.** Per (group, numeric) pair: what fraction of total is in top 20% of group? Flag pairs >70%.

**Output.** Ranked Pareto findings.

**Component.** Ranked table + Pareto curve for top-3.

**Money chart.** ★

**Pitfalls.** Some Paretos are tautological (e.g., revenue concentration in top customers). Filter out the obvious ones.

---

# Cross-domain notes

## Money chart selection — synthesizer logic

Each task is tagged with star ratings. The synthesizer picks Exhibit A by:

1. Take all ★★★ tasks that ran successfully.
2. If only one, that's Exhibit A.
3. If multiple, prefer the one whose underlying finding is the most *non-linear* (steepest slope change in its rendered chart) — non-linearities make the most memorable billboards.
4. If still tied, prefer the chart that fits in a single panel without scrolling.

The selected Exhibit A's component call gets `moneyChart: true`.

## Domain-tie behavior

When two domains both trigger (e.g., a healthcare dataset with timestamps qualifies as both `D_HC_DX` and time-series analysis), run both task lists in full. The synthesizer interleaves chapters:

- Chapter 5 heatmap → from whichever domain's best heatmap won
- Chapter 6 threshold → from whichever domain's best curve won
- Other chapters split across domains as appropriate

Two parallel narratives are not a problem if the synthesizer weaves transitions ("Having seen the diagnostic threshold above, we now turn to how the cohort's lab values drifted across the same period…").

## When in doubt — run more, prune later

The marginal cost of an extra worker is small. The marginal cost of a missed insight is the entire report's credibility. If a task is borderline applicable, run it and let the synthesizer decide whether to include the result. Pardus over-produces and edits down.

---

# Self-check before dispatching workers

- [ ] At least one ★★★ task in the dispatch list (Exhibit A candidate)
- [ ] All universal pool tasks (`T01`–`T08`) included
- [ ] All conditional structural tasks evaluated (run if conditions met, skipped explicitly otherwise)
- [ ] Domain task list selected based on `profile.json` signals
- [ ] If two domains tied — both lists included
- [ ] If no domain — `D_GEN` list included
- [ ] Total task count appropriate for data scale (10–15 small / 30–50 medium / 60–100 large)
- [ ] Each task has a unique ID; no collisions

If any check fails, regenerate the task list. The orchestrator's job is to over-prepare. Workers cannot recover from missing tasks; the synthesizer cannot recover from missing data.

Now dispatch.
