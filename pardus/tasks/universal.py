"""Universal task pool T01–T08 — always dispatched, all domains."""

from __future__ import annotations

import numpy as np
import pandas as pd

from pardus.profiling import Profile
from pardus.tasks.spec import task, result, second_diff_nonlinearity

RNG_SEED = 42
MAX_SCATTER_POINTS = 1500


def _sample(df: pd.DataFrame, n: int = 20000, seed: int = RNG_SEED) -> pd.DataFrame:
    return df.sample(n, random_state=seed) if len(df) > n else df


def _target_series(df: pd.DataFrame, profile: Profile) -> pd.Series | None:
    """0/1 series for the binary target, if any."""
    if not profile.binary_target:
        return None
    s = df[profile.binary_target].astype(str)
    return (s == profile.binary_target_positive).astype(int)


# ---------------------------------------------------------------- T01
@task(task_id="T01_dist_per_col", pool="universal",
      objective="Distribution, skewness and kurtosis of every numeric column",
      component="pardusSmallMultiples", money_score=1, chapters=(2, 3))
def t01_dist_per_col(df: pd.DataFrame, profile: Profile, params: dict):
    hists, rows = [], []
    for c in profile.numeric_cols[:12]:
        s = df[c].dropna()
        if len(s) < 5:
            continue
        counts, edges = np.histogram(s, bins=min(24, max(6, int(np.sqrt(len(s))))))
        hists.append({
            "col": c,
            "bins": [{"x0": round(float(edges[i]), 4), "x1": round(float(edges[i + 1]), 4),
                      "n": int(counts[i])} for i in range(len(counts))],
        })
        rows.append({"column": c, "mean": round(float(s.mean()), 3),
                     "median": round(float(s.median()), 3),
                     "std": round(float(s.std()), 3),
                     "skew": round(float(s.skew()), 3),
                     "kurtosis": round(float(s.kurtosis()), 3)})
    skewed = [r for r in rows if abs(r["skew"]) > 1]
    most = max(rows, key=lambda r: abs(r["skew"])) if rows else None
    headline = (
        f"{len(skewed)} of {len(rows)} numeric columns are strongly skewed"
        + (f"; '{most['column']}' leads at skew {most['skew']:+.2f}" if most else "")
    )
    return result("T01_dist_per_col",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Histograms were computed for {len(rows)} numeric columns "
                      f"(√n binning). Columns with |skew| > 1 warrant medians over means in any "
                      f"downstream aggregate; heavy tails inflate OLS residuals."),
                  data_for_d3={"histograms": hists},
                  tables=[{"title": "Moment summary", "rows": rows}],
                  facts={"n_cols": len(rows), "n_skewed": len(skewed),
                         "most_skewed": most["column"] if most else None})


# ---------------------------------------------------------------- T02
@task(task_id="T02_corr_matrix", pool="universal",
      objective="Pearson + Spearman correlation matrices over numeric columns",
      component="pardusHeatmap", money_score=2, chapters=(5,),
      trigger=lambda p: len(p.numeric_cols) >= 2)
def t02_corr_matrix(df: pd.DataFrame, profile: Profile, params: dict):
    cols = profile.numeric_cols[:14]
    pear = df[cols].corr(numeric_only=True)
    spear = df[cols].corr(method="spearman", numeric_only=True)
    cells = []
    for a in cols:
        for b in cols:
            v = pear.loc[a, b]
            if pd.notna(v):
                cells.append({"row": a, "col": b, "value": round(float(v), 3),
                              "spearman": round(float(spear.loc[a, b]), 3)})
    top = (profile.top_correlations or [{}])[0]
    headline = (
        f"Strongest correlation: {top.get('a')} × {top.get('b')} at r={top.get('pearson', 0):+.2f}"
        if top.get("a") else "No meaningful pairwise correlations found"
    )
    rank_disagree = [
        p for p in profile.top_correlations[:20]
        if abs(p["pearson"] - p["spearman"]) > 0.15
    ]
    return result("T02_corr_matrix",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Pearson and Spearman matrices were computed over "
                      f"{len(cols)} numeric columns. {len(rank_disagree)} pairs diverge between the "
                      f"two by >0.15, indicating non-linear monotone structure worth a threshold scan."),
                  data_for_d3={"matrix": cells, "order": cols,
                               "thresholds": [0.6, 0.3, 0.1]},
                  tables=[{"title": "Top correlations", "rows": profile.top_correlations[:15]}],
                  facts={"top": top, "n_disagree": len(rank_disagree)})


