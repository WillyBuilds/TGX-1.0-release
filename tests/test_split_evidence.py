"""Regression checks for binary split evidence."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
from split_evidence import learning_risk, pooled_estimate, projected_log_odds  # noqa: E402


def test_learning_risk_ignores_held_outcomes_and_feature_levels():
    rng = np.random.default_rng(21)
    table = pd.DataFrame({"pressure": rng.normal(size=400), "test": np.tile(["a", "b"], 200)})
    table["y"] = (rng.random(len(table)) < 0.4 + 0.12 * np.tanh(table["pressure"])).astype(int)
    learn = np.arange(280)
    baseline = learning_risk(table, "y", learn, None)
    table.loc[280:, "y"] = 1 - table.loc[280:, "y"]
    assert learning_risk(table, "y", learn, None) == pytest.approx(baseline)
    table.loc[280:, "test"] = "held only"
    assert learning_risk(table, "y", learn, None)[:280] == pytest.approx(baseline[:280])


def test_constant_predictions_recover_held_group_odds_and_require_support():
    group = np.repeat([0, 1], 40)
    outcomes = np.r_[np.tile([0, 0, 0, 1], 10), np.tile([0, 1], 20)]
    learn = np.r_[0:20, 40:60]
    held = np.r_[20:40, 60:80]
    prediction = np.full(80, 0.4)
    odds, se = projected_log_odds(outcomes, group, learn, held, prediction, minimum_rows=20, minimum_events=5)
    assert np.exp(odds) == pytest.approx(3.0)
    assert se > 0
    assert projected_log_odds(outcomes, group, learn, held, prediction, minimum_rows=21, minimum_events=5) is None


def test_pooled_estimates_require_direction_agreement():
    estimate, se, p = pooled_estimate(0.4, 0.2, 0.4, 0.2, 1)
    assert estimate == pytest.approx(0.4)
    assert se == pytest.approx(0.2 / np.sqrt(2))
    assert p < 0.05
    assert np.isnan(pooled_estimate(0.4, 0.2, -0.2, 0.2, 1)).all()
