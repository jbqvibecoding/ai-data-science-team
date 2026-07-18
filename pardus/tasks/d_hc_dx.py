"""D_HC_DX — healthcare diagnostic pool.

Implemented: 01 class balance, 02 univariate features, 03 correlation
clusters, 07 ROC/PR, 08 optimal cutoffs, 09 diagnostic formula (the
killer feature). 04/05/06/10–13 remain declared stubs — their modeling
backbone is covered generically by T16/T17.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pardus.profiling import Profile
from pardus.tasks.spec import task, stub, result, second_diff_nonlinearity

RNG_SEED = 42


def _y01(df, profile):
    s = df[profile.binary_target].astype(str)
    return (s == profile.binary_target_positive).astype(int)


def _num_features(df, profile):
    cols = [c for c in profile.numeric_cols if c != profile.numeric_target]
    return df[cols]


def _has_target(p: Profile) -> bool:
    return p.binary_target is not None


# ---------------------------------------------------------------- 01
@task(task_id="D_HC_DX_01_class_balance", pool="D_HC_DX",
      objective="Positive-class prevalence, imbalance severity, base-rate floor",
      component="pardusRankedTable", money_score=1, chapters=(2,),
      trigger=_has_target)
def dx01_class_balance(df, profile, params):
    y = _y01(df, profile)
    prev = float(y.mean())
    severe = prev < 0.05 or prev > 0.95
    floor = max(prev, 1 - prev)
    headline = (f"Prevalence of '{profile.binary_target_positive}' is {prev:.1%} "
                f"({'severely imbalanced' if severe else 'workably balanced'}); "
                f"base-rate accuracy floor {floor:.1%}")
    return result("D_HC_DX_01_class_balance", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Any model must beat {floor:.1%} accuracy to add "
                      f"value. " +
                      ("SMOTE-style resampling is recommended for training, with all "
                       "reported metrics kept at natural prevalence." if severe else
                       "No resampling needed; metrics are reported at natural prevalence.")),
                  tables=[{"title": "Class balance",
                           "rows": [{"class": str(profile.binary_target_positive),
                                     "n": int(y.sum()), "share": round(prev, 4)},
                                    {"class": "other", "n": int((1 - y).sum()),
                                     "share": round(1 - prev, 4)}]}],
                  facts={"prevalence": prev, "severe": severe})


# ---------------------------------------------------------------- 02
@task(task_id="D_HC_DX_02_univariate_features", pool="D_HC_DX",
      objective="Univariate discriminative power: Mann-Whitney + effect size + 1-feature AUC",
      component="pardusRankedTable", money_score=1, chapters=(3,),
      trigger=lambda p: _has_target(p) and len(p.numeric_cols) >= 3)
def dx02_univariate(df, profile, params):
    from scipy.stats import mannwhitneyu
    from sklearn.metrics import roc_auc_score
    y = _y01(df, profile)
    X = _num_features(df, profile)
    n_tests = X.shape[1]
    rows = []
    for c in X.columns:
        x = X[c]
        mask = x.notna()
        a, b = x[mask & (y == 1)], x[mask & (y == 0)]
        if len(a) < 5 or len(b) < 5:
            continue
        u, p = mannwhitneyu(a, b, alternative="two-sided")
        rbc = 1 - 2 * u / (len(a) * len(b))          # rank-biserial correlation
        auc = float(roc_auc_score(y[mask], x[mask]))
        auc = max(auc, 1 - auc)
        rows.append({"feature": c, "auc_1feat": round(auc, 3),
                     "effect_rbc": round(abs(float(rbc)), 3),
                     "p_bonferroni": float(min(1.0, p * n_tests)),
                     "significant": bool(p * n_tests < 0.05)})
    rows.sort(key=lambda r: -r["auc_1feat"])
    sig = [r for r in rows if r["significant"]]
    top = rows[0] if rows else None
    headline = (f"{len(sig)} of {len(rows)} features discriminate after Bonferroni; "
                f"'{top['feature']}' alone reaches AUC {top['auc_1feat']}" if top
                else "No feature discriminates univariately")
    return result("D_HC_DX_02_univariate_features", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Mann-Whitney U per feature "
                      f"(Bonferroni ×{n_tests}); effect size is rank-biserial correlation — "
                      f"p-values are not effect sizes and both are reported."),
                  tables=[{"title": "Univariate ranking", "rows": rows[:20]}],
                  data_for_d3={"ranking": rows[:20]},
                  facts={"n_sig": len(sig), "top": top})


# ---------------------------------------------------------------- 03
@task(task_id="D_HC_DX_03_correlation_clusters", pool="D_HC_DX",
      objective="Cluster redundant features; one representative per cluster",
      component="pardusHeatmap", money_score=1, chapters=(5,),
      trigger=lambda p: _has_target(p) and len(p.numeric_cols) >= 6)
def dx03_corr_clusters(df, profile, params):
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform
    from sklearn.metrics import roc_auc_score
    y = _y01(df, profile)
    X = _num_features(df, profile).dropna()
    yx = y.loc[X.index]
    corr = X.corr(method="spearman").fillna(0)
    dist = squareform((1 - corr.abs()).to_numpy(), checks=False)
    labels = fcluster(linkage(dist, method="average"), t=0.3, criterion="distance")
    clusters: dict[int, list[str]] = {}
    for c, lab in zip(corr.columns, labels):
        clusters.setdefault(int(lab), []).append(c)
    reps = []
    for lab, feats in sorted(clusters.items()):
        aucs = {}
        for f in feats:
            a = roc_auc_score(yx, X[f])
            aucs[f] = max(a, 1 - a)
        rep = max(aucs, key=aucs.get)
        reps.append({"cluster": lab, "n_features": len(feats),
                     "representative": rep, "rep_auc": round(aucs[rep], 3),
                     "members": ", ".join(feats[:6]) + ("…" if len(feats) > 6 else "")})
    cells = [{"row": a, "col": b, "value": round(float(corr.loc[a, b]), 2)}
             for a in corr.columns[:14] for b in corr.columns[:14]]
    headline = (f"{X.shape[1]} features collapse into {len(reps)} independent signal "
                f"clusters (|ρ| ≥ 0.7 within cluster)")
    return result("D_HC_DX_03_correlation_clusters", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Hierarchical clustering on 1−|ρ| (Spearman), tree cut "
                      f"at 0.3; each cluster's representative is its best univariate "
                      f"discriminator. Redundant features are grouped, not dropped — tails can "
                      f"carry distinct signal."),
                  data_for_d3={"matrix": cells, "thresholds": [0.7, 0.4, 0.2],
                               "absTier": True, "valueFormat": "+.2f"},
                  tables=[{"title": "Clusters", "rows": reps}],
                  facts={"n_clusters": len(reps)})


def _fit_calibrated(df, profile):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    y = _y01(df, profile)
    X = _num_features(df, profile)
    X = X.fillna(X.median(numeric_only=True))
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3,
                                          random_state=RNG_SEED, stratify=y)
    method = "isotonic" if len(Xtr) > 3000 else "sigmoid"
    model = CalibratedClassifierCV(
        RandomForestClassifier(n_estimators=300, max_depth=10,
                               random_state=RNG_SEED, n_jobs=1),
        method=method, cv=3).fit(Xtr, ytr)
    return model.predict_proba(Xte)[:, 1], yte.to_numpy(), method


# ---------------------------------------------------------------- 07
@task(task_id="D_HC_DX_07_roc_pr_curves", pool="D_HC_DX",
      objective="ROC + PR curves with bootstrap AUC confidence intervals",
      component="pardusLineChart", money_score=2, chapters=(6,),
      trigger=lambda p: _has_target(p) and p.n_rows >= 100 and len(p.numeric_cols) >= 3)
def dx07_roc_pr(df, profile, params):
    from sklearn.metrics import roc_auc_score, roc_curve, precision_recall_curve, auc
    proba, yte, method = _fit_calibrated(df, profile)
    auc_pt = float(roc_auc_score(yte, proba))
    rng = np.random.RandomState(RNG_SEED)
    boots = []
    for _ in range(300):
        idx = rng.randint(0, len(yte), len(yte))
        if yte[idx].min() == yte[idx].max():
            continue
        boots.append(roc_auc_score(yte[idx], proba[idx]))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    fpr, tpr, _ = roc_curve(yte, proba)
    prec, rec, _ = precision_recall_curve(yte, proba)
    pr_auc = float(auc(rec, prec))
    prev = float(yte.mean())
    step = max(1, len(fpr) // 100)
    roc_pts = [{"x": round(float(fpr[i]), 4), "y": round(float(tpr[i]), 4)}
               for i in range(0, len(fpr), step)]
    step2 = max(1, len(rec) // 100)
    pr_pts = [{"x": round(float(rec[i]), 4), "y": round(float(prec[i]), 4)}
              for i in range(0, len(rec), step2)]
    primary = "PR-AUC" if prev < 0.2 else "ROC-AUC"
    headline = (f"ROC-AUC {auc_pt:.3f} [95% CI {lo:.3f}–{hi:.3f}], "
                f"PR-AUC {pr_auc:.3f} at prevalence {prev:.0%} — primary metric: {primary}")
    return result("D_HC_DX_07_roc_pr_curves", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Calibrated random forest ({method}), 30% stratified "
                      f"holdout, 300 bootstrap resamples for the CI. Both curves are shown — "
                      f"at low prevalence ROC flatters while PR tells the truth."),
                  data_for_d3={"series": [
                      {"name": "ROC", "points": roc_pts},
                      {"name": "PR", "points": pr_pts}],
                      "xLabel": "FPR / recall", "yLabel": "TPR / precision"},
                  facts={"auc": auc_pt, "auc_ci": [float(lo), float(hi)],
                         "pr_auc": pr_auc, "prevalence": prev})


def _cutoff_metrics(proba, yte, t):
    flag = proba >= t
    tp = int((flag & (yte == 1)).sum())
    fp = int((flag & (yte == 0)).sum())
    fn = int((~flag & (yte == 1)).sum())
    tn = int((~flag & (yte == 0)).sum())
    sens = tp / max(tp + fn, 1)
    spec = tn / max(tn + fp, 1)
    ppv = tp / max(tp + fp, 1)
    npv = tn / max(tn + fn, 1)
    return {"cutoff": round(float(t), 3), "sensitivity": round(sens, 3),
            "specificity": round(spec, 3), "ppv": round(ppv, 3), "npv": round(npv, 3),
            "flagged_share": round(float(flag.mean()), 3),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn}


# ---------------------------------------------------------------- 08
@task(task_id="D_HC_DX_08_optimal_cutoff", pool="D_HC_DX",
      objective="Three clinically meaningful cutoffs: Youden, cost-weighted 5:1, high-sensitivity",
      component="pardusThresholdCurve", money_score=3, chapters=(6, 7),
      trigger=lambda p: _has_target(p) and p.n_rows >= 100 and len(p.numeric_cols) >= 3)
def dx08_optimal_cutoff(df, profile, params):
    proba, yte, method = _fit_calibrated(df, profile)
    grid = np.arange(0.02, 0.99, 0.02)
    scans = [_cutoff_metrics(proba, yte, t) for t in grid]
    youden = max(scans, key=lambda s: s["sensitivity"] + s["specificity"] - 1)
    prev = float(yte.mean())
    cost = min(scans, key=lambda s: 5 * s["fn"] + s["fp"])   # FN:FP = 5:1
    hi_sens_c = [s for s in scans if s["sensitivity"] >= 0.90]
    hi_sens = max(hi_sens_c, key=lambda s: s["cutoff"]) if hi_sens_c else scans[0]
    sens_list = [s["sensitivity"] for s in scans]
    headline = (f"Youden-optimal cutoff {youden['cutoff']}: sensitivity "
                f"{youden['sensitivity']:.0%} / specificity {youden['specificity']:.0%}; "
                f"cost-weighted (FN:FP=5:1) cutoff sits at {cost['cutoff']}")
    strip = ("tp", "fp", "fn", "tn")
    rows = [dict(name="Youden J", **{k: v for k, v in youden.items() if k not in strip}),
            dict(name="Cost 5:1", **{k: v for k, v in cost.items() if k not in strip}),
            dict(name="Sens ≥ 90%", **{k: v for k, v in hi_sens.items() if k not in strip})]
    return result("D_HC_DX_08_optimal_cutoff", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Cutoffs from a calibrated classifier on a 30% holdout "
                      f"(prevalence {prev:.0%}). Youden assumes equal miss costs — almost never "
                      f"true clinically, hence the explicit 5:1 FN:FP alternative and the "
                      f"90%-sensitivity floor variant."),
                  data_for_d3={"scan": [{"cutoff": s["cutoff"], "recall": s["sensitivity"],
                                         "flagged_share": s["flagged_share"],
                                         "precision": s["ppv"]} for s in scans],
                               "threshold": cost["cutoff"],
                               "xLabel": "decision cutoff", "yLabel": "sensitivity"},
                  tables=[{"title": "Candidate cutoffs", "rows": rows}],
                  facts={"youden": youden, "cost": cost, "hi_sens": hi_sens,
                         "prevalence": prev},
                  assumptions=["Cost ratio FN:FP assumed 5:1 (cancer-like setting)."],
                  nonlinearity=second_diff_nonlinearity(sens_list))


# ---------------------------------------------------------------- 09
@task(task_id="D_HC_DX_09_diagnostic_formula", pool="D_HC_DX",
      objective="A usable clinical scoring formula with worked examples",
      component="pardusRankedTable", money_score=3, chapters=(6, 11),
      trigger=lambda p: _has_target(p) and p.n_rows >= 100 and len(p.numeric_cols) >= 3)
def dx09_diagnostic_formula(df, profile, params):
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import train_test_split

    y = _y01(df, profile)
    X = _num_features(df, profile)
    X = X.fillna(X.median(numeric_only=True))
    # top-6 features by univariate AUC — point-of-care usability beats completeness
    aucs = {}
    for c in X.columns:
        a = roc_auc_score(y, X[c])
        aucs[c] = max(a, 1 - a)
    feats = sorted(aucs, key=aucs.get, reverse=True)[:6]
    Xf = X[feats]
    Xtr, Xte, ytr, yte = train_test_split(Xf, y, test_size=0.3,
                                          random_state=RNG_SEED, stratify=y)
    # natural-units logistic — the coefficients ARE the formula
    lr = LogisticRegression(max_iter=5000, C=1.0).fit(Xtr, ytr)
    proba = lr.predict_proba(Xte)[:, 1]
    auc = float(roc_auc_score(yte, proba))
    m = _cutoff_metrics(proba, yte.to_numpy(), 0.5)
    prev = float(yte.mean())

    b0 = float(lr.intercept_[0])
    coefs = {f: float(b) for f, b in zip(feats, lr.coef_[0])}
    formula_lines = [f"S = {b0:+.4g}"] + [f"  {b:+.4g} × {f}" for f, b in coefs.items()]
    formula = "\n".join(formula_lines)

    # worked examples — one confidently positive, one confidently negative,
    # recomputed through the formula so the printed example is verified
    pos_label = profile.binary_target_positive
    te = Xte.copy()
    te["_p"] = proba
    te["_y"] = yte.to_numpy()
    ex_pos = te[(te._y == 1) & (te._p > 0.8)].head(1)
    ex_neg = te[(te._y == 0) & (te._p < 0.2)].head(1)

    def worked(row_df, label):
        if row_df.empty:
            return None
        row = row_df.iloc[0]
        s = b0 + sum(coefs[f] * row[f] for f in feats)
        p = 1 / (1 + np.exp(-s))
        vals = ", ".join(f"{f}={row[f]:g}" for f in feats[:3])
        return (f"Case {label}: {vals}, … → S = {s:.2f} → P = {p:.2f} → "
                f"{'**Flag**' if p > 0.5 else 'No flag'}")

    examples = [w for w in (worked(ex_pos, "A"), worked(ex_neg, "B")) if w]
    headline = (f"Standalone diagnostic formula from {len(feats)} point-of-care features "
                f"reaches AUC {auc:.3f}; at cutoff 0.5: sensitivity "
                f"{m['sensitivity']:.1%}, specificity {m['specificity']:.1%}, "
                f"PPV {m['ppv']:.1%} at natural prevalence {prev:.0%}")
    narrative = (
        f"**{headline}.**\n\n"
        f"**Formula.**\n\n`{formula}`\n\n"
        f"`P({pos_label}) = 1 / (1 + exp(−S))` — flag for confirmatory testing when "
        f"P > 0.50.\n\n"
        f"**Worked examples (holdout cases, verified).**\n\n"
        + "\n".join(f"- {e}" for e in examples))
    conf_rows = [{"actual": "+", "predicted_pos": m["tp"], "predicted_neg": m["fn"]},
                 {"actual": "−", "predicted_pos": m["fp"], "predicted_neg": m["tn"]}]
    return result("D_HC_DX_09_diagnostic_formula", headline=headline,
                  narrative_md=narrative,
                  formulas=[formula,
                            f"P({pos_label}) = 1 / (1 + exp(-S)); flag if P > 0.5"],
                  tables=[{"title": "Confusion matrix at cutoff 0.5 (holdout)",
                           "rows": conf_rows},
                          {"title": "Performance at cutoff 0.5",
                           "rows": [{"metric": k, "value": m[k]} for k in
                                    ("sensitivity", "specificity", "ppv", "npv")]}],
                  data_for_d3={"coefficients": [{"feature": f, "beta": round(b, 4)}
                                                for f, b in coefs.items()],
                               "intercept": round(b0, 4),
                               "confusion": m},
                  facts={"auc": auc, "cutoff_05": m, "prevalence": prev,
                         "features": feats},
                  assumptions=["Natural-units logistic regression — coefficients are "
                               "directly usable at point of care."])


# ---------------------------------------------------------------- declared stubs
stub(task_id="D_HC_DX_04_logistic_baseline", pool="D_HC_DX",
     objective="Interpretable L2 logistic baseline with CIs", component="table",
     money_score=1, chapters=(11,))
stub(task_id="D_HC_DX_05_random_forest", pool="D_HC_DX",
     objective="Non-linear benchmark + permutation importance", component="table",
     money_score=1, chapters=(11,))
stub(task_id="D_HC_DX_06_xgboost_calibrated", pool="D_HC_DX",
     objective="Best point performance, calibrated", component="table",
     money_score=2, chapters=(11,))
stub(task_id="D_HC_DX_10_subgroup_performance", pool="D_HC_DX",
     objective="Subgroup performance", component="pardusRankedTable",
     money_score=1, chapters=(10,))
stub(task_id="D_HC_DX_11_calibration_curve", pool="D_HC_DX",
     objective="Calibration curve", component="pardusLineChart",
     money_score=1, chapters=(6,))
stub(task_id="D_HC_DX_12_decision_curve_analysis", pool="D_HC_DX",
     objective="Decision curve analysis", component="pardusLineChart",
     money_score=2, chapters=(7,))
stub(task_id="D_HC_DX_13_misclassification_audit", pool="D_HC_DX",
     objective="Misclassification audit", component="pardusScatter",
     money_score=1, chapters=(9,))