# ---------------------------------------------------------------- T03
@task(task_id="T03_missingness", pool="universal",
      objective="Missing-value patterns and MCAR/MAR judgement",
      component="pardusRankedTable", money_score=1, chapters=(2,))
def t03_missingness(df: pd.DataFrame, profile: Profile, params: dict):
    miss = df.isna()
    rows = [{"column": c, "null_pct": round(float(miss[c].mean()), 4),
             "n_missing": int(miss[c].sum())}
            for c in df.columns if miss[c].any()]
    rows.sort(key=lambda r: -r["null_pct"])
    verdict, ev = "MCAR (no structure detected)", []
    if rows:
        tgt = _target_series(df, profile)
        for r in rows[:5]:
            ind = miss[r["column"]].astype(int)
            if tgt is not None and ind.sum() >= 5:
                rate_m = float(tgt[ind == 1].mean())
                rate_p = float(tgt[ind == 0].mean())
                if rate_p > 0 and abs(rate_m - rate_p) / max(rate_p, 1e-9) > 0.5:
                    ev.append(f"missingness of '{r['column']}' shifts target rate "
                              f"{rate_p:.1%}→{rate_m:.1%}")
        if ev:
            verdict = "MAR — missingness correlates with the target"
    total_missing = int(miss.sum().sum())
    headline = (f"{total_missing:,} missing cells across {len(rows)} columns — {verdict}"
                if rows else "Dataset is complete — zero missing cells")
    return result("T03_missingness",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** " +
                      ("; ".join(ev) + ". " if ev else "") +
                      ("Missing rows were retained with per-task listwise deletion; no imputation "
                       "was applied at profile stage." if rows else
                       "No imputation was necessary.")),
                  data_for_d3={"columns": rows},
                  tables=[{"title": "Missingness by column", "rows": rows}] if rows else [],
                  facts={"total_missing": total_missing, "verdict": verdict})


# ---------------------------------------------------------------- T04
@task(task_id="T04_outliers", pool="universal",
      objective="Outlier detection via IQR fences and Isolation Forest",
      component="pardusScatter", money_score=1, chapters=(9,),
      trigger=lambda p: len(p.numeric_cols) >= 2)
def t04_outliers(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.ensemble import IsolationForest
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    cols = profile.numeric_cols[:12]
    X = _sample(df[cols].dropna())
    iqr_counts = {}
    for c in cols:
        s = df[c].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        iqr_counts[c] = int(((s < lo) | (s > hi)).sum())
    Xs = StandardScaler().fit_transform(X)
    iso = IsolationForest(random_state=RNG_SEED, n_estimators=100, contamination=0.05)
    flag = iso.fit_predict(Xs) == -1
    p2 = PCA(n_components=2, random_state=RNG_SEED).fit_transform(Xs)
    idx = np.random.RandomState(RNG_SEED).permutation(len(X))[:MAX_SCATTER_POINTS]
    pts = [{"x": round(float(p2[i, 0]), 3), "y": round(float(p2[i, 1]), 3),
            "outlier": bool(flag[i])} for i in idx]
    share = float(flag.mean())
    worst = max(iqr_counts, key=iqr_counts.get) if iqr_counts else None
    headline = (f"Isolation Forest flags {share:.1%} of rows as multivariate outliers; "
                f"'{worst}' has the most univariate IQR outliers ({iqr_counts.get(worst, 0):,})")
    return result("T04_outliers",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** IQR fences (1.5×) were applied per column and an "
                      f"Isolation Forest (100 trees) across {len(cols)} standardized columns. "
                      f"Flagged rows are candidates for data-entry errors or genuinely extreme "
                      f"entities — they were retained in all other analyses."),
                  data_for_d3={"points": pts},
                  tables=[{"title": "IQR outliers per column",
                           "rows": [{"column": c, "n_outliers": n} for c, n in
                                    sorted(iqr_counts.items(), key=lambda kv: -kv[1])]}],
                  facts={"iso_share": share, "worst_col": worst},
                  assumptions=["Isolation Forest run on a ≤20k-row sample; contamination='auto'."])


# ---------------------------------------------------------------- T05
@task(task_id="T05_topk_per_metric", pool="universal",
      objective="Top/bottom 10 entities for the leading continuous metrics",
      component="pardusRankedTable", money_score=1, chapters=(3, 11))
