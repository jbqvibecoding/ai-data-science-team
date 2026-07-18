"""Pardus engine tests: ingest, domains, discovery, analyzers, synthesis, render."""

import numpy as np
import pandas as pd
import pytest

from pardus import ingest, profiling, domains
from pardus.config import PardusConfig
from pardus.tasks import discover_tasks, REGISTRY
from pardus.tasks.spec import second_diff_nonlinearity


@pytest.fixture(scope="module")
def churn_profile():
    df = ingest.load_tabular("data/churn_data.csv")
    df2, prof = profiling.build_profile(df, "data/churn_data.csv", "churn", "en")
    prof.domains = domains.detect_domains(prof)
    return df2, prof


def make_profile(df, name="synth"):
    df2, prof = profiling.build_profile(df, name, name, "en")
    prof.domains = domains.detect_domains(prof)
    return df2, prof


# ---------------------------------------------------------------- ingest

def test_slugify_has_date():
    import re
    assert re.match(r"^my_data_\d{8}$", ingest.slugify("/tmp/My Data.csv"))


def test_language_detection_zh():
    df = pd.DataFrame({"城市": ["北京", "上海"], "价格": [1, 2]})
    assert ingest.detect_language(df) == "zh"


def test_language_detection_en():
    df = pd.DataFrame({"city": ["nyc", "la"], "price": [1, 2]})
    assert ingest.detect_language(df) == "en"


def test_unsupported_input():
    with pytest.raises(ingest.UnsupportedInputError):
        ingest.input_kind("photo.jpg")


# ---------------------------------------------------------------- profiling

def test_churn_profile_targets(churn_profile):
    _, prof = churn_profile
    assert prof.binary_target == "Churn"
    assert prof.binary_target_positive == "Yes"
    assert "TotalCharges" in prof.numeric_cols          # text column coerced
    assert prof.entity_col == "customerID"
    assert prof.numeric_target is None                  # "y" hint must not fire


# ---------------------------------------------------------------- domains

def test_churn_triggers_d_ec(churn_profile):
    _, prof = churn_profile
    assert prof.domains == ["D_EC"]


def test_healthcare_signals():
    df = pd.DataFrame({
        "patient_id": [f"p{i}" for i in range(100)],
        "age": np.random.randint(20, 90, 100),
        "diagnosis": np.random.choice(["malignant", "benign"], 100),
        "radius_mean": np.random.rand(100),
    })
    _, prof = make_profile(df)
    assert "D_HC_DX" in prof.domains


def test_no_domain_falls_back_to_gen():
    df = pd.DataFrame({"a": np.random.rand(50), "b": np.random.rand(50),
                       "c": np.random.choice(list("xyz"), 50)})
    _, prof = make_profile(df)
    assert prof.domains == ["D_GEN"]


# ---------------------------------------------------------------- discovery

def test_discovery_ledger_is_complete(churn_profile):
    _, prof = churn_profile
    run, skipped = discover_tasks(prof)
    ids = {s.task_id for s in run} | {s.task_id for s in skipped}
    active_pools = {"universal", "structural", "D_GEN", "D_EC"}
    declared = {t for t, s in REGISTRY.items() if s.pool in active_pools}
    assert ids == declared                      # nothing silently dropped
    assert {s.task_id for s in run} & {s.task_id for s in skipped} == set()
    universal_ids = {t for t, s in REGISTRY.items() if s.pool == "universal"}
    assert universal_ids <= ids                 # T01–T08 all evaluated


def test_discovery_has_exhibit_a_candidate(churn_profile):
    _, prof = churn_profile
    run, _ = discover_tasks(prof)
    assert any(s.money_score == 3 for s in run)


# ---------------------------------------------------------------- analyzers

def test_t02_correlation_known_answer():
    rng = np.random.RandomState(0)
    x = rng.rand(300)
    df = pd.DataFrame({"x": x, "y": 2 * x + rng.rand(300) * 1e-6,
                       "z": rng.rand(300)})
    df2, prof = make_profile(df)
    res = REGISTRY["T02_corr_matrix"].analyzer(df2, prof, {})
    top = res.facts["top"]
    assert {top["a"], top["b"]} == {"x", "y"}
    assert top["pearson"] > 0.999


