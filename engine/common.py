"""Shared by the explorer, the Judge, the Decision layer and the brief, so the parts cannot drift apart:
one way to read a table, one cleaning step, and the Judge's leak screen (a column that alone separates the
outcome with AUC 0.80 or more on the unseen rows is flagged as a possible leak).

There are two leak screens in TGX, not one. The explorer has a second one of its own in ml_explore.py: a column
that alone predicts the outcome with AUC above 0.95 is left out before anything is tested.

Nothing here writes a row or a per-patient number.
"""

from __future__ import annotations

import hashlib
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7  # one seed and one hold-back share for the explorer and the Judge:
HOLD_BACK = 0.30  # the rows the explorer never saw are the rows the Judge repeats every finding on

# "None" is a real answer in many health tables (test not done), so only blanks and "?" count as missing
NA_VALUES = ["", "?", "NaN", "nan", "NULL"]

DUP_SHARE = 0.01  # exact copies of a row are dropped when they are at least this share of the table
SENTINEL_MIN_SHARE = 0.005  # a code for "missing" (-1, 999 ...) must repeat on at least this share of rows
SENTINEL_GAP = 3.0  # ... and sit this many spans (of the middle 98%) away from every other value
DETAILED_VALUES, DETAILED_SHARE = 50, 0.90  # when rows count as detailed enough for copies to be told apart
MIN_CELL = 10  # no number is written out for a group of fewer patients than this
LEAK_WARN = 0.80  # one column alone separating the outcome this well is flagged as a possible leak


# words in a column name that point at a person or a record, not at a measurement
ID_WORDS = {
    "id",
    "ids",
    "mrn",
    "nbr",
    "uuid",
    "guid",
    "ssn",
    "nin",
    "iqama",
    "passport",
    "phone",
    "mobile",
    "tel",
    "email",
    "name",
    "names",
    "fullname",
    "firstname",
    "lastname",
    "surname",
    "dob",
    "birth",
    "birthdate",
    "address",
    "fileno",
    "file",
    "national",
    "account",
    "acct",
    "serial",
}
ID_SUBJECTS = {
    "patient",
    "visit",
    "encounter",
    "record",
    "file",
    "case",
    "account",
    "admission",
    "member",
    "episode",
    "person",
    "subject",
    "chart",
    "medical",
}
ID_NUMBER_WORDS = {"no", "nr", "num", "number"}


def outcome_words(outcome: str) -> dict[str, str]:
    """The words the reports use for the outcome. A readmission column keeps the wording the first reports were
    written with. Any other 0/1 outcome is called "the outcome": the engine cannot know what the column means,
    and a page that says "readmitted" about deaths would be wrong."""
    if "readmi" in str(outcome).lower():
        return {
            "did": "readmitted",
            "were": "were readmitted",
            "Did": "Readmitted",
            "noun": "readmission",
            "rate": "readmission rate",
            "Rate": "Readmission rate",
        }
    return {
        "did": "with the outcome",
        "were": "had the outcome",
        "Did": "With the outcome",
        "noun": "the outcome",
        "rate": "outcome rate",
        "Rate": "Outcome rate",
    }


