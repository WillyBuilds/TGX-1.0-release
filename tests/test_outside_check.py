"""Tests for the paper's outside check (paper/outside_check.py): the split rules and the outside test.

The small table below is made up in the test (random numbers, no patients), built only to test the rules.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))
import outside_check as oc  # noqa: E402


def test_time_split_takes_the_earliest_70_percent_and_never_cuts_a_date():
    dates = pd.Series(pd.date_range("2020-01-01", periods=25).repeat(8).astype(str)).sample(frac=1, random_state=1)
    m = oc.time_split(dates)
    d = pd.to_datetime(dates)
    assert m.mean() >= 0.70
    assert d[m].max() < d[~m].min()
    assert m.mean() < 0.70 + 8 / len(dates)  # at most one date more than 70%


def test_site_split_is_fixed_keeps_sites_whole_and_reaches_70_percent():
    sites = pd.Series(np.random.default_rng(0).choice(list("abcdefgh"), 2000))
    m1, inside1 = oc.site_split(sites)
    m2, inside2 = oc.site_split(sites.sample(frac=1, random_state=3))  # row order must not matter
    assert inside1 == inside2
    assert m1.mean() >= 0.70
    assert set(sites[m1]) == set(inside1) and not set(sites[~m1]) & set(inside1)
    assert 0 < len(inside1) < sites.nunique()


def test_wilson_interval():
    lo, hi = oc.wilson(8, 10)
    assert round(lo, 3) == 0.490 and round(hi, 3) == 0.943
    assert oc.wilson(0, 0) is None
    assert round(oc.wilson(10, 10)[1], 6) == 1.0


def _table(n, seed):
    r = np.random.default_rng(seed)
    real, noise = r.normal(size=n), r.normal(size=n)
    ward = r.choice(["north", "south", "east"], n)
    logit = -1.5 + 0.8 * real + 0.9 * (ward == "east")
    y = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return pd.DataFrame({"real": real, "noise": noise, "ward": ward, "y": y})


def test_outside_test_a_real_link_repeats_and_the_split_column_is_not_tested():
    inside, outside = _table(3000, 1), _table(1500, 2)
    j = oc.judge.judge(inside, "y", None, use_dowhy=False)
    recs = {r["finding"]: r for r in oc.outside_test(j, inside, outside, split_col="ward")}
    assert not any(f.startswith("shuffled_") for f in recs)  # fake columns are not findings
    assert recs["real"]["tested"] and recs["real"]["repeats"] and recs["real"]["repeats_and_big"]
    assert recs["real"]["rows_outside"] == 1500
    assert not recs["ward"]["tested"] and recs["ward"]["why_not"] == "about the split column itself"
    t = oc.tally(list(recs.values()))
    assert t["tested"] == 2 and t["findings"] == 3


def test_outside_test_measures_the_group_the_engine_named_not_a_new_one():
    inside, outside = _table(3000, 1), _table(1500, 2)
    outside["ward"] = outside["ward"].replace({"east": "south", "south": "east"})  # outside, the risk sits elsewhere
    outside["y"] = _table(1500, 2).assign(ward=outside["ward"])["y"]  # same outcomes as before
    j = oc.judge.judge(inside, "y", None, use_dowhy=False)
    rec = {r["finding"]: r for r in oc.outside_test(j, inside, outside, split_col="none")}["ward"]
    focus = next(r["focus"] for r in j["findings"] if r["finding"] == "ward")
    assert focus == "ward=east" and rec["tested"] and not rec["repeats"]
