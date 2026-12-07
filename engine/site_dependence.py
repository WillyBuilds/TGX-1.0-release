"""Class-conditional measurement likelihoods for the external site experiment."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit, logit


def _encode_measurements(train: pd.DataFrame, check: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, list[int]]:
    learning, checking, widths = [], [], []
    for name, column in train.items():
        observed = column.dropna()
        if observed.nunique() < 2:
            continue
        values = (column, check[name])
        if pd.api.types.is_numeric_dtype(column):
            cuts = np.unique(observed.quantile(np.arange(1, 7) / 7))
            width = len(cuts) + 1
            encoded = [
                np.where(part.notna(), np.searchsorted(cuts, part.to_numpy(dtype=float, na_value=np.nan)), -1)
                for part in values
            ]
        else:
            counts = observed.value_counts()
            levels = counts[counts >= 4].index
            width = len(levels)
            if width < 2:
                continue
            encoded = [levels.get_indexer(part) for part in values]
        learning.append(encoded[0])
        checking.append(encoded[1])
        widths.append(width)
    if not widths:
        return np.empty((len(train), 0), dtype=int), np.empty((len(check), 0), dtype=int), widths
    return np.column_stack(learning), np.column_stack(checking), widths


def _joint_counts(left: np.ndarray, right: np.ndarray, left_width: int, right_width: int) -> np.ndarray:
    observed = (left >= 0) & (right >= 0)
    indices = left[observed] * right_width + right[observed]
    return np.bincount(indices, minlength=left_width * right_width).reshape(left_width, right_width)


def _class_dependence(codes: np.ndarray, labels: np.ndarray, widths: list[int]) -> np.ndarray:
    """Estimate pairwise conditional mutual information with shrinkage for small overlaps."""
    dependence = np.zeros((len(widths), len(widths)))
    classes = [codes[labels == value] for value in (0, 1)]
    for left, left_width in enumerate(widths):
        for right, right_width in enumerate(widths[:left]):
            values, weights = [], []
            for subset in classes:
                joint = _joint_counts(subset[:, left], subset[:, right], left_width, right_width)
                count = joint.sum()
                if count < 6:
                    continue
                probability = joint + 12 / joint.size
                probability /= probability.sum()
                independent = probability.sum(axis=1)[:, None] * probability.sum(axis=0)[None, :]
                information = np.sum(probability * np.log(probability / independent))
                values.append(information * count / (count + 30))
                weights.append(np.sqrt(count))
            if weights:
                dependence[left, right] = dependence[right, left] = np.average(values, weights=weights)
    return dependence


def _dependence_tree(dependence: np.ndarray, root: int) -> list[list[int]]:
    """Orient a maximum spanning tree from the given root."""
    children = [[] for _ in dependence]
    visited = [root]
    remaining = [index for index in range(len(dependence)) if index != root]
    while remaining:
        edges = dependence[np.ix_(visited, remaining)]
        parent, child = np.unravel_index(edges.argmax(), edges.shape)
        node = remaining.pop(child)
        children[visited[parent]].append(node)
        visited.append(node)
    return children


def _marginals(train: np.ndarray, widths: list[int]) -> list[np.ndarray]:
    marginal = []
    for column, width in zip(train.T, widths, strict=True):
        counts = np.bincount(column[column >= 0], minlength=width) + 1.0
        marginal.append(counts / counts.sum())
    return marginal


def _conditional_tables(
    train: np.ndarray, widths: list[int], children: list[list[int]], marginal: list[np.ndarray]
) -> dict[int, np.ndarray]:
    conditional = {}
    for node, descendants in enumerate(children):
        for child in descendants:
            counts = _joint_counts(train[:, node], train[:, child], widths[node], widths[child])
            table = counts + 8 * marginal[child]
            conditional[child] = table / table.sum(axis=1, keepdims=True)
    return conditional


def _measurement_likelihood(
    check: np.ndarray,
    widths: list[int],
    children: list[list[int]],
    root: int,
    root_mass: np.ndarray,
    conditional: dict[int, np.ndarray],
) -> np.ndarray:
    """Sum over unobserved states during likelihood evaluation."""

    def message(node: int) -> np.ndarray:
        measured = check[:, node, None]
        states = np.arange(widths[node])
        likelihood = np.where(measured >= 0, measured == states, 1.0)
        for child in children[node]:
            likelihood *= message(child) @ conditional[child].T
        return likelihood

    return message(root) @ root_mass


def _log_measurement_likelihood(
    train: np.ndarray, check: np.ndarray, widths: list[int], children: list[list[int]], root: int
) -> np.ndarray:
    marginal = _marginals(train, widths)
    conditional = _conditional_tables(train, widths, children, marginal)
    likelihood = _measurement_likelihood(check, widths, children, root, marginal[root], conditional)
    return np.log(np.maximum(likelihood, 1e-40))


def blend_dependence_risk(
    train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame, forecast: np.ndarray
) -> np.ndarray:
    """Blend the regular estimate with class-conditional dependence trees."""
    learning, checking, widths = _encode_measurements(train, check)
    if not widths or np.unique(labels).size < 2:
        return forecast
    dependence = _class_dependence(learning, labels, widths)
    roots = np.argsort(-(learning >= 0).sum(axis=0))[:5]
    positive, negative = learning[labels == 1], learning[labels == 0]
    differences = []
    for root in roots:
        tree = _dependence_tree(dependence, root)
        differences.append(
            _log_measurement_likelihood(positive, checking, widths, tree, root)
            - _log_measurement_likelihood(negative, checking, widths, tree, root)
        )
    likelihood = expit(logit(labels.mean()) + 0.85 * np.mean(differences, axis=0))
    return 0.8 * forecast + 0.2 * likelihood


def _slope_groups(table: pd.DataFrame) -> np.ndarray:
    slope = table["slope"].astype("string")
    # The UCI exercise ECG coding uses 3 for downsloping ST segments.
    return np.where(slope.notna(), slope.eq("3").fillna(False), -1).astype(int)


def _exercise_likelihood(
    train: np.ndarray,
    check: np.ndarray,
    widths: list[int],
    children: list[list[int]],
    root: int,
    learning_groups: np.ndarray,
    checking_groups: np.ndarray,
) -> np.ndarray:
    """Shrink the slope-specific estimates to their pooled measurement distributions."""
    shrinkage = 30
    marginal = _marginals(train, widths)
    pooled = _conditional_tables(train, widths, children, marginal)
    group_mass = np.bincount(learning_groups[learning_groups >= 0], minlength=2) + 3.0
    group_mass /= group_mass.sum()
    estimate = np.zeros(len(check))
    for group in (0, 1):
        subset = train[learning_groups == group]
        root_state = subset[:, root]
        root_mass = np.bincount(root_state[root_state >= 0], minlength=widths[root]) + shrinkage * marginal[root]
        root_mass /= root_mass.sum()
        conditional = {}
        for parent, descendants in enumerate(children):
            for child in descendants:
                table = _joint_counts(subset[:, parent], subset[:, child], widths[parent], widths[child])
                table = table + shrinkage * pooled[child]
                conditional[child] = table / table.sum(axis=1, keepdims=True)
        eligible = (checking_groups < 0) | (checking_groups == group)
        estimate += (
            eligible
            * group_mass[group]
            * _measurement_likelihood(check, widths, children, root, root_mass, conditional)
        )
    return np.log(np.maximum(estimate, 1e-35))


def blend_exercise_risk(
    train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame, forecast: np.ndarray
) -> np.ndarray:
    """Add an exercise response estimate for records with fewer measurements."""
    if not {"slope", "oldpeak", "chol", "fbs"} <= set(train) or np.unique(labels).size < 2:
        return forecast
    learning_groups, checking_groups = (_slope_groups(part) for part in (train, check))
    learning, checking, widths = _encode_measurements(
        *(part.drop(columns="slope").assign(oldpeak=part["oldpeak"].abs()) for part in (train, check))
    )
    if not widths:
        return forecast
    dependence = _class_dependence(learning, labels, widths)
    roots = np.argsort(-(learning >= 0).sum(axis=0))[:4]
    trees = [_dependence_tree(dependence, root) for root in roots]
    log_likelihood = []
    for value in (0, 1):
        take = labels == value
        values = [
            _exercise_likelihood(learning[take], checking, widths, tree, root, learning_groups[take], checking_groups)
            for tree, root in zip(trees, roots, strict=True)
        ]
        log_likelihood.append(np.mean(values, axis=0))
    prior = logit(labels.mean())
    exercise_odds = prior + 0.85 * (log_likelihood[1] - log_likelihood[0])
    exercise_odds = np.clip(exercise_odds, logit(1e-6), logit(1 - 1e-6))
    exercise = expit(prior + 1.2 * (exercise_odds - prior) + 0.45)
    observed = check.notna()
    coverage = observed.mean(axis=1).to_numpy()
    exercise_coverage = observed[["slope", "oldpeak"]].mean(axis=1).to_numpy()
    missing_labs = (~observed[["chol", "fbs"]]).mean(axis=1).to_numpy()
    share = np.clip((0.98 - coverage) / 0.14, 0, 1) * exercise_coverage * missing_labs
    return forecast + share * (exercise - forecast)
