"""Tests for the ML explorer (part 2) on real open data: Diabetes 130 (CC BY 4.0)."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "datasets" / "diabetes130"))

pytest.importorskip("interpret")
pytest.importorskip("lightgbm")
import common  # noqa: E402
import ml_explore  # noqa: E402
import prepare  # noqa: E402


@pytest.fixture(scope="module")
def cohort():
    if not (ROOT / "datasets/diabetes130/diabetic_data.csv").exists():
        pytest.skip("Diabetes 130 not downloaded")
    return prepare.build().sample(6000, random_state=1).reset_index(drop=True)


def test_cohort_matches_paper_shape():
    if not (ROOT / "datasets/diabetes130/diabetic_data.csv").exists():
        pytest.skip("Diabetes 130 not downloaded")
    c = prepare.build()
    assert abs(len(c) - 69_984) < 50  # Strack 2014 cohort size
    assert "patient_nbr" not in c and "encounter_id" not in c


def test_runs_and_ranks(cohort):
    r = ml_explore.run(cohort, "readmit_30d", group="diag_1_group")
    assert r["drivers"] and r["drivers"][0]["ebm_rank"] == 1
    assert set(r["performance_on_held_back"]) == {"ebm", "lightgbm", "logistic"}
    assert r["group_prediction"]["rows"]
    assert not {"patient_nbr", "encounter_id"} & {d["column"] for d in r["drivers"]}


def test_no_score_for_a_group_of_fewer_than_10_patients(cohort):
    """Safety review, 18 Nov: the explorer file held a model score for 17 groups of exactly 1 patient."""
    r = ml_explore.run(cohort, "readmit_30d")
    held = 0
    for d in r["drivers"]:
        col = cohort[d["column"]]
        counts = col.astype(object).where(col.notna(), "missing").astype(str).value_counts()
        for b in d["curve"]:
            if "bin" not in b:
                held += b["bins_not_shown_under_10_patients"]
            elif not pd.api.types.is_numeric_dtype(col):
                assert counts.get(b["bin"], 0) >= 10, (d["column"], b["bin"])
    assert held > 0
    assert all(b["n"] >= 10 for m in r["performance_on_held_back"].values() for b in m["calibration"])
    y, p = np.array([0, 1] * 25), np.linspace(0.1, 0.9, 50)
    assert [b["n"] for b in ml_explore._calibration(y, p)] == [10] * 5  # 50 rows: 5 bins of 10, not 10 of 5
    assert ml_explore._calibration(y[:15], p[:15]) == []


def test_shuffled_outcome_finds_nothing(cohort):
    """Negative control: break every link; the models must do no better than a coin."""
    d = cohort.copy()
    d["readmit_30d"] = np.random.default_rng(0).permutation(d["readmit_30d"].to_numpy())
    r = ml_explore.run(d, "readmit_30d")
    for m in r["performance_on_held_back"].values():
        assert 0.40 < m["auc"] < 0.60


def test_leaked_answer_is_left_out(cohort):
    d = cohort.copy()
    d["answer_copy"] = d["readmit_30d"]
    cols, left_out = ml_explore._columns(d, "readmit_30d")
    assert "answer_copy" not in cols and "leak" in left_out["answer_copy"]


def test_odd_column_names_and_infinite_values_do_not_crash(cohort):
    """Red team, 18 Nov: quotes, commas or colons in a column name crashed LightGBM; an infinite value crashed sklearn."""
    d = cohort.rename(columns={"num_medications": 'meds "count": a,b', "time_in_hospital": "<b>days</b>"})
    d["ratio"] = d["num_lab_procedures"] / d["num_procedures"]  # division by zero gives infinite values
    r = ml_explore.run(d, "readmit_30d")
    assert 'meds "count": a,b' in r["columns_used"] and r["cleaning"]["infinite_values_set_missing"] > 0
    assert {x["column"] for x in r["drivers"]} == set(r["columns_used"])


def test_explorer_and_judge_hold_back_the_same_rows(cohort):
    sys.path.insert(0, str(ROOT / "engine"))
    import judge

    r = ml_explore.run(cohort, "readmit_30d")
    assert r["held_back_rows_fingerprint"] and r["library_versions"]["python"]
    res = judge.judge(cohort, "readmit_30d", r, adjust=["age", "gender"], use_dowhy=False)
    assert res["unseen_rows_checked_against_explorer"]
    assert res["unseen_rows_fingerprint"] == r["held_back_rows_fingerprint"]
    assert "max_glu_serum" in r["columns_used"]  # "None" = test not done: a real answer, kept


def test_patient_column_is_used_to_split_and_never_tested(cohort):
    """A made-up patient label on the open cohort sample: about 3 rows per label (test of the split only)."""
    d = cohort.copy()
    d["patient_nbr"] = np.arange(len(d)) // 3 + 50_000
    r = ml_explore.run(d, "readmit_30d", patient="patient_nbr")
    assert r["split_by_patient"] and r["patients"] == 2000 and "patient_nbr" not in r["columns_used"]
    assert "patient column" in r["columns_left_out"]["patient_nbr"]
    import judge

    res = judge.judge(d, "readmit_30d", r, adjust=["age", "gender"], use_dowhy=False)
    assert res["split_by_patient"] and res["unseen_rows_checked_against_explorer"]


def test_a_number_column_with_one_value_on_the_learn_rows_is_left_out(cohort):
    """A flag that only varies on unseen rows gives the explorer nothing to learn from."""
    df = cohort.head(3000).reset_index(drop=True)
    _, unseen = common.split_rows(df["readmit_30d"].to_numpy(), None, common.SEED)
    df["rare_flag"] = 0.0
    df.loc[unseen[0], "rare_flag"] = 1.0
    out = ml_explore.run(df, "readmit_30d")
    assert "rare_flag" not in out["columns_used"]
    assert out["columns_left_out"]["rare_flag"] == "only one value"


def test_a_missing_or_one_value_outcome_stops_with_a_plain_message():
    """An outcome column that is absent, or holds only one value, stops the run with a sentence, not a crash."""
    d = pd.DataFrame({"x": np.arange(300) % 7, "y": np.ones(300, dtype=int)})
    with pytest.raises(ValueError, match="only one value"):
        ml_explore.run(d, "y")
    with pytest.raises(ValueError, match="no column named"):
        ml_explore.run(d, "readmitted")


def test_stability_candidates_match_full_explorer_judgments(cohort, monkeypatch):
    import stability

    columns = ["age", "gender", "time_in_hospital", "number_inpatient", "num_medications", "readmit_30d"]
    table = cohort.loc[:, columns].sample(n=1200, random_state=5)
    limited = stability.one_split(table, "readmit_30d", seed=7)
    explore = ml_explore.run

    def full_explorer(*args, **kwargs):
        kwargs.pop("candidates_only")
        return explore(*args, **kwargs)

    monkeypatch.setattr(ml_explore, "run", full_explorer)
    assert limited == stability.one_split(table, "readmit_30d", seed=7)


def test_external_check_screens_predictors_using_learning_rows_only(cohort, monkeypatch):
    columns = ["age", "gender", "time_in_hospital", "number_inpatient", "num_medications", "readmit_30d"]
    training = cohort.loc[:, columns].iloc[:450]
    checked = cohort.loc[:, columns].iloc[450:750]
    screening_sizes = []
    original = ml_explore._columns

    def record_screening(table, *args):
        screening_sizes.append(len(table))
        return original(table, *args)

    monkeypatch.setattr(ml_explore, "_columns", record_screening)
    monkeypatch.setattr(ml_explore, "_auc", lambda *_: 0.99999)
    result = ml_explore.run(training, "readmit_30d", external_check=checked)
    assert screening_sizes == [result["rows_learn"]]
    assert result["rows_checked"] == len(checked)
    assert set(result["performance_on_held_back"]) == {"ebm", "lightgbm", "logistic", "ensemble"}
    assert all(model["auc"] == 0.99999 for model in result["performance_on_held_back"].values())


def test_masked_neighbors_uses_only_learning_statistics():
    train = pd.DataFrame({"value": pd.array([1] * 10 + [10] * 10, dtype="Int64"), "result": ["a", "b"] * 10})
    check = pd.DataFrame({"value": pd.array([1, 10, None], dtype="Int64"), "result": ["a", "a", None]})
    labels = np.repeat([0, 1], 10)
    forecast = ml_explore._masked_neighbors(train, labels, check)
    assert forecast[0] < 0.5 < forecast[1]
    assert forecast[2] == pytest.approx(0.5)
    assert forecast[0] == pytest.approx(ml_explore._masked_neighbors(train, labels, check.iloc[:1])[0])


def test_masked_neighbors_requires_shared_measurements():
    train = pd.DataFrame({"value": [1.0, 2.0] * 10 + [np.nan] * 20})
    labels = np.repeat([0, 1], 20)
    check = pd.DataFrame({"value": [1.0, np.nan]})
    forecast = ml_explore._masked_neighbors(train, labels, check)
    assert forecast[0] < 0.01
    assert forecast[1] == pytest.approx(0.5)


def test_measurement_blend_learns_profiles_without_other_check_rows():
    from site_risk import blend_measurement_risk

    train = pd.DataFrame({"test": ["normal"] * 12 + ["high"] * 12})
    check = pd.DataFrame({"test": ["normal", "high", "new"]})
    labels = np.repeat([0, 1], 12)
    sites = np.tile(["a", "b"], 12)
    forecast = blend_measurement_risk(train, labels, check, sites, np.full(3, 0.5))
    assert forecast[0] < 0.5 < forecast[1]
    assert forecast[2] == pytest.approx(0.5)
    single = blend_measurement_risk(train, labels, check.iloc[:1], sites, np.full(1, 0.5))
    assert single[0] == pytest.approx(forecast[0])


def test_measurement_blend_checks_site_alignment():
    train = pd.DataFrame({"value": [1, 2, 1, 2], "outcome": [0, 1, 0, 1]})
    with pytest.raises(ValueError, match="site for every learning row"):
        ml_explore.run(train, "outcome", external_check=train, measurement_blend_sites=["a"])


def test_correlated_numeric_distance_uses_only_shared_values():
    from site_risk import _numeric_gaps, _observed_patterns

    learning = np.array([[0.0, 0.0], [0.0, np.nan]])
    checking = np.array([[1.0, 1.0]])
    groups = _observed_patterns(learning)
    correlated = _numeric_gaps(learning, checking, np.ones((2, 2)), groups)
    independent = _numeric_gaps(learning, checking, np.eye(2), groups)
    assert correlated[0, 0] == pytest.approx(np.sqrt(2))
    assert independent[0, 0] == pytest.approx(2.0)
    assert correlated[0, 1] == independent[0, 1] == pytest.approx(1.0)


def test_correlated_neighbors_preserves_missing_support():
    from site_risk import correlated_neighbors

    train = pd.DataFrame({"measurement": [0.0, 1.0] * 6 + [np.nan] * 12})
    check = pd.DataFrame({"measurement": [1.0, np.nan]})
    labels = np.repeat([0, 1], 12)
    fields = ml_explore._neighbor_fields(train, check)
    probabilities = correlated_neighbors(fields, labels, len(check))
    assert probabilities[0] < 0.01
    assert probabilities[1] == pytest.approx(0.5)


def test_site_calibration_preserves_order_and_ties():
    from site_risk import calibrate_measurement_risk

    observed = np.array([0, 0, 1, 1])
    prediction = np.array([0.15, 0.5, 0.5, 0.75])
    result = calibrate_measurement_risk([prediction, prediction + 0.01], [observed, observed], prediction, 0.5)
    assert result[0] < result[1] == result[2] < result[3]
    assert not np.array_equal(result, prediction)


def test_measurement_blend_aligns_sites_after_duplicate_cleaning(monkeypatch):
    rng = np.random.default_rng(7)
    learn = pd.DataFrame(
        {"pressure": rng.normal(130, 25, 160), "pulse": rng.normal(80, 18, 160), "y": np.tile([0, 1], 80)}
    )
    train = pd.concat([learn.iloc[:80], learn.iloc[:8], learn.iloc[80:]], ignore_index=True)
    groups = ["a"] * 80 + ["repeated"] * 8 + ["b"] * 80
    seen = []

    def record(table, labels, checking, learning_sites):
        assert len(table) == len(labels) == len(learning_sites)
        seen.append(set(learning_sites))
        return np.full(len(checking), labels.mean())

    monkeypatch.setattr(ml_explore, "_measurement_forecast", record)
    result = ml_explore.run(train, "y", external_check=learn.iloc[:20], measurement_blend_sites=groups)
    assert result["rows_learn"] == 160
    assert seen == [{"a", "b"}, {"b"}, {"a"}]


def test_observed_likelihood_omits_missing_and_unseen_measurements():
    training = pd.DataFrame({"result": ["normal"] * 4 + ["elevated"] * 4, "count": [5, 5, 6, 6, 7, 7, 8, 8]})
    checked = pd.DataFrame({"result": ["future code", "normal", "elevated"], "count": [np.nan, np.nan, 8]})
    forecast = ml_explore._observed_likelihood(training, np.repeat([0, 1], 4), checked)
    assert forecast[0] == 0.5
    assert forecast[1] < 0.5 < forecast[2]


def test_tabforest_overlay_uses_only_high_coverage_rows(monkeypatch, tmp_path):
    import site_pretrained

    train = pd.DataFrame(np.ones((2, 10)))
    labels = np.array([0, 1])
    check = pd.DataFrame(np.ones((3, 10)))
    check.iloc[1, 0] = np.nan
    check.iloc[2, :2] = np.nan
    forecast = np.full(3, 0.3)
    checkpoint = tmp_path / "checkpoint.pt"

    def predict(learning, target, eligible, weights):
        assert learning is train and target is labels and weights == checkpoint
        assert eligible.index.tolist() == [0, 1]
        return np.full(len(eligible), 0.9)

    monkeypatch.setattr(site_pretrained, "_tabforest_probabilities", predict)
    result = site_pretrained.blend_tabforest_risk(train, labels, check, forecast, checkpoint)
    assert result == pytest.approx([0.6, 0.4, 0.3])
    assert forecast == pytest.approx([0.3, 0.3, 0.3])
    fallback = site_pretrained.blend_tabforest_risk(train, labels, check.iloc[2:], forecast[2:], checkpoint)
    assert fallback == pytest.approx([0.3])


def test_tabforest_overlay_rejects_unpinned_checkpoint(tmp_path):
    from site_pretrained import _tabforest_probabilities

    path = tmp_path / "checkpoint.pt"
    path.write_bytes(b"not the pinned checkpoint")
    with pytest.raises(ValueError, match="checkpoint SHA-256"):
        _tabforest_probabilities(pd.DataFrame(), np.array([]), pd.DataFrame(), path)


def test_dependence_tree_marginalizes_missing_parent_and_child():
    from site_dependence import _log_measurement_likelihood

    train = np.repeat([[0, 0], [1, 1]], 8, axis=0)
    check = np.array([[-1, -1], [0, -1], [-1, 1], [0, 0], [0, 1]])
    log_likelihood = _log_measurement_likelihood(train, check, [2, 2], [[1], []], 0)
    assert np.exp(log_likelihood) == pytest.approx([1.0, 0.5, 0.5, 0.375, 0.125])


def test_dependence_blend_predicts_each_record_independently():
    from site_dependence import blend_dependence_risk

    train = pd.DataFrame({"test": ["normal"] * 8 + ["abnormal"] * 8, "count": [0] * 8 + [1] * 8})
    labels = np.repeat([0, 1], 8)
    check = pd.DataFrame({"test": ["normal", "abnormal", "unknown"], "count": [np.nan, 1.0, np.nan]})
    forecast = blend_dependence_risk(train, labels, check, np.full(3, 0.5))
    assert forecast[0] < 0.5 < forecast[1]
    assert forecast[2] == pytest.approx(0.5)
    single = blend_dependence_risk(train, labels, check.iloc[:1], np.full(1, 0.5))
    assert single[0] == pytest.approx(forecast[0])


def test_exercise_likelihood_sums_over_unobserved_slope():
    from site_dependence import _exercise_likelihood

    train = np.repeat([[0], [1]], 8, axis=0)
    check = np.zeros((3, 1), dtype=int)
    groups = np.repeat([0, 1], 8)
    likelihood = _exercise_likelihood(train, check, [2], [[]], 0, groups, np.array([-1, 0, 1]))
    unknown, level, downsloping = np.exp(likelihood)
    assert unknown == pytest.approx(level + downsloping)


def test_exercise_blend_uses_recorded_exercise_with_missing_labs():
    from site_dependence import blend_exercise_risk

    train = pd.DataFrame(
        {
            "slope": ["1"] * 8 + ["3"] * 8,
            "oldpeak": [0.0] * 8 + [2.0] * 8,
            "chol": [180.0] * 8 + [240.0] * 8,
            "fbs": [0] * 8 + [1] * 8,
        }
    )
    check = pd.DataFrame(
        {
            "slope": ["3", "3", None],
            "oldpeak": [-2.0, 2.0, np.nan],
            "chol": [np.nan, 240.0, np.nan],
            "fbs": [np.nan, 1, np.nan],
        }
    )
    labels = np.repeat([0, 1], 8)
    result = blend_exercise_risk(train, labels, check, np.full(3, 0.5))
    assert result[0] > 0.5
    assert result[1:] == pytest.approx([0.5, 0.5])
    single = blend_exercise_risk(train, labels, check.iloc[0:1], np.full(1, 0.5))
    assert single[0] == pytest.approx(result[0])


def test_complete_profiles_preserve_estimates_for_partial_records():
    from site_risk import blend_complete_profile_risk

    train = pd.DataFrame({"test": ["normal"] * 12 + ["abnormal"] * 12, "count": [0.0] * 12 + [2.0] * 12})
    labels = np.repeat([0, 1], 12)
    sites = np.tile(["a", "b"], 12)
    check = pd.DataFrame({"test": ["normal", "abnormal", "abnormal"], "count": [0.0, 2.0, np.nan]})
    baseline = np.full(3, 0.5)
    result = blend_complete_profile_risk(train, labels, check, sites, baseline)
    assert result[0] < 0.5 < result[1]
    assert result[2] == baseline[2]
    one = blend_complete_profile_risk(train, labels, check.iloc[:1], sites, baseline[:1])
    assert one[0] == pytest.approx(result[0])


def test_risk_shrinkage_moves_only_incomplete_records_toward_neutral():
    from site_risk import shrink_incomplete_risk

    check = pd.DataFrame([[1.0, np.nan], [1.0, np.nan], [1.0, np.nan], [1.0, 1.0]])
    original = np.array([0.1, 0.8, 0.9, 0.9])
    adjusted = shrink_incomplete_risk(check, original)
    assert 0.1 < adjusted[0] < 0.5 < adjusted[1] < adjusted[2] < 0.9
    assert adjusted[3] == original[3]
    one = shrink_incomplete_risk(check.iloc[:1], original[:1])
    assert one[0] == pytest.approx(adjusted[0])


def test_default_screening_excludes_held_back_outcomes(cohort, monkeypatch):
    columns = ["age", "gender", "time_in_hospital", "number_inpatient", "num_medications", "readmit_30d"]
    table = cohort.loc[:, columns].iloc[:650]
    expected, _ = common.split_rows(table["readmit_30d"].to_numpy())
    original = ml_explore._columns
    observed = []

    def record_screening(learning, *args):
        observed.extend(learning.index)
        return original(learning, *args)

    monkeypatch.setattr(ml_explore, "_columns", record_screening)
    ml_explore.run(table, "readmit_30d")
    assert observed == expected.tolist()
