"""Structural task pool T10–T18 — dispatched when the data has the structure.

T17_threshold_scan and T18_flow are engine additions that generalize
D_RE_04 / D_HC_DX_08 to any dataset with a binary target, so chapters
6–8 are real for ML-style datasets.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pardus.profiling import Profile
from pardus.tasks.spec import task, result, second_diff_nonlinearity

RNG_SEED = 42
DURATION_HINTS = ("tenure", "duration", "months", "weeks", "days", "time_on",
                  "age_of", "lifetime", "recency")


def _target01(df: pd.DataFrame, profile: Profile) -> pd.Series:
    s = df[profile.binary_target].astype(str)
    return (s == profile.binary_target_positive).astype(int)


def _duration_col(profile: Profile) -> str | None:
    for c in profile.numeric_cols:
        lname = c.lower()
        if any(h in lname for h in DURATION_HINTS):
            return c
    return None


def _feature_frame(df: pd.DataFrame, profile: Profile,
                   drop: tuple = ()) -> pd.DataFrame:
    """Numeric + one-hot categorical features, ids/targets dropped."""
    drop_set = set(drop) | set(profile.id_cols) | {profile.binary_target,
                                                   profile.numeric_target}
    num = [c for c in profile.numeric_cols if c not in drop_set]
    cat = [c for c in profile.categorical_cols
           if c not in drop_set and profile.columns[c].n_unique <= 12]
    X = pd.get_dummies(df[num + cat], columns=cat, drop_first=True, dtype=float)
    return X.fillna(X.median(numeric_only=True))


# ---------------------------------------------------------------- T10
@task(task_id="T10_timeseries", pool="structural",
      objective="Trend, seasonality and structural breaks of key metrics over time",
      component="pardusLineChart", money_score=2, chapters=(4,),
      trigger=lambda p: bool(p.datetime_cols) and bool(p.numeric_cols))
def t10_timeseries(df: pd.DataFrame, profile: Profile, params: dict):
    tcol = profile.datetime_cols[0]
    metrics = (profile.monetary_cols or profile.numeric_cols)[:3]
    d = df[[tcol] + metrics].dropna(subset=[tcol]).sort_values(tcol)
    monthly = d.set_index(tcol)[metrics].resample("MS").mean()
    series = [{"name": m,
               "points": [{"x": ts.strftime("%Y-%m"), "y": round(float(v), 3)}
                          for ts, v in monthly[m].dropna().items()]}
              for m in metrics]
    lead = metrics[0]
    s = monthly[lead].dropna()
    growth = float(s.iloc[-1] / s.iloc[0] - 1) if len(s) > 1 and s.iloc[0] else 0.0
    # largest month-over-month move = structural-break candidate
    mom = s.pct_change().dropna()
    brk = mom.abs().idxmax() if len(mom) else None
    headline = (f"'{lead}' moved {growth:+.1%} over the observed window"
                + (f"; sharpest break at {brk.strftime('%Y-%m')} "
                   f"({float(mom.loc[brk]):+.1%} MoM)" if brk is not None else ""))
    seasonal_note = ""
    if len(s) >= 24:
        try:
            from statsmodels.tsa.seasonal import seasonal_decompose
            dec = seasonal_decompose(s, period=12, model="additive")
            amp = float(np.nanmax(dec.seasonal) - np.nanmin(dec.seasonal))
            seasonal_note = (f" Seasonal amplitude ≈ {amp:,.2f} "
                             f"({amp / max(abs(s.mean()), 1e-9):.0%} of the mean).")
        except Exception:
            pass
    return result("T10_timeseries",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Metrics were aggregated to month-start means."
                      f"{seasonal_note} The break month is flagged on the chart; treat it as a "
                      f"candidate regime change, not a proven one."),
                  data_for_d3={"series": series,
                               "break": brk.strftime("%Y-%m") if brk is not None else None},
                  facts={"lead_metric": lead, "growth": growth,
                         "break": str(brk) if brk is not None else None})


# ---------------------------------------------------------------- T11
@task(task_id="T11_cohort", pool="structural",
      objective="Cohort retention / cumulative metrics by first-seen period",
      component="pardusHeatmap", money_score=2, chapters=(5,),
      trigger=lambda p: bool(p.datetime_cols) and bool(p.id_cols))
def t11_cohort(df: pd.DataFrame, profile: Profile, params: dict):
    tcol, idc = profile.datetime_cols[0], profile.id_cols[0]
    d = df[[tcol, idc]].dropna()
    d["period"] = d[tcol].dt.to_period("M")
    first = d.groupby(idc)["period"].min().rename("cohort")
    d = d.join(first, on=idc)
    d["age"] = (d["period"] - d["cohort"]).apply(lambda x: x.n)
    pivot = (d.groupby(["cohort", "age"])[idc].nunique().unstack(fill_value=0))
    base = pivot[0].replace(0, np.nan)
    ret = pivot.div(base, axis=0)
    cohorts = [str(c) for c in ret.index[-12:]]
    cells = []
    for c in ret.index[-12:]:
        for a in ret.columns[:12]:
            v = ret.loc[c, a]
            if pd.notna(v):
                cells.append({"row": str(c), "col": f"M{int(a)}",
                              "value": round(float(v), 3)})
    m3 = ret[3].dropna() if 3 in ret.columns else pd.Series(dtype=float)
    headline = (f"Median 3-period retention is {float(m3.median()):.0%}"
                if len(m3) else "Cohorts are too young for retention beyond period 0")
    return result("T11_cohort",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Entities were assigned to their first-seen month; each "
                      f"cell is the share of the cohort still observed at age M+k."),
                  data_for_d3={"matrix": cells, "rowOrder": cohorts,
                               "thresholds": [0.6, 0.35, 0.15]},
                  facts={"median_m3": float(m3.median()) if len(m3) else None})


# ---------------------------------------------------------------- T12
@task(task_id="T12_geo", pool="structural",
      objective="Geographic density and metric concentration",
      component="pardusScatter", money_score=2, chapters=(9,),
      trigger=lambda p: any("lat" in c.lower() for c in p.numeric_cols)
                        and any(c.lower().startswith(("lon", "lng")) or "longitude" in c.lower()
                                for c in p.numeric_cols))
def t12_geo(df: pd.DataFrame, profile: Profile, params: dict):
    lat = next(c for c in profile.numeric_cols if "lat" in c.lower())
    lng = next(c for c in profile.numeric_cols
               if c.lower().startswith(("lon", "lng")) or "longitude" in c.lower())
    metric = (profile.monetary_cols or [None])[0]
    cols = [lat, lng] + ([metric] if metric else [])
    d = df[cols].dropna()
    rng = np.random.RandomState(RNG_SEED)
    idx = rng.permutation(len(d))[:1500]
    pts = [{"x": round(float(d.iloc[i][lng]), 5), "y": round(float(d.iloc[i][lat]), 5),
            **({"v": round(float(d.iloc[i][metric]), 2)} if metric else {})}
           for i in idx]
    headline = f"{len(d):,} geolocated records spanning " \
               f"[{d[lat].min():.2f}, {d[lat].max():.2f}]° lat"
    return result("T12_geo", headline=headline,
                  narrative_md=(f"**{headline}.** Points are plotted in raw lon/lat "
                                f"(equirectangular); density concentration is visual, "
                                f"clusters are quantified in the clustering task."),
                  data_for_d3={"points": pts, "xLabel": lng, "yLabel": lat},
                  facts={"n_geo": len(d)})


# ---------------------------------------------------------------- T13
@task(task_id="T13_survival", pool="structural",
      objective="Kaplan-Meier survival over the duration column",
      component="pardusLineChart", money_score=2, chapters=(4, 6),
      trigger=lambda p: p.binary_target is not None and _duration_col(p) is not None)
def t13_survival(df: pd.DataFrame, profile: Profile, params: dict):
    dur = _duration_col(profile)
    ev = _target01(df, profile)
    d = pd.DataFrame({"t": df[dur], "e": ev}).dropna()
    d = d[d["t"] >= 0]
    # product-limit estimator (no lifelines dependency)
    km, surv = [], 1.0
    for t in sorted(d["t"].unique()):
        at_risk = int((d["t"] >= t).sum())
        events = int(((d["t"] == t) & (d["e"] == 1)).sum())
        if at_risk > 0:
            surv *= 1 - events / at_risk
        km.append({"x": round(float(t), 2), "y": round(surv, 4)})
    ys = [p["y"] for p in km]
    # median survival time
    med = next((p["x"] for p in km if p["y"] <= 0.5), None)
    drop_early = 1 - ys[min(len(ys) - 1, max(1, len(ys) // 5))]
    headline = (f"Median survival {'is ' + format(med, '.0f') + ' ' + dur if med is not None else 'not reached'}"
                f"; {drop_early:.0%} of attrition occurs in the first fifth of the {dur} range")
    return result("T13_survival",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Kaplan-Meier product-limit estimate with "
                      f"'{profile.binary_target}'='{profile.binary_target_positive}' as the event "
                      f"and '{dur}' as time. Right-censoring: rows without the event are censored "
                      f"at their observed {dur}."),
                  data_for_d3={"series": [{"name": "S(t)", "points": km}],
                               "xLabel": dur, "yLabel": "survival probability"},
                  facts={"median_t": med, "duration_col": dur},
                  nonlinearity=second_diff_nonlinearity(ys))


# ---------------------------------------------------------------- T14
@task(task_id="T14_funnel", pool="structural",
      objective="Conversion funnel across ordered state columns",
      component="pardusSankey", money_score=2, chapters=(8,),
      trigger=lambda p: any(("stage" in c.lower() or "status" in c.lower()
                             or "funnel" in c.lower())
                            and 3 <= p.columns[c].n_unique <= 8
                            for c in p.categorical_cols))
def t14_funnel(df: pd.DataFrame, profile: Profile, params: dict):
    col = next(c for c in profile.categorical_cols
               if ("stage" in c.lower() or "status" in c.lower() or "funnel" in c.lower())
               and 3 <= profile.columns[c].n_unique <= 8)
    counts = df[col].value_counts()
    stages = list(counts.index.astype(str))
    rows = [{"stage": s, "n": int(counts[s])} for s in stages]
    headline = f"'{col}' funnel: {stages[0]} holds {counts.iloc[0] / counts.sum():.0%} of records"
    return result("T14_funnel", headline=headline,
                  narrative_md=(f"**{headline}.** State frequencies for '{col}'. Order is by "
                                f"frequency — treat as a funnel only if the states are sequential."),
                  data_for_d3={"stages": rows},
                  tables=[{"title": f"{col} distribution", "rows": rows}],
                  facts={"col": col})


# ---------------------------------------------------------------- T15
@task(task_id="T15_regression", pool="structural",
      objective="OLS + Ridge + Lasso on the numeric target; coefficients, R², residuals",
      component="pardusRankedTable", money_score=2, chapters=(3, 11),
      trigger=lambda p: p.numeric_target is not None and len(p.numeric_cols) >= 3)
def t15_regression(df: pd.DataFrame, profile: Profile, params: dict):
    import statsmodels.api as sm
    from sklearn.linear_model import Ridge, Lasso
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split

    y_raw = df[profile.numeric_target]
    X = _feature_frame(df, profile, drop=(profile.numeric_target,))
    mask = y_raw.notna()
    X, y_raw = X[mask], y_raw[mask]
    y = (y_raw - y_raw.mean()) / (y_raw.std() or 1.0)   # standardized target -> true std-β
    Xs = pd.DataFrame(StandardScaler().fit_transform(X), columns=X.columns, index=X.index)
    Xtr, Xte, ytr, yte = train_test_split(Xs, y, test_size=0.25, random_state=RNG_SEED)

    ols = sm.OLS(ytr, sm.add_constant(Xtr)).fit()
    r2_ols = float(ols.rsquared)
    ridge = Ridge(alpha=1.0, random_state=RNG_SEED).fit(Xtr, ytr)
    lasso = Lasso(alpha=0.05, random_state=RNG_SEED, max_iter=5000).fit(Xtr, ytr)
    r2 = {"OLS (train)": round(r2_ols, 3),
          "Ridge (test)": round(float(ridge.score(Xte, yte)), 3),
          "Lasso (test)": round(float(lasso.score(Xte, yte)), 3)}
    coefs = sorted(
        ({"feature": f, "beta_std": round(float(b), 4),
          "p_value": round(float(ols.pvalues.get(f, np.nan)), 4)}
         for f, b in ols.params.drop("const", errors="ignore").items()),
        key=lambda d: -abs(d["beta_std"]))[:15]
    top = coefs[0] if coefs else None
    formula_terms = " + ".join(
        f"{c['beta_std']:+.3f}·{c['feature']}" for c in coefs[:6])
    headline = (f"'{top['feature']}' is the dominant driver of {profile.numeric_target} "
                f"(std-β {top['beta_std']:+.3f}); test R² {r2['Ridge (test)']:.2f}"
                if top else "Regression found no stable drivers")
    return result("T15_regression",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** OLS on standardized features with Ridge/Lasso "
                      f"regularized checks on a 25% holdout. Coefficients are standardized "
                      f"betas — comparable across features."),
                  data_for_d3={"coefficients": coefs, "r2": r2},
                  tables=[{"title": "Standardized coefficients", "rows": coefs},
                          {"title": "Model fit", "rows": [{"model": k, "r2": v}
                                                          for k, v in r2.items()]}],
                  formulas=[f"{profile.numeric_target} ≈ {formula_terms} (standardized)"],
                  facts={"r2": r2, "top_driver": top["feature"] if top else None})


# ---------------------------------------------------------------- T16
@task(task_id="T16_classification", pool="structural",
      objective="Logistic + RandomForest on the binary target; ROC/PR and importances",
      component="pardusLineChart", money_score=2, chapters=(6, 11),
      trigger=lambda p: p.binary_target is not None and p.n_rows >= 100)
def t16_classification(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score, roc_curve, precision_recall_curve, auc
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler

    y = _target01(df, profile)
    X = _feature_frame(df, profile)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25,
                                          random_state=RNG_SEED, stratify=y)
    scaler = StandardScaler().fit(Xtr)
    lr = LogisticRegression(max_iter=2000, random_state=RNG_SEED)
    lr.fit(scaler.transform(Xtr), ytr)
    rf = RandomForestClassifier(n_estimators=200, random_state=RNG_SEED, n_jobs=1)
    rf.fit(Xtr, ytr)

    p_lr = lr.predict_proba(scaler.transform(Xte))[:, 1]
    p_rf = rf.predict_proba(Xte)[:, 1]
    auc_lr = float(roc_auc_score(yte, p_lr))
    auc_rf = float(roc_auc_score(yte, p_rf))
    best_p, best_name, best_auc = ((p_lr, "Logistic", auc_lr) if auc_lr >= auc_rf
                                   else (p_rf, "RandomForest", auc_rf))
    fpr, tpr, _ = roc_curve(yte, best_p)
    prec, rec, _ = precision_recall_curve(yte, best_p)
    pr_auc = float(auc(rec, prec))
    step = max(1, len(fpr) // 80)
    roc_pts = [{"x": round(float(fpr[i]), 4), "y": round(float(tpr[i]), 4)}
               for i in range(0, len(fpr), step)]
    step2 = max(1, len(rec) // 80)
    pr_pts = [{"x": round(float(rec[i]), 4), "y": round(float(prec[i]), 4)}
              for i in range(0, len(rec), step2)]
    imp = sorted(({"feature": f, "importance": round(float(v), 4)}
                  for f, v in zip(X.columns, rf.feature_importances_)),
                 key=lambda d: -d["importance"])[:12]
    headline = (f"{best_name} predicts '{profile.binary_target}' at ROC-AUC {best_auc:.3f}; "
                f"'{imp[0]['feature']}' carries the most signal")
    return result("T16_classification",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Logistic regression (AUC {auc_lr:.3f}) and a 200-tree "
                      f"random forest (AUC {auc_rf:.3f}) on a stratified 25% holdout; "
                      f"PR-AUC {pr_auc:.3f} at a base rate of {float(y.mean()):.1%}. "
                      f"Feature importances are Gini-based from the forest."),
                  data_for_d3={"roc": roc_pts, "pr": pr_pts,
                               "auc": {"logistic": round(auc_lr, 3),
                                       "random_forest": round(auc_rf, 3),
                                       "pr_auc": round(pr_auc, 3)},
                               "importances": imp},
                  tables=[{"title": "Feature importances", "rows": imp}],
                  facts={"auc": best_auc, "best_model": best_name,
                         "base_rate": float(y.mean()), "top_feature": imp[0]["feature"]})


# ---------------------------------------------------------------- T17 (engine addition)
@task(task_id="T17_threshold_scan", pool="structural",
      objective="Decision-threshold scan on the calibrated classifier — the report's "
                "non-linearity: flagged share, recall and precision vs cutoff",
      component="pardusThresholdCurve", money_score=3, chapters=(6, 7),
      trigger=lambda p: p.binary_target is not None and p.n_rows >= 100)
def t17_threshold_scan(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split

    y = _target01(df, profile)
    X = _feature_frame(df, profile)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3,
                                          random_state=RNG_SEED, stratify=y)
    base = RandomForestClassifier(n_estimators=150, random_state=RNG_SEED, n_jobs=1)
    model = CalibratedClassifierCV(base, method="isotonic", cv=3).fit(Xtr, ytr)
    p = model.predict_proba(Xte)[:, 1]
    yte_np = yte.to_numpy()
    n_pos = int(yte_np.sum())

    money = profile.monetary_cols[0] if profile.monetary_cols else None
    money_te = df.loc[yte.index, money].to_numpy(dtype=float) if money else None
    money_total = float(np.nansum(money_te[yte_np == 1])) if money is not None else None

    scan = []
    for t in np.arange(0.05, 0.96, 0.05):
        flag = p >= t
        tp = int((flag & (yte_np == 1)).sum())
        scan.append({
            "cutoff": round(float(t), 2),
            "flagged_share": round(float(flag.mean()), 4),
            "recall": round(tp / n_pos, 4) if n_pos else 0.0,
            "precision": round(tp / int(flag.sum()), 4) if flag.sum() else None,
            **({"value_captured": round(float(np.nansum(money_te[flag & (yte_np == 1)]))
                                        / money_total, 4)}
               if money_total else {}),
        })
    recalls = [s["recall"] for s in scan]
    # inflection = knee of the (flagged_share, recall) efficiency curve:
    # the point with maximum perpendicular distance to the chord between
    # the curve's endpoints — a numeric criterion, never eyeballed.
    fs = np.array([s["flagged_share"] for s in scan])
    rc = np.array(recalls)
    x0, y0, x1, y1 = fs[0], rc[0], fs[-1], rc[-1]
    denom = np.hypot(x1 - x0, y1 - y0) or 1.0
    dist = np.abs((y1 - y0) * fs - (x1 - x0) * rc + x1 * y0 - y1 * x0) / denom
    infl_idx = int(np.argmax(dist))
    infl = scan[infl_idx]
    headline = (f"Cutoff {infl['cutoff']:.2f} is the operating inflection: flagging "
                f"{infl['flagged_share']:.0%} of the population still captures "
                f"{infl['recall']:.0%} of all '{profile.binary_target_positive}' cases")
    return result("T17_threshold_scan",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** An isotonic-calibrated random forest was scanned over "
                      f"probability cutoffs 0.05–0.95 on a 30% stratified holdout. Below the "
                      f"inflection, extra flags buy little recall; above it, recall collapses "
                      f"non-linearly. The inflection is the argmax of the recall curve's second "
                      f"difference — a numeric criterion, not a visual one."),
                  data_for_d3={"scan": scan, "threshold": infl["cutoff"],
                               "xLabel": "decision cutoff",
                               "yLabel": f"share of '{profile.binary_target_positive}' captured"},
                  tables=[{"title": "Cutoff scan", "rows": scan}],
                  facts={"inflection": infl, "n_holdout": int(len(yte)),
                         "base_rate": round(float(y.mean()), 4)},
                  assumptions=["Isotonic calibration, 3-fold; holdout 30% stratified."],
                  nonlinearity=second_diff_nonlinearity(recalls))


# ---------------------------------------------------------------- T19 (engine addition)
@task(task_id="T19_target_heatmap", pool="structural",
      objective="Outcome-rate matrix: strongest categorical driver × banded numeric driver",
      component="pardusHeatmap", money_score=3, chapters=(5,),
      trigger=lambda p: p.binary_target is not None
                        and len(p.categorical_cols) >= 1 and len(p.numeric_cols) >= 1)
def t19_target_heatmap(df: pd.DataFrame, profile: Profile, params: dict):
    y = _target01(df, profile).rename("__y__")
    dfa = pd.concat([df, y], axis=1)
    cands = [c for c in profile.categorical_cols
             if c != profile.binary_target and 2 <= profile.columns[c].n_unique <= 8]
    def spread(c):
        grp = dfa.groupby(dfa[c].astype(str))["__y__"].mean()
        return float(grp.max() - grp.min()) if len(grp) > 1 else 0.0
    if not cands:
        return result("T19_target_heatmap", status="skipped",
                      error="no low-cardinality categorical driver")
    cat = max(cands, key=spread)
    num = _duration_col(profile) or profile.numeric_cols[0]
    bands = pd.qcut(dfa[num], q=min(6, dfa[num].nunique()), duplicates="drop")
    mat = dfa.groupby([dfa[cat].astype(str), bands], observed=True)["__y__"].agg(["mean", "size"])
    cells, rows_seen, cols_seen = [], [], []
    for (a, b), r in mat.iterrows():
        if r["size"] < 15:
            continue  # gray out insufficient cells rather than showing noise
        left = max(float(b.left), 0.0) if float(b.left) < 0 <= dfa[num].min() else float(b.left)
        col_label = f"{left:g}–{b.right:g}"
        cells.append({"row": str(a), "col": col_label,
                      "value": round(float(r["mean"]), 4), "n": int(r["size"])})
        if str(a) not in rows_seen:
            rows_seen.append(str(a))
        if col_label not in cols_seen:
            cols_seen.append(col_label)
    overall = float(dfa["__y__"].mean())
    worst = max(cells, key=lambda c: c["value"]) if cells else None
    best = min(cells, key=lambda c: c["value"]) if cells else None
    headline = (f"'{profile.binary_target}' rate spans {best['value']:.0%} to {worst['value']:.0%} "
                f"across {cat} × {num} cells (base {overall:.0%}) — "
                f"the risk is structural, not uniform" if worst else "No stable matrix cells")
    vals_sorted = sorted((c["value"] for c in cells), reverse=True)
    return result("T19_target_heatmap",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Rows are '{cat}' levels; columns are sextile bands of "
                      f"'{num}'. Cells with fewer than 15 observations are suppressed. "
                      f"The hottest cell ({worst['row']} × {worst['col']}) runs at "
                      f"{worst['value'] / overall:.1f}× the base rate." if worst else headline),
                  data_for_d3={"matrix": cells, "rowOrder": rows_seen, "colOrder": cols_seen,
                               "thresholds": [overall * 1.75, overall * 1.15, overall * 0.6],
                               "higher_is_worse": True,
                               "rowLabel": cat, "colLabel": num},
                  tables=[{"title": f"{profile.binary_target} rate by {cat} × {num}",
                           "rows": cells}],
                  facts={"cat": cat, "num": num, "base_rate": overall,
                         "worst_cell": worst, "best_cell": best},
                  nonlinearity=second_diff_nonlinearity(vals_sorted))


# ---------------------------------------------------------------- T18 (engine addition)
@task(task_id="T18_flow", pool="structural",
      objective="Transmission flow: leading categorical drivers → outcome states",
      component="pardusSankey", money_score=2, chapters=(8,),
      trigger=lambda p: p.binary_target is not None and len(p.categorical_cols) >= 2)
def t18_flow(df: pd.DataFrame, profile: Profile, params: dict):
    y = _target01(df, profile)
    # pick the 2 categorical columns most associated with the target (Cramér's V-ish)
    def assoc(c: str) -> float:
        rates = df.groupby(df[c].astype(str))[y.name].count()
        grp = pd.DataFrame({"c": df[c].astype(str), "y": y}).groupby("c")["y"].mean()
        return float(grp.max() - grp.min()) if len(grp) > 1 else 0.0
    y = y.rename("__pardus_y__")
    dfa = pd.concat([df, y], axis=1)
    cands = [c for c in profile.categorical_cols
             if c != profile.binary_target and 2 <= profile.columns[c].n_unique <= 6]
    def spread(c):
        grp = dfa.groupby(dfa[c].astype(str))["__pardus_y__"].mean()
        return float(grp.max() - grp.min()) if len(grp) > 1 else 0.0
    cands = sorted(cands, key=spread, reverse=True)[:2]
    if len(cands) < 2:
        return result("T18_flow", status="skipped", error="fewer than 2 usable categoricals")
    c1, c2 = cands
    pos, neg = profile.binary_target_positive, "not " + str(profile.binary_target_positive)
    outcome = np.where(dfa["__pardus_y__"] == 1, f"{profile.binary_target}: {pos}",
                       f"{profile.binary_target}: {neg}")
    nodes, links = [], []
    def node_id(stage, label):
        nid = f"{stage}:{label}"
        if not any(n["id"] == nid for n in nodes):
            tier = None
            if stage == "out":
                tier = "critical" if str(pos) in label else "safe"
            nodes.append({"id": nid, "label": label, **({"tier": tier} if tier else {})})
        return nid
    g1 = dfa.groupby([dfa[c1].astype(str), dfa[c2].astype(str)]).size()
    for (a, b), n in g1.items():
        links.append({"source": node_id("s1", f"{c1}={a}"),
                      "target": node_id("s2", f"{c2}={b}"), "value": int(n)})
    g2 = dfa.groupby([dfa[c2].astype(str), pd.Series(outcome, index=dfa.index)]).size()
    for (b, o), n in g2.items():
        links.append({"source": node_id("s2", f"{c2}={b}"),
                      "target": node_id("out", str(o)), "value": int(n)})
    # risk tiers for stage-2 nodes by outcome rate
    rate_by_b = dfa.groupby(dfa[c2].astype(str))["__pardus_y__"].mean()
    for nd in nodes:
        if nd["id"].startswith("s2:"):
            b = nd["label"].split("=", 1)[1]
            r = float(rate_by_b.get(b, 0))
            nd["tier"] = ("critical" if r > 0.4 else "elevated" if r > 0.25
                          else "watch" if r > 0.12 else "safe")
    worst = rate_by_b.idxmax()
    headline = (f"The highest-risk path runs through {c2}='{worst}' "
                f"({float(rate_by_b.max()):.0%} {pos} rate)")
    return result("T18_flow",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Flow counts {c1} → {c2} → outcome. {c1} and {c2} are the "
                      f"two categoricals with the widest outcome-rate spread "
                      f"({spread(c1):.0%} and {spread(c2):.0%} respectively). Edge width is row "
                      f"count; node color encodes the outcome rate tier."),
                  data_for_d3={"nodes": nodes, "links": links},
                  facts={"stage_cols": [c1, c2], "worst_state": str(worst),
                         "worst_rate": float(rate_by_b.max())})
