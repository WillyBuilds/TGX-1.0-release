"""Tests for the rebuild of the Q-Finder rules (paper/qfinder_compare.py).

The small tables are made up in the test (random numbers, no patients), built only to test the rules.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))
import qfinder_compare as qf  # noqa: E402


def _table(n, seed, effect=1.2):
    r = np.random.default_rng(seed)
    x, noise = r.normal(size=n), r.normal(size=n)
    ward = r.choice(["north", "south", "east"], n)
    y = (r.random(n) < 1 / (1 + np.exp(1.5 - effect * (x > 0.8) - 0.0 * noise))).astype(int)
    return pd.DataFrame({"x": x, "noise": noise, "ward": ward, "y": y})


def test_patterns_and_masks():
    df = _table(500, 0)
    pats = qf.patterns(df, ["x", "ward"])
    assert sum(p["column"] == "x" for p in pats) == 18 and sum(p["column"] == "ward" for p in pats) == 3
    df.loc[0, "x"] = np.nan
    assert not any(qf.mask(df, p)[0] for p in pats if p["column"] == "x")  # a missing value is in no pattern


def test_logit_matches_a_known_library():
    import statsmodels.api as sm

    df = _table(2000, 1)
    X = np.column_stack([(df["x"] > 0.8).astype(float), df["noise"]])
    b, se = qf.logit(df["y"].to_numpy(), X)
    ref = sm.Logit(df["y"], sm.add_constant(X)).fit(disp=0)
    assert abs(b - ref.params.iloc[1]) < 1e-5 and abs(se - ref.bse.iloc[1]) < 1e-5


def test_a_planted_subgroup_is_top_rank_and_repeats_and_noise_is_not_top_rank():
    inside, outside = _table(4000, 2), _table(2000, 3)
    res = qf.run_table(inside, outside, "y", set())
    top = res["targets"]["outcome"]["top"]
    assert top[0]["rank"] == 7 and top[0]["patterns"][0]["column"] == "x" and top[0]["patterns"][0]["sel"] == ">="
    assert top[0]["repeats"] and top[0]["own_test"]
    flat = qf.run_table(_table(4000, 4, effect=0.0), _table(2000, 5, effect=0.0), "y", set())
    assert all(r["rank"] < 7 for t in flat["targets"].values() for r in t["top"])


def test_top_10_skips_redundant_subgroups():
    res = qf.run_table(_table(4000, 2), _table(2000, 3), "y", set())
    top = res["targets"]["outcome"]["top"]
    singles = [r["patterns"][0] for r in top if len(r["patterns"]) == 1]
    assert len({(p["column"], p["sel"]) for p in singles}) == len(singles) and len(top) <= qf.TOP_K