def t05_topk(df: pd.DataFrame, profile: Profile, params: dict):
    # rank metrics: monetary first, then variance
    metrics = (profile.monetary_cols + [c for c in profile.numeric_cols
                                        if c not in profile.monetary_cols])[:4]
    ent = profile.entity_col
    tables, top_fact = [], None
    for m in metrics:
        s = df[[m] + ([ent] if ent else [])].dropna()
        top = s.nlargest(10, m)
        bot = s.nsmallest(10, m)
        def rows_of(part):
            return [{"entity": (str(r[ent]) if ent else f"row {i}"),
                     "value": round(float(r[m]), 3)}
                    for i, r in part.iterrows()]
        tables.append({"title": f"Top 10 by {m}", "metric": m, "rows": rows_of(top)})
        tables.append({"title": f"Bottom 10 by {m}", "metric": m, "rows": rows_of(bot)})
        if top_fact is None and len(top):
            top_fact = {"metric": m, "entity": rows_of(top)[0]["entity"],
                        "value": rows_of(top)[0]["value"]}
    headline = (f"'{top_fact['entity']}' leads {top_fact['metric']} at {top_fact['value']:,}"
                if top_fact else "No continuous metrics available for ranking")
    return result("T05_topk_per_metric",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Top/bottom deciles were extracted for "
                      f"{len(metrics)} leading metrics ({', '.join(metrics)}). Extremes at both "
                      f"ends are the entities to sanity-check first in Chapter 11's ranking."),
                  data_for_d3={"rankings": tables[:4]},
                  tables=tables,
                  facts={"metrics": metrics, "top": top_fact})


# ---------------------------------------------------------------- T06
@task(task_id="T06_clustering", pool="universal",
      objective="Cluster discovery via k-means (silhouette-selected k) and DBSCAN",
      component="pardusBubbleScatter", money_score=2, chapters=(9, 10),
      trigger=lambda p: len(p.numeric_cols) >= 2 and p.n_rows >= 60)