def test_t17_threshold_scan_curve_monotone(churn_profile):
    df, prof = churn_profile
    res = REGISTRY["T17_threshold_scan"].analyzer(df, prof, {})
    assert res.status == "ok"
    recalls = [s["recall"] for s in res.data_for_d3["scan"]]
    assert all(a >= b - 1e-9 for a, b in zip(recalls, recalls[1:]))  # non-increasing
    assert 0.05 <= res.data_for_d3["threshold"] <= 0.95


def test_second_diff_nonlinearity():
    assert second_diff_nonlinearity([0, 1, 2, 3, 4]) == pytest.approx(0.0)
    assert second_diff_nonlinearity([0, 0, 0, 1]) > 0


def test_dx09_formula_verified_on_wdbc():
    from sklearn.datasets import load_breast_cancer
    d = load_breast_cancer(as_frame=True)
    df = d.frame.rename(columns=lambda c: c.replace(" ", "_"))
    df["diagnosis"] = df.pop("target").map({0: "malignant", 1: "benign"})
    df["patient_id"] = [f"p{i}" for i in range(len(df))]
    df2, prof = make_profile(df)
    assert "D_HC_DX" in prof.domains
    res = REGISTRY["D_HC_DX_09_diagnostic_formula"].analyzer(df2, prof, {})
    assert res.status == "ok"
    assert res.facts["auc"] > 0.9
    m = res.facts["cutoff_05"]
    assert m["tp"] + m["fp"] + m["fn"] + m["tn"] > 100   # confusion matrix real


# ---------------------------------------------------------------- scenarios

def test_scenarios_grammar():
    from pardus.synthesis.scenarios import build_scenarios, BANNED
    curve = [{"x": t / 10, "y": 1 - t / 10} for t in range(1, 10)]
    sc = build_scenarios(curve, inflection_x=0.4, lang="en",
                         axis_label="cutoff", outcome_label="recall")
    assert len(sc.blocks) == 6
    assert sum(b.starred for b in sc.blocks) == 1
    assert sc.deferred_line          # probabilities deferred without history
    import re
    for b in sc.blocks:
        assert len(re.findall(r"\d", b.outcome)) >= 3
        text = " ".join([b.trigger, b.outcome, b.decision]).lower()
        assert not any(re.search(rf"\b{w}\b", text) for w in BANNED)


def test_probability_rules():
    from pardus.synthesis.scenarios import build_scenarios, derive_probabilities
    curve = [{"x": t / 10, "y": 1 - t / 10} for t in range(1, 10)]
    sc = build_scenarios(curve, 0.4, "en", "cutoff", "recall")
    moves = list(np.random.RandomState(0).normal(0.4, 0.25, 60))
    derive_probabilities(sc, moves, [0.15, 0.35, 0.42, 0.6, 0.8])
    assert sc.ribbon is not None
    total = sum(c["pct"] for c in sc.ribbon)
    assert total == 100
    assert 3 <= sc.ribbon[5]["pct"] <= 8
    assert sc.ribbon[1]["pct"] <= 40


# ---------------------------------------------------------------- render

def test_report_self_contained(tmp_path, churn_profile):
    from pardus.workers import run_tasks
    from pardus.synthesis import synthesize
    from pardus.render.html import build_html, self_containment_violations
    df, prof = churn_profile
    cfg = PardusConfig(out_dir=str(tmp_path))
    run, skipped = discover_tasks(prof)
    fast = [s for s in run if s.task_id in
            ("T01_dist_per_col", "T02_corr_matrix", "T05_topk_per_metric",
             "T19_target_heatmap", "T18_flow")]
    results = run_tasks("data/churn_data.csv", prof, fast, cfg)
    report = synthesize(prof, results, skipped, cfg)
    html = build_html(report)
    assert self_containment_violations(html) == []
    assert "pardusBootstrap" in html
    assert len(report.chapters) == 14
