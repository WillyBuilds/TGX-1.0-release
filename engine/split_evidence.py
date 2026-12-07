"""Precision estimates for a binary claim on the existing discovery and checking split."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import norm

import common


def learning_risk(df: pd.DataFrame, outcome: str, learn: np.ndarray, patient: str | None) -> np.ndarray | None:
    """Fit a risk model with screening, encoding and outcome access limited to learning rows."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    from ml_explore import _columns

    fit = df.iloc[learn]
    columns, _ = _columns(fit, outcome, patient)
    columns = sorted(c for c in columns if common.alone_auc(fit[c], fit[outcome]) < common.LEAK_WARN)
    if not columns or fit[outcome].nunique() < 2:
        return None
    numeric = list(fit[columns].select_dtypes(include="number").columns)
    categorical = [c for c in columns if c not in numeric]
    preprocess = ColumnTransformer(
        [
            ("number", make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), numeric),
            (
                "category",
                make_pipeline(
                    SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore", min_frequency=8)
                ),
                categorical,
            ),
        ]
    )
    model = make_pipeline(preprocess, LogisticRegression(C=0.1, max_iter=300))
    model.fit(fit[columns], fit[outcome])
    return model.predict_proba(df[columns])[:, 1]


def projected_log_odds(
    y: np.ndarray,
    group: np.ndarray,
    learn: np.ndarray,
    held: np.ndarray,
    prediction: np.ndarray,
    *,
    minimum_rows: int,
    minimum_events: int,
) -> tuple[float, float] | None:
    """Estimate marginal group odds with held-out residuals and a fixed cohort covariate mix."""
    log_odds, variance = [], []
    for value in (0, 1):
        left, right = learn[group[learn] == value], held[group[held] == value]
        held_events = y[right].sum()
        if min(len(left), len(right)) < minimum_rows or min(held_events, len(right) - held_events) < minimum_events:
            return None
        # The same checking rows enter the prediction mean and the residual mean. Combine their
        # terms before estimating variance so their covariance is included in the standard error.
        weight = 0.6 * len(left) / (len(left) + len(right))
        held_term = y[right] - weight * prediction[right]
        learning_term = weight * prediction[left]
        p = held_term.mean() + learning_term.mean()
        if not 0 < p < 1:
            return None
        log_odds.append(logit(p))
        var = held_term.var(ddof=1) / len(right) + learning_term.var(ddof=1) / len(left)
        variance.append(var / (p * (1 - p)) ** 2)
    se = float(np.sqrt(sum(variance)))
    return (float(log_odds[1] - log_odds[0]), se) if np.isfinite(se) and se > 0 else None


def pooled_estimate(b: float, se: float, other: float, other_se: float, sign: float) -> tuple[float, float, float]:
    """Combine two disjoint estimates only with agreement on the direction."""
    errors = np.array([se, other_se])
    if not np.isfinite(errors).all() or np.any(errors <= 0) or np.sign(b) != sign or np.sign(other) != sign:
        return np.nan, np.nan, np.nan
    weights = errors**-2
    estimate = float(np.average([b, other], weights=weights))
    combined_se = float(np.sqrt(1 / weights.sum()))
    return estimate, combined_se, float(2 * norm.sf(abs(estimate / combined_se)))
