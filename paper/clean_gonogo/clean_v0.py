"""Clean v0: a throwaway, one-day cleaning step for the go/no-go test (see BARS.md). Not part of the engine.

The rules are fixed at the commit that adds BARS.md and are not tuned after any result.

fit(df, outcome, patient) learns what to change; apply(df, plan) changes it. Learning on some rows and
applying to others is what the outside check needs. clean(df, ...) does both on the same table.

Rules, in order:
1. Text cells: spaces trimmed and collapsed; words that mean "missing" ("", na, n/a, nan, null, #null!, blank)
   become missing. "None" is kept: in some tables it is an answer.
2. A text column whose non-missing values are 95% or more numbers becomes a number column (others: missing).
3. A text column whose non-missing values are 95% or more dates (and contain a digit) becomes days since
   1960-01-01.
4. Spelling variants: text values that are equal after lower-casing become the most common way it is written.
5. Impossible values: a number column named age (any case) keeps 0 to 120. A number column with 20 or more
   values: anything further than 10 interquartile ranges from the median becomes missing.
6. Columns dropped: one value only; an ID-like column (the engine's own rule, common.id_like); a column that
   alone separates the outcome with AUC 0.90 or more (likely the outcome in another form, a "leak").
Every change is counted in the plan's log. No row is dropped here (copied rows stay the engine's job).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import common  # noqa: E402

MISSING_WORDS = {"", "na", "n/a", "nan", "null", "#null!", "blank"}
SHARE = 0.95
AGE_RANGE = (0, 120)
IQR_TIMES = 10
LEAK_AUC = 0.90


def _text_cols(df: pd.DataFrame, skip: set) -> list[str]:
    return [c for c in df.columns if c not in skip and (df[c].dtype == object or pd.api.types.is_string_dtype(df[c]))]


def _tidy_text(s: pd.Series) -> pd.Series:
    def one(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return np.nan
        if not isinstance(v, str):
            return v
        v = re.sub(r"\s+", " ", v).strip()
        return np.nan if v.lower() in MISSING_WORDS else v

    return s.map(one)


def _is_age(name: str) -> bool:
    return str(name).strip().lower() == "age"


def fit(df: pd.DataFrame, outcome: str, patient: str | None = None) -> dict:
    skip = {outcome} | ({patient} if patient else set())
    t = df.copy()
    plan: dict = {"to_number": [], "to_days": [], "variants": {}, "limits": {}, "drop": {}, "log": {}}
    for c in _text_cols(t, skip):
        t[c] = _tidy_text(t[c])
        v = t[c].dropna()
        if not len(v):
            continue
        num = pd.to_numeric(v, errors="coerce")
        if num.notna().mean() >= SHARE:
            plan["to_number"].append(c)
            t[c] = pd.to_numeric(t[c], errors="coerce")
            continue
        sv = v.astype(str)
        if sv.str.contains(r"\d").mean() >= SHARE:
            dt = pd.to_datetime(sv, errors="coerce", format="mixed")
            if dt.notna().mean() >= SHARE:
                plan["to_days"].append(c)
                t[c] = (
                    pd.to_datetime(t[c].astype(str), errors="coerce", format="mixed") - pd.Timestamp("1960-01-01")
                ).dt.days
                continue
        counts = sv.value_counts()
        best: dict[str, str] = {}
        for form, _n in counts.items():  # most common first
            best.setdefault(form.lower(), form)
        m = {form: best[form.lower()] for form in counts.index if best[form.lower()] != form}
        if m:
            plan["variants"][c] = m
            t[c] = t[c].map(lambda x, m=m: m.get(x, x) if isinstance(x, str) else x)
    for c in t.columns:
        if c in skip or not pd.api.types.is_numeric_dtype(t[c]) or pd.api.types.is_bool_dtype(t[c]):
            continue
        x = t[c].astype(float)
        if _is_age(c):
            plan["limits"][c] = AGE_RANGE
        elif x.nunique() >= 20:
            q1, med, q3 = x.quantile([0.25, 0.5, 0.75])
            iqr = q3 - q1
            if iqr > 0:
                plan["limits"][c] = (float(med - IQR_TIMES * iqr), float(med + IQR_TIMES * iqr))
        if c in plan["limits"]:
            lo, hi = plan["limits"][c]
            t[c] = x.where(x.isna() | ((x >= lo) & (x <= hi)))
    y = t[outcome]
    for c in t.columns:
        if c in skip:
            continue
        if t[c].nunique(dropna=True) <= 1:
            plan["drop"][c] = "one value"
        elif common.id_like(c, t[c]):
            plan["drop"][c] = "looks like an ID"
        else:
            a = common.alone_auc(t[c], y)
            if a >= LEAK_AUC:
                plan["drop"][c] = f"alone separates the outcome (AUC {a:.2f}): likely a leak"
    return plan


def apply(df: pd.DataFrame, plan: dict) -> tuple[pd.DataFrame, dict]:
    t = df.copy()
    log = {
        "text_cells_tidied_to_missing": 0,
        "to_number": 0,
        "to_days": 0,
        "variants_merged": 0,
        "impossible_set_missing": 0,
        "columns_dropped": dict(plan["drop"]),
    }
    for c in _text_cols(t, set()):
        before = t[c].isna().sum()
        t[c] = _tidy_text(t[c])
        log["text_cells_tidied_to_missing"] += int(t[c].isna().sum() - before)
    for c in plan["to_number"]:
        if c in t:
            t[c] = pd.to_numeric(t[c], errors="coerce")
            log["to_number"] += 1
    for c in plan["to_days"]:
        if c in t:
            t[c] = (
                pd.to_datetime(t[c].astype(str), errors="coerce", format="mixed") - pd.Timestamp("1960-01-01")
            ).dt.days
            log["to_days"] += 1
    for c, m in plan["variants"].items():
        if c in t:
            hit = t[c].isin(list(m))
            log["variants_merged"] += int(hit.sum())
            t[c] = t[c].map(lambda x, m=m: m.get(x, x) if isinstance(x, str) else x)
    for c, (lo, hi) in plan["limits"].items():
        if c in t:
            x = t[c].astype(float)
            bad = x.notna() & ((x < lo) | (x > hi))
            log["impossible_set_missing"] += int(bad.sum())
            t[c] = x.where(~bad)
    t = t.drop(columns=[c for c in plan["drop"] if c in t])
    return t, log


def clean(df: pd.DataFrame, outcome: str, patient: str | None = None) -> tuple[pd.DataFrame, dict]:
    return apply(df, fit(df, outcome, patient))