def per100(x: float) -> str:
    """A rate as "out of 100" with one decimal, rounded half up on the decimal value (0.0905 -> 9.1).
    The one place a rate is rounded for print: the Decision report and the brief both call this, on rates the
    Judge stores with six decimals, so the two can no longer print 7.5 and 7.6 for the same group."""
    return str((Decimal(repr(float(x))) * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def small(n: int | np.integer | None) -> bool:
    """True when a group is too small to print a number for (it could point at a person)."""
    return n is None or n < MIN_CELL


def _name_tokens(name: str) -> set[str]:
    out = set()
    for part in re.split(r"[^A-Za-z0-9]+", str(name)):
        out.update(t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", part))
    return out


def id_like(name: str, s: pd.Series) -> str | None:
    """Why this column looks like an ID, a name or a file number (it must stay out of the tests), or None.

    One rule for every part of TGX:
    - a number column with decimals is a measurement, never an ID;
    - every value different (whole numbers or text; blanks do not count);
    - text where at least half the values are different (names, free text, IDs);
    - a name that points at a person or record ("patient_nbr", "MRN", "visit_no", "full_name",
      "date_of_birth") together with many different values. Many values are required because code columns
      are often called "..._id" too (discharge_disposition_id has 26 codes and is a real driver)."""
    v = s.dropna()
    n, u = len(v), v.nunique()
    if n < 20 or u <= 1:
        return None
    numeric = pd.api.types.is_numeric_dtype(v) and not pd.api.types.is_bool_dtype(v)
    if numeric and not (v.astype(float) % 1 == 0).all():
        return None
    if u == n:
        return "looks like an ID (every value different)"
    if not numeric and u > 50 and u >= 0.5 * n:
        return f"looks like names, IDs or free text ({u:,} different values in {n:,} rows)"
    tok = _name_tokens(name)
    named = bool(tok & ID_WORDS) or bool(tok & ID_NUMBER_WORDS and tok & ID_SUBJECTS)
    if named and u > max(50, 0.05 * n):
        return f"named like an ID, a name or a file number, with {u:,} different values"
    return None


def read_table(path: Path) -> pd.DataFrame:
    """The one way every part reads a table. pandas' default reader turns the text "None" into a missing
    value, which made the explorer drop a "test not done" column as 95% missing while the Judge kept it."""
    return pd.read_csv(path, low_memory=False, keep_default_na=False, na_values=NA_VALUES)


def split_rows(y: np.ndarray, patients: np.ndarray | None = None, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Learn rows and unseen rows (70 / 30, same outcome rate in both). The one place the split is made, so the
    explorer and the Judge cannot split differently.

    With `patients` (one label per row) every stay of a patient lands on the same side. Without that, two stays
    of one person can sit on both sides, and "it repeats on rows the explorer never saw" stops meaning much:
    the unseen rows are the same people (red team, 18 Nov 2026: pure noise reached grade A)."""
    idx = np.arange(len(y))
    if patients is None:
        from sklearn.model_selection import train_test_split

        learn, unseen = train_test_split(idx, test_size=HOLD_BACK, stratify=y, random_state=seed)
    else:
        from sklearn.model_selection import StratifiedGroupKFold

        folds = [
            test
            for _, test in StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=seed).split(idx, y, patients)
        ]
        held = round(10 * HOLD_BACK)
        unseen, learn = np.concatenate(folds[:held]), np.concatenate(folds[held:])
    return learn, unseen  # not sorted: the explorer's models were fitted in this row order


def half_splits(y: np.ndarray, patients: np.ndarray | None, n: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """`n` random half / half splits of all rows (patients kept whole when given)."""
    idx = np.arange(len(y))
    out = []
    for s in range(n):
        if patients is None:
            from sklearn.model_selection import train_test_split

            a, b = train_test_split(idx, test_size=0.5, stratify=y, random_state=1000 + s)
        else:
            from sklearn.model_selection import StratifiedGroupKFold

            (_, a), (_, b) = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=1000 + s).split(
                idx, y, patients
            )
        out.append((np.sort(a), np.sort(b)))
    return out


def patient_labels(df: pd.DataFrame, patient: str | None) -> np.ndarray | None:
    """One whole-number label per row from the patient column, or None when there is no such column or every
    patient has one row (then nothing needs keeping together). A row with no patient value is its own patient."""
    if not patient:
        return None
    if patient not in df.columns:
        raise ValueError(f"--patient {patient!r} is not a column of the table")
    s = df[patient]
    codes = pd.factorize(s)[0].astype(np.int64)
    blank = codes < 0
    codes[blank] = codes.max() + 1 + np.arange(int(blank.sum()))
    return codes if len(np.unique(codes)) < len(codes) else None


def repeating_id(name: str, s: pd.Series) -> bool:
    """A column that looks like a patient number AND repeats: the table probably holds several rows per patient."""
    v = s.dropna()
    return bool(id_like(name, s)) and 1 < v.nunique() < 0.98 * len(v)


def rows_fingerprint(rows: np.ndarray) -> str:
    """A short hash of a set of row positions, so the Judge can prove its unseen rows are the explorer's."""
    return hashlib.sha256(np.sort(np.asarray(rows, dtype=np.int64)).tobytes()).hexdigest()[:16]


def versions() -> dict:
    """The library versions a result was made with (results can move in the last digits between versions)."""
    from importlib.metadata import PackageNotFoundError, version

    out = {"python": sys.version.split()[0]}
    for pkg in ("numpy", "pandas", "scipy", "scikit-learn", "interpret-core", "lightgbm", "dowhy"):
        try:
            out[pkg] = version(pkg)
        except PackageNotFoundError:
            out[pkg] = None
    return out


def sentinel_codes(s: pd.Series) -> list[tuple[float, int]]:
    """Repeated extreme values that sit far outside the rest of a number column: codes for "missing"
    such as -1 or 999. Returns [(value, how many rows)]. The first engine's rule (engine/run.py, kept in git
    history at commit 4d37f44), with one change: a lone negative whole number in an otherwise non-negative
    column counts as a code whenever it repeats on 0.5% of the rows or more (the old rule missed -1 in a column of small whole numbers)."""
    if not pd.api.types.is_numeric_dtype(s) or s.nunique() <= 10:
        return []
    v = s.dropna().astype(float)
    out = []
    for val in (float(v.min()), float(v.max())):
        cnt = int((v == val).sum())
        rest = v[v != val]
        if cnt < max(5, SENTINEL_MIN_SHARE * len(v)) or rest.nunique() < 10:
            continue
        lo, hi = rest.quantile([0.01, 0.99])
        span = float(hi - lo)
        if span <= 0:
            continue
        gap = float(rest.min() - val) if val < rest.min() else float(val - rest.max())
        far = gap > SENTINEL_GAP * span
        # a lone negative whole number, repeated, in an otherwise non-negative column (-1, -9, -99 ...)
        lone_negative = val < 0 <= rest.min() and val == round(val)
        if far or lone_negative:
            out.append((val, cnt))
    return out


def clean(df: pd.DataFrame, outcome: str | None = None, *, keep_index: bool = False) -> tuple[pd.DataFrame, dict]:
    """The same cleaning for every part, so the explorer and the Judge split the very same rows.

    - infinite values count as missing;
    - exact copies of a row are dropped, but only when there are many (1% of the table or more) AND the rows
      are detailed enough that two different people would not look identical by coincidence (see
      `_rows_are_detailed`). A copied row can sit on both sides of the learn / unseen split and make a chance
      link look repeated. In a table of a few coded columns identical rows are normal, so they are kept and
      only counted;
    - a code for "missing" in a number column (-1, 999 ...) counts as missing.
    Returns the cleaned table and a note of what was done (counts only)."""
    df = df.copy()
    notes: dict = {
        "rows_in": int(len(df)),
        "infinite_values_set_missing": 0,
        "missing_codes": {},
        "identical_rows": 0,
        "identical_rows_dropped": 0,
    }
    numeric = [
        c
        for c in df.columns
        if c != outcome and pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    for c in numeric:
        bad = np.isinf(df[c].astype(float))
        if bad.any():
            notes["infinite_values_set_missing"] += int(bad.sum())
            df[c] = df[c].astype(float).where(~bad)
    dup = df.duplicated(keep="first")
    notes["identical_rows"] = int(dup.sum())
    if len(df) and dup.mean() >= DUP_SHARE and _rows_are_detailed(df[~dup], numeric):
        df = df[~dup]
        notes["identical_rows_dropped"] = int(dup.sum())
    for c in numeric:
        for val, cnt in sentinel_codes(df[c]):
            notes["missing_codes"].setdefault(c, []).append({"value": val, "rows": cnt})
            df[c] = df[c].astype(float).where(df[c] != val)
    notes["rows_out"] = int(len(df))
    return (df if keep_index else df.reset_index(drop=True)), notes


def _rows_are_detailed(distinct_rows: pd.DataFrame, numeric: list[str]) -> bool:
    """True when the number columns with many values (50 or more) already tell almost every row apart: at least
    90% of the distinct rows have their own combination of them. Then a row that is identical on EVERY column is
    a copy, not a second person. False for tables of a few coded columns, where look-alikes are normal."""
    rich = [c for c in numeric if distinct_rows[c].nunique() >= DETAILED_VALUES]
    if not rich or not len(distinct_rows):
        return False
    return len(distinct_rows[rich].drop_duplicates()) >= DETAILED_SHARE * len(distinct_rows)


def alone_auc(s: pd.Series, y: pd.Series, fit: np.ndarray | None = None, score: np.ndarray | None = None) -> float:
    """How well one column alone separates the outcome (0.5 = not at all, 1 = perfectly).

    A group column is scored by each group's outcome rate. With `fit` and `score` (row positions) the rates are
    learned on the fit rows and the score rows are graded, so a column with many small groups is not flattered."""
    from sklearn.metrics import roc_auc_score

    ok = y.notna().to_numpy()
    idx = np.arange(len(s))
    fit = idx[ok] if fit is None else np.intersect1d(fit, idx[ok])
    score = idx[ok] if score is None else np.intersect1d(score, idx[ok])
    yy = y.to_numpy(dtype=float)
    if len(score) == 0 or len(np.unique(yy[score])) < 2:
        return 0.5
    if pd.api.types.is_numeric_dtype(s):
        x = s.fillna(s.iloc[fit].median()).to_numpy(dtype=float)
    else:
        g = s.astype(object).where(s.notna(), "missing").astype(str)
        rates = pd.Series(yy[fit]).groupby(g.iloc[fit].to_numpy()).mean()
        x = g.map(rates).fillna(float(yy[fit].mean())).to_numpy(dtype=float)
    a = float(roc_auc_score(yy[score], x[score]))
    return max(a, 1 - a)
