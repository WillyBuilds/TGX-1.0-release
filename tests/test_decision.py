"""Tests for the Decision layer (part 4): Act / Watch / Ignore.

The small findings below are hand-made Judge records (no table, no rows), built only to test the rules.
The last tests read the real Judge output on Diabetes 130 (open data, CC BY 4.0).
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import decision  # noqa: E402

REAL = ROOT / "reports/judge/diabetes130/judge_findings.json"


def F(name, grade, q=None, or_adj=1.5, source="ml_driver", focus=None, direction="higher", kind="main", ci=None):
    lo, hi = ci or (or_adj / 1.05, or_adj * 1.05)  # default: a tight range that excludes 1
    return {
        "finding": name,
        "focus": focus or f"{name}=x",
        "kind": kind,
        "source": source,
        "grade": grade,
        "direction": direction,
        "why": f"why {grade}",
        "checks": {
            "unseen_rows": {"q": q, "odds_ratio": {"or": or_adj, "lo": lo, "hi": hi}},
            "third_factor": {"odds_ratio_adjusted": {"or": or_adj}},
        },
    }


def run(findings, **kw):
    return decision.decide({"outcome": "y", "findings": findings}, **kw)


def by_name(res):
    return {d["finding"]: d for d in res["decisions"]}


def test_grades_map_to_buckets():
    res = by_name(run([F("a", "A", 0.01), F("b", "B", 0.01), F("c", "C", 0.5), F("q1", "?"), F("q2", "?", 0.15)]))
    assert res["a"]["decision"] == "Act"
    assert res["b"]["decision"] == "Watch" and res["b"]["reason_code"] == "grade_b"
    assert res["c"]["decision"] == "Ignore" and res["c"]["reason_code"] == "failed_checks"
    assert res["q1"]["decision"] == "Ignore" and res["q1"]["reason_code"] == "too_little_data"
    assert res["q2"]["decision"] == "Watch" and res["q2"]["reason_code"] == "needs_more_data"


def test_negative_controls_never_acted_on_and_raise_alarm():
    res = run(
        [
            F("shuffled_x", "A", 0.0, source="negative_control"),
            F("shuffled_y", "B", 0.0, source="negative_control"),
            F("shuffled_z", "C", source="negative_control"),
        ]
    )
    assert all(d["decision"] == "Ignore" for d in res["decisions"])
    assert len(res["alarms"]) == 2 and "must never happen" in res["alarms"][0]


def test_act_line_follows_the_one_question():
    f = [F("a", "A", 0.2)]  # 0.2 / 0.8 = 0.25 false alarms per catch
    strict = by_name(run(f, false_alarms=0.2))["a"]
    loose = by_name(run(f, false_alarms=0.5))["a"]
    assert strict["decision"] == "Watch" and strict["reason_code"] == "above_line"
    assert strict["false_alarms_per_catch"] == pytest.approx(0.25)
    assert loose["decision"] == "Act"
    zero = by_name(run([F("a", "A", 0.0)], false_alarms=0.0))["a"]
    assert zero["decision"] == "Act"  # q = 0 passes even the strictest answer


def test_missing_q_never_acts():
    assert by_name(run([F("a", "A", None)], false_alarms=100))["a"]["decision"] == "Watch"


def test_pooled_group_is_watch():
    d = by_name(run([F("a", "A", 0.0, focus="a=other (rare) x b")]))["a"]
    assert d["decision"] == "Watch" and d["reason_code"] == "pooled_group"


def test_range_that_includes_no_effect_is_watch():
    """The HbA1c pair on Diabetes 130 passed every check with a range of 0.32 to 1.07 (review, 18 Nov)."""
    d = by_name(run([F("a", "A", 0.06, or_adj=0.58, ci=(0.317, 1.068))]))["a"]
    assert d["decision"] == "Watch" and d["reason_code"] == "range_includes_no_effect"
    assert "0.32 to 1.07" in d["reason"]
    d = by_name(run([F("a", "A", 0.0, ci=(None, None))]))["a"]
    assert d["decision"] == "Watch" and "not known" in d["reason"]


def test_a_solid_small_link_outranks_a_big_shaky_one():
    res = run(
        [F("shaky", "A", 0.0, or_adj=5.0, ci=(1.02, 24.0)), F("solid", "A", 0.0, or_adj=2.0, ci=(1.8, 2.2))], cap=1
    )
    assert [d["finding"] for d in res["decisions"] if d["decision"] == "Act"] == ["solid"]


def test_a_pair_that_details_an_act_item_takes_no_place():
    f = [
        F("ward", "A", 0.0, or_adj=3.0, focus="ward=C"),
        F("ward x age", "A", 0.0, or_adj=0.6, focus="ward=C x age", kind="pair"),
        F("drug", "A", 0.0, or_adj=1.6, focus="drug=No"),
        F("lab x age", "A", 0.0, or_adj=0.5, focus="lab=high x age", kind="pair"),
    ]
    res = run(f, cap=2)
    d = by_name(res)
    assert d["ward"]["decision"] == "Act" and d["ward"]["details"] == ["ward x age|ward=C x age"]
    assert d["ward x age"]["decision"] == "Watch" and d["ward x age"]["reason_code"] == "detail_of_act_item"
    assert d["ward x age"]["detail_of"] == "ward|ward=C"
    assert d["lab x age"]["decision"] == "Act"  # a pair with no single link on the list competes as before
    assert d["drug"]["reason_code"] == "over_cap"
    # with cap 1 the single link's own detail waits with whatever happens to its parent
    d = by_name(run(f[:2] + [F("big", "A", 0.0, or_adj=9.0)], cap=1))
    assert d["big"]["decision"] == "Act" and d["ward"]["reason_code"] == "over_cap"
    assert d["ward x age"]["reason_code"] == "detail_of_watch_item"


def test_two_columns_that_are_one_measurement_take_one_act_place():
    """Red team, 18 Nov: los_days and los_hours both sat on the Act list."""
    days = F("los_days", "A", 0.0, or_adj=1.6, focus="los_days")
    hours = F("los_hours", "A", 0.0, or_adj=1.5, focus="los_hours")
    hours["same_measurement_as"] = ["los_days"]
    other = F("ward", "A", 0.0, or_adj=1.3, focus="ward=C")
    res = run([hours, days, other], cap=3)
    d = by_name(res)
    assert d["los_days"]["decision"] == "Act" and d["los_days"]["same_measurement"] == ["los_hours|los_hours"]
    assert d["los_hours"]["decision"] == "Watch" and d["los_hours"]["reason_code"] == "same_measurement"
    assert d["ward"]["decision"] == "Act" and res["counts"]["Act"] == 2


def test_pooled_means_the_pool_itself_not_a_lookalike_name():
    assert decision.is_pooled({"focus": "a=other (rare) x b"}) and decision.is_pooled({"focus": "a=other (rare)"})
    assert not decision.is_pooled({"focus": "a=mother (rare) case"})


def test_cap_keeps_the_strongest():
    f = [F(f"a{i}", "A", 0.0, or_adj=o) for i, o in enumerate([1.4, 0.2, 3.0, 0.9, 1.1])]
    res = run(f, cap=2)
    act = [d["finding"] for d in res["decisions"] if d["decision"] == "Act"]
    assert act == ["a1", "a2"]  # OR 0.2 (|log| 1.61) then OR 3.0 (1.10)
    over = [d for d in res["decisions"] if d["reason_code"] == "over_cap"]
    assert len(over) == 3 and all(d["decision"] == "Watch" for d in over)
    assert res["counts"] == {"Act": 2, "Watch": 3, "Ignore": 0}


def test_no_limit_by_default_puts_every_passing_item_on_act():
    f = [F(f"a{i}", "A", 0.0, or_adj=o) for i, o in enumerate([1.4, 0.2, 3.0, 0.9, 1.1])]
    res = run(f)
    assert res["act_cap"] is None
    capped = run(f, cap=2)
    passing = [d["finding"] for d in capped["decisions"] if d["decision"] == "Act" or d["reason_code"] == "over_cap"]
    act = [d["finding"] for d in res["decisions"] if d["decision"] == "Act"]
    assert act == passing and len(act) > 2  # same order, nothing waits "over the cap"
    assert [d["act_rank"] for d in res["decisions"] if d["decision"] == "Act"] == list(range(1, len(act) + 1))
    for bad in (-1, 1.5, True):
        with pytest.raises(ValueError):
            run(f, cap=bad)


def test_act_list_guarantee_is_a_group_statement():
    """Sum of the q of hand-picked items is not a valid count. What holds: among all findings at least as strong
    as the weakest Act item, at most (their number x that q) are chance links."""
    res = run([F("a", "A", 0.05), F("b", "A", 0.1), F("c", "B", 0.02), F("d", "C", 0.6)], false_alarms=0.2)
    g = res["act_list_guarantee"]
    assert g == {"weakest_q_on_act_list": 0.1, "findings_at_least_this_strong": 3, "chance_links_at_most": 0.3}
    assert run([F("c", "C", 0.6)])["act_list_guarantee"] is None


def test_tipping_points_come_from_the_findings():
    f = [F("a", "A", 0.0), F("b", "A", 0.0603), F("c", "A", 0.02)]
    res = run(f, false_alarms=0.2)
    ks = [s["false_alarms_per_catch"] for s in res["sensitivity"]]
    assert ks == [0.0, 0.0205, 0.0642, 0.2]  # 0, each candidate's own value rounded up, the answer in use
    assert [s["act"] for s in res["sensitivity"]] == [1, 2, 3, 3]
    assert res["answer"]["same_list_from"] == 0.0642 and not res["answer"]["looser_changes"]
    assert res["answer"]["stricter_change"]["leave"] == ["b|b=x"]
    assert "does not change the Act list" in decision.answer_line(res)
    strict = run(f, false_alarms=0.01)
    assert strict["answer"]["looser_changes"] and "looser answer adds" in decision.answer_line(strict)


def test_bad_q_never_acts_and_bad_answers_are_refused():
    for q in (float("nan"), -0.1, 1.5, "x"):
        assert by_name(run([F("a", "A", q)], false_alarms=100))["a"]["decision"] == "Watch", q
    for k in (float("nan"), float("inf"), -1):
        with pytest.raises(ValueError):
            run([F("a", "A", 0.0)], false_alarms=k)


def test_wrong_files_are_refused():
    with pytest.raises(ValueError):
        decision.decide({"part": "decision", "findings": []})  # a decisions file, not a Judge file
    with pytest.raises(ValueError):
        decision.decide({"outcome": "y"})  # no findings
    with pytest.raises(ValueError):
        decision.decide({"findings": [{"grade": "A"}]})  # a finding with no name
    first = run([F("a", "A", 0.01)])
    with pytest.raises(ValueError):
        run([F("a", "A", 0.01)], previous={"findings": []})  # not a decisions.json
    with pytest.raises(ValueError):
        run([F("a", "A", 0.01)], previous=first)  # the same Judge run is not a repeat
    with pytest.raises(ValueError):
        decision.decide({"outcome": "z", "findings": [F("a", "B", 0.01)]}, previous=first)  # another outcome
    f = F("a", "A", 0.01)
    f["checks"]["unseen_rows"]["odds_ratio"] = None  # used to crash
    del f["checks"]["third_factor"]
    assert by_name(run([f]))["a"]["decision"] == "Watch"


def test_control_named_by_the_judge_is_a_control_even_without_its_source():
    f = F("shuffled_x", "A", 0.0)
    del f["source"]
    res = decision.decide({"outcome": "y", "negative_controls": ["shuffled_x"], "findings": [f]})
    assert res["decisions"][0]["decision"] == "Ignore" and len(res["alarms"]) == 1


def test_a_changed_group_is_still_the_same_finding_and_missing_items_are_listed():
    first = run([F("ward", "B", 0.01, focus="ward=C", direction="higher"), F("gone", "A", 0.0)])
    second = run([F("ward", "B", 0.01, focus="ward=D", direction="lower")], previous=first)
    d = by_name(second)["ward"]
    assert d["decision"] == "Ignore" and d["last_run_group"] == "ward=C"  # the flip is seen despite the new group
    assert second["not_seen_this_run"] == [{"key": "gone|gone=x", "last_run": "Act"}]


def test_watch_until_it_repeats():
    first = run([F("b", "B", 0.01), F("a", "A", 0.01), F("w", "A", 0.01, focus="w=other (rare)")])
    assert by_name(first)["b"]["decision"] == "Watch" and by_name(first)["a"]["decision"] == "Act"
    second = by_name(
        run([F("b", "A", 0.01), F("a", "C", 0.5), F("w", "B", 0.01, focus="w=other (rare)")], previous=first)
    )
    assert second["b"]["decision"] == "Act" and second["b"]["last_run"] == "Watch"
    assert second["b"]["runs_in_a_row"] == 2
    assert second["a"]["decision"] == "Ignore" and second["a"]["reason_code"] == "did_not_hold"
    assert second["w"]["decision"] == "Watch" and second["w"]["runs_in_a_row"] == 2


def test_direction_flip_drops_to_ignore():
    first = run([F("b", "B", 0.01, direction="higher")])
    d = by_name(run([F("b", "B", 0.01, direction="lower")], previous=first))["b"]
    assert d["decision"] == "Ignore" and "other way" in d["reason"] and d["runs_in_a_row"] == 1


@pytest.mark.skipif(not REAL.exists(), reason="Judge output for Diabetes 130 not present")
def test_real_diabetes130_run(tmp_path):
    judge = json.loads(REAL.read_text())
    res = decision.decide(judge)
    n = len(judge["findings"])
    assert sum(res["counts"].values()) == n
    assert res["act_cap"] is None and not any(d["reason_code"] == "over_cap" for d in res["decisions"])
    assert not res["alarms"]
    for d in res["decisions"]:
        if d["decision"] == "Act":
            assert d["grade"] == "A" and "other (rare)" not in str(d["focus"])
        if d["source"] == "negative_control":
            assert d["decision"] == "Ignore"
        if d["grade"] in ("C",):
            assert d["decision"] == "Ignore"
    # totals and rates only: no per-row or per-patient fields
    text = json.dumps(res)
    for bad in ("patient_id", "encounter_id", "per_patient", "row_scores"):
        assert bad not in text
    # the command line writes both files
    out = tmp_path / "dec"
    subprocess.run(
        [sys.executable, str(ROOT / "engine/decision.py"), str(REAL), "--out", str(out)],
        check=True,
        capture_output=True,
    )
    assert (out / "decisions.json").exists() and (out / "report.md").exists()


def _seen(r: dict, on: bool = True, **change) -> dict:
    """What stability.one_split records for a finding on another split."""
    return {"decision": "Act" if on else "Watch", "group": r["focus"], "direction": r["direction"]} | change


def test_an_act_item_must_hold_on_the_other_splits():
    """Rule of 19 Nov 2026 (A3): with the other splits handed in, an item is on Act only if it was on Act in 4 of 5 of them.
    Fix of 20 Nov (fault 3): "it" means the same link: same column, same group, same direction. Before, the column alone
    was matched, so another group of the column, even one pointing the other way, counted as "held"."""
    j = json.loads(REAL.read_text())
    plain = decision.decide(j)
    acts = [r for r in plain["decisions"] if r["decision"] == "Act"]
    assert len(acts) >= 3
    keep, drop, moved = acts[:3]
    flip = "lower" if moved["direction"] == "higher" else "higher"
    other = [
        {
            "findings": {
                keep["finding"]: _seen(keep),
                drop["finding"]: _seen(drop, on=i < 3),
                # on Act on every other split, but as another group that points the other way
                moved["finding"]: _seen(moved, group=f"{moved['finding']}=another group", direction=flip),
            }
        }
        for i in range(5)
    ]
    st = decision.steadiness_of(other)
    assert st["splits"] == 5 and st["need"] == 4
    assert [st["on_act"][r["finding"]] for r in (keep, drop, moved)] == [5, 3, 5]  # by column, for display
    claims = st["on_act_by_claim"]
    assert [
        claims.get(decision.claim_key(r["finding"], r["focus"], r["direction"]), 0) for r in (keep, drop, moved)
    ] == [
        5,
        3,
        0,
    ]
    d = {r["finding"]: r for r in decision.decide(j, steadiness=st)["decisions"]}
    k, dr, mv = (d[r["finding"]] for r in (keep, drop, moved))
    assert k["decision"] == "Act" and k["held_in_other_splits"] == 5
    assert dr["decision"] == "Watch" and dr["reason_code"] == "not_steady" and "3 of 5" in dr["reason"]
    assert mv["decision"] == "Watch" and mv["reason_code"] == "not_steady" and mv["held_in_other_splits"] == 0
    assert all(r["decision"] != "Act" for f, r in d.items() if f != keep["finding"])
    # the same group pointing the other way is not the same link either
    for run_ in other:
        run_["findings"][keep["finding"]] = _seen(
            keep, direction="lower" if keep["direction"] == "higher" else "higher"
        )
    d = {r["finding"]: r for r in decision.decide(j, steadiness=decision.steadiness_of(other))["decisions"]}
    assert d[keep["finding"]]["reason_code"] == "not_steady"
    # a steadiness file made before the fixes of 20 Nov (a count per column) is refused, not read as "held"
    with pytest.raises(ValueError, match="before the fixes of 20 Nov"):
        decision.decide(j, steadiness={"splits": 5, "need": 4, "on_act": {keep["finding"]: 5}})
    assert decision.decide(j)["counts"] == plain["counts"]  # without it, nothing changes


def test_act_stability_requires_the_same_group_and_direction():
    judge = json.loads((ROOT / "reports/judge/diabetes130/judge_findings.json").read_text())
    current = next(r for r in decision.decide(judge)["decisions"] if r["decision"] == "Act")
    focus, direction = current["focus"], current["direction"]
    opposite = "higher" if direction == "lower" else "lower"
    other_claims = [(focus, direction)] * 3 + [(focus, opposite), ("a different group", direction)]
    other = [
        {"findings": {current["finding"]: {"decision": "Act", "group": group, "direction": sign}}}
        for group, sign in other_claims
    ]

    def item(match_claim):
        steadiness = decision.steadiness_of(other, match_claim=match_claim)
        return next(r for r in decision.decide(judge, steadiness=steadiness)["decisions"] if r["key"] == current["key"])

    with pytest.raises(ValueError, match="before the fixes of 20 Nov"):
        item(False)  # counting by column only is refused (fault 3)
    assert item(True)["decision"] == "Watch"
    assert item(True)["held_in_other_splits"] == 3


def test_a_twin_or_a_pair_cannot_take_the_place_of_an_item_that_is_not_steady():
    """Fix of 20 Nov, fault 4. Before, "not steady" was applied first: the stronger twin or the single link went to Watch,
    and its weaker twin or its pair then took an Act place of its own."""
    days = F("los_days", "A", 0.0, or_adj=1.6, focus="los_days")
    hours = F("los_hours", "A", 0.0, or_adj=1.5, focus="los_hours")
    hours["same_measurement_as"] = ["los_days"]
    ward = F("ward", "A", 0.0, or_adj=3.0, focus="ward=C")
    pair = F("ward x age", "A", 0.0, or_adj=0.6, focus="ward=C x age", kind="pair", direction="lower")
    # the stronger twin and the single link hold in 2 of 5 other splits; the weaker twin and the pair in all 5
    other = [
        {
            "findings": {"los_hours": _seen(hours), "ward x age": _seen(pair)}
            | ({"los_days": _seen(days), "ward": _seen(ward)} if i < 2 else {})
        }
        for i in range(5)
    ]
    res = run([hours, days, ward, pair], steadiness=decision.steadiness_of(other))
    d = by_name(res)
    assert d["los_days"]["reason_code"] == "not_steady" and d["ward"]["reason_code"] == "not_steady"
    assert d["los_hours"]["decision"] == "Watch" and d["los_hours"]["reason_code"] == "same_measurement"
    assert d["ward x age"]["decision"] == "Watch" and d["ward x age"]["reason_code"] == "detail_of_watch_item"
    assert "not steady" in d["ward x age"]["reason"] and d["ward x age"]["detail_of"] == "ward|ward=C"
    assert res["counts"]["Act"] == 0
    # when the parents do hold, nothing changes: one place each, the twin and the pair shown with them
    all_hold = [{"findings": {f["finding"]: _seen(f) for f in (hours, days, ward, pair)}} for _ in range(5)]
    d = by_name(run([hours, days, ward, pair], steadiness=decision.steadiness_of(all_hold)))
    assert d["los_days"]["decision"] == "Act" and d["ward"]["decision"] == "Act"
    assert (
        d["los_hours"]["reason_code"] == "same_measurement" and d["ward x age"]["reason_code"] == "detail_of_act_item"
    )


def test_the_adjusted_odds_ratio_of_a_number_column_is_called_per_standard_deviation():
    """Fix of 20 Nov, fault 8. The rates of a number column are top group against bottom group; its adjusted odds ratio
    is per standard deviation. The line now says so."""
    number = {
        "finding": "visits",
        "odds_ratio_adjusted": 1.08,
        "rates": {
            "rate_lowest_quarter": 0.087,
            "lowest_quarter": "<= 0",
            "rate_highest_quarter": 0.12,
            "highest_quarter": ">= 1",
        },
    }
    assert "(odds ratio per standard deviation, after adjusting for third factors, 1.08)" in decision.plain_line(number)
    group = {
        "finding": "ward",
        "odds_ratio_adjusted": 2.0,
        "rates": {"group": "ward=C", "rate_in_group": 0.2, "rate_rest": 0.1, "n_in_group": 500},
    }
    assert "per standard deviation" not in decision.plain_line(group)


def test_known_at_start_is_applied_before_pairs_are_attached():
    """22 Nov 2026. A pair that only says how a single link changes used to stay "a detail of Act item 1" after
    --known-at-start moved that item to Watch. Now the rule runs inside decide(), like "not steady"."""
    ward = F("ward", "A", 0.0, or_adj=3.0, focus="ward=C")
    ward["columns"] = ["ward"]
    age = F("age", "A", 0.0, or_adj=2.0, focus="age=old")
    age["columns"] = ["age"]
    pair = F("ward x age", "A", 0.0, or_adj=0.6, focus="ward=C x age", kind="pair", direction="lower")
    pair["columns"] = ["ward", "age"]
    plain = by_name(run([ward, age, pair]))
    assert plain["ward"]["decision"] == "Act" and plain["ward x age"]["reason_code"] == "detail_of_act_item"
    d = by_name(run([ward, age, pair], not_known={"ward"}))
    assert d["ward"]["decision"] == "Watch" and d["ward"]["reason_code"] == "not_known_at_start"
    assert d["age"]["decision"] == "Act" and d["age"]["act_rank"] == 1
    assert d["ward x age"]["decision"] == "Watch"
    assert "Act item" not in d["ward x age"]["reason"]
    assert run([ward, age, pair], not_known=set())["counts"] == run([ward, age, pair])["counts"]
