"""Tests for the Judge (part 3).

Real open data (Diabetes 130, CC BY 4.0) for the real checks; the made-up hospital table is read only
from tests/hidden_kit/, as the rules require.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "datasets" / "diabetes130"))
import judge  # noqa: E402

HAVE_DIABETES = (ROOT / "datasets/diabetes130/diabetic_data.csv").exists()


def test_bh_matches_hand_calculation():
    q = judge.bh([0.01, 0.04, 0.03, np.nan, 0.5])
    assert q[0] == pytest.approx(0.01 * 4 / 1)
    assert q[2] == pytest.approx(min(0.03 * 4 / 2, 0.04 * 4 / 3))
    assert np.isnan(q[3]) and q[4] == pytest.approx(0.5)


def test_e_value():
    ev, ev_ci = judge.e_value(2.0, 1.5, 2.7)
    assert ev == pytest.approx(2 + np.sqrt(2), abs=1e-3)
    assert ev_ci == pytest.approx(1.5 + np.sqrt(1.5 * 0.5), abs=1e-3)
    assert judge.e_value(0.5, 0.3, 1.2)[1] == 1.0  # interval holds 1


def test_fit_matches_statsmodels():
    sm = pytest.importorskip("statsmodels.api")
    r = np.random.default_rng(0)
    X = r.normal(size=(3000, 3))
    y = (r.random(3000) < 1 / (1 + np.exp(-(X @ [0.5, -0.3, 0.0]) + 2))).astype(int)
    a, b = judge._fit(y, X), sm.Logit(y, sm.add_constant(X)).fit(disp=0)
    assert np.allclose(a.params, b.params, atol=1e-6) and np.allclose(a.bse, b.bse, atol=1e-6)
    a, b = judge._fit(y, X, linear=True), sm.OLS(y, sm.add_constant(X)).fit(cov_type="HC1")
    assert np.allclose(a.params, b.params) and np.allclose(a.bse, b.bse)


def test_hidden_kit_planted_truths():
    """Made-up hospital table: comorbidity truly raises readmission; three noise columns do not."""
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    df = df.drop(columns=["admission_id", "los_days"])
    res = judge.judge(df, "readmit_30d", adjust=["age", "sex", "severity_score"], use_dowhy=False)
    g = {r["finding"]: r["grade"] for r in res["findings"]}
    assert g["comorbidity_score"] in ("A", "B")
    for noise in ["lab_sodium", "bed_floor", "staff_ratio"]:
        assert g[noise] not in ("A", "B"), noise
    for c in res["negative_controls"]:  # a shuffled column can look linked by pure chance (seed 7 makes
        assert g[c] != "A", c  # shuffled age p = 0.0003 here), but the effect floor stops an A


@pytest.fixture(scope="module")
def cohort():
    if not HAVE_DIABETES:
        pytest.skip("Diabetes 130 not downloaded")
    import prepare

    return prepare.build().sample(12000, random_state=3).reset_index(drop=True)


def _ml(cols):
    return {"columns_used": cols, "drivers": [{"column": c} for c in cols], "interactions": []}


COLS = [
    "medical_specialty",
    "number_inpatient",
    "discharge_disposition_id",
    "age",
    "gender",
    "num_medications",
    "a1c_tested",
    "diag_1_group",
]


def test_real_data_shuffled_outcome_gets_no_a_or_b(cohort):
    d = cohort.copy()
    d["readmit_30d"] = np.random.default_rng(0).permutation(d["readmit_30d"].to_numpy())
    res = judge.judge(
        d, "readmit_30d", _ml(COLS), pairs=[("a1c_tested", "diag_1_group")], adjust=["age", "gender"], use_dowhy=False
    )
    assert all(r["grade"] not in ("A", "B") for r in res["findings"])


def test_real_data_chosen_pair_is_tested_and_strong_link_found(cohort):
    res = judge.judge(
        cohort,
        "readmit_30d",
        _ml(COLS),
        pairs=[("a1c_tested", "diag_1_group")],
        adjust=["age", "gender", "diag_1_group", "medical_specialty"],
        use_dowhy=True,
    )
    by = {r["finding"]: r for r in res["findings"]}
    pair = by["a1c_tested x diag_1_group"]
    assert pair["source"] == "chosen" and pair["checks"]["enough_data"]["pass"]
    assert by["number_inpatient"]["grade"] in ("A", "B")  # past admissions: the strongest known driver
    dw = by["number_inpatient"]["checks"]["third_factor"]["dowhy"]
    assert isinstance(dw, dict) and dw["fake_cause"]["pass"]
    assert all(by[c]["grade"] not in ("A", "B") for c in res["negative_controls"])
    # a specialty with no readmissions must not break the adjusted fits (review finding, 17 Nov)
    assert by["number_inpatient"]["checks"]["third_factor"]["fitted"]
    assert not by["number_inpatient"]["checks"]["third_factor"]["fails_badly"]
    assert not any("patient" in k for r in res["findings"] for k in r)  # no per-patient output


def test_unknown_column_names_are_refused():
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    with pytest.raises(ValueError):
        judge.judge(df, "readmit_30d", adjust=["no_such_column"], use_dowhy=False)


def test_site_and_time_blocks_are_checked():
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv").drop(
        columns=["admission_id"]
    )
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    assert set(res["site_or_time_columns"]) == {"period", "ward"}
    r = next(r for r in res["findings"] if r["finding"] == "comorbidity_score")
    assert isinstance(r["checks"]["data_quality"]["site_or_time_check"], list)


def test_a_crashing_dowhy_check_is_reported_not_hidden(monkeypatch):
    """A refuter that crashes is a failed check, and the run must say so (the command line then exits 2)."""
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    df = df.drop(columns=["admission_id", "los_days"])

    def boom(*a, **k):
        raise RuntimeError("refuter crashed")

    monkeypatch.setattr(judge, "dowhy_refute", boom)
    res = judge.judge(df, "readmit_30d", adjust=["age", "sex", "severity_score"], use_dowhy=True)
    assert res["dowhy_errors"] and all("refuter crashed" in e for e in res["dowhy_errors"])
    assert all(r["grade"] != "A" for r in res["findings"] if r["kind"] == "main")


def test_missing_dowhy_stops_the_run(monkeypatch):
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    monkeypatch.setitem(sys.modules, "dowhy", None)  # makes "import dowhy" fail
    with pytest.raises(ImportError):
        judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=True)


# ---- guards added after the red-team review of 18 Nov 2026 (made-up table from tests/hidden_kit only)


def _kit():
    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    return df.drop(columns=["admission_id", "los_days"])


def test_a_column_that_leaks_the_answer_is_flagged_and_cannot_reach_a():
    df = _kit()
    rng = np.random.default_rng(1)
    df["followup_score"] = (df["readmit_30d"] * 2.0 + rng.normal(size=len(df))).round(1)  # known only after the outcome
    res = judge.judge(df, "readmit_30d", use_dowhy=False)
    assert "followup_score" in res["possible_leaks"] and res["possible_leaks"]["followup_score"] >= 0.8
    r = next(r for r in res["findings"] if r["finding"] == "followup_score")
    assert r["grade"] != "A" and not r["checks"]["data_quality"]["pass"]
    assert "possible leak" in r["checks"]["data_quality"]["issues"][0]
    assert "followup_score" not in res["adjusted_for"]  # it must not "explain away" the real links


def test_missing_is_never_the_group_a_finding_is_about():
    df = _kit()
    rng = np.random.default_rng(2)
    gone = np.where(df["readmit_30d"] == 1, rng.random(len(df)) < 0.6, rng.random(len(df)) < 0.05)
    df["ward"] = df["ward"].where(~gone)  # missing far more often when readmitted
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "ward")
    assert "missing" not in str(r["focus"])
    assert all("=missing" not in str(x["focus"]) for x in res["findings"])


def test_cleaning_missing_codes_copies_and_infinite_values():
    common = judge.common
    rng = np.random.default_rng(3)
    df = pd.DataFrame(
        {
            "y": rng.integers(0, 2, 2000),
            "score": rng.integers(0, 12, 2000).astype(float),
            "lab": rng.normal(140, 4, 2000),
            "ratio": rng.normal(1, 0.1, 2000),
        }
    )
    df.loc[:599, "score"] = -1  # "missing" written as -1
    df.loc[:599, "lab"] = 999  # ... and as 999
    df.loc[5, "ratio"] = np.inf
    out, notes = common.clean(df, "y")
    assert notes["missing_codes"]["score"] == [{"value": -1.0, "rows": 600}]
    assert notes["missing_codes"]["lab"] == [{"value": 999.0, "rows": 600}]
    assert out["score"].isna().sum() == 600 and out["lab"].isna().sum() == 600
    assert notes["infinite_values_set_missing"] == 1 and np.isnan(out.loc[5, "ratio"])
    kit = _kit()
    few, n1 = common.clean(pd.concat([kit, kit.iloc[:2]]), "readmit_30d")  # 2 identical rows: could be two people
    many, n2 = common.clean(pd.concat([kit, kit, kit]), "readmit_30d")  # every row three times: copies
    assert len(few) == len(kit) + 2 and n1["identical_rows"] == 2 and n1["identical_rows_dropped"] == 0
    assert len(many) == len(kit) and n2["identical_rows_dropped"] == 2 * len(kit)
    assert common.clean(kit, "readmit_30d")[1]["missing_codes"] == {}  # a clean table is left alone
    coded = pd.DataFrame({"y": [0, 1] * 500, "ward": ["A", "B", "C", "D"] * 250, "n": list(range(5)) * 200})
    kept, n3 = common.clean(coded, "y")  # a few coded columns: look-alikes
    assert len(kept) == 1000 and n3["identical_rows"] > 900 and n3["identical_rows_dropped"] == 0


def test_copied_rows_do_not_turn_noise_into_findings():
    """Every row three times puts copies on both sides of the learn / unseen split (red team: 3 false B)."""
    kit = _kit()
    kit["readmit_30d"] = np.random.default_rng(4).permutation(kit["readmit_30d"].to_numpy())
    res = judge.judge(pd.concat([kit, kit, kit], ignore_index=True), "readmit_30d", adjust=["age"], use_dowhy=False)
    assert res["rows"] == len(kit) and res["cleaning"]["identical_rows_dropped"] == 2 * len(kit)
    assert all(r["grade"] not in ("A", "B") for r in res["findings"])


def test_a_real_column_named_like_a_control_is_not_overwritten():
    df = _kit()
    df["shuffled_period"] = df["comorbidity_score"]  # "period" is the first column, so its control collides
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    assert "_shuffled_period" in res["negative_controls"] and "shuffled_period" not in res["negative_controls"]
    real = next(r for r in res["findings"] if r["finding"] == "shuffled_period")
    assert real["source"] != "negative_control" and real["grade"] in ("A", "B")  # still the real comorbidity link


# ---- one ID rule and one small-group rule for every part (safety review, 18 Nov 2026)


def test_id_rule_catches_ids_names_and_dates_of_birth_but_keeps_codes_and_measurements():
    common = judge.common
    rng = np.random.default_rng(0)
    n = 2000
    t = pd.DataFrame(
        {
            "patient_nbr": rng.integers(1, 900, n) + 10_000_000,  # an ID that repeats
            "visit_no": pd.Series(np.arange(n) + 5.0).where(rng.random(n) > 0.01),  # unique, with a few blanks
            "patient_fullname": [f"Name {i % 1500}" for i in range(n)],
            "date_of_birth": [f"19{50 + i % 40}-0{1 + i % 9}-{10 + i % 18}" for i in range(n)],
            "MRN": rng.integers(1, 1200, n),
            "patientId": np.arange(n) % 700,
            "discharge_disposition_id": rng.integers(1, 27, n),  # a code column, named like an ID
            "num_lab_procedures": rng.integers(1, 130, n),
            "lab_sodium": rng.normal(140, 4, n),  # every value different
            "ward": rng.choice(list("ABCD"), n),
        }
    )
    flagged = {c for c in t.columns if common.id_like(c, t[c])}
    assert flagged == {"patient_nbr", "visit_no", "patient_fullname", "date_of_birth", "MRN", "patientId"}


def test_an_id_that_repeats_is_not_judged_and_tiny_groups_get_no_rate():
    df = _kit()
    rng = np.random.default_rng(6)
    df["patient_nbr"] = rng.integers(1, 900, len(df)) + 10_000_000
    df["rare_events"] = 0
    df.loc[df.index[:5], "rare_events"] = 1
    df.loc[df.index[5:9], "rare_events"] = 2  # 9 patients above zero
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    names = {r["finding"] for r in res["findings"]}
    assert "patient_nbr" not in names and not any("patient_nbr" in n for n in names)
    r = next(r for r in res["findings"] if r["finding"] == "rare_events")
    assert not r.get("rates")  # no "5 of 9 patients" on any page

    def no_small_n(v):
        if isinstance(v, dict):
            for k, w in v.items():
                if k.startswith("n_") and isinstance(w, int):
                    assert w >= 10, (k, w)
                no_small_n(w)
        elif isinstance(v, list):
            for w in v:
                no_small_n(w)

    no_small_n(res["findings"])


# ---- one reader, and the Judge checks the explorer file is about the same rows (review, 18 Nov 2026)


def test_none_is_an_answer_not_a_missing_value(tmp_path):
    """pandas' default reader turned "None" (test not done) into missing, so the explorer dropped max_glu_serum
    as "95% missing" and the Judge never saw it."""
    f = tmp_path / "t.csv"
    f.write_text(
        "y,test_result,other\n"
        + "\n".join(f"{i % 2},{'None' if i % 20 else 'High'},{'?' if i % 3 == 0 else 'a'}" for i in range(400))
        + "\n"
    )
    t = judge.common.read_table(f)
    assert t["test_result"].isna().sum() == 0 and (t["test_result"] == "None").mean() == 0.95
    assert t["other"].isna().mean() > 0.3  # "?" and blanks are still missing
    assert judge.read_table is judge.common.read_table


def test_the_judge_refuses_an_explorer_file_from_another_table_or_another_split():
    df = _kit()
    cols = [c for c in df.columns if c != "readmit_30d"]
    base = {
        "columns_used": cols,
        "drivers": [{"column": c} for c in cols],
        "interactions": [],
        "outcome": "readmit_30d",
        "rows": len(df),
        "seed": 7,
    }
    ok = judge.judge(df, "readmit_30d", dict(base), adjust=["age"], use_dowhy=False)
    assert ok["unseen_rows_fingerprint"] and not ok["unseen_rows_checked_against_explorer"]
    same = judge.judge(
        df,
        "readmit_30d",
        dict(base, held_back_rows_fingerprint=ok["unseen_rows_fingerprint"]),
        adjust=["age"],
        use_dowhy=False,
    )
    assert same["unseen_rows_checked_against_explorer"]
    for wrong in (
        dict(base, rows=len(df) + 5),
        dict(base, outcome="los_days"),
        dict(base, held_back_rows_fingerprint="0" * 16),
    ):
        with pytest.raises(ValueError):
            judge.judge(df, "readmit_30d", wrong, adjust=["age"], use_dowhy=False)
    other_seed = judge.judge(df, "readmit_30d", dict(base, seed=11), adjust=["age"], use_dowhy=False)
    assert other_seed["seed"] == 11  # the Judge follows the explorer's seed
    assert other_seed["unseen_rows_fingerprint"] != ok["unseen_rows_fingerprint"]


# ---- grades that turned on noise (statistics review, 18 Nov 2026)


def _rec(**checks):
    base = {
        "enough_data": {"pass": True},
        "many_tests": {"pass": True, "q": 0.01},
        "unseen_rows": {"pass": False, "fitted": True, "same_direction": True, "power": 0.6},
        "big_enough": {"pass": True},
        "third_factor": {"pass": True},
        "analysis_choices": {"pass": True},
        "random_splits": {"pass": True},
        "data_quality": {"pass": True},
    }
    for k, v in checks.items():
        base[k] = {**base[k], **v}
    return judge._grade({"checks": base})


def test_needs_more_data_only_when_more_data_is_all_that_is_missing():
    """A pair that failed analysis choices, random splits and data quality was graded ? and sat on Watch."""
    assert _rec()["grade"] == "?"
    r = _rec(analysis_choices={"pass": False}, random_splits={"pass": False})
    assert r["grade"] == "C" and "more data alone would not settle it" in r["why"]
    assert _rec(big_enough={"pass": False})["grade"] == "?"  # size is measured on the same too-few rows
    assert _rec(unseen_rows={"same_direction": False})["grade"] == "C"


def test_the_group_picked_is_the_one_we_can_be_most_sure_differs():
    """Largest odds ratio outright picked age 10 to 20 (365 rows) over age 50 to 60 (thousands of rows)."""
    rng = np.random.default_rng(8)
    n = 6000
    g = rng.choice(["big", "tiny", "rest"], n, p=[0.45, 0.03, 0.52])
    p = np.select([g == "big", g == "tiny"], [0.30, 0.38], 0.20)  # tiny is further off, but only about 180 rows
    df = pd.DataFrame({"y": (rng.random(n) < p).astype(int), "g": g, "noise": rng.normal(size=n)})
    res = judge.judge(df, "y", adjust=["noise"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "g")
    assert r["focus"] in ("g=big", "g=rest")  # a big, steady group, not the tiny one
    assert r["rates"]["n_in_group"] > 2000


def test_a_link_at_the_size_floor_does_not_pass_on_one_lucky_draw():
    """diabetesMed = No was A with 0.763 on the unseen rows; on all rows it is 0.785, over the 0.77 bar, and it
    cleared the bar in only about half of 40 re-draws of the unseen rows."""
    if not HAVE_DIABETES:
        pytest.skip("Diabetes 130 not downloaded")
    import prepare

    df = prepare.build()[["readmit_30d", "diabetesMed", "age", "gender", "discharge_disposition_id"]]
    res = judge.judge(df, "readmit_30d", adjust=["age", "gender"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "diabetesMed")
    big = r["checks"]["big_enough"]
    assert big["odds_ratio_unseen"] <= 0.77 < big["odds_ratio_all_rows"]
    assert big["at_the_floor"] and not big["pass"] and r["grade"] != "A"
    assert "at the size floor" in big["issues"][0]  # the reason carries both numbers
    top = next(r for r in res["findings"] if r["finding"] == "discharge_disposition_id")
    assert top["checks"]["big_enough"]["pass"] and not top["checks"]["big_enough"]["at_the_floor"]


def test_a_design_that_cannot_be_solved_says_so_instead_of_returning_noise():
    """GitHub graded a pair B that this machine graded C: an analysis-choice refit had columns that added up to
    the constant, and inverting it returned rounding noise that differs from machine to machine."""
    r = np.random.default_rng(9)
    n = 4000
    g = r.integers(0, 3, n)
    D = np.column_stack([(g == i).astype(float) for i in range(3)])  # three group columns: they sum to 1
    x = r.normal(size=n)
    y = (r.random(n) < 1 / (1 + np.exp(-(0.5 * x - 1)))).astype(int)
    for linear in (False, True):
        ok = judge._fit(y, np.column_stack([x, D]), linear=linear)  # focus x is fine: a spare column is dropped
        ref = judge._fit(y, np.column_stack([x, D[:, :2]]), linear=linear)
        assert ok is not None and ok.kept.sum() == 3 and ok.kept[0]
        assert ok.params[1] == pytest.approx(ref.params[1], abs=1e-8) and ok.bse[1] == pytest.approx(
            ref.bse[1], abs=1e-8
        )
        bad = judge._fit(y, np.column_stack([D[:, 0], D[:, 1:]]), linear=linear)  # the focus itself is a combination
        assert bad is not None and not bad.kept[0] and np.isnan(judge._focus(bad)[0])
        twin = judge._fit(y, np.column_stack([x, 2 * x + 0.0]), linear=linear)  # focus copied by another column
        assert np.isnan(judge._focus(twin)[0])


# ---- several stays of one patient (next pass after the review, 18 Nov 2026; made-up table from tests/hidden_kit)


def _stays(seed: int = 0) -> pd.DataFrame:
    """About 2,000 made-up patients with 1 to 7 stays each; everything is the same within a patient and the
    outcome is shuffled across patients, so every link is false."""
    sys.path.insert(0, str(ROOT / "tests" / "hidden_kit"))
    from make_hospital import make

    p = make(2000, seed=40 + seed)
    p["readmit_30d"] = np.random.default_rng(500 + seed).permutation(p["readmit_30d"].to_numpy())
    rng = np.random.default_rng(80 + seed)
    reps = rng.integers(1, 8, len(p))
    df = p.loc[p.index.repeat(reps)].reset_index(drop=True)
    df.insert(1, "patient_id", np.repeat(np.arange(len(p)) + 5000, reps))
    df["admission_id"] = np.arange(len(df)) + 100000
    return df.sample(frac=1, random_state=4).reset_index(drop=True)


def test_a_patients_stays_all_land_on_one_side_of_every_split():
    common = judge.common
    df = _stays()
    who = common.patient_labels(df, "patient_id")
    y = df["readmit_30d"].to_numpy()
    learn, unseen = common.split_rows(y, who)
    assert not set(who[learn]) & set(who[unseen])
    assert 0.25 < len(unseen) / len(df) < 0.35 and abs(y[learn].mean() - y[unseen].mean()) < 0.03
    for a, b in common.half_splits(y, who, 5):
        assert not set(who[a]) & set(who[b]) and 0.45 < len(a) / len(df) < 0.55
    one_each = df.drop_duplicates("patient_id")
    assert common.patient_labels(one_each, "patient_id") is None  # one row per patient: nothing to keep together
    with pytest.raises(ValueError):
        common.patient_labels(df, "no_such_column")


def test_error_bars_count_patients_not_rows():
    """Every row copied 4 times under one patient label: the estimate is the same, the error bar must not shrink."""
    r = np.random.default_rng(1)
    n = 1500
    X = r.normal(size=(n, 2))
    y = (r.random(n) < 1 / (1 + np.exp(-(0.3 * X[:, 0] - 1)))).astype(int)
    once = judge._fit(y, X)
    X4, y4, who = np.tile(X, (4, 1)), np.tile(y, 4), np.tile(np.arange(n), 4)
    naive, by_patient = judge._fit(y4, X4), judge._fit(y4, X4, patients=who)
    assert by_patient.params == pytest.approx(once.params, abs=1e-6)
    assert naive.bse[1] == pytest.approx(once.bse[1] / 2, rel=0.01)  # 4 times the rows: half the error bar. Wrong.
    assert by_patient.bse[1] == pytest.approx(once.bse[1], rel=0.10)  # by patient: about the true one
    lin = judge._fit(y4, X4, linear=True, patients=who)
    assert lin.bse[1] == pytest.approx(judge._fit(y, X, linear=True).bse[1], rel=0.10)


def test_repeated_stays_of_noise_patients_find_nothing_when_split_by_patient():
    df = _stays(1)
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False, patient="patient_id")
    assert res["split_by_patient"] and res["patients"] == 2000 and res["repeated_id_columns"] == []
    assert "patient_id" not in {c for r in res["findings"] for c in r["columns"]}
    assert all(r["grade"] not in ("A", "B") for r in res["findings"])
    assert "patient_id" not in json_text(res).replace('"patient_column": "patient_id"', "")  # never written out


def test_a_repeating_patient_number_without_the_patient_option_is_called_out():
    df = _stays(2)
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    assert res["repeated_id_columns"] == ["patient_id"] and not res["split_by_patient"]


def json_text(res: dict) -> str:
    import json

    return json.dumps(res)


# ---- third factors chosen per finding, one measurement in two columns, and "everyone else" (next pass)


def _trap(n: int = 8000) -> pd.DataFrame:
    """home_visits has no effect of its own: it follows frailty_index, which does. Three stronger drivers rank
    above frailty_index, so "adjust for the explorer's top 3" misses it."""
    sys.path.insert(0, str(ROOT / "tests" / "hidden_kit"))
    from make_hospital import make

    df = make(n).drop(columns=["admission_id"])
    rng = np.random.default_rng(5)
    for c in ("troponin", "creatinine", "crp"):
        df[c] = rng.normal(0, 1, n).round(2)
    fr = rng.normal(0, 1, n)
    df["frailty_index"] = fr.round(2)
    df["home_visits"] = np.clip(np.round(3 + 1.5 * fr + rng.normal(0, 0.6, n)), 0, None)
    lin = (
        0.25 * df["comorbidity_score"]
        + 0.12 * df["los_days"]
        + 0.9 * (df["troponin"] + df["creatinine"] + df["crp"])
        + 0.45 * fr
        - 4.2
    ).to_numpy()
    df["readmit_30d"] = (rng.random(n) < 1 / (1 + np.exp(-lin))).astype(int)
    return df


def test_a_third_factor_that_is_a_column_is_found_for_the_finding_it_explains():
    res = judge.judge(_trap(), "readmit_30d", use_dowhy=False)
    assert res["third_factors"] == "chosen per finding"
    by = {r["finding"]: r for r in res["findings"]}
    assert "frailty_index" in by["home_visits"]["checks"]["third_factor"]["adjusted_for"]
    assert by["home_visits"]["grade"] != "A" and not by["home_visits"]["checks"]["third_factor"]["pass"]
    assert by["frailty_index"]["grade"] in ("A", "B")  # the real one is kept
    named = judge.judge(_trap(), "readmit_30d", adjust=["age"], use_dowhy=False)
    assert named["third_factors"] == "named"
    assert all(
        r["checks"]["third_factor"]["adjusted_for"] in (["age"], [])
        for r in named["findings"]
        if "third_factor" in r["checks"]
    )  # named third factors always win


def test_two_columns_that_are_one_measurement_are_listed_not_adjusted_for():
    df = _kit_with_stay()
    df["los_hours"] = (df["los_days"] * 24 + np.random.default_rng(9).normal(0, 3, len(df))).round()
    res = judge.judge(df, "readmit_30d", use_dowhy=False)
    by = {r["finding"]: r for r in res["findings"]}
    assert by["los_days"]["same_measurement_as"] == ["los_hours"]
    assert "los_hours" not in by["los_days"]["checks"]["third_factor"]["adjusted_for"]
    assert by["los_days"]["grade"] in ("A", "B")  # not erased by its own copy


def _kit_with_stay() -> pd.DataFrame:
    return pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv").drop(
        columns=["admission_id"]
    )


def test_a_group_is_compared_with_everyone_else_who_has_a_value():
    df = _kit()
    rng = np.random.default_rng(2)
    gone = np.where(df["readmit_30d"] == 1, rng.random(len(df)) < 0.6, rng.random(len(df)) < 0.05)
    df["ward"] = df["ward"].where(~gone)
    res = judge.judge(df, "readmit_30d", adjust=["age"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "ward")
    known = int(df["ward"].notna().sum())
    if r.get("rates"):
        assert r["rates"]["n_in_group"] + r["rates"]["n_rest"] == known  # the blank rows are on neither side
    assert r["grade"] not in ("A", "B")  # no ward differs once the blanks are set aside


# ---- how steady is each grade (engine/stability.py)


def test_stability_counts_grades_and_act_over_splits():
    import stability

    f = lambda grade, group, dec: {"grade": grade, "group": group, "decision": dec}  # noqa: E731
    splits = [
        {
            "seed": 7,
            "grade_counts": {"A": 1, "B": 1, "C": 0, "?": 0},
            "controls": {"shuffled_x": "C"},
            "findings": {"ward": f("A", "ward=C", "Act"), "age": f("B", "age", "Watch")},
        },
        {
            "seed": 8,
            "grade_counts": {"A": 1, "B": 0, "C": 1, "?": 0},
            "controls": {"shuffled_x": "B"},
            "findings": {
                "ward": f("A", "ward=D", "Act"),
                "age": f("C", "age", "Ignore"),
                "pair": f("C", "p", "Ignore"),
            },
        },
    ]
    res = stability.summarise(splits)
    by = {r["finding"]: r for r in res["findings"]}
    assert res["splits"] == 2 and res["shuffled_columns_graded_a_or_b"] == 1
    assert by["ward"]["grades"]["A"] == 2 and by["ward"]["act"] == 2 and by["ward"]["different_groups"] == 2
    assert by["age"]["grades"] == {"A": 0, "B": 1, "C": 1, "?": 0} and by["pair"]["splits_present"] == 1
    md = stability.to_markdown(res, "y")
    assert "On the Act list in every one of the 2 splits: ward" in md and "| pair |" not in md


def test_a_number_column_is_sized_top_quarter_against_bottom_quarter():
    """A count that is 0 for most patients: small per standard deviation, large for "any against none"."""
    rng = np.random.default_rng(11)
    n = 12000
    visits = (rng.random(n) < 0.12) * rng.integers(1, 4, n)  # 88% zero
    y = (rng.random(n) < np.where(visits > 0, 0.20, 0.10)).astype(int)
    df = pd.DataFrame({"y": y, "visits": visits, "noise": rng.normal(size=n)})
    res = judge.judge(df, "y", adjust=["noise"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "visits")
    big = r["checks"]["big_enough"]
    assert big["measure"] == "top quarter against bottom quarter" and big["pass"] and big["odds_ratio_unseen"] > 1.6
    if r.get("shape") is None:  # a straight line: per SD is the smaller number
        assert r["checks"]["unseen_rows"]["odds_ratio"]["or"] < big["odds_ratio_unseen"]
    else:  # rules of 21 and 22 Nov 2026: the only other shape is bent
        assert r["shape"] == "bent" and r["rates"]["shape"] == "bent"
    assert r["rates"]["lowest_quarter"] == "<= 0" and r["rates"]["n_lowest"] + r["rates"]["n_highest"] == n


def test_a_size_that_cannot_be_measured_says_so_and_never_prints_nan():
    """Found on the open-dataset scorecard (Singapore surgery, 0.6% deaths, age): the youngest quarter had under
    10 deaths on the unseen rows, the quarters could not be compared, and the reason read "at the size floor:
    odds ratio nan"."""
    rng = np.random.default_rng(5)
    n = 30000
    age = rng.uniform(20, 90, n)
    y = (rng.random(n) < 0.0004 * np.exp((age - 20) / 14)).astype(int)  # rare, and almost none when young
    df = pd.DataFrame({"y": y, "age": age, "noise": rng.normal(size=n)})
    res = judge.judge(df, "y", adjust=["noise"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "age")
    big = r["checks"]["big_enough"]
    assert big["could_not_be_measured_on"] and not big["pass"] and not big["at_the_floor"]
    assert "could not be measured" in big["issues"][0] and "nan" not in r["why"]


def test_size_falls_back_to_halves_when_a_quarter_has_too_few_events():
    """Rule of 19 Nov 2026 (A2): a rare outcome that rises with age. The youngest quarter of the unseen rows has too few events
    to compare with, so the size is measured on top half against bottom half instead of not at all."""
    rng = np.random.default_rng(5)
    n = 40000
    age = rng.uniform(20, 90, n)
    y = (rng.random(n) < 0.0008 * np.exp((age - 20) / 16)).astype(int)
    df = pd.DataFrame({"y": y, "age": age, "noise": rng.normal(size=n)})
    res = judge.judge(df, "y", adjust=["noise"], use_dowhy=False)
    r = next(r for r in res["findings"] if r["finding"] == "age")
    big = r["checks"]["big_enough"]
    assert big["measure"] == "top half against bottom half" and big["odds_ratio_unseen"] > 1.3 and big["pass"]
    assert not big["could_not_be_measured_on"]


def test_shared_group_requires_agreement_among_members_and_nonmembers():
    group = np.arange(4000) < 200
    duplicate = np.arange(4000) < 193
    different = np.arange(4000) < 170

    assert judge._same_group(group, duplicate)
    assert judge._same_group(group, ~duplicate)
    assert not judge._same_group(group, different)


def test_shared_group_leaves_room_for_a_separate_contrast():
    rng = np.random.default_rng(743)
    severity = np.repeat(["none", "single", "combined"], [3000, 1250, 1750])
    recorded = severity == "single"
    recorded[rng.choice(np.flatnonzero(recorded), size=55, replace=False)] = False
    risk = np.select([severity == "single", severity == "combined"], [0.45, 0.08], default=0.20)
    df = pd.DataFrame(
        {
            "severity": severity,
            "recorded": np.where(recorded, "yes", "no"),
            "outcome": (rng.random(len(severity)) < risk).astype(int),
        }
    )

    report = judge.judge(df, "outcome", controls=0, use_dowhy=False)
    by = {entry["finding"]: entry for entry in report["findings"]}

    assert by["severity"]["focus"] == "severity=combined"
    assert by["recorded"]["focus"] == "recorded=yes"
    assert by["recorded"]["checks"]["third_factor"]["adjusted_contrasts"] == {"severity": "severity=combined"}
    assert "shared_contrast_represented_by" not in by["recorded"]


def test_separate_group_choice_ignores_solver_noise(monkeypatch):
    # Both levels of a two-level remainder are one contrast: nudging one p-value by ~1e-11 must not change the group named.
    rng = np.random.default_rng(743)
    severity = np.repeat(["none", "single", "combined"], [3000, 1250, 1750])
    recorded = severity == "single"
    recorded[rng.choice(np.flatnonzero(recorded), size=55, replace=False)] = False
    risk = np.select([severity == "single", severity == "combined"], [0.45, 0.08], default=0.20)
    df = pd.DataFrame(
        {
            "severity": severity,
            "recorded": np.where(recorded, "yes", "no"),
            "outcome": (rng.random(len(severity)) < risk).astype(int),
        }
    )
    focus = {}
    for label, nudge in (("down", 1 - 1e-11), ("up", 1 + 1e-11)):
        original = judge.Finding.estimate

        def estimate(self, rows, covs=None, *args, original=original, nudge=nudge, **kwargs):
            a, b, p, d = original(self, rows, covs, *args, **kwargs)
            return a, b, (p * nudge if self.focus_name == "severity=combined" else p), d

        monkeypatch.setattr(judge.Finding, "estimate", estimate)
        report = judge.judge(df, "outcome", controls=0, use_dowhy=False)
        focus[label] = {e["finding"]: e["focus"] for e in report["findings"]}["severity"]
        monkeypatch.setattr(judge.Finding, "estimate", original)
    assert focus["down"] == focus["up"] == "severity=combined"


def test_shared_group_is_reported_once():
    rng = np.random.default_rng(943)
    severity = np.repeat(["none", "single", "combined"], [3000, 1250, 1750])
    recorded = severity == "single"
    recorded[rng.choice(np.flatnonzero(recorded), size=28, replace=False)] = False
    risk = np.where(severity == "single", 0.36, 0.19)
    df = pd.DataFrame(
        {
            "severity": severity,
            "recorded": np.where(recorded, "yes", "no"),
            "outcome": (rng.random(len(severity)) < risk).astype(int),
        }
    )

    report = judge.judge(df, "outcome", controls=0, use_dowhy=False)
    by = {entry["finding"]: entry for entry in report["findings"]}

    assert by["severity"]["focus"] == "severity=single"
    assert by["severity"]["grade"] == "B"
    assert by["recorded"]["shared_contrast_represented_by"] == "severity"
    assert by["recorded"]["grade"] == "C"
    assert by["recorded"]["exit"] == "Shared group contrast"


def test_in_table_outcome_rates_fail_data_quality_even_at_moderate_auc():
    group_size = 500
    counts = [45, 65, 90, 115, 140]
    outcome = np.concatenate([np.r_[np.ones(count), np.zeros(group_size - count)] for count in counts])
    encoded = np.repeat(np.array(counts) / group_size, group_size)
    data = pd.DataFrame({"y": outcome, "stored_rate": encoded, "prior_risk": encoded + 0.02})
    assert judge.matches_outcome_rate(data["stored_rate"] * 100, data["y"])
    assert not judge.matches_outcome_rate(data["prior_risk"], data["y"])

    audit = judge.judge(data, "y", use_dowhy=False)
    assert audit["possible_outcome_rate_encodings"] == ["stored_rate"]
    assert "stored_rate" not in audit["possible_leaks"]
    finding = next(item for item in audit["findings"] if item["finding"] == "stored_rate")
    assert not finding["checks"]["data_quality"]["pass"]
    assert "same rows" in finding["checks"]["data_quality"]["issues"][0]


def test_context_uses_joint_site_month_and_requires_unambiguous_dates():
    frame = pd.DataFrame(
        {
            "site": ["a", "a", "b", "b"],
            "admit_date": ["01/02/2020", "02/03/2020", "01/02/2020", "02/03/2020"],
            "y": [0, 1, 1, 0],
        }
    )
    assert judge._comparison_context(frame, "y") is None
    frame["admit_date"] = ["20/02/2020", "22/03/2020", "20/02/2020", "22/03/2020"]
    fields, design = judge._comparison_context(frame, "y")
    assert fields == ["admit_date", "site"]
    assert design.shape == (4, 3)
    assert design.drop_duplicates().shape[0] == 4


# ---- the fixes of 20 Nov: the faults a code review found (docs/grading-rules.md, "The nine fixes of 20 Nov 2026")


def _wards(seed: int, wards: int = 60, per: int = 200, rate: float = 0.07) -> pd.DataFrame:
    """Pure noise: `wards` wards of `per` rows each, the outcome drawn at random."""
    rng = np.random.default_rng(seed)
    n = wards * per
    return pd.DataFrame(
        {
            "ward": np.repeat([f"w{i:02d}" for i in range(wards)], per),
            "x": rng.normal(size=n),
            "y": (rng.random(n) < rate).astype(int),
        }
    )


def test_rare_groups_are_pooled_without_looking_at_the_unseen_rows():
    """Fault 1. Which wards go into "other (rare)" must not depend on the outcome of the unseen rows. Before
    the fixes of 20 Nov every row decided: the pool was picked for having few patients with the outcome, unseen rows included,
    and then looked protective on those very rows (odds ratio about 0.5 on pure noise)."""
    common = judge.common
    df = _wards(0)
    learn, unseen = (np.sort(part) for part in common.split_rows(df["y"].to_numpy(), None, 7))
    T = judge.Table(df, "y", ["ward"], learn=learn)
    turned = df.copy()
    turned.loc[unseen, "y"] = 1 - turned.loc[unseen, "y"]  # every unseen outcome turned around
    T2 = judge.Table(turned, "y", ["ward"], learn=learn)
    assert (T.raw["ward"] == T2.raw["ward"]).all() and list(T.design["ward"]) == list(T2.design["ward"])
    assert 0 < (T.raw["ward"] == "other (rare)").sum() < len(df)  # some wards are pooled, some stand alone
    old, new = [], []
    for seed in range(8):
        df = _wards(seed)
        y = df["y"].to_numpy()
        learn, unseen = (np.sort(part) for part in common.split_rows(y, None, 7))
        every_row = judge.Table(
            df, "y", ["ward"]
        )  # no learn rows named: every row decides, as before the fixes of 20 Nov
        learn_only = judge.Table(df, "y", ["ward"], learn=learn)
        for table, gaps in ((every_row, old), (learn_only, new)):
            pooled = table.raw["ward"][unseen] == "other (rare)"
            gaps.append(y[unseen][pooled].mean() - y[unseen][~pooled].mean())
    assert np.mean(old) < -0.02  # the old way: the pool has about 4 fewer events per 100 on the unseen rows
    assert abs(np.mean(new)) < 0.01  # the fixed way: no gap


def test_nothing_is_relabelled_a_small_pool_and_missing_keep_their_names():
    """Fault 2. before the fixes of 20 Nov a pool that was too small was renamed to the most common group, and a small
    "missing" group went into the pool: rows were counted in a group they do not belong to."""
    rng = np.random.default_rng(4)
    site = np.array(["A"] * 5000 + ["B"] * 3000 + ["C"] * 30 + ["D"] * 20 + [None] * 40, dtype=object)
    df = pd.DataFrame({"site": site, "y": (rng.random(len(site)) < 0.2).astype(int)})
    T = judge.Table(df, "y", ["site"])
    raw = T.raw["site"]
    assert (raw == "A").sum() == 5000 and (raw == "B").sum() == 3000  # nobody else is counted as A
    assert (raw == "other (rare)").sum() == 50 and (raw == "missing").sum() == 40
    assert list(T.design["site"]) == ["site=B"] and T.ref["site"] == "A"  # too small for a term of their own
    assert len(T.design["site"]) == len(df)
    F = judge.Finding(T, ["site"], "test")
    rows = np.arange(len(df))
    assert F.setup(rows) is None and F.focus_name == "site=B"
    assert len(F.recorded(rows)) == len(df) - 40  # rows with no value are on neither side
    rates = judge._rates(F, rows)
    assert rates["n_in_group"] == 3000 and rates["n_rest"] == 5050  # A and the 50 rare rows, not the 40 blanks
    # a big enough "missing" group does get a term (it can explain something as a third factor), still no focus
    df2 = pd.DataFrame({"site": np.array(["A"] * 3000 + [None] * 3000, dtype=object)})
    df2["y"] = (rng.random(6000) < 0.2).astype(int)
    T3 = judge.Table(df2, "y", ["site"])
    assert set(T3.raw["site"]) == {"A", "missing"} and T3.design["site"].shape == (6000, 1)
    assert judge.Finding(T3, ["site"], "test").setup(np.arange(6000)) is not None  # "missing" is never the group


def test_the_range_of_a_number_column_counts_patients_not_rows():
    """Fault 5. Every row copied 4 times under one patient label: the odds ratio of top against bottom is the
    same, and its error bar must not shrink."""
    rng = np.random.default_rng(3)
    n = 3000
    x = rng.normal(size=n)
    once = pd.DataFrame({"x": x, "y": (rng.random(n) < 1 / (1 + np.exp(-(0.5 * x - 1.5)))).astype(int)})
    four = pd.concat([once] * 4, ignore_index=True)
    who = np.tile(np.arange(n), 4)
    r1, r4 = np.arange(n), np.arange(4 * n)
    b1, se1 = judge.Finding(judge.Table(once, "y", ["x"]), ["x"], "test").quarter_or(r1, r1)
    bn, sen = judge.Finding(judge.Table(four, "y", ["x"]), ["x"], "test").quarter_or(r4, r4)
    bp, sep = judge.Finding(judge.Table(four, "y", ["x"], who), ["x"], "test").quarter_or(r4, r4)
    assert bn == pytest.approx(b1) and bp == pytest.approx(b1)
    assert sen == pytest.approx(se1 / 2, rel=0.01)  # copies counted as patients: half the error bar. Wrong.
    assert sep == pytest.approx(se1, rel=0.10)  # by patient: about the true one


def test_age_and_sex_are_adjusted_for_whatever_their_capitals():
    """Fault 6. A table that writes AGE and SEX: before the fixes of 20 Nov the "age and sex" refits adjusted for nothing and
    repeated the unadjusted ones."""
    rng = np.random.default_rng(5)
    n = 6000
    age = rng.normal(60, 12, n)
    df = pd.DataFrame({"AGE": age, "SEX": rng.choice(["F", "M"], n), "x": 0.05 * age + rng.normal(size=n)})
    df["y"] = (rng.random(n) < 1 / (1 + np.exp(-(0.06 * (age - 60) - 1.5)))).astype(int)  # age drives it, x does not
    res = judge.judge(df, "y", adjust=["AGE", "SEX"], use_dowhy=False)
    specs = next(r for r in res["findings"] if r["finding"] == "x")["checks"]["analysis_choices"]["detail"]
    p = {(s["adjust"], s["outliers_dropped"], s["model"]): s["p"] for s in specs}
    assert p[("none", False, "logistic")] < 0.001  # x goes with age, so unadjusted it looks linked
    assert p[("age and sex", False, "logistic")] > 0.01  # adjusted for age the link is gone
    assert p[("age and sex", False, "logistic")] == p[("full", False, "logistic")]  # here "full" is age and sex


def test_power_is_worked_out_at_the_threshold_that_really_applies():
    """Fault 7. "Needs more data" asks whether the unseen rows could have shown the effect. before the fixes of 20 Nov the
    answer used the plain threshold (one-sided p of 0.10), not the stricter one left after the correction for
    many tests, so the power was overstated."""
    assert judge._power(2.0, 0.10) == pytest.approx(0.7637, abs=1e-3)
    assert judge._power(2.0, 0.02) == pytest.approx(0.4786, abs=1e-3)
    assert np.isnan(judge._power(np.nan, 0.10))
    # 8 findings tested on the unseen rows, 1 under the corrected line: the next one needed 0.10 x 2 / 8
    assert judge._needed_p([0.01, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, np.nan]) == pytest.approx(0.025)
    assert judge._needed_p([0.01, 0.02]) == pytest.approx(0.10)  # all under the line: the plain threshold
    assert judge._needed_p([np.nan]) == pytest.approx(0.10) and judge._needed_p([]) == pytest.approx(0.10)
    # in a run: every finding tested on the unseen rows carries the power at that threshold, never above the old one
    df = _kit()
    rng = np.random.default_rng(6)
    for i in range(12):  # weak links: they pass on the learn rows now and then and fail on the unseen rows
        df[f"weak_{i}"] = 0.25 * df["readmit_30d"] + rng.normal(size=len(df))
    res = judge.judge(df, "readmit_30d", use_dowhy=False)
    tested = [
        r["checks"]["unseen_rows"]
        for r in res["findings"]
        if r["checks"].get("many_tests", {}).get("pass") and r["checks"]["unseen_rows"]["q"] is not None
    ]
    needed = judge._needed_p([u["q"] for u in tested])
    assert len(tested) >= 3
    for u in tested:
        assert u["power_at_one_sided_p"] == pytest.approx(needed, abs=1e-6)
        assert u["power"] <= u["power_uncorrected"]
    if needed < 0.10:
        assert any(u["power"] < u["power_uncorrected"] for u in tested if u["power_uncorrected"] < 1)
    assert all("_size_in_se" not in r for r in res["findings"])  # the working value is not written out


def _shape_table(kind: str, seed: int = 5, n: int = 6000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    if kind == "u":
        logit = -2.2 + 1.2 * (np.abs(x) > 0.67)
    elif kind == "line":
        logit = -2.0 + 0.5 * x
    else:  # heavy tail: the effect is on the log scale and a few values are a thousand times too large
        logit = -2.0 + 0.6 * x
        x = np.exp(x)
        x[rng.choice(n, 30, replace=False)] *= 1000
    return pd.DataFrame(
        {"x": x, "noise": rng.normal(size=n), "outcome": (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)}
    )


def test_a_u_shaped_number_column_is_judged_bent():
    """Rule of 21 Nov 2026: the U shape has no slope, so it is judged outside against inside the middle half."""
    by = {f["finding"]: f for f in judge.judge(_shape_table("u"), "outcome", controls=0, use_dowhy=False)["findings"]}
    x = by["x"]
    assert x["shape"] == "bent" and x["focus"] == "x outside the middle half"
    assert x["checks"]["big_enough"]["measure"] == "outside the middle half against inside it"
    assert x["rates"]["shape"] == "bent" and x["direction"] == "higher"
    shapes = x["checks"]["many_tests"]
    assert shapes["p_weighted_bonferroni"] == pytest.approx(min(1, shapes["p_by_shape"]["bent"] / 0.1), abs=1e-4)


def test_a_straight_line_keeps_its_shape_and_pays_only_the_line_weight():
    by = {
        f["finding"]: f for f in judge.judge(_shape_table("line"), "outcome", controls=0, use_dowhy=False)["findings"]
    }
    x = by["x"]
    assert "shape" not in x and x["focus"] == "x"
    mt = x["checks"]["many_tests"]
    assert mt["shape"] == "line" and mt["p_weighted_bonferroni"] == pytest.approx(
        min(1, mt["p_by_shape"]["line"] / 0.8), abs=1e-4
    )


def test_a_heavy_tailed_number_column_is_offered_only_line_and_bent():
    """Change of 22 Nov 2026: the rank shape was removed (it let a borrowed column pass the third-factor check)."""
    by = {
        f["finding"]: f for f in judge.judge(_shape_table("tail"), "outcome", controls=0, use_dowhy=False)["findings"]
    }
    assert set(by["x"]["checks"]["many_tests"]["p_by_shape"]) <= {"line", "bent"}
    assert by["x"].get("shape", "line") in {"line", "bent"}


def test_shapes_are_built_from_the_learn_rows_only():
    """Changing only held-back outcomes cannot change the shape a number column is offered or its cut-offs."""
    df = _shape_table("u")
    T = judge.Table(df, "outcome", ["x"], None)
    learn = np.arange(0, len(df), 2)
    a = judge.Finding(T, ["x"], "all_columns")._shape_terms(learn)
    df2 = df.copy()
    df2.loc[df2.index % 2 == 1, "outcome"] = 1 - df2.loc[df2.index % 2 == 1, "outcome"]
    b = judge.Finding(judge.Table(df2, "outcome", ["x"], None), ["x"], "all_columns")._shape_terms(learn)
    assert set(a) == set(b)
    for k in a:
        assert np.array_equal(a[k].to_numpy(), b[k].to_numpy())


def test_a_group_column_is_still_tested_as_a_whole_for_many_tests():
    """The shapes of 21 Nov apply to number columns only: a group column's many-tests p uses all its levels."""
    rng = np.random.default_rng(2)
    n = 4000
    ward = rng.choice(["a", "b", "c", "d"], n)
    y = (rng.random(n) < np.select([ward == "b", ward == "c"], [0.25, 0.05], default=0.12)).astype(int)
    df = pd.DataFrame({"ward": ward, "outcome": y})
    T = judge.Table(df, "outcome", ["ward"], None)
    learn = np.arange(n)
    F = judge.Finding(T, ["ward"], "all_columns")
    assert F.setup(learn) is None and F.discovery_p is None
    whole = F._term_p(learn, T.design["ward"].to_numpy())
    assert F.lr_p(learn) == pytest.approx(whole)
    assert T.design["ward"].shape[1] > 1  # more than the one chosen group
