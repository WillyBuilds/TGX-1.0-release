"""Experimental risk estimates from measurements with different recording patterns."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit, logit, logsumexp, softmax


def _observed_patterns(values: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    patterns, membership = np.unique(np.isfinite(values), axis=0, return_inverse=True)
    return [(pattern, np.flatnonzero(membership == index)) for index, pattern in enumerate(patterns)]


def _numeric_gaps(
    learning: np.ndarray, checking: np.ndarray, correlation: np.ndarray, source_patterns: list
) -> np.ndarray:
    """Compute each distance in the subspace of jointly observed measurements."""
    distances = np.zeros((len(checking), len(learning)))
    for checked_pattern, checked_rows in _observed_patterns(checking):
        for learning_pattern, learning_rows in source_patterns:
            shared = checked_pattern & learning_pattern
            if not np.any(shared):
                continue
            local_correlation = correlation[np.ix_(shared, shared)]
            values, vectors = np.linalg.eigh(local_correlation)
            inverse = (vectors / np.maximum(values, 0.15)) @ vectors.T
            checked = checking[np.ix_(checked_rows, shared)]
            learned = learning[np.ix_(learning_rows, shared)]
            diff = checked[:, None, :] - learned[None, :, :]
            squared_distance = np.einsum("ijk,ijk->ij", diff @ inverse, diff)
            distances[np.ix_(checked_rows, learning_rows)] = np.sqrt(np.maximum(0, squared_distance) * shared.sum())
    return distances


def correlated_neighbors(fields: list[tuple], labels: np.ndarray, check_rows: int) -> np.ndarray:
    """Reduce the influence of correlated numeric measurements on neighborhood risk."""
    prevalence = labels.mean()
    forecast = np.full(check_rows, prevalence)
    if not fields:
        return forecast
    numeric = [(a, b) for a, b, _, _, is_numeric in fields if is_numeric]
    if numeric:
        learn, check = (np.column_stack(values) for values in zip(*numeric))
        correlation = pd.DataFrame(learn).corr(min_periods=10).fillna(0).to_numpy(dtype=float, copy=True)
        np.fill_diagonal(correlation, 1)
        source_patterns = _observed_patterns(learn)
    max_pairs = min(250_000, 2_000_000 // max(1, len(numeric)))
    batch_size = max(1, max_pairs // len(labels))
    for start in range(0, check_rows, batch_size):
        batch = slice(start, start + batch_size)
        shape = (len(forecast[batch]), len(labels))
        distance = np.zeros(shape)
        overlap = np.zeros(shape)
        missing = np.zeros(shape)
        for a, b, seen_train, seen_check, is_numeric in fields:
            seen = seen_check[batch, None]
            both = seen & seen_train
            overlap += both
            missing += seen ^ seen_train
            if not is_numeric:
                distance += both & (b[batch, None] != a)
        if numeric:
            distance += 0.65 * _numeric_gaps(learn, check[batch], correlation, source_patterns)
        penalty = 0.05 * missing
        support = np.maximum(1, overlap + penalty)
        scaled_distance = (distance + penalty) / (0.07 * support)
        weights = np.exp(-(scaled_distance**0.75)) * (overlap > 0)
        forecast[batch] = (weights @ labels + 0.001 * prevalence) / (weights.sum(axis=1) + 0.001)
    return forecast


def _measurement_indicators(
    train: pd.DataFrame, check: pd.DataFrame, *, bins: int = 7
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    learn_blocks, check_blocks, widths = [], [], []
    for name, learn in train.items():
        recorded = learn.dropna()
        if len(recorded) < 10 or recorded.nunique() < 2:
            continue
        values = (learn, check[name])
        if pd.api.types.is_numeric_dtype(learn):
            cuts = np.unique(np.quantile(recorded, np.arange(1, bins) / bins))
            codes = np.eye(len(cuts) + 1)
            blocks = [
                codes[np.searchsorted(cuts, part.to_numpy(dtype=float, na_value=np.nan))]
                * part.notna().to_numpy()[:, None]
                for part in values
            ]
        else:
            counts = recorded.value_counts()
            levels = counts[counts >= 3].index
            if len(levels) == 0:
                continue
            blocks = [
                np.column_stack([part.eq(level).fillna(False).to_numpy(dtype=float) for level in levels])
                for part in values
            ]
        if learn.isna().mean() > 0.02:
            blocks = [np.c_[block, part.isna().to_numpy()] for block, part in zip(blocks, values)]
        learn_blocks.append(blocks[0])
        check_blocks.append(blocks[1])
        widths.append(blocks[0].shape[1])

    if not widths:
        return np.empty((len(train), 0)), np.empty((len(check), 0)), np.array([], dtype=int)
    return np.column_stack(learn_blocks), np.column_stack(check_blocks), np.asarray(widths)


def _class_likelihood(
    train: np.ndarray, check: np.ndarray, source: np.ndarray, widths: np.ndarray, seed: int, *, site_prior: float = 1000
) -> np.ndarray:
    """Fit a mixture of measurement profiles, shrinking each site's mixture weights strongly."""
    components = min(4, len(train))
    starts = np.r_[0, np.cumsum(widths[:-1])]
    fields = np.repeat(np.arange(len(widths)), widths)
    base = train.sum(axis=0) + 1
    base /= np.add.reduceat(base, starts)[fields]
    assignments = np.random.default_rng(seed).dirichlet(np.full(components, 0.2), len(train))
    for _ in range(65):
        frequency = assignments.T @ train + 20 * base
        emissions = np.log(frequency / np.add.reduceat(frequency, starts, axis=1)[:, fields])
        mass = source.T @ assignments + site_prior / components
        site_log_weights = np.log(mass / mass.sum(axis=1, keepdims=True))
        assignments = softmax(train @ emissions.T + source @ site_log_weights, axis=1)
    pooled_weights = assignments.mean(axis=0)
    return logsumexp(check @ emissions.T + np.log(pooled_weights), axis=1)