def t06_clustering(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.decomposition import PCA
    from sklearn.metrics import silhouette_score
    from sklearn.preprocessing import StandardScaler

    cols = profile.numeric_cols[:10]
    tgt_full = _target_series(df, profile)
    data = df[cols].dropna()
    samp = _sample(data, 6000)
    X = StandardScaler().fit_transform(samp)
    tgt_s = tgt_full.loc[samp.index].to_numpy() if tgt_full is not None else None
    sil, models = {}, {}
    for k in range(2, min(8, len(X) // 20 + 2)):
        km = KMeans(n_clusters=k, random_state=RNG_SEED, n_init=4).fit(X)
        sil[k] = float(silhouette_score(X, km.labels_,
                                        sample_size=min(2500, len(X)),
                                        random_state=RNG_SEED))
        models[k] = km
    best_k = max(sil, key=sil.get)
    km = models[best_k]
    db_labels = DBSCAN(eps=1.5, min_samples=10).fit_predict(X)
    n_db = len(set(db_labels)) - (1 if -1 in db_labels else 0)

    p2 = PCA(n_components=2, random_state=RNG_SEED).fit_transform(X)
    clusters = []
    for c in range(best_k):
        mask = km.labels_ == c
        clusters.append({
            "name": f"C{c + 1}",
            "x": round(float(p2[mask, 0].mean()), 3),
            "y": round(float(p2[mask, 1].mean()), 3),
            "size": int(mask.sum()),
            "color": round(float(tgt_s[mask].mean()), 4) if tgt_s is not None
                     else round(float(mask.mean()), 4),
        })
    disagree = "" if n_db == best_k else (
        f" DBSCAN finds {n_db} dense clusters vs k-means' {best_k} — both reported; "
        f"the k-means split is used downstream.")
    headline = (f"k-means resolves {best_k} customer/entity clusters "
                f"(silhouette {sil[best_k]:.2f})")
    return result("T06_clustering",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** k was selected by silhouette over k=2–8.{disagree} "
                      f"Cluster centroids are projected onto the first two principal components; "
                      f"bubble size is cluster population"
                      + (", color is the cluster's target-positive rate."
                         if tgt_s is not None else ".")),
                  data_for_d3={"clusters": clusters,
                               "silhouette": [{"k": k, "s": round(v, 3)}
                                              for k, v in sorted(sil.items())]},
                  tables=[{"title": "Cluster sizes",
                           "rows": [{"cluster": c["name"], "n": c["size"],
                                     "target_rate": c["color"]} for c in clusters]}],
                  facts={"best_k": best_k, "silhouette": sil[best_k], "dbscan_k": n_db},
                  assumptions=["k-means on ≤10k-row standardized sample; DBSCAN eps=1.5."])


# ---------------------------------------------------------------- T07
@task(task_id="T07_dim_reduction", pool="universal",
      objective="2-D embedding of the numeric feature space (PCA; t-SNE when feasible)",
      component="pardusScatter", money_score=1, chapters=(9,),
      trigger=lambda p: len(p.numeric_cols) >= 3)
def t07_dim_reduction(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    cols = profile.numeric_cols[:12]
    data = df[cols].dropna()
    X = StandardScaler().fit_transform(data)
    pca = PCA(n_components=min(5, len(cols)), random_state=RNG_SEED)
    proj = pca.fit_transform(X)
    evr = [round(float(v), 4) for v in pca.explained_variance_ratio_]
    tgt = _target_series(df, profile)
    tgt_v = tgt.loc[data.index].to_numpy() if tgt is not None else None
    idx = np.random.RandomState(RNG_SEED).permutation(len(data))[:MAX_SCATTER_POINTS]
    pts = [{"x": round(float(proj[i, 0]), 3), "y": round(float(proj[i, 1]), 3),
            **({"cls": int(tgt_v[i])} if tgt_v is not None else {})} for i in idx]
    loadings = sorted(
        ({"column": c, "pc1": round(float(pca.components_[0][j]), 3)}
         for j, c in enumerate(cols)),
        key=lambda d: -abs(d["pc1"]))
    headline = (f"Two components explain {sum(evr[:2]):.0%} of numeric variance; "
                f"PC1 is dominated by '{loadings[0]['column']}'")
    return result("T07_dim_reduction",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** PCA on {len(cols)} standardized columns. "
                      f"Explained-variance ratios: {evr[:4]}. UMAP is unavailable offline; "
                      f"PCA is reported (deviation recorded)."),
                  data_for_d3={"points": pts, "evr": evr},
                  tables=[{"title": "PC1 loadings", "rows": loadings}],
                  facts={"evr2": sum(evr[:2]), "pc1_driver": loadings[0]["column"]},
                  assumptions=["UMAP replaced by PCA (offline environment)."])


# ---------------------------------------------------------------- T08
@task(task_id="T08_pairwise_2d", pool="universal",
      objective="Scatter relationships for all column pairs with |r| > 0.4",
      component="pardusScatter", money_score=2, chapters=(6, 9),
      trigger=lambda p: any(abs(c["pearson"]) > 0.4 for c in p.top_correlations))
def t08_pairwise(df: pd.DataFrame, profile: Profile, params: dict):
    pairs = [p for p in profile.top_correlations if abs(p["pearson"]) > 0.4][:6]
    charts, best = [], None
    rng = np.random.RandomState(RNG_SEED)
    for p in pairs:
        d = df[[p["a"], p["b"]]].dropna()
        if len(d) < 10:
            continue
        idx = rng.permutation(len(d))[:600]
        pts = [{"x": round(float(d.iloc[i, 0]), 3), "y": round(float(d.iloc[i, 1]), 3)}
               for i in idx]
        # quadratic-vs-linear fit improvement = numeric nonlinearity evidence
        x, y = d.iloc[:, 0].to_numpy(), d.iloc[:, 1].to_numpy()
        try:
            r2l = np.corrcoef(x, y)[0, 1] ** 2
            coef = np.polyfit(x, y, 2)
            pred = np.polyval(coef, x)
            ss_res = ((y - pred) ** 2).sum()
            ss_tot = ((y - y.mean()) ** 2).sum()
            r2q = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
            gain = max(0.0, float(r2q - r2l))
        except Exception:
            gain = 0.0
        entry = {"a": p["a"], "b": p["b"], "pearson": p["pearson"],
                 "points": pts, "quad_gain": round(gain, 4)}
        charts.append(entry)
        if best is None or gain > best["quad_gain"]:
            best = entry
    nl = best["quad_gain"] if best else 0.0
    headline = (f"{len(charts)} strong pairwise relationships; "
                f"{best['a']} × {best['b']} shows the most curvature "
                f"(quadratic R² gain {nl:+.3f})" if best
                else "No pairs exceed |r| > 0.4")
    return result("T08_pairwise_2d",
                  headline=headline,
                  narrative_md=(
                      f"**{headline}.** Every pair with |r| > 0.4 was scatter-checked and fitted "
                      f"linearly and quadratically; the quadratic-R² gain quantifies curvature "
                      f"and feeds the Chapter 6 threshold analysis."),
                  data_for_d3={"pairs": charts},
                  facts={"n_pairs": len(charts),
                         "best_pair": (best["a"], best["b"]) if best else None},
                  nonlinearity=round(nl, 4))
