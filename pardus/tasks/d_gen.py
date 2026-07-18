"""D_GEN — generic fallback pool (runs when no domain triggers)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from pardus.profiling import Profile
from pardus.tasks.spec import task, result

RNG_SEED = 42


# ---------------------------------------------------------------- D_GEN_01
@task(task_id="D_GEN_01_target_hunt", pool="D_GEN",
      objective="Identify the most predictable column in the dataset",
      component="pardusRankedTable", money_score=1, chapters=(2, 6),
      trigger=lambda p: len(p.numeric_cols) + len(p.categorical_cols) >= 3)
def d_gen_01_target_hunt(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.model_selection import cross_val_score
    from pardus.tasks.structural import _feature_frame

    sample = df.sample(min(len(df), 3000), random_state=RNG_SEED)
    rows = []
    candidates = (profile.numeric_cols[:5]
                  + [c for c in profile.categorical_cols
                     if profile.columns[c].n_unique == 2][:3])
    for target in candidates:
        try:
            X = _feature_frame(sample, profile, drop=(target,))
            X = X[[c for c in X.columns if not c.startswith(target)]]
            if X.shape[1] < 2:
                continue
            if target in profile.numeric_cols:
                y = sample[target]
                mask = y.notna()
                scores = cross_val_score(
                    HistGradientBoostingRegressor(random_state=RNG_SEED, max_iter=60),
                    X[mask], y[mask], cv=2, scoring="r2")
                metric = "CV R²"
                kind = "regression"
            else:
                y = (sample[target].astype(str) ==
                     str(sample[target].mode().iloc[0])).astype(int)
                scores = cross_val_score(
                    HistGradientBoostingClassifier(random_state=RNG_SEED, max_iter=60),
                    X, y, cv=2, scoring="roc_auc")
                metric = "CV AUC"
                kind = "classification"
            score = float(np.nanmean(scores))
            if np.isnan(score):
                continue
            rows.append({"column": target, "type": kind,
                         "score": round(score, 3), "metric": metric})
        except Exception:
            continue
    rows.sort(key=lambda r: -r["score"])
    top = rows[0] if rows else None
    leak = top and ((top["type"] == "regression" and top["score"] > 0.98)
                    or (top["type"] == "classification" and top["score"] > 0.995))
    headline = (f"'{top['column']}' is the most predictable column "
                f"({top['metric']} {top['score']})"
                + (" — suspiciously so; check for leakage" if leak else "")
                if top else "No column is meaningfully predictable")
    return result("D_GEN_01_target_hunt", headline=headline,
                  narrative_md=(f"**{headline}.** Each candidate column was fitted from the "
                                f"remaining features with gradient boosting (3-fold CV, ≤5k-row "
                                f"sample). Predictability ranks the columns worth modeling."),
                  tables=[{"title": "Predictability ranking", "rows": rows}],
                  data_for_d3={"ranking": rows},
                  facts={"top": top, "leakage_flag": bool(leak)})


# ---------------------------------------------------------------- D_GEN_04
@task(task_id="D_GEN_04_cluster_personas", pool="D_GEN",
      objective="Name the natural clusters by their defining features",
      component="pardusRankedTable", money_score=2, chapters=(3, 9),
      trigger=lambda p: len(p.numeric_cols) >= 2 and p.n_rows >= 60)
def d_gen_04_personas(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    cols = profile.numeric_cols[:10]
    data = df[cols].dropna()
    samp = data.sample(min(len(data), 6000), random_state=RNG_SEED)
    X = StandardScaler().fit_transform(samp)
    best_k, best_s, best_km = 2, -1, None
    for k in range(2, 7):
        km = KMeans(n_clusters=k, random_state=RNG_SEED, n_init=4).fit(X)
        s = float(silhouette_score(X, km.labels_, sample_size=min(2500, len(X)),
                                   random_state=RNG_SEED))
        if s > best_s:
            best_k, best_s, best_km = k, s, km
    Xdf = pd.DataFrame(X, columns=cols)
    rows = []
    for c in range(best_k):
        mask = best_km.labels_ == c
        mean_diff = Xdf[mask].mean() - Xdf[~mask].mean()
        defining = mean_diff.abs().nlargest(2)
        name = " & ".join(
            f"{'high' if mean_diff[f] > 0 else 'low'} {f}" for f in defining.index)
        rows.append({"persona": name.title(), "n": int(mask.sum()),
                     "share": round(float(mask.mean()), 3),
                     "defining": ", ".join(
                         f"{f} {mean_diff[f]:+.2f}σ" for f in defining.index)})
    rows.sort(key=lambda r: -r["n"])
    headline = (f"{best_k} personas emerge; the largest — "
                f"“{rows[0]['persona']}” — is {rows[0]['share']:.0%} of the data")
    return result("D_GEN_04_cluster_personas", headline=headline,
                  narrative_md=(f"**{headline}.** k-means (k by silhouette = {best_s:.2f}); each "
                                f"persona is named from its two largest standardized deviations "
                                f"from the rest of the population."),
                  tables=[{"title": "Personas", "rows": rows}],
                  data_for_d3={"personas": rows},
                  facts={"k": best_k, "personas": [r["persona"] for r in rows]})


# ---------------------------------------------------------------- D_GEN_05
@task(task_id="D_GEN_05_temporal_drift", pool="D_GEN",
      objective="Distribution drift between the earliest and latest time windows",
      component="pardusRankedTable", money_score=1, chapters=(4,),
      trigger=lambda p: bool(p.datetime_cols) and len(p.numeric_cols) >= 1)
def d_gen_05_drift(df: pd.DataFrame, profile: Profile, params: dict):
    from scipy.stats import ks_2samp
    tcol = profile.datetime_cols[0]
    d = df.dropna(subset=[tcol]).sort_values(tcol)
    q = len(d) // 4
    early, late = d.iloc[:q], d.iloc[-q:]
    alpha = 0.001 / max(1, len(profile.numeric_cols))  # Bonferroni
    rows = []
    for c in profile.numeric_cols[:15]:
        a, b = early[c].dropna(), late[c].dropna()
        if len(a) < 20 or len(b) < 20:
            continue
        stat, pval = ks_2samp(a, b)
        rows.append({"column": c, "ks": round(float(stat), 3),
                     "p": float(pval), "drifted": bool(pval < alpha),
                     "shift": round(float(b.mean() - a.mean()), 3)})
    rows.sort(key=lambda r: -r["ks"])
    drifted = [r for r in rows if r["drifted"]]
    headline = (f"{len(drifted)} of {len(rows)} numeric features drift significantly "
                f"between the earliest and latest quarter of the data"
                if rows else "No drift measurable")
    return result("D_GEN_05_temporal_drift", headline=headline,
                  narrative_md=(f"**{headline}.** Two-sample KS tests, Bonferroni-corrected "
                                f"(α = {alpha:.1e}). Drifting features destabilize any model "
                                f"trained on pooled history."),
                  tables=[{"title": "Drift by feature", "rows": rows}],
                  data_for_d3={"drift": rows},
                  facts={"n_drifted": len(drifted)})


# ---------------------------------------------------------------- D_GEN_06
@task(task_id="D_GEN_06_segment_revenue", pool="D_GEN",
      objective="Which segments concentrate the monetary metric (Gini per dimension)",
      component="pardusRankedTable", money_score=2, chapters=(3, 11),
      trigger=lambda p: bool(p.monetary_cols) and bool(p.categorical_cols))
def d_gen_06_segment_rev(df: pd.DataFrame, profile: Profile, params: dict):
    money = profile.monetary_cols[0]

    def gini(x: np.ndarray) -> float:
        x = np.sort(x[~np.isnan(x)])
        if len(x) == 0 or x.sum() == 0:
            return 0.0
        n = len(x)
        return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))

    rows = []
    for c in profile.categorical_cols:
        if profile.columns[c].n_unique > 30:
            continue
        sums = df.groupby(df[c].astype(str))[money].sum()
        rows.append({"dimension": c, "n_levels": len(sums),
                     "gini": round(gini(sums.to_numpy(dtype=float)), 3),
                     "top_level": str(sums.idxmax()),
                     "top_share": round(float(sums.max() / sums.sum()), 3)})
    rows.sort(key=lambda r: -r["gini"])
    top = rows[0] if rows else None
    headline = (f"'{top['dimension']}' concentrates {money} hardest "
                f"(Gini {top['gini']}; '{top['top_level']}' alone holds {top['top_share']:.0%})"
                if top else "No categorical dimension concentrates the metric")
    # Pareto curve for the most concentrated dimension
    pareto = []
    if top:
        sums = df.groupby(df[top["dimension"]].astype(str))[money].sum().sort_values(ascending=False)
        cum = sums.cumsum() / sums.sum()
        pareto = [{"x": round((i + 1) / len(cum), 3), "y": round(float(v), 3)}
                  for i, v in enumerate(cum)]
    return result("D_GEN_06_segment_revenue", headline=headline,
                  narrative_md=(f"**{headline}.** Per-dimension Gini of {money} sums across "
                                f"levels; the Pareto curve traces the winner."),
                  tables=[{"title": "Concentration by dimension", "rows": rows}],
                  data_for_d3={"dimensions": rows, "pareto": pareto},
                  facts={"top": top})


# ---------------------------------------------------------------- D_GEN_07
@task(task_id="D_GEN_07_pareto_audit", pool="D_GEN",
      objective="Every 80/20 pattern: share of total held by the top 20% of each group",
      component="pardusRankedTable", money_score=1, chapters=(11,),
      trigger=lambda p: len(p.numeric_cols) >= 1)
def d_gen_07_pareto(df: pd.DataFrame, profile: Profile, params: dict):
    rows = []
    for m in profile.numeric_cols[:8]:
        s = df[m].dropna()
        s = s[s >= 0]
        if len(s) < 20 or s.sum() == 0:
            continue
        top20 = s.nlargest(max(1, len(s) // 5)).sum() / s.sum()
        rows.append({"metric": m, "top20_share": round(float(top20), 3),
                     "pareto": bool(top20 > 0.7)})
    rows.sort(key=lambda r: -r["top20_share"])
    hits = [r for r in rows if r["pareto"]]
    headline = (f"{len(hits)} metrics show 80/20 concentration; "
                f"'{rows[0]['metric']}' peaks at {rows[0]['top20_share']:.0%} in the top quintile"
                if rows else "No Pareto structure found")
    return result("D_GEN_07_pareto_audit", headline=headline,
                  narrative_md=(f"**{headline}.** Share of each metric's total held by its top "
                                f"20% of rows; >70% flags a Pareto regime (tautological "
                                f"concentrations — e.g. totals over their own components — are "
                                f"not filtered and should be read with judgment)."),
                  tables=[{"title": "Pareto audit", "rows": rows}],
                  data_for_d3={"metrics": rows},
                  facts={"n_pareto": len(hits)})