def blend_measurement_risk(
    train: pd.DataFrame,
    labels: np.ndarray,
    check: pd.DataFrame,
    learning_sites: np.ndarray,
    neighborhood: np.ndarray,
) -> np.ndarray:
    """Give the measurement likelihood more weight for records with more observed fields."""
    learning, checking, widths = _measurement_indicators(train, check)
    if not len(widths):
        return neighborhood
    training_groups, sites = pd.factorize(learning_sites)
    source = np.eye(len(sites))[training_groups]
    prevalence = labels.mean()
    baseline = np.log(prevalence / (1 - prevalence))
    likelihoods = []
    for seed in (13, 91):
        negative, positive = [
            _class_likelihood(learning[labels == value], checking, source[labels == value], widths, seed)
            for value in (0, 1)
        ]
        likelihoods.append(expit(baseline + 0.65 * (positive - negative)))
    p_likelihood = np.mean(likelihoods, axis=0)
    coverage = check.notna().mean(axis=1).to_numpy()
    weight = 0.35 * expit(4 * (coverage - 0.55))
    return (1 - weight) * neighborhood + weight * p_likelihood


def blend_complete_profile_risk(
    train: pd.DataFrame,
    labels: np.ndarray,
    check: pd.DataFrame,
    learning_sites: np.ndarray,
    forecast: np.ndarray,
) -> np.ndarray:
    """Use coarser measurement profiles when almost every value is recorded."""
    minimum_coverage = 0.94
    coverage = check.notna().mean(axis=1).to_numpy()
    share = 0.5 * np.clip((coverage - minimum_coverage) / (1 - minimum_coverage), 0, 1)
    eligible = share > 0
    if not eligible.any() or np.unique(labels).size < 2:
        return forecast
    learning, checking, widths = _measurement_indicators(train, check.loc[eligible], bins=4)
    if not len(widths):
        return forecast
    membership, sites = pd.factorize(learning_sites)
    source = np.eye(len(sites))[membership]
    baseline = logit(labels.mean())
    profiles = []
    for seed in (13, 91):
        negative, positive = [
            _class_likelihood(learning[take], checking, source[take], widths, seed, site_prior=20)
            for take in (labels == 0, labels == 1)
        ]
        profiles.append(expit(baseline + 0.65 * (positive - negative)))
    p = np.mean(profiles, axis=0)
    result = forecast.copy()
    result[eligible] += share[eligible] * (p - forecast[eligible])
    return result


def shrink_incomplete_risk(check: pd.DataFrame, forecast: np.ndarray) -> np.ndarray:
    """Pull risk estimates toward 0.5 when fewer measurements support them."""
    coverage = check.notna().mean(axis=1).to_numpy()
    shrinkage = 0.8 * np.clip((0.9 - coverage) / 0.29, 0, 1)
    eligible = shrinkage > 0
    result = forecast.copy()
    result[eligible] = expit((1 - shrinkage[eligible]) * logit(forecast[eligible]))
    return result


def calibrate_measurement_risk(
    profiles: list[np.ndarray], outcomes: list[np.ndarray], prediction: np.ndarray, prevalence: float
) -> np.ndarray:
    """Fit a positive log-odds slope on source-held predictions, preserving the ranking at inference."""
    from sklearn.linear_model import LogisticRegression

    if len(profiles) < 2:
        return prediction
    observed = np.concatenate(outcomes)
    if np.unique(observed).size < 2:
        return prediction
    site = np.repeat(np.arange(len(profiles)), [len(profile) for profile in profiles])
    raw = logit(np.clip(np.concatenate(profiles), 1e-9, 1 - 1e-9))
    design = np.c_[raw, 7 * np.eye(len(profiles))[site]]
    model = LogisticRegression(C=10.0, max_iter=250).fit(design, observed)
    slope = np.clip(model.coef_[0, 0], 0.25, 4.0)
    center = logit(prevalence)
    return expit(center + slope * (logit(prediction) - center))
