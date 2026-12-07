"""TGX part 2, ML explorer: finds candidate drivers of one binary outcome.

  python engine/ml_explore.py datasets/diabetes130/cohort.csv --outcome readmit_30d \
      --group diag_1_group --out reports/ml/diabetes130/ml_findings.json

What it does (numbers only from code, no language model)
  1. split rows: 70% to learn, 30% held back to check (stratified, fixed seed; with --patient every stay of
     a patient stays on one side)
  2. EBM (InterpretML, glass box) on the learn rows: one readable curve per column,
     plus the strongest column pairs (interactions), looked for among the 10 strongest drivers only
  3. LightGBM (black box) on the same rows as a second opinion: its driver ranking comes
     from per-row contributions (SHAP values computed inside LightGBM)
  4. driver list ranked by EBM, with LightGBM's rank and whether the two agree
  5. one group-level prediction: for each group (for example diagnosis group), the
     predicted rate on held-back rows vs the real rate, EBM against plain logistic regression and
     against the group's own rate on the learn rows, with the size of miss chance alone would give

It does NOT grade anything. Grades (A/B/C), many-tests correction, several splits and
third-factor checks are the judge's job (part 3). Everything here is a candidate.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import common

SEED = common.SEED
HOLD_BACK = common.HOLD_BACK
MAX_MISSING = 0.90  # columns missing more than this are left out
MAX_LEVELS = 80  # text columns with more levels than this are left out (codes, free text)
TOP_K = 10  # "agree" = both models put the column in their top K
N_INTERACTIONS = 15  # column pairs EBM is allowed to learn
PAIR_DRIVERS = 10  # pairs are looked for only among this many strongest drivers (v0.4, the project owner, 18 Nov 2026)
MIN_GROUP = 100  # groups smaller than this on held-back rows are not scored
LEAK_AUC = 0.95  # one column alone predicting the outcome this well is treated as a leak


def _columns(df: pd.DataFrame, outcome: str, patient: str | None = None) -> tuple[list[str], dict[str, str]]:
    """Which columns go in, and why the others stay out."""
    keep, left_out = [], {}
    for c in df.columns:
        if c == outcome:
            continue
        if c == patient:
            left_out[c] = "the patient column: used only to keep one patient's stays together, never tested"
            continue
        s = df[c]
        if s.isna().mean() > MAX_MISSING:
            left_out[c] = f"{s.isna().mean():.0%} missing"
        elif s.nunique(dropna=True) <= 1:
            left_out[c] = "only one value"
        elif common.id_like(c, s):
            left_out[c] = common.id_like(c, s)
        elif not pd.api.types.is_numeric_dtype(s) and s.nunique() > MAX_LEVELS:
            left_out[c] = f"{s.nunique()} different text values"
        elif _alone_auc(s, df[outcome]) > LEAK_AUC:
            left_out[c] = "predicts the outcome almost perfectly on its own (possible leak of the answer)"
        else:
            keep.append(c)
    return keep, left_out


def _alone_auc(s: pd.Series, y: pd.Series) -> float:
    """How well one column alone separates the outcome (0.5 = not at all, 1 = perfectly)."""
    from sklearn.metrics import roc_auc_score

    ok = y.notna()
    s, y = s[ok], y[ok].astype(int)
    if y.nunique() < 2:
        return 0.5
    if pd.api.types.is_numeric_dtype(s):
        x = s.fillna(s.median())
    else:
        x = s.fillna("missing").astype(str).map(y.groupby(s.fillna("missing").astype(str)).mean())
    a = roc_auc_score(y, x)
    return max(a, 1 - a)


def _as_model_frame(X: pd.DataFrame) -> pd.DataFrame:
    X = X.copy()
    for c in X.columns:
        if not pd.api.types.is_numeric_dtype(X[c]):
            X[c] = X[c].fillna("missing").astype(str).astype("category")
    return X


def _auc(y: np.ndarray, p: np.ndarray) -> float:
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(y, p))


def _brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def _observed_likelihood(train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame) -> np.ndarray:
    """Learn feature likelihoods from observed values and omit unavailable tests from prediction."""
    from scipy.special import expit

    outcome = pd.Series(labels, index=train.index)
    rate = float(outcome.mean())
    log_odds = np.full(len(check), np.log(rate / (1 - rate)))
    for column in train:
        values = train[column].dropna()
        candidate = check[column]
        if pd.api.types.is_numeric_dtype(values):
            inner = np.unique(np.quantile(values, [0.2, 0.4, 0.6, 0.8]))
            cuts = np.r_[-np.inf, inner, np.inf]
            values = pd.cut(values, cuts, labels=False)
            candidate = pd.cut(candidate, cuts, labels=False)
        counts = pd.crosstab(values, outcome.loc[values.index]).reindex(columns=[0, 1], fill_value=0) + 1
        probability = counts / counts.sum()
        adjustment = np.log(probability[1] / probability[0])
        log_odds += candidate.map(adjustment).astype(float).fillna(0).to_numpy()
    return expit(log_odds)


def _neighbor_fields(train: pd.DataFrame, check: pd.DataFrame) -> list[tuple]:
    """Map numeric measurements onto ranks estimated from learning rows."""
    fields = []
    for column in train:
        learning, checking = train[column], check[column]
        observed = learning.dropna()
        if len(observed) < 10 or observed.nunique() < 2:
            continue
        numeric = pd.api.types.is_numeric_dtype(learning)
        if numeric:
            knots = np.unique(np.quantile(observed, np.linspace(0, 1, 21)))
            ranks = np.linspace(0, 1, len(knots))
            a, b = (np.interp(s.to_numpy(dtype=float, na_value=np.nan), knots, ranks) for s in (learning, checking))
        else:
            a, b = (s.astype(str).to_numpy() for s in (learning, checking))
        fields.append((a, b, learning.notna().to_numpy(), checking.notna().to_numpy(), numeric))
    return fields


def _masked_neighbors(train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame) -> np.ndarray:
    """Smooth observed outcomes over records with similar measured values."""
    missing_weight = 0.15
    bandwidth = 0.1
    prior_weight = 0.001
    prevalence = labels.mean()
    fields = _neighbor_fields(train, check)
    predictions = np.full(len(check), prevalence)
    if not fields:
        return predictions
    batch_size = max(1, 250_000 // len(train))
    for start in range(0, len(check), batch_size):
        batch = slice(start, start + batch_size)
        shape = (len(predictions[batch]), len(train))
        distance = np.zeros(shape)
        overlap = np.zeros(shape)
        missing = np.zeros(shape)
        for a, b, seen_train, seen_check, numeric in fields:
            seen = seen_check[batch, None]
            both_observed = seen & seen_train
            gap = np.abs(b[batch, None] - a) if numeric else b[batch, None] != a
            distance += np.where(both_observed, gap, 0)
            overlap += both_observed
            missing += seen ^ seen_train
        # Jointly missing measurements contribute no evidence of similarity.
        penalty = missing_weight * missing
        support = np.maximum(1, overlap + penalty)
        weights = np.where(overlap > 0, np.exp(-(distance + penalty) / (bandwidth * support)), 0)
        predictions[batch] = (weights @ labels + prior_weight * prevalence) / (weights.sum(axis=1) + prior_weight)
    return predictions


def _apply_learning_codes(check: pd.DataFrame, learning: pd.DataFrame, cleaning: dict) -> pd.DataFrame:
    """Apply the missing-value rules learned for numeric measurements to other rows."""
    check = check.copy()
    for column in learning.select_dtypes(include="number"):
        missing_codes = [item["value"] for item in cleaning["missing_codes"].get(column, ())]
        check[column] = check[column].replace([np.inf, -np.inf, *missing_codes], np.nan)
    return check


def _measurement_forecast(
    train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame, learning_sites: np.ndarray
) -> np.ndarray:
    from site_risk import blend_measurement_risk, correlated_neighbors

    fields = _neighbor_fields(train, check)
    neighborhood = correlated_neighbors(fields, labels, len(check))
    return blend_measurement_risk(train, labels, check, learning_sites, neighborhood)


def _calibrate_measurement_forecast(
    learning_rows: pd.DataFrame,
    learning_sites: np.ndarray,
    outcome: str,
    patient: str | None,
    prediction: np.ndarray,
    prevalence: float,
) -> np.ndarray:
    from site_risk import calibrate_measurement_risk

    profiles, outcomes = [], []
    for site in pd.unique(learning_sites):
        in_site = learning_sites == site
        earlier, later = learning_rows.loc[~in_site], learning_rows.loc[in_site]
        if patient is not None and patient in later:
            earlier = earlier.loc[~earlier[patient].isin(later[patient].dropna())]
        fit, cleaning = common.clean(earlier, outcome, keep_index=True)
        if fit[outcome].nunique() < 2:
            continue
        columns, _ = _columns(fit, outcome, patient)
        check = _apply_learning_codes(later[columns], fit[columns], cleaning)
        profiles.append(_measurement_forecast(fit[columns], fit[outcome].to_numpy(), check, learning_sites[fit.index]))
        outcomes.append(later[outcome].to_numpy())
    return calibrate_measurement_risk(profiles, outcomes, prediction, prevalence)


def _calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict]:
    """Predicted vs real rate in 10 equal-size bins of predicted risk (fewer bins, or none, when a bin
    would hold under 10 patients)."""
    bins = min(bins, len(y) // common.MIN_CELL)
    if bins < 2:
        return []
    order = np.argsort(p)
    out = []
    for chunk in np.array_split(order, bins):
        out.append(
            {
                "predicted": round(float(p[chunk].mean()), 4),
                "observed": round(float(y[chunk].mean()), 4),
                "n": int(len(chunk)),
            }
        )
    return out


def run(
    df: pd.DataFrame,
    outcome: str,
    group: str | None = None,
    seed: int = SEED,
    patient: str | None = None,
    *,
    candidates_only: bool = False,
    external_check: pd.DataFrame | None = None,
    observed_likelihood: bool = False,
    masked_neighbors: bool = False,
    measurement_blend_sites: list[str] | None = None,
    tabforest_checkpoint: Path | None = None,
    measurement_dependence: bool | str = False,
) -> dict:
    """Fit the exploratory models and return candidate findings and model diagnostics."""
    from interpret.glassbox import ExplainableBoostingClassifier

    t0 = time.time()
    if outcome not in df.columns:
        raise ValueError(f"the table has no column named {outcome!r}")
    y_all = df[outcome]
    if set(y_all.dropna().unique()) - {0, 1}:
        raise ValueError(f"{outcome} must be 0/1")
    if y_all.nunique(dropna=True) < 2:  # nothing to explain; the models cannot be fitted
        raise ValueError(f"{outcome} must have both 0 and 1 (it has only one value)")
    learning_sites = None
    if tabforest_checkpoint is not None and measurement_blend_sites is None:
        raise ValueError("TabForestPFN requires the external measurement blend")
    if measurement_dependence and measurement_blend_sites is None:
        raise ValueError("Dependence trees require the external measurement blend")
    if measurement_blend_sites is not None:
        if external_check is None or len(measurement_blend_sites) != len(df) or pd.isna(measurement_blend_sites).any():
            raise ValueError("The measurement blend requires an external check and a site for every learning row")
        learning_sites = np.asarray(measurement_blend_sites)[y_all.notna().to_numpy()]
    learning_rows = df[y_all.notna()].reset_index(drop=True)
    df, cleaning = common.clean(learning_rows, outcome, keep_index=learning_sites is not None)
    if learning_sites is not None:
        # Keep site membership aligned when learning-table cleaning drops exact copies.
        retained = df.index.to_numpy()
        learning_rows = learning_rows.iloc[retained].reset_index(drop=True)
        learning_sites = learning_sites[retained]
        df = df.reset_index(drop=True)
    if external_check is None:
        y = df[outcome].astype(int).to_numpy()
        who = common.patient_labels(df, patient)  # None unless some patient has more than one row
        idx_learn, idx_check = common.split_rows(y, who, seed)
        # The outcome-based screen must only see learning rows.
        cols, left_out = _columns(df.iloc[idx_learn], outcome, patient)
        X = _as_model_frame(df[cols])
        Xl, Xc, yl, yc = X.iloc[idx_learn], X.iloc[idx_check], y[idx_learn], y[idx_check]
    else:
        if set(df.columns) != set(external_check.columns):
            raise ValueError("The external check table must contain the same columns as the learning table")
        checked = external_check.loc[external_check[outcome].notna(), df.columns]
        if set(checked[outcome].unique()) != {0, 1}:
            raise ValueError("The external check table must contain both outcome classes, coded 0 and 1")
        cols, left_out = _columns(df, outcome, patient)
        X = _as_model_frame(df[cols])
        checked = _apply_learning_codes(checked, X, cleaning)
        idx_learn = np.arange(len(df))
        idx_check = np.arange(len(df), len(df) + len(checked))
        Xl, Xc = X, _as_model_frame(checked[cols])
        yl, yc = df[outcome].astype(int).to_numpy(), checked[outcome].astype(int).to_numpy()
        df = pd.concat([df, checked], ignore_index=True)
        y = df[outcome].astype(int).to_numpy()
        who = common.patient_labels(df, patient)
        if who is not None and np.intersect1d(who[idx_learn], who[idx_check]).size:
            raise ValueError("A patient appears in both the learning and external check tables")

    # 1. EBM, the glass box
    ebm = ExplainableBoostingClassifier(random_state=seed, n_jobs=-1)  # settings only; fitted twice below
    bags = None
    if who is not None:
        # EBM stops adding rounds when its own validation rows stop improving. Drawn row by row, those rows hold
        # other stays of the very patients it trains on, so they never stop improving: it memorises patients and
        # trains for many minutes (seen on the made-up repeated-stays tables). Its validation rows are therefore
        # drawn patient by patient too.
        rng = np.random.default_rng(seed)
        who_l = who[idx_learn]
        ids = np.unique(who_l)
        bags = np.ones((len(idx_learn), ebm.outer_bags), np.int8)
        for bag in range(ebm.outer_bags):
            held = rng.choice(ids, max(1, round(ebm.validation_size * len(ids))), replace=False)
            bags[np.isin(who_l, held), bag] = -1
    # Pairs are looked for only among the strongest drivers. Every pair looked at counts as a test in the Judge's
    # many-tests correction; with all 861 pairs of 42 columns, 846 dropped pairs drowned real small links. A first
    # fit without pairs ranks the drivers, the second looks for pairs among the top ones only.
    first = ExplainableBoostingClassifier(interactions=0, random_state=seed, n_jobs=-1)
    first.fit(Xl, yl, bags=bags)
    rank0 = dict(zip(first.term_names_, np.asarray(first.term_importances())))
    pair_cols = sorted(cols, key=lambda c: -rank0[c])[:PAIR_DRIVERS]
    outside = [(a, b) for i, a in enumerate(cols) for b in cols[i + 1 :] if not (a in pair_cols and b in pair_cols)]
    ebm = ExplainableBoostingClassifier(interactions=N_INTERACTIONS, exclude=outside, random_state=seed, n_jobs=-1)
    ebm.fit(Xl, yl, bags=bags)
    names = list(ebm.term_names_)
    imp = np.asarray(ebm.term_importances())
    mains = sorted(((n, float(v)) for n, v in zip(names, imp) if " & " not in n), key=lambda term: -term[1])
    pairs = [(n, float(v)) for n, v in zip(names, imp) if " & " in n]
    interactions = [
        {"columns": n.split(" & "), "ebm_importance": round(v, 5)} for n, v in sorted(pairs, key=lambda t: -t[1])
    ]
    fingerprint = common.rows_fingerprint(idx_check)
    pairs_screened = len(pair_cols) * (len(pair_cols) - 1) // 2
    if candidates_only:
        # Stability uses only the identical Judge candidates, not curves or model predictions.
        return {
            "outcome": outcome,
            "seed": seed,
            "rows": int(len(df)),
            "held_back_rows_fingerprint": fingerprint,
            "patient_column": patient,
            "columns_used": cols,
            "columns_left_out": left_out,
            "drivers": [
                {"column": name, "ebm_rank": rank, "ebm_importance": round(value, 5)}
                for rank, (name, value) in enumerate(mains, start=1)
            ],
            "interactions": interactions,
            "pairs_screened": pairs_screened,
        }

    p_ebm = ebm.predict_proba(Xc)[:, 1]
    import lightgbm as lgb
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.impute import SimpleImputer

    # 2. LightGBM, the second opinion
    gbm = lgb.LGBMClassifier(
        n_estimators=400,
        learning_rate=0.03,
        num_leaves=31,
        min_child_samples=50,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        random_state=seed,
        verbose=-1,
    )
    safe = [f"c{i}" for i in range(len(cols))]  # LightGBM refuses quotes, commas and colons in names
    gbm.fit(Xl.set_axis(safe, axis=1), yl)
    p_gbm = gbm.predict_proba(Xc.set_axis(safe, axis=1))[:, 1]
    contrib = gbm.predict(Xc.set_axis(safe, axis=1), pred_contrib=True)  # SHAP values, last column = baseline
    shap_imp = dict(zip(cols, np.abs(contrib[:, :-1]).mean(axis=0)))

    # 3. Plain logistic regression, the bar ML has to beat
    num = [c for c in cols if pd.api.types.is_numeric_dtype(X[c])]
    cat = [c for c in cols if c not in num]
    pre = ColumnTransformer(
        [
            ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), num),
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), cat),
        ]
    )
    lr = make_pipeline(pre, LogisticRegression(max_iter=2000, C=1.0))
    lr.fit(Xl, yl)
    p_lr = lr.predict_proba(Xc)[:, 1]

    # 4. Driver list
    gbm_rank = {n: i + 1 for i, (n, _) in enumerate(sorted(shap_imp.items(), key=lambda t: -t[1]))}
    drivers = []
    for e, (n, v) in enumerate(mains, start=1):
        g = gbm_rank.get(n)
        drivers.append(
            {
                "column": n,
                "ebm_rank": e,
                "ebm_importance": round(v, 5),
                "lightgbm_rank": g,
                "lightgbm_importance": round(float(shap_imp.get(n, 0.0)), 5),
                "models_agree": bool(g is not None and e <= TOP_K and g <= TOP_K),
                "curve": _curve(ebm, n, Xl[n]),
            }
        )

    # 5. Group-level prediction (never per patient)
    groups = None
    if group and group in df.columns:
        g_check = df[group].iloc[idx_check].fillna("missing").astype(str).to_numpy()
        g_learn = df[group].iloc[idx_learn].fillna("missing").astype(str).to_numpy()
        rows = []
        for lev in sorted(set(g_check)):
            m = g_check == lev
            if m.sum() < MIN_GROUP:
                continue
            past = float(yl[g_learn == lev].mean()) if (g_learn == lev).any() else float(yl.mean())
            rows.append(
                {
                    "group": lev,
                    "n_checked": int(m.sum()),
                    "real_rate": round(float(yc[m].mean()), 6),
                    "ebm_predicted": round(float(p_ebm[m].mean()), 6),
                    "logistic_predicted": round(float(p_lr[m].mean()), 6),
                    "own_rate_on_learn_rows": round(past, 6),
                }
            )

        def mae(key: str) -> float:
            w = np.array([r["n_checked"] for r in rows], float)
            e = np.array([abs(r[key] - r["real_rate"]) for r in rows])
            return round(float((w * e).sum() / w.sum()), 4)

        # what a perfect predictor would still miss by, from chance alone: for a group of n patients with true
        # rate p, the average gap between the seen rate and p is about sqrt(2 / pi) standard errors
        w = np.array([r["n_checked"] for r in rows], float)
        se = np.array([np.sqrt(r["real_rate"] * (1 - r["real_rate"]) / r["n_checked"]) for r in rows])
        noise = round(float((w * np.sqrt(2 / np.pi) * se).sum() / w.sum()), 4) if rows else None
        groups = {
            "column": group,
            "rows": rows,
            "weighted_error": {
                "ebm": mae("ebm_predicted"),
                "logistic": mae("logistic_predicted"),
                "own_rate_on_learn_rows": mae("own_rate_on_learn_rows"),
            },
            "noise_floor": noise,
            "note": (
                "Same-period check: the rows checked are a random 30% of the same table, not a later "
                "period. own_rate_on_learn_rows is each group's plain rate on the learn rows."
                if external_check is None
                else "External check: own_rate_on_learn_rows is each group's plain rate in the learning table."
            ),
        }

    predictions = [("ebm", p_ebm), ("lightgbm", p_gbm), ("logistic", p_lr)]
    if external_check is not None:
        ensemble = (p_ebm + p_gbm + p_lr) / 3
        predictions.append(("ensemble", ensemble))
        if observed_likelihood:
            likelihood = _observed_likelihood(df.iloc[idx_learn][cols], yl, df.iloc[idx_check][cols])
            predictions.extend(
                [("observed_likelihood", likelihood), ("observed_ensemble", (likelihood + ensemble) / 2)]
            )
        if masked_neighbors:
            forecast = _masked_neighbors(df.iloc[idx_learn][cols], yl, df.iloc[idx_check][cols])
            predictions.append(("masked_neighbors", forecast))
        if learning_sites is not None:
            measurement_train, measurement_check = df.iloc[idx_learn][cols], df.iloc[idx_check][cols]
            risk = _measurement_forecast(measurement_train, yl, measurement_check, learning_sites)
            calibrated = _calibrate_measurement_forecast(
                learning_rows, learning_sites, outcome, patient, risk, yl.mean()
            )
            predictions.append(("measurement_blend", calibrated))
            if measurement_dependence:
                from site_dependence import blend_dependence_risk, blend_exercise_risk

                if measurement_dependence == "exercise":
                    calibrated = blend_exercise_risk(measurement_train, yl, measurement_check, calibrated)
                    predictions.append(("measurement_exercise", calibrated))
                else:
                    calibrated = blend_dependence_risk(measurement_train, yl, measurement_check, calibrated)
                    predictions.append(("measurement_dependence", calibrated))
            if tabforest_checkpoint is not None:
                from site_pretrained import blend_tabforest_risk

                pretrained = blend_tabforest_risk(
                    measurement_train, yl, measurement_check, calibrated, tabforest_checkpoint
                )
                name = "measurement_pretrained"
                if measurement_dependence == "exercise":
                    from site_risk import blend_complete_profile_risk, shrink_incomplete_risk

                    pretrained = blend_complete_profile_risk(
                        measurement_train, yl, measurement_check, learning_sites, pretrained
                    )
                    pretrained = shrink_incomplete_risk(measurement_check, pretrained)
                    name = "measurement_pretrained_exercise"
                elif measurement_dependence:
                    name = "measurement_pretrained_dependence"
                predictions.append((name, pretrained))
    performance = {}
    for name, prediction in predictions:
        auc = _auc(yc, prediction)
        brier = _brier(yc, prediction)
        performance[name] = {
            "auc": round(auc, 4) if external_check is None else auc,
            "brier": round(brier, 5) if external_check is None else brier,
            "calibration": _calibration(yc, prediction),
        }

    return {
        "part": "ml_explorer",
        "version": "0.2",
        "outcome": outcome,
        "seed": seed,
        "rows": int(len(df)),
        "rows_learn": int(len(idx_learn)),
        "rows_checked": int(len(idx_check)),
        "held_back_rows_fingerprint": fingerprint,
        "library_versions": common.versions(),
        "patient_column": patient,
        "patients": None if who is None else int(len(np.unique(who))),
        "split_by_patient": who is not None,
        "outcome_rate": round(float(y.mean()), 4),
        "columns_used": cols,
        "columns_left_out": left_out,
        "cleaning": cleaning,
        "performance_on_held_back": performance,
        "drivers": drivers,
        "interactions": interactions,
        "group_prediction": groups,
        "pair_screen_columns": pair_cols,
        "pairs_screened": pairs_screened,
        "note": (
            "Candidates only. Not graded. The judge (part 3) decides what is trustworthy."
            if external_check is None
            else "Prediction on a separate table. The candidate screen used learning rows only."
        ),
        "seconds": round(time.time() - t0, 1),
    }


def _curve(ebm, name: str, x: pd.Series) -> list[dict]:
    """The EBM curve for one column: bin label and its push on the log-odds of the outcome.

    A bin that holds under 10 of the learn rows is not written out: a score for a group of one or two
    patients is a per-patient number in all but name. The last entry says how many bins were held back."""
    i = list(ebm.term_names_).index(name)
    scores = np.asarray(ebm.term_scores_[i])[1:-1]  # drop the missing and unknown slots
    feat = ebm.term_features_[i][0]
    bins = ebm.bins_[feat][0]
    if isinstance(bins, dict):  # categorical: level -> slot
        counts = x.astype(str).value_counts()
        rows = [(str(k), float(scores[v - 1]), int(counts.get(str(k), 0))) for k, v in bins.items()]
    else:
        edges = list(np.asarray(bins, float))
        if not edges:  # one value on the learn rows: nothing to split on
            return [{"bin": "one value on the learn rows", "score": round(float(scores[0]) if len(scores) else 0.0, 4)}]
        labels = [f"< {edges[0]:g}"] + [f"{a:g} to {b:g}" for a, b in zip(edges, edges[1:])] + [f">= {edges[-1]:g}"]
        slot = np.searchsorted(edges, x.dropna().to_numpy(dtype=float), side="right")
        counts = np.bincount(slot, minlength=len(labels))
        rows = [(lab, float(sc), int(c)) for lab, sc, c in zip(labels, scores, counts)]
    out = [{"bin": lab, "score": round(sc, 4)} for lab, sc, c in rows if not common.small(c)]
    held = sum(common.small(c) for _, _, c in rows)
    if held:
        out.append({"bins_not_shown_under_10_patients": int(held)})
    return out


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", type=Path)
    ap.add_argument("--outcome", required=True)
    ap.add_argument("--group", default=None, help="column to predict rates for (per group, never per patient)")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument(
        "--patient",
        default=None,
        help="patient number column: keeps one patient's stays together "
        "when splitting; never tested, never written out",
    )
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    res = run(common.read_table(a.csv), a.outcome, a.group, a.seed, a.patient)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1))
    perf = res["performance_on_held_back"]
    print(f"{res['rows']:,} rows, {len(res['columns_used'])} columns, {res['seconds']} s")
    print("AUC  " + "  ".join(f"{k} {v['auc']:.3f}" for k, v in perf.items()))
    for d in res["drivers"][:10]:
        print(
            f"  {d['ebm_rank']:>2}. {d['column']:<26} LightGBM rank {d['lightgbm_rank']:>2}  agree {d['models_agree']}"
        )
    print("pairs: " + "; ".join(" x ".join(i["columns"]) for i in res["interactions"][:8]))
    if res["group_prediction"]:
        print("group error", res["group_prediction"]["weighted_error"])


if __name__ == "__main__":
    main()
