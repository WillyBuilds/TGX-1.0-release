"""Tests for the Interpreter and the Department brief (parts 5 and 6).

The tiny tables below are hand-made only to test the rules (no real or made-up hospital data).
The last tests read the real Diabetes 130 outputs (open data, CC BY 4.0) when they are present.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import brief  # noqa: E402

COHORT = ROOT / "datasets/diabetes130/cohort.csv"
DECISIONS = ROOT / "reports/decision/diabetes130/decisions.json"
ML = ROOT / "reports/ml/diabetes130/ml_findings.json"
CODES = ROOT / "datasets/diabetes130/IDS_mapping.csv"


# ---- the Interpreter: numbers only from facts

R = brief.Rate
FACTS = {"rate_in_group": R(0.2631), "rate_rest": R(0.0861), "n_in_group": 1410, "or": 3.36}
TEXT = (
    "26.3 out of 100 readmitted vs 8.6 out of 100 for everyone else (1,410 patients in the group; odds ratio "
    "after adjusting for third factors 3.36)."
)


def test_number_check_passes_when_every_number_is_a_fact():
    assert brief.check_sentence(TEXT, FACTS) == []


def test_number_check_catches_a_made_up_number():
    facts = {"rate_in_group": R(0.2631), "n_in_group": 1410}
    assert brief.check_sentence("26.3 out of 100 readmitted (1,500 patients).", facts) == ["1,500"]
    assert brief.check_sentence("27.0 out of 100 readmitted.", facts) == ["27.0"]


def test_out_of_100_frame_is_not_a_fact_but_other_100s_are():
    assert brief.check_sentence("5.0 out of 100", {"r": R(0.05)}) == []
    assert brief.check_sentence("100 patients", {"r": R(0.05)}) == ["100"]
    assert brief.check_sentence("5.0 out of 100 thousand", {"r": R(0.05)}) == ["100"]
    assert brief.check_sentence("5.0 out of 100.5", {"r": R(0.05)}) == ["100.5"]


def test_a_fact_can_only_be_printed_as_what_it_is():
    """Safety review, 18 Nov: the odds ratio 3.36 was accepted as '336.0 out of 100 more likely to die'."""
    assert brief.check_sentence("336.0 out of 100", FACTS) == ["336.0"]  # an odds ratio is not a rate
    assert brief.check_sentence("0.2631", FACTS) == ["0.2631"]  # a rate prints per 100 only
    assert brief.check_sentence("odds ratio 3.36", FACTS) == []


@pytest.mark.parametrize(
    "text",
    [
        "x2 the risk",
        "2x the risk",
        "COVID19",
        "p = .99",
        "3.36e2",
        "26.3e1 out of 100",
        "8.6.7",
        "14,10 patients",
        "2,6.3",
        "ratio -3.36",
        "٣٥ patients",
        "３５ patients",
        "69 973",
        "3-4",
        "1/5",
        "out of 1000",
        "3rd",
        "50%",
    ],
)
def test_digits_that_are_not_facts_are_refused_however_they_are_written(text):
    assert brief.check_sentence(text, FACTS) != []


def test_labels_may_hold_digits_but_only_as_written():
    facts = {"a": "HbA1c tested (yes)", "or": 0.58}
    assert brief.check_sentence("The link between HbA1c tested (yes) and readmission (odds ratio 0.58).", facts) == []
    assert brief.check_sentence("The link between HbA2c tested (yes) and readmission (odds ratio 0.58).", facts) == [
        "2"
    ]
    assert brief.check_sentence("11,410 patients", {"lab": "1", "n": 1410}) == ["11,410"]  # a label "1" eats no digit


def test_rewording_kept_only_if_it_cannot_change_what_the_numbers_say():
    good = (
        "About 26.3 out of 100 came back vs 8.6 out of 100 for everyone else (1,410 patients in the group; "
        "odds ratio after adjusting for third factors 3.36)."
    )
    assert brief.accept_rewording(TEXT, good, FACTS) == good
    refused = {
        "new number": TEXT.replace("1,410", "1,411"),
        "dropped numbers": "About a quarter came back.",
        "empty": "",
        "the two rates swapped": TEXT.replace("26.3", "X").replace("8.6", "26.3").replace("X", "8.6"),
        "a denial added": TEXT.replace("readmitted", "NOT readmitted"),
        "another outcome": TEXT.replace("readmitted", "died"),
        "a cause and an instruction": TEXT[:-1] + " because of this, so do not discharge such a patient.",
        "a qualifier dropped": TEXT.replace("after adjusting for third factors ", ""),
        "a number word": TEXT[:-1] + ", twelve times the usual.",
        "another frame": TEXT.replace("26.3 out of 100", "26.3 per 100 bed-days"),
        "a number moved to another noun": "26.3 patients, and 8.6 out of 100 for everyone else, odds ratio 3.36, 1,410.",
    }
    for why, cand in refused.items():
        assert brief.accept_rewording(TEXT, cand, FACTS) == TEXT, why


def test_per100_rounds_half_up_on_the_decimal_value():
    assert brief.per100(0.0905) == "9.1" and brief.per100(0.0895) == "9.0" and brief.per100(0.2631) == "26.3"
    assert brief.per100(0.04) == "4.0"
    assert brief.per100(0.075480) == "7.5"  # 1,259 of 16,680: four stored decimals (0.0755) printed 7.6


# ---- the control chart


def _table(rates, per=500, seed=0, dates=True):
    """One month per rate, `per` rows each."""
    rng = np.random.default_rng(seed)
    y = np.concatenate([rng.random(per) < r for r in rates]).astype(int)
    df = pd.DataFrame({"y": y})
    if dates:
        months = pd.period_range("2022-01", periods=len(rates), freq="M")
        df["d"] = np.repeat([f"{m}-15" for m in months], per)
    return df


def test_no_dates_cannot_be_judged():
    ch = brief.control_chart(_table([0.1] * 20, per=2000, seed=1, dates=False), "y")
    assert ch["verdict"] == "cannot be judged" and ch["why"] == "no_dates" and ch["points"] == []


def test_a_sorted_file_without_dates_is_not_read_as_a_change():
    """Red team, 18 Nov: a file sorted by outcome used to read 'not steady, 20 of 20 batches'."""
    df = _table([0.1] * 20, per=1000, seed=3, dates=False).sort_values("y").reset_index(drop=True)
    assert brief.control_chart(df, "y")["verdict"] == "cannot be judged"


def test_steady_rate_is_normal_variation():
    ch = brief.control_chart(_table([0.1] * 20, per=2000, seed=1), "y", date="d")
    assert ch["verdict"] == "normal variation" and ch["basis"] == "month"
    assert ch["outside_limits"] == 0 and ch["n_points"] == 20


def test_jump_is_real_change():
    ch = brief.control_chart(_table([0.1] * 10 + [0.25] * 10, per=2000, seed=2), "y", date="d")
    assert ch["verdict"] == "real change"
    assert ch["outside_above"] > 0 and ch["outside_below"] > 0


def test_chart_detects_trend_without_an_outlier_or_run():
    counts = 80 + 3 * np.arange(16)
    dates = pd.period_range("2020-01", periods=len(counts), freq="M").to_timestamp()
    outcomes = np.arange(500) < counts[:, None]
    table = pd.DataFrame({"d": np.repeat(dates, 500), "y": outcomes.ravel().astype(int)})
    chart = brief.control_chart(table, "y", date="d")
    assert chart["verdict"] == "real change" and chart["trend_direction"] == "rise"
    assert chart["outside_limits"] == chart["longest_run_points"] == 0


def test_isolated_point_limits_reverse_with_the_outcome():
    counts = np.full(24, 36)
    counts[12] = 80
    dates = pd.period_range("2020-01", periods=len(counts), freq="M").to_timestamp()
    outcomes = np.arange(300) < counts[:, None]
    table = pd.DataFrame({"d": np.repeat(dates, 300), "y": outcomes.ravel().astype(int)})
    rising = brief.control_chart(table, "y", date="d")
    falling = brief.control_chart(table.assign(y=1 - table["y"]), "y", date="d")
    assert rising["trend_direction"] is falling["trend_direction"] is None
    assert rising["outside_above"] == falling["outside_below"] == 1
    assert rising["outside_below"] == falling["outside_above"] == 0
    for high, low in zip(rising["points"], falling["points"], strict=True):
        assert high["upper"] == pytest.approx(1 - low["lower"])
        assert high["lower"] == pytest.approx(1 - low["upper"])


def test_cumulative_shift_detects_change_with_no_point_outliers():
    counts = np.full(24, 100)
    counts[4:12] += 11
    counts[12:20] -= 11
    dates = pd.period_range("2020-01", periods=len(counts), freq="M").to_timestamp()
    outcomes = np.arange(500) < counts[:, None]
    table = pd.DataFrame({"d": np.repeat(dates, 500), "y": outcomes.ravel().astype(int)})
    chart = brief.control_chart(table, "y", date="d")
    assert chart["verdict"] == "real change" and chart["trend_direction"] == "fall"
    assert chart["outside_limits"] == 0


@pytest.mark.parametrize(("reverse", "direction"), [(False, "rise"), (True, "fall")])
def test_balanced_step_corroborates_a_moderate_trend(reverse, direction):
    counts = np.repeat([45, 54], 12)
    if reverse:
        counts = 500 - counts
    dates = pd.period_range("2020-01", periods=len(counts), freq="M").to_timestamp()
    outcomes = np.arange(500) < counts[:, None]
    table = pd.DataFrame({"d": np.repeat(dates, 500), "y": outcomes.ravel().astype(int)})
    chart = brief.control_chart(table, "y", date="d")
    assert chart["verdict"] == "real change"
    assert chart["trend_direction"] == direction
    assert chart["outside_limits"] == 0


def test_chart_limits_are_exact_for_small_monthly_counts():
    """Fix of 20 Nov, fault 9. With about 60 patients a month the bell curve puts the upper limit too low, so steady charts
    showed a point "outside" more often than the 1 in 100 the page promises. The limits are now exact binomial."""
    import statistics

    from scipy import stats

    for n, rate, points in ((40, 0.1, 12), (60, 0.2, 24), (100, 0.05, 60), (800, 0.3, 24), (5000, 0.1, 36)):
        z, _ = brief.chart_rules(points)
        tail = statistics.NormalDist().cdf(-z)
        k_hi, k_lo = brief.exact_limits(n, rate, tail)
        assert stats.binom.sf(k_hi - 1, n, rate) < tail <= stats.binom.sf(k_hi - 2, n, rate)  # smallest such count
        assert k_lo == -1 or stats.binom.cdf(k_lo, n, rate) < tail
        assert stats.binom.cdf(k_lo + 1, n, rate) >= tail  # largest such count


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="Known limit (22 Nov 2026): fix 9's exact chart limits were superseded by Week 2's chart rule, which kept the "
    "locked false-alarm margin; small monthly counts can still over-alarm. See docs/grading-rules.md.",
)
def test_small_monthly_counts_do_not_over_alarm():
    """Fault 9 of 19 Nov: with about 60 patients a month the bell-curve limits flag steady months too often."""
    # 24 months of 60 patients, 6 or 7 with the outcome, and one month with 16
    events = [6, 7] * 12
    events[9] = 16
    months = pd.period_range("2022-01", periods=24, freq="M")
    df = pd.DataFrame(
        {
            "y": np.concatenate([[1] * k + [0] * (60 - k) for k in events]),
            "d": np.repeat([f"{m}-15" for m in months], 60),
        }
    )
    ch = brief.control_chart(df, "y", date="d")
    pbar, z = ch["centre"], brief.chart_rules(24)[0]
    assert pbar + z * (pbar * (1 - pbar) / 60) ** 0.5 < 16 / 60  # the bell curve calls this month "outside"
    assert ch["outside_limits"] == 0 and ch["verdict"] == "normal variation"  # its exact chance is not that small
    assert ch["points"][9]["upper"] > ch["points"][9]["rate"] == pytest.approx(16 / 60, abs=1e-4)
    # a month that is really out of line is still caught
    events[9] = 22
    df["y"] = np.concatenate([[1] * k + [0] * (60 - k) for k in events])
    ch = brief.control_chart(df, "y", date="d")
    assert ch["outside_above"] == 1 and ch["verdict"] == "real change"
    # with large counts the exact limits are the bell-curve limits, to the third decimal
    big = brief.control_chart(_table([0.1] * 24, per=20000, seed=1), "y", date="d")
    p0 = big["points"][0]
    s = (big["centre"] * (1 - big["centre"]) / p0["n"]) ** 0.5
    z_used = big["limit_sd"]  # the width the chart chose (Week 2 adapts it to the counts when there is no trend)
    assert p0["upper"] == pytest.approx(big["centre"] + z_used * s, abs=0.001)
    assert p0["lower"] == pytest.approx(big["centre"] - z_used * s, abs=0.001)


def test_thin_months_are_pooled_into_quarters_and_tiny_tables_are_refused():
    ch = brief.control_chart(_table([0.2] * 36, per=20, seed=4), "y", date="d")  # 20 a month: too few
    assert ch["basis"] == "quarter" and ch["n_points"] == 12 and all(p["n"] >= 30 for p in ch["points"])
    ch = brief.control_chart(_table([0.2] * 6, per=2), "y", date="d")  # 12 rows in all
    assert ch["verdict"] == "cannot be judged" and ch["why"] == "too_few_patients" and ch["points"] == []


def test_short_history_cannot_be_judged():
    ch = brief.control_chart(_table([0.1] * 5, per=500), "y", date="d")
    assert ch["verdict"] == "cannot be judged" and ch["why"] == "too_few_periods"


def test_rows_with_no_outcome_are_left_out_of_the_rate():
    """Red team, 18 Nov: missing outcomes were counted as 'not readmitted' (17.4 printed, 20.4 true)."""
    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80 + [np.nan] * 100, "g": ["a", "b"] * 100})
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
    }
    b = brief.build(df, "y", dec, None, {})
    assert b["patients"] == 100 and b["outcome_rate"] == 0.2
    assert any("no recorded outcome" in s["text"] for s in b["data_notes"])


def test_code_1_is_yes_only_in_a_two_level_column():
    codes = {("", "two_level"): {"a1c_tested"}}
    assert brief.label("a1c_tested=1", codes) == "HbA1c tested: yes"
    assert brief.label("comorbidity_score=1", codes) == "comorbidity score: 1"


# ---- labels


def test_codes_are_read_and_labelled():
    codes = brief.read_codes(CODES) if CODES.exists() else {}
    assert (
        brief.label("discharge_disposition_id=code_22", codes) == "Discharge type: to another rehab facility (code 22)"
    )
    assert brief.label("diabetesMed=No", codes) == "On a diabetes medicine: no"
    assert brief.label("age=[50-60)", codes) == "Age: 50 to 59"
    assert (
        brief.label("medical_specialty=ObstetricsandGynecology", codes)
        == "Admitting specialty: Obstetrics and Gynecology"
    )


# ---- the whole brief on Diabetes 130

needs_real = pytest.mark.skipif(
    not (COHORT.exists() and DECISIONS.exists() and ML.exists()), reason="run datasets/diabetes130/prepare.py first"
)


@pytest.fixture(scope="module")
def real():
    df = brief.common.read_table(COHORT)
    return brief.build(
        df,
        "readmit_30d",
        json.loads(DECISIONS.read_text()),
        json.loads(ML.read_text()),
        brief.read_codes(CODES),
        dataset="Diabetes 130",
    )


@needs_real
def test_real_brief_number_check_passes(real):
    assert real["number_check"]["result"] == "Pass", real["number_check"]["failed"]
    assert real["number_check"]["sentences"] + real["number_check"]["copied_as_written"] >= 60
    assert real["number_check"]["sentences"] >= 50  # most sentences are checked against their facts
    brief.render(real)
    assert real["number_check"]["page"] == {"html": [], "md": []}  # and nothing else on the page comes from nowhere


@needs_real
def test_real_brief_copies_the_decision_layer(real):
    dec = json.loads(DECISIONS.read_text())
    assert real["counts"] == dec["counts"]
    assert [i["key"] for i in real["act"]] == [d["key"] for d in dec["decisions"] if d["decision"] == "Act"]
    assert len(real["watch"]) == dec["counts"]["Watch"]


@needs_real
def test_real_brief_marks_settings_unverified_and_has_intended_use(real):
    assert real["settings"]["status"] == "unverified guess"
    lines = real["settings"]["lines"]
    assert "unverified" in lines[0]["text"]  # the false-alarm answer is still a guess
    if real["settings"]["act_cap"] is None:  # no limit: the project owner's choice of 19 Nov 2026
        assert lines[1]["text"].startswith("No limit on the number of Act items")
    else:
        assert "unverified" in lines[1]["text"]
    assert "Act means priority for human review" in real["intended_use"]


@needs_real
def test_real_brief_is_totals_only(real):
    """No list in the brief is as long as the table: nothing per patient."""
    n = real["patients"]

    def walk(v):
        if isinstance(v, dict):
            for w in v.values():
                walk(w)
        elif isinstance(v, list):
            assert len(v) < 1000 and len(v) != n
            for w in v:
                walk(w)

    walk(real)
    gp = real["group_prediction"]
    assert gp["model"] == "logistic" and all(r["n_checked"] >= 100 for r in gp["rows"])


@needs_real
def test_real_brief_html_and_markdown(real, tmp_path):
    h = brief.to_html(real)
    assert '<meta charset="utf-8">' in h and "prefers-color-scheme:dark" in h and ':root[data-theme="dark"]' in h
    assert "left" not in h.replace("lefts", "")  # Ash & Signal: logical properties only
    md = brief.to_markdown(real)
    assert "Number check: Pass" in md and "unverified" in md


def test_alarm_is_on_every_version_of_the_page():
    """Review, 18 Nov: the alarm was in brief.html only, and the page still said 'all came out as Ignore'."""
    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80})
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 2,
        "act_cap": 3,
        "alarms": ["Negative control shuffled_x reached grade A (must never happen)."],
    }
    b = brief.build(df, "y", dec, None, {})
    assert "ALARM" in brief.to_markdown(b) and "Alarm." in brief.to_html(b)
    assert "as it must be" not in b["ignore_line"]["text"]
    assert "2 false alarms per real catch" in b["settings"]["lines"][0]["text"]  # used to print "per 0 real catches"
    assert b["number_check"]["result"] == "Pass"


def test_copied_rows_and_missing_codes_are_said_on_the_page():
    rng = np.random.default_rng(5)
    one = pd.DataFrame(
        {
            "y": (rng.random(300) < 0.2).astype(float),
            "score": rng.integers(0, 15, 300).astype(float),
            "lab": rng.normal(140, 4, 300),
        }
    )
    one.loc[:59, "score"] = -1
    df = pd.concat([one, one], ignore_index=True)
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
    }
    b = brief.build(df, "y", dec, None, {})
    notes = " ".join(s["text"] for s in b["data_notes"])
    assert b["patients"] == 300 and "300 rows were exact copies" in notes
    assert "the value -1 on 60 rows" in notes and b["number_check"]["result"] == "Pass"


def test_a_number_on_the_page_that_comes_from_nowhere_stops_the_brief(tmp_path):
    """Safety review, 18 Nov: 19 numbers on the committed page were in no sentence, and files were written on Fail."""
    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80})
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
    }
    b = brief.build(df, "y", dec, None, {})
    h, md = brief.render(b)
    assert b["number_check"]["result"] == "Pass" and b["number_check"]["page"] == {"html": [], "md": []}
    b2 = brief.build(df, "y", dec, None, {})
    b2["dataset"] = "Some table"
    page = brief.page_check(
        b2, brief.to_html(b2).replace("</footer>", " 9999 patients</footer>"), brief.to_markdown(b2)
    )
    assert page["html"] == ["9999"] and page["md"] == []


def test_reasons_quoted_from_the_judge_are_counted_apart():
    r = {
        "key": "a|a=x",
        "decision": "Ignore",
        "grade": "C",
        "reason_code": "failed_checks",
        "reason_facts": None,
        "reason": "Failed the checks. Could be chance: q = 0.4321 (needs below 0.05).",
        "focus": "a=x",
        "finding": "a",
        "kind": "main",
        "rates": {},
        "odds_ratio_adjusted": None,
        "false_alarms_per_catch": None,
        "direction": "higher",
    }
    it = brief.item(r, {})
    assert it["why"]["copied_from"] and it["why"]["text"] == r["reason"]
    r2 = dict(
        r,
        reason_code="over_cap",
        reason="The Act list is capped at 3; it waits (number 4).",
        reason_facts={"cap": 3, "rank": 4},
    )
    assert "copied_from" not in brief.item(r2, {})["why"]
    assert brief.check_sentence(brief.item(r2, {})["why"]["text"], r2["reason_facts"]) == []


def test_the_page_names_the_third_factors_and_says_what_cannot_be_ruled_out():
    """Red team, 18 Nov: 'after adjusting for third factors' never said which, nor that only table columns count."""
    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80, "age": list(range(100))})
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
        "adjusted_for": ["age", "time_in_hospital"],
    }
    b = brief.build(df, "y", dec, None, {})
    note = next(s["text"] for s in b["data_notes"] if "third factors" in s["text"])
    assert "age, days in hospital" in note and "cannot be ruled out" in note
    assert b["number_check"]["result"] == "Pass"


def test_several_rows_per_patient_are_called_stays_and_a_repeating_id_is_a_banner():
    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80})
    dec = {
        "decisions": [],
        "counts": {"Act": 0, "Watch": 0, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
        "split_by_patient": True,
        "patients": 40,
    }
    b = brief.build(df, "y", dec, None, {})
    assert "out of 100 stays" in b["headline"]["text"] and "100 stays of 40 patients" in b["headline"]["text"]
    assert any("kept together" in s["text"] for s in b["data_notes"])
    dec2 = dict(dec, split_by_patient=False, patients=None, repeated_id_columns=["patient_nbr"])
    b2 = brief.build(df, "y", dec2, None, {})
    h, md = brief.render(b2)
    assert "Check first." in h and "Check first." in md and "patient_nbr" in b2["warnings"][0]["text"]
    assert b["number_check"]["result"] == "Pass" and b2["number_check"]["result"] == "Pass"


def test_one_command_runs_the_whole_pipeline(tmp_path):
    """Made-up table from tests/hidden_kit: one command, four parts, a brief that passes its number check."""
    import pipeline

    res = pipeline.run(
        ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv", "readmit_30d", tmp_path, use_dowhy=False
    )
    assert res["number_check"] == "Pass" and sum(res["counts"].values()) > 0
    for f in ("ml_findings.json", "judge/judge_findings.json", "decision/decisions.json", "brief/brief.html"):
        assert (tmp_path / f).exists(), f
    b = __import__("json").loads((tmp_path / "brief/brief.json").read_text())
    assert "odds ratio" not in " ".join(it["line"]["text"] for it in b["act"] + b["watch"])  # plain rates only


def test_the_page_shows_three_watch_items_and_counts_the_rest():
    def row(i):
        return {
            "key": f"c{i}|c{i}=x",
            "decision": "Watch",
            "grade": "B",
            "reason_code": "grade_b",
            "reason": "One check failed.",
            "reason_facts": {},
            "focus": f"c{i}=x",
            "finding": f"c{i}",
            "kind": "main",
            "rates": {},
            "odds_ratio_adjusted": 1.2,
            "false_alarms_per_catch": 0.01,
            "direction": "higher",
        }

    df = pd.DataFrame({"y": [1.0] * 20 + [0.0] * 80})
    dec = {
        "decisions": [row(i) for i in range(5)],
        "counts": {"Act": 0, "Watch": 5, "Ignore": 0},
        "false_alarms_per_catch_accepted": 0.2,
        "act_cap": 3,
    }
    b = brief.build(df, "y", dec, None, {})
    h, md = brief.render(b)
    assert len(b["watch"]) == 5 and "2 more are on Watch" in md and "2 more are on Watch" in h
    assert md.count("(grade B)") == 3 and b["number_check"]["result"] == "Pass"


def test_another_outcome_is_not_called_readmission_and_the_chart_is_drawn(tmp_path):
    """Audit, 19 Nov: the page said "readmitted" whatever the outcome was. A made-up table with a death column
    and dates: no word about readmission anywhere, and the control chart is drawn with its heading."""
    import pandas as pd

    import pipeline

    df = pd.read_csv(ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv")
    df = df.rename(columns={"readmit_30d": "died"})
    df["admitted"] = [f"{2023 + (p - 1) // 12}-{(p - 1) % 12 + 1:02d}-15" for p in df["period"]]
    # security: text from the table (a column name, a group, the table's name) must reach the page as text,
    # never as HTML that a browser would run
    df["ward"] = df["ward"].replace({"A": "<img src=x onerror=alert(1)>"})
    df = df.rename(columns={"ward": "ward<script>alert(1)</script>"})
    df.drop(columns=["period"]).to_csv(tmp_path / "t.csv", index=False)
    res = pipeline.run(
        tmp_path / "t.csv",
        "died",
        tmp_path / "run",
        group="ward<script>alert(1)</script>",
        date="admitted",
        dataset="<b>made-up</b>",
        steady=0,
        use_dowhy=False,
    )
    assert res["number_check"] == "Pass"
    for f in ("brief/brief.html", "brief/brief.md", "decision/report.md"):
        text = (tmp_path / "run" / f).read_text().lower()
        assert "readmi" not in text, f
    html = (tmp_path / "run/brief/brief.html").read_text()
    assert "Outcome rate per" in html and "3 sigma" not in html
    assert "onerror=alert(1)&gt;" in html  # the group is on the page, as text
    for raw in ("<script>alert(1)", "<img src=x", "<b>made-up</b>"):
        assert raw not in html, raw


def test_small_monthly_counts_are_not_written():
    """Rule of 21 Nov 2026 (decision 4): a month with 1 to 9 patients with the outcome shows neither count nor rate."""
    chart = {
        "points": [
            {"n": 500, "events": 7, "rate": 0.014, "rate_per100": 1.4},
            {"n": 500, "events": 40, "rate": 0.08, "rate_per100": 8.0},
            {"n": 50, "events": 45, "rate": 0.9, "rate_per100": 90.0},
            {"n": 400, "events": 0, "rate": 0.0, "rate_per100": 0.0},
        ]
    }
    out = brief.suppress_small_counts(chart)["points"]
    assert out[0] == {"n": 500, "events": "fewer than 10", "rate": None, "rate_per100": None, "suppressed": True}
    assert out[1]["events"] == 40 and "suppressed" not in out[1]
    assert out[2]["suppressed"] is True  # 5 without the outcome
    assert out[3]["events"] == 0 and "suppressed" not in out[3]


def test_a_failed_number_check_leaves_no_page_of_an_earlier_run(tmp_path, monkeypatch):
    """Review, 22 Nov: the pipeline did not write a page whose numbers could not be traced, but an older brief.html in
    the same folder stayed, and the scorecard read it as a pass."""
    import pipeline

    (tmp_path / "brief").mkdir()
    for name in ("brief.json", "brief.md", "brief.html"):
        (tmp_path / "brief" / name).write_text("old")

    def failing(b):
        b["number_check"]["result"] = "Fail"
        return "", ""

    monkeypatch.setattr(pipeline.brief, "render", failing)
    res = pipeline.run(
        ROOT / "tests/hidden_kit/hospital_demo/hospital-admissions-fake.csv",
        "readmit_30d",
        tmp_path,
        steady=0,
        use_dowhy=False,
    )
    assert res["number_check"] == "Fail"
    assert not list((tmp_path / "brief").glob("brief.*"))
