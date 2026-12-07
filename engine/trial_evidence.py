"""Prespecified treatment-versus-control evidence for documented randomized trials."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests


def _covariates(frame: pd.DataFrame, minimum_count: int) -> np.ndarray:
    """Encode baseline covariates without using outcomes."""
    blocks = []
    for column in frame:
        values = frame[column]
        observed = values.dropna()
        if pd.api.types.is_numeric_dtype(values) and observed.nunique() > 3:
            low, high = observed.quantile([0.01, 0.99])
            numeric = values.fillna(observed.median()).clip(low, high).to_numpy(dtype=float)
            scale = numeric.std()
            if scale > 0:
                blocks.append(((numeric - numeric.mean()) / scale)[:, None])
            if values.isna().sum() >= minimum_count:
                blocks.append(values.isna().to_numpy(dtype=float)[:, None])
        else:
            observed_codes = values.astype("string").fillna("(missing)")
            counts = observed_codes.value_counts()
            supported = counts[counts >= minimum_count].index[1:]
            if len(supported):
                blocks.append(np.column_stack([observed_codes.eq(code).to_numpy(dtype=float) for code in supported]))
    return np.column_stack(blocks) if blocks else np.empty((len(frame), 0))


def _declared_assignments(df: pd.DataFrame, outcome: str, design: dict) -> tuple[list[str], dict]:
    """Read the treatment codes and the covariates identified before randomization."""
    if not isinstance(design, dict):
        raise ValueError("A trial design must be a JSON object")
    source = design.get("source")
    baseline, factors = design.get("pretreatment"), design.get("factors")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("A trial design needs a source for the randomized assignments and control groups")
    if not isinstance(baseline, list) or not isinstance(factors, dict) or not factors:
        raise ValueError("A trial design needs a pretreatment column list and randomized factors")
    columns = [*baseline, *factors]
    if any(not isinstance(column, str) or column not in df or column == outcome for column in columns):
        raise ValueError("Trial design columns must exist and must exclude the outcome")
    if len(set(columns)) != len(columns):
        raise ValueError("Each trial design column must have one role")
    assignments = {}
    for column, factor in factors.items():
        if not isinstance(factor, dict):
            raise ValueError(f"{column}: expected a control code and active arm codes")
        control, active = factor.get("control"), factor.get("active")
        aliases = factor.get("aliases", {})
        if not isinstance(control, str) or not isinstance(active, list) or not active:
            raise ValueError(f"{column}: expected a control code and active arm codes")
        arms = [control, *active]
        if any(not isinstance(code, str) or not code for code in arms) or len(set(arms)) != len(arms):
            raise ValueError(f"{column}: treatment codes must be distinct, nonempty strings")
        if not isinstance(aliases, dict) or any(
            old in arms or canonical not in arms for old, canonical in aliases.items()
        ):
            raise ValueError(f"{column}: each alias must map an alternative code to a declared arm")
        codes = df[column].astype("string").replace(aliases)
        if codes.isna().any() or not codes.isin(arms).all():
            raise ValueError(f"{column}: each participant needs a declared, recorded assignment")
        assignments[column] = codes
    return baseline, assignments


def _difference(y: np.ndarray, active: np.ndarray, control: np.ndarray, rows: np.ndarray) -> float:
    treated, reference = y[rows][active[rows]], y[rows][control[rows]]
    return float(treated.mean() - reference.mean()) if len(treated) and len(reference) else np.nan


def planned_comparisons(
    df: pd.DataFrame,
    outcome: str,
    design: dict,
    learning: np.ndarray,
    held: np.ndarray,
    estimate: Callable,
    *,
    minimum_rows: int,
    minimum_events: int,
    alpha: float,
) -> dict[str, list[dict]]:
    """Fit every declared active arm versus control and Holm-correct the entire family."""
    baseline, assignments = _declared_assignments(df, outcome, design)
    y = df[outcome].to_numpy(dtype=int)
    results = {}
    family = []
    for column, spec in design["factors"].items():
        codes = assignments[column]
        other_factors = {key: value for key, value in assignments.items() if key != column}
        adjust = pd.concat([df[baseline], pd.DataFrame(other_factors, index=df.index)], axis=1)
        X = _covariates(adjust, 2 * minimum_events)
        reference = codes.eq(spec["control"]).to_numpy(dtype=bool)
        results[column] = []
        for arm in spec["active"]:
            active = codes.eq(arm).to_numpy(dtype=bool)
            eligible = active | reference
            support = all(
                int(mask.sum()) >= minimum_rows and min(y[mask].sum(), (1 - y[mask]).sum()) >= minimum_events
                for mask in (active, reference)
            )
            b, se, p = estimate(y[eligible], np.column_stack([active, X])[eligible]) if support else (None, None, None)
            fitted = p is not None and np.isfinite(p)
            # Agreement is only a directional diagnostic. The corrected p-value uses all randomized participants.
            differences = [_difference(y, active, reference, rows) for rows in (learning, held)]
            checks = bool(
                fitted
                and all(min(active[rows].sum(), reference[rows].sum()) >= minimum_rows for rows in (learning, held))
                and all(np.sign(difference) == np.sign(b) for difference in differences)
            )
            entry = {
                "arm": arm,
                "control": spec["control"],
                "n_arm": int(active.sum()),
                "n_control": int(reference.sum()),
                "log_odds_ratio": float(b) if fitted else None,
                "standard_error": float(se) if fitted else None,
                "p": float(p) if fitted else None,
                "direction_agrees_across_partitions": checks,
            }
            family.append(entry)
            results[column].append(entry)
    adjusted = multipletests([test["p"] if test["p"] is not None else 1.0 for test in family], method="holm")[1]
    for test, p in zip(family, adjusted):
        test["p_holm"] = float(p)
        test["pass"] = bool(p < alpha and test["direction_agrees_across_partitions"])
    return results
