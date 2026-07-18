"""D_EC — E-commerce domain task pool (domain_recipes.md).

Triggers follow each recipe's Inputs contract: tasks whose required
columns are absent are skipped explicitly (SkipRecord in the appendix).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pardus.profiling import Profile
from pardus.tasks.spec import task, result, second_diff_nonlinearity

RNG_SEED = 42


def _find(profile: Profile, hints: tuple[str, ...], roles=("id", "categorical", "text")) -> str | None:
    for c, cp in profile.columns.items():
        lname = c.lower()
        if any(h in lname for h in hints) and cp.role in roles:
            return c
    return None


def _customer_col(p: Profile):
    return _find(p, ("customer_id", "customerid", "customer", "user_id", "userid"))


def _order_date_col(p: Profile):
    return p.datetime_cols[0] if p.datetime_cols else None


def _order_value_col(p: Profile):
    for c in p.monetary_cols:
        if any(h in c.lower() for h in ("value", "amount", "total", "price", "gmv", "revenue", "sales", "charge")):
            return c
    return p.monetary_cols[0] if p.monetary_cols else None


def _target01(df, profile):
    s = df[profile.binary_target].astype(str)
    return (s == profile.binary_target_positive).astype(int)


# ---------------------------------------------------------------- D_EC_01
@task(task_id="D_EC_01_rfm", pool="D_EC",
      objective="RFM segmentation of customers (rank-based quintiles)",
      component="pardusHeatmap", money_score=2, chapters=(3, 5),
      trigger=lambda p: _customer_col(p) is not None and _order_date_col(p) is not None
                        and _order_value_col(p) is not None)
def d_ec_01_rfm(df: pd.DataFrame, profile: Profile, params: dict):
    cid, dcol, vcol = _customer_col(profile), _order_date_col(profile), _order_value_col(profile)
    now = df[dcol].max()
    g = df.groupby(cid).agg(recency=(dcol, lambda s: (now - s.max()).days),
                            frequency=(dcol, "count"), monetary=(vcol, "sum"))
    for c, asc in (("recency", True), ("frequency", False), ("monetary", False)):
        g[c[0].upper()] = pd.qcut(g[c].rank(method="first", ascending=asc),
                                  q=5, labels=[5, 4, 3, 2, 1]).astype(int)
    cells = (g.groupby(["R", "F"])
             .agg(n=("monetary", "size"), m=("monetary", "mean")).reset_index())
    data = [{"row": f"R{int(r.R)}", "col": f"F{int(r.F)}",
             "value": round(float(r.m), 2), "n": int(r.n)} for r in cells.itertuples()]
    champions = int(((g.R >= 4) & (g.F >= 4)).sum())
    lost = int(((g.R <= 2) & (g.F <= 2)).sum())
    headline = (f"{champions / len(g):.0%} of customers are champions (R≥4,F≥4); "
                f"{lost / len(g):.0%} are effectively lost")
    return result("D_EC_01_rfm", headline=headline,
                  narrative_md=(f"**{headline}.** Rank-based quintile RFM over {len(g):,} "
                                f"customers (rank binning avoids skew-noise in quintile edges). "
                                f"Cell color is mean monetary value."),
                  data_for_d3={"matrix": data,
                               "thresholds": [float(g.monetary.quantile(q)) for q in (0.75, 0.5, 0.25)]},
                  tables=[{"title": "RF grid", "rows": data}],
                  facts={"n_customers": len(g), "champions_pct": champions / len(g)})


# ---------------------------------------------------------------- D_EC_02
@task(task_id="D_EC_02_basket_affinity", pool="D_EC",
      objective="SKU pairs frequently bought together (support/confidence/lift)",
      component="pardusRankedTable", money_score=1, chapters=(8,),
      trigger=lambda p: _find(p, ("order_id", "orderid", "basket", "cart")) is not None
                        and _find(p, ("sku", "product", "item")) is not None)
def d_ec_02_basket(df: pd.DataFrame, profile: Profile, params: dict):
    oid = _find(profile, ("order_id", "orderid", "basket", "cart"))
    sku = _find(profile, ("sku", "product", "item"))
    baskets = df.groupby(oid)[sku].apply(lambda s: frozenset(s.astype(str)))
    n = len(baskets)
    from collections import Counter
    single, pair = Counter(), Counter()
    for b in baskets:
        items = sorted(b)
        for it in items:
            single[it] += 1
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                pair[(items[i], items[j])] += 1
    min_support = max(3, int(0.005 * n))
    rules = []
    for (a, b), c in pair.items():
        if c < min_support:
            continue
        support = c / n
        lift = support / ((single[a] / n) * (single[b] / n))
        rules.append({"a": a, "b": b, "support": round(support, 4),
                      "confidence": round(c / single[a], 3), "lift": round(lift, 2),
                      "score": round(lift * support, 4)})
    rules.sort(key=lambda r: -r["score"])
    top = rules[0] if rules else None
    headline = (f"'{top['a']}' + '{top['b']}' co-occur at {top['lift']:.1f}× random"
                if top else "No SKU pair clears the 0.5% support floor")
    return result("D_EC_02_basket_affinity", headline=headline,
                  narrative_md=(f"**{headline}.** Pairwise co-occurrence over {n:,} baskets; "
                                f"minimum support {min_support} baskets — lift below that is noise."),
                  tables=[{"title": "Top rules by lift × support", "rows": rules[:20]}],
                  data_for_d3={"rules": rules[:20]},
                  facts={"n_baskets": n, "top_rule": top})


# ---------------------------------------------------------------- D_EC_03
@task(task_id="D_EC_03_churn_model", pool="D_EC",
      objective="Churn model: calibrated probabilities, top features, at-risk list",
      component="pardusRankedTable", money_score=2, chapters=(11,),
      trigger=lambda p: p.binary_target is not None and "churn" in p.binary_target.lower())
def d_ec_03_churn(df: pd.DataFrame, profile: Profile, params: dict):
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import cross_val_predict
    from pardus.tasks.structural import _feature_frame

    y = _target01(df, profile)
    X = _feature_frame(df, profile)
    model = CalibratedClassifierCV(
        HistGradientBoostingClassifier(random_state=RNG_SEED, max_iter=80),
        method="isotonic", cv=2)
    proba = cross_val_predict(model, X, y, cv=3, method="predict_proba")[:, 1]

    from sklearn.metrics import roc_auc_score
    auc = float(roc_auc_score(y, proba))
    ent = profile.entity_col
    money = profile.monetary_cols[0] if profile.monetary_cols else None
    at_risk = pd.DataFrame({
        "entity": df[ent].astype(str) if ent else [f"row {i}" for i in range(len(df))],
        "churn_prob": np.round(proba, 3),
        **({"monthly_value": df[money].round(2)} if money else {}),
    })
    at_risk = at_risk[y.to_numpy() == 0].sort_values("churn_prob", ascending=False).head(20)
    value_at_risk = (float((proba[(y == 0).to_numpy()] *
                            df.loc[y == 0, money].to_numpy(dtype=float)).sum())
                     if money else None)
    headline = (f"Cross-validated churn model reaches AUC {auc:.3f}; "
                + (f"expected value-at-risk among active customers ≈ "
                   f"{value_at_risk:,.0f} {money} units/period" if value_at_risk else
                   f"top-20 at-risk list extracted"))
    return result("D_EC_03_churn_model", headline=headline,
                  narrative_md=(
                      f"**{headline}.** HistGradientBoosting (offline stand-in for XGBoost) with "
                      f"isotonic calibration, 3-fold out-of-fold probabilities — no row is scored "
                      f"by a model that saw it. The at-risk list ranks active customers by "
                      f"calibrated churn probability."),
                  tables=[{"title": "Top-20 at-risk active customers",
                           "rows": at_risk.to_dict("records")}],
                  data_for_d3={"at_risk": at_risk.to_dict("records")},
                  facts={"auc": auc, "value_at_risk": value_at_risk},
                  assumptions=["XGBoost replaced by sklearn HistGradientBoosting (offline).",
                               "Churn window is whatever the source column encodes."])


# ---------------------------------------------------------------- D_EC_04
@task(task_id="D_EC_04_ltv_distribution", pool="D_EC",
      objective="Empirical LTV distribution with decile cutoffs and top-decile share",
      component="pardusRankedTable", money_score=1, chapters=(3,),
      trigger=lambda p: _order_value_col(p) is not None)
def d_ec_04_ltv(df: pd.DataFrame, profile: Profile, params: dict):
    vcol = _order_value_col(profile)
    cid = _customer_col(profile)
    spend = (df.groupby(cid)[vcol].sum() if cid and _order_date_col(profile)
             else df[vcol].dropna())
    deciles = [round(float(spend.quantile(q / 10)), 2) for q in range(1, 10)]
    top_share = float(spend.nlargest(max(1, len(spend) // 10)).sum() / spend.sum())
    headline = (f"The top customer decile holds {top_share:.0%} of total {vcol}")
    return result("D_EC_04_ltv_distribution", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Empirical spend distribution over {len(spend):,} "
                      f"{'customers' if cid else 'rows'}; decile cutoffs listed below. "
                      f"Projection models (BG/NBD) require order timestamps and are omitted — "
                      f"figures are observed-to-date, right-censored."),
                  tables=[{"title": "Decile cutoffs",
                           "rows": [{"decile": f"P{q * 10}", "cutoff": d}
                                    for q, d in zip(range(1, 10), deciles)]}],
                  data_for_d3={"deciles": deciles, "top_decile_share": round(top_share, 4)},
                  facts={"top_decile_share": top_share},
                  assumptions=["Observed spend only; no LTV projection (right-censored)."])


# ---------------------------------------------------------------- D_EC_05
@task(task_id="D_EC_05_funnel", pool="D_EC",
      objective="Stage-to-stage conversion through the event funnel",
      component="pardusSankey", money_score=1, chapters=(8,),
      trigger=lambda p: _find(p, ("stage", "funnel", "step", "event")) is not None)
def d_ec_05_funnel(df: pd.DataFrame, profile: Profile, params: dict):
    col = _find(profile, ("stage", "funnel", "step", "event"))
    counts = df[col].value_counts()
    rows = [{"stage": str(s), "n": int(n)} for s, n in counts.items()]
    conv = [{"from": rows[i]["stage"], "to": rows[i + 1]["stage"],
             "rate": round(rows[i + 1]["n"] / rows[i]["n"], 3)}
            for i in range(len(rows) - 1) if rows[i]["n"]]
    weakest = min(conv, key=lambda c: c["rate"]) if conv else None
    headline = (f"Weakest funnel step: {weakest['from']} → {weakest['to']} "
                f"at {weakest['rate']:.0%}" if weakest else f"'{col}' has a single stage")
    return result("D_EC_05_funnel", headline=headline,
                  narrative_md=f"**{headline}.** Stages ordered by frequency; sequential "
                               f"interpretation assumes monotone funnel flow.",
                  tables=[{"title": "Stage counts", "rows": rows},
                          {"title": "Step conversion", "rows": conv}],
                  data_for_d3={"stages": rows, "conversions": conv},
                  facts={"weakest": weakest})


# ---------------------------------------------------------------- D_EC_06
@task(task_id="D_EC_06_acquisition_attribution", pool="D_EC",
      objective="Channel mix: population share and outcome-rate per acquisition channel",
      component="pardusRankedTable", money_score=2, chapters=(3, 11),
      trigger=lambda p: _find(p, ("channel", "source", "campaign", "paymentmethod",
                                  "payment_method")) is not None)
def d_ec_06_channels(df: pd.DataFrame, profile: Profile, params: dict):
    col = _find(profile, ("channel", "source", "campaign", "paymentmethod", "payment_method"))
    money = profile.monetary_cols[0] if profile.monetary_cols else None
    y = _target01(df, profile) if profile.binary_target else None
    g = df.groupby(df[col].astype(str))
    rows = []
    for name, part in g:
        rows.append({"channel": name, "n": len(part),
                     "share": round(len(part) / len(df), 3),
                     **({"avg_value": round(float(part[money].mean()), 2)} if money else {}),
                     **({"outcome_rate": round(float(y.loc[part.index].mean()), 3)}
                        if y is not None else {})})
    rows.sort(key=lambda r: -r["n"])
    key = "outcome_rate" if y is not None else ("avg_value" if money else "share")
    worst = max(rows, key=lambda r: r.get(key, 0))
    headline = f"'{worst['channel']}' leads {col} on {key} at {worst[key]}"
    return result("D_EC_06_acquisition_attribution", headline=headline,
                  narrative_md=(f"**{headline}.** First-touch attribution by '{col}'. "
                                f"CAC requires cost data absent from this file — rates and values "
                                f"are reported instead; treat as directional."),
                  tables=[{"title": f"Mix by {col}", "rows": rows}],
                  data_for_d3={"channels": rows},
                  facts={"col": col, "worst": worst},
                  assumptions=["No cost data — CAC not computable; rates reported instead."])


# ---------------------------------------------------------------- D_EC_07
@task(task_id="D_EC_07_repeat_purchase_curve", pool="D_EC",
      objective="Cohort × month repeat-purchase retention matrix",
      component="pardusHeatmap", money_score=3, chapters=(5,),
      trigger=lambda p: _customer_col(p) is not None and _order_date_col(p) is not None)
def d_ec_07_repeat(df: pd.DataFrame, profile: Profile, params: dict):
    cid, dcol = _customer_col(profile), _order_date_col(profile)
    d = df[[cid, dcol]].dropna()
    d["period"] = d[dcol].dt.to_period("M")
    first = d.groupby(cid)["period"].min().rename("cohort")
    d = d.join(first, on=cid)
    d["age"] = (d["period"] - d["cohort"]).apply(lambda x: x.n)
    pivot = d.groupby(["cohort", "age"])[cid].nunique().unstack(fill_value=0)
    base = pivot[0].replace(0, np.nan)
    ret = pivot.div(base, axis=0)
    max_age = {c: (d["period"].max() - c).n for c in ret.index}
    cells = []
    for c in ret.index[-12:]:
        for a in [a for a in ret.columns if a <= max_age[c]][:12]:
            v = ret.loc[c, a]
            if pd.notna(v):
                cells.append({"row": str(c), "col": f"M{int(a)}", "value": round(float(v), 3)})
    m1 = ret[1].dropna() if 1 in ret.columns else pd.Series(dtype=float)
    vals = sorted((c["value"] for c in cells if not c["col"] == "M0"), reverse=True)
    headline = (f"Median month-1 repeat rate is {float(m1.median()):.0%}"
                if len(m1) else "No cohort survives past its first month yet")
    return result("D_EC_07_repeat_purchase_curve", headline=headline,
                  narrative_md=(f"**{headline}.** Retention = share of the cohort with ≥1 order "
                                f"at age M+k. Cells beyond a cohort's observation window are "
                                f"omitted, not zeroed (late cohorts are censored, not dead)."),
                  data_for_d3={"matrix": cells, "thresholds": [0.6, 0.35, 0.15]},
                  facts={"median_m1": float(m1.median()) if len(m1) else None},
                  nonlinearity=second_diff_nonlinearity(vals))


# ---------------------------------------------------------------- D_EC_08
@task(task_id="D_EC_08_seasonality", pool="D_EC",
      objective="STL decomposition of revenue into trend/seasonal/residual",
      component="pardusLineChart", money_score=1, chapters=(4,),
      trigger=lambda p: _order_date_col(p) is not None and _order_value_col(p) is not None)
def d_ec_08_seasonality(df: pd.DataFrame, profile: Profile, params: dict):
    dcol, vcol = _order_date_col(profile), _order_value_col(profile)
    s = df.set_index(dcol)[vcol].resample("D").sum().dropna()
    if len(s) < 60:
        s = df.set_index(dcol)[vcol].resample("W").sum().dropna()
    period = 7 if s.index.freqstr and s.index.freqstr.startswith("D") else 52
    from statsmodels.tsa.seasonal import STL
    try:
        res = STL(s, period=min(period, max(2, len(s) // 3))).fit()
    except Exception as e:
        return result("D_EC_08_seasonality", status="skipped", error=f"STL failed: {e}")
    def pts(series):
        return [{"x": ts.strftime("%Y-%m-%d"), "y": round(float(v), 2)}
                for ts, v in series.dropna().items()][:400]
    amp = float(np.nanmax(res.seasonal) - np.nanmin(res.seasonal))
    headline = (f"Seasonality swings {vcol} by ±{amp / 2:,.0f} around trend "
                f"({amp / max(abs(float(s.mean())), 1e-9):.0%} of the mean)")
    return result("D_EC_08_seasonality", headline=headline,
                  narrative_md=(f"**{headline}.** STL decomposition of "
                                f"{'daily' if period == 7 else 'weekly'} {vcol}. Headline metrics "
                                f"elsewhere in this report are raw, not seasonally adjusted."),
                  data_for_d3={"series": [
                      {"name": "trend", "points": pts(res.trend)},
                      {"name": "seasonal", "points": pts(res.seasonal)},
                      {"name": "residual", "points": pts(res.resid)}]},
                  facts={"seasonal_amp": amp})


# ---------------------------------------------------------------- D_EC_09
@task(task_id="D_EC_09_price_elasticity", pool="D_EC",
      objective="Log-log price elasticity per SKU/category",
      component="pardusRankedTable", money_score=1, chapters=(6, 11),
      trigger=lambda p: any("price" in c.lower() for c in p.numeric_cols)
                        and any(h in c.lower() for c in p.numeric_cols
                                for h in ("quantity", "units", "qty", "sold")))
def d_ec_09_elasticity(df: pd.DataFrame, profile: Profile, params: dict):
    import statsmodels.api as sm
    price = next(c for c in profile.numeric_cols if "price" in c.lower())
    qty = next(c for c in profile.numeric_cols
               if any(h in c.lower() for h in ("quantity", "units", "qty", "sold")))
    sku = _find(profile, ("sku", "product", "item", "model"))
    d = df[[price, qty] + ([sku] if sku else [])].dropna()
    d = d[(d[price] > 0) & (d[qty] > 0)]
    X = pd.DataFrame({"log_p": np.log(d[price])})
    if sku:
        X = pd.concat([X, pd.get_dummies(d[sku].astype(str), prefix="fe",
                                         drop_first=True, dtype=float)], axis=1)
    fit = sm.OLS(np.log(d[qty]), sm.add_constant(X)).fit()
    beta = float(fit.params["log_p"])
    lo, hi = (float(v) for v in fit.conf_int().loc["log_p"])
    rows = []
    if sku:
        for name, part in d.groupby(d[sku].astype(str)):
            if len(part) >= 12 and part[price].nunique() >= 3:
                f = sm.OLS(np.log(part[qty]), sm.add_constant(np.log(part[price]))).fit()
                b = float(f.params.iloc[1])
                rows.append({"sku": name, "elasticity": round(b, 2),
                             "n": len(part),
                             "verdict": "elastic" if b < -1 else "inelastic"})
        rows.sort(key=lambda r: r["elasticity"])
    headline = (f"Pooled price elasticity is {beta:.2f} "
                f"[{lo:.2f}, {hi:.2f}] — demand is "
                f"{'elastic' if beta < -1 else 'inelastic'}")
    return result("D_EC_09_price_elasticity", headline=headline,
                  narrative_md=(
                      f"**{headline}.** Log-log OLS"
                      + (f" with {sku} fixed effects" if sku else "") +
                      f". Promotions move price and quantity together — without an instrument "
                      f"this is an upper bound on true elasticity."),
                  tables=[{"title": "Per-SKU elasticity", "rows": rows}] if rows else [],
                  data_for_d3={"pooled": {"beta": round(beta, 3), "ci": [round(lo, 3), round(hi, 3)]},
                               "per_sku": rows},
                  formulas=[f"log({qty}) = α {beta:+.3f}·log({price}) + FE"],
                  facts={"beta": beta, "elastic": beta < -1},
                  assumptions=["No instrument — elasticity is an upper bound (endogeneity)."])


# ---------------------------------------------------------------- D_EC_10
@task(task_id="D_EC_10_cohort_revenue", pool="D_EC",
      objective="Cohort × age cumulative revenue per acquired customer",
      component="pardusHeatmap", money_score=2, chapters=(5,),
      trigger=lambda p: _customer_col(p) is not None and _order_date_col(p) is not None
                        and _order_value_col(p) is not None)
def d_ec_10_cohort_rev(df: pd.DataFrame, profile: Profile, params: dict):
    cid, dcol, vcol = _customer_col(profile), _order_date_col(profile), _order_value_col(profile)
    d = df[[cid, dcol, vcol]].dropna()
    d["period"] = d[dcol].dt.to_period("M")
    first = d.groupby(cid)["period"].min().rename("cohort")
    d = d.join(first, on=cid)
    d["age"] = (d["period"] - d["cohort"]).apply(lambda x: x.n)
    size = d.groupby("cohort")[cid].nunique()
    rev = d.groupby(["cohort", "age"])[vcol].sum().unstack(fill_value=0).cumsum(axis=1)
    percust = rev.div(size, axis=0)
    cells = [{"row": str(c), "col": f"M{int(a)}", "value": round(float(percust.loc[c, a]), 2)}
             for c in percust.index[-12:] for a in percust.columns[:12]
             if pd.notna(percust.loc[c, a])]
    best = max(cells, key=lambda c: c["value"]) if cells else None
    headline = (f"Best cohort ({best['row']}) reaches {best['value']:,.0f} {vcol}/customer "
                f"by {best['col']}" if best else "No cohort revenue accumulable")
    return result("D_EC_10_cohort_revenue", headline=headline,
                  narrative_md=(f"**{headline}.** Cumulative {vcol} per acquired customer, "
                                f"compared at equal cohort age (never equal calendar month)."),
                  data_for_d3={"matrix": cells,
                               "thresholds": [float(np.percentile([c['value'] for c in cells], q))
                                              for q in (75, 50, 25)] if cells else [0, 0, 0]},
                  facts={"best": best})
