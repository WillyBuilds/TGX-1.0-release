"""The adjusted-regression baseline of the paper must do what its rules say (made-up toy table only)."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))
import adjusted_baseline as ab  # noqa: E402


def toy(n: int = 6000, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    driver = rng.normal(size=n)
    bystander = driver + rng.normal(scale=0.7, size=n)  # goes with the driver, has no effect of its own
    noise = rng.normal(size=n)
    group = rng.choice(list("abcd"), size=n, p=[0.4, 0.3, 0.2, 0.1])
    logit = -1.5 + 0.8 * driver + 1.0 * (group == "b")
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    df = pd.DataFrame({"driver": driver, "bystander": bystander, "noise": noise, "group": group, "y": y})
    df.loc[rng.random(n) < 0.1, "noise"] = np.nan
    df.loc[rng.random(n) < 0.05, "group"] = None
    return df


def test_a_bystander_is_not_trusted_after_adjusting_and_the_true_drivers_are():
    df = toy()
    alone = stats.ttest_ind(df.bystander[df.y == 1], df.bystander[df.y == 0], equal_var=False).pvalue
    assert alone < 1e-6  # tested alone, the bystander looks like a driver
    p = ab.adjusted_tests(df, "y", {"y"})
    assert set(p.index) == {"driver", "bystander", "noise", "group"}
    assert p["driver"] < 1e-6 and p["group"] < 1e-6
    assert p["bystander"] > 0.01 and p["noise"] > 0.01
    assert sorted(ab.trusted(p)) == ["driver", "group"]


def test_group_columns_get_one_term_per_group_and_rare_groups_are_pooled():
    df = toy()
    df["codes"] = [f"c{i % 400}" for i in range(len(df))]  # 400 rare codes: all pooled, nothing left to test
    X, y, terms = ab.design(df, "y", {"y"})
    assert len(terms["group"]) == 4  # five groups with "(missing)", the commonest is the reference
    assert "codes" not in terms
    assert X.shape == (len(df), sum(len(v) for v in terms.values())) and len(y) == len(df)


def test_a_column_that_gives_the_outcome_away_does_not_stop_the_fit():
    df = toy(2000)
    df["leak"] = df.y * 1.0 + np.random.default_rng(1).normal(scale=0.01, size=len(df))
    p = ab.adjusted_tests(df, "y", {"y"})
    assert np.isfinite(p).all() and p["leak"] < 1e-6
