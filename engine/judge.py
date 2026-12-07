"""TGX part 3, the Judge: checks every candidate finding and grades it A, B, C or ?.

  python engine/judge.py datasets/diabetes130/cohort.csv --outcome readmit_30d \
      --ml reports/ml/diabetes130/ml_findings.json \
      --pairs a1c_tested:diag_1_group,discharge_disposition_id:time_in_hospital,gender:number_diagnoses \
      --adjust age,race,admission_source_id,discharge_disposition_id,diag_1_group,medical_specialty,time_in_hospital,gender \
      --out reports/judge/diabetes130

  (Three pairs are named, as in README.md and in tests/test_pinned_results.py, whose full run compares this
  command's result with the committed Diabetes 130 reports.)

What goes in
  - the table and its 0/1 outcome
  - the ML explorer's candidates (part 2): every driver it ranked and every pair it learned
  - pairs chosen on purpose (--pairs), tested even if ML ranked them low (lesson from step 3)
  - three shuffled copies of real columns (negative controls): their links are broken on purpose,
    so they must never reach grade A (a B can happen by pure chance about as often as the 5% error rate allows)

The flowchart every finding walks (checks in this order; the first failure is its exit)
  1 Enough data        at least MIN_N rows; a group or pair cell needs MIN_LEVEL rows and MIN_EVENTS events
  2 Many-tests         Benjamini-Hochberg false discovery rate across every test of the run, q < 0.05,
                       on the rows ML learned from
  3 Unseen rows        same direction on the rows ML never saw, one-sided p corrected for many tests (q) < 0.10
  4 Big enough         odds ratio at least 1.3 (or at most 0.77; for a number column: top quarter against bottom
                       quarter; for a group: that group against everyone else) on the unseen rows (the learn rows chose the
                       group or pair term and would make it look bigger than it is) and on all rows too (so one
                       lucky draw of unseen rows cannot carry a link that sits at the floor)
  5 Third factor       still there after adjusting for third factors, keeping half its size. The third factors
                       are the ones named with --adjust, or else chosen per finding: the 3 columns that go most
                       closely with both the finding's column and the outcome, plus age, sex and the like;
                       DoWhy refuters (fake cause, random extra factor, row subsets) do not break it;
                       E-value reported (how strong a hidden third factor would have to be)
  6 Analysis choices   12 reasonable ways to analyse: same direction in 90%, p < 0.05 in 70%
  7 Random splits      5 random half/half splits of all rows: same direction in all 10 halves,
                       p < 0.05 in 70% of them
  8 Data quality       no column more than 20% missing, no column flagged as an ID or a leak (a column that alone
                       separates the outcome with AUC 0.80 or more on unseen rows is a possible leak); if the table
                       has a site or time column, the link survives dropping any one site or time block

Several rows per patient: name the patient column with --patient. Every stay of a patient then stays on one
side of every split (learn / unseen, and the 5 random halves), and the error bars count patients, not rows.
Without it, a table with repeated stays lets pure noise reach grade A (the unseen rows are the same people).

Before anything else the table is cleaned the same way the explorer cleans it (engine/common.py): infinite values
and codes for "missing" (-1, 999 ...) count as missing, and exact copies of rows are dropped when they are 1% of
the table or more. "No value recorded" is never the group a finding is about.

Grades
  ?  not enough data to judge: fails step 1, a model cannot be fitted, or fails step 3 in the right direction
     only because the unseen rows were too few to see an effect this size (power below 80%) AND passes steps
     5 to 8, which do not depend on the unseen rows (a finding that fails those is C: more data would not help)
  A  every check passes
  B  steps 2 and 3 pass, exactly one of steps 4 to 8 fails, and it does not fail badly (direction flip or
     disappearance)
  C  anything else: do not trust yet

A finding is a link in this table, never a proven cause. Only totals and rates are written out,
never a row or a per-patient score. Numbers come only from code; no language model runs here.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import common

SEED = common.SEED  # same seed and hold-back as the ML explorer, so its unseen rows stay unseen
HOLD_BACK = common.HOLD_BACK
N_SPLITS = 5
FDR_Q = 0.05
REPL_P = 0.10  # one-sided, in the direction found
POWER_OK = 0.80
OR_FLOOR = 1.3  # from docs/grading-rules.md (OR 1.3 or below 0.77)
CONF_KEEP = 0.50
CONF_FLOOR = 2 * np.log(OR_FLOOR)  # a strong link that shrinks but stays twice the floor still passes
MV_SIGN, MV_SIG = 0.90, 0.70
SPLIT_SIG = 0.70
MAX_MISSING = 0.20
MIN_N = 200
MIN_LEVEL = 100
MIN_EVENTS = 10
# Rule of 21 Nov 2026: shapes a number column can take, with their fixed weights for the weighted Bonferroni p
SHAPE_WEIGHTS = {"line": 0.8, "bent": 0.1}  # changed 22 Nov 2026: the rank shape was removed
SHAPE_LABEL = {"bent": " outside the middle half"}
DOWHY_ROWS = 30_000
THIRD_FACTORS = 3  # third factors chosen per finding when none are named (docs/grading-rules.md, v0.1)
SAME_THING = 0.98  # two columns that go together this closely are one measurement, not a cause and an effect
SAME_GROUP = 0.95  # require this share of each group in both directions
IDENTIFY = "maximal-adjustment"
DOWHY_SIMS = 20  # repeats per refuter. With 5, the average of the fake-cause runs was so noisy that a
# real link with z about 3 failed the "under 20% of the effect" rule 1 time in 6 by
# chance alone (review, 18 Nov 2026). With 20 the noise is half as large.
CONTROLS = 3
SITE_TIME_NAMES = {"site", "ward", "hospital", "unit", "period", "month", "quarter", "year"}
BASICS = {"age", "sex", "gender", "race", "site", "period"}  # always adjusted for when they are columns
MAX_BLOCKS = 30
MAX_CONTEXT_LEVELS = 60
ENCOUNTER_DATES = {"date", "admit_date", "admitted_date", "admission_date", "encounter_date", "visit_date"}

STEPS = [
    ("enough_data", "Enough data"),
    ("many_tests", "Survives many-tests correction"),
    ("unseen_rows", "Repeats on unseen rows"),
    ("big_enough", "Big enough to matter"),
    ("third_factor", "Not explained by a third factor"),
    ("analysis_choices", "Holds across analysis choices"),
    ("random_splits", "Stable across 5 random splits"),
    ("data_quality", "Data quality"),
]

warnings.filterwarnings("ignore")
logging.getLogger("dowhy").setLevel(logging.ERROR)


# ---------------------------------------------------------------- table preparation


class Table:
    """The table in model-ready form: numbers scaled, groups as indicator columns, rare groups merged.

    `learn` (fix of 20 Nov): the rows that decide which groups are rare. The Judge hands in its learn rows, so the outcome
    on the unseen rows has no say in how groups are pooled. Before the fixes of 20 Nov every row decided, and a pool chosen for
    having few patients with the outcome then looked protective on the unseen rows (fault 1). Without `learn`
    every row decides: right for a table that is not split, such as the answer-key checks on all rows.

    Labels and model terms are kept apart (fix of 20 Nov, fault 2). `raw` holds what each row really is: its group,
    "other (rare)" for a rare group, or "missing" for no value. Nothing is relabelled. `design` has a term only
    for a group that is big enough to carry one (100 rows, 10 with and 10 without the outcome, on the deciding
    rows). A pool or a "missing" group below that has no term, so in a model it counts with the reference group;
    it is never counted as a member of another group, and it cannot be the group a finding is about."""

    def __init__(
        self,
        df: pd.DataFrame,
        outcome: str,
        cols: list[str],
        patients: np.ndarray | None = None,
        learn: np.ndarray | None = None,
    ):
        self.y = df[outcome].astype(int).to_numpy()
        self.n = len(df)
        self.patients = patients  # one label per row when a patient can have several rows, else None
        self.kind, self.design, self.raw, self.ref, self.missing = {}, {}, {}, {}, {}
        decide = np.arange(self.n) if learn is None else np.asarray(learn)
        y_decide = self.y[decide]

        def solid(v: np.ndarray) -> list[str]:
            """The groups big enough to carry a term of their own, most common first (on the deciding rows)."""
            counts = pd.Series(v[decide]).value_counts()
            ev = pd.Series(y_decide).groupby(v[decide]).sum()
            return [
                lv
                for lv, n in counts.items()
                if n >= MIN_LEVEL and ev[lv] >= MIN_EVENTS and n - ev[lv] >= MIN_EVENTS  # fewer would break the fits
            ]

        for c in cols:
            s = df[c]
            self.missing[c] = float(s.isna().mean())
            if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 2:
                v = s.fillna(s.median()).astype(float)
                sd = v.std() or 1.0
                self.kind[c] = "num"
                self.raw[c] = v.to_numpy()
                self.design[c] = pd.DataFrame({c: ((v - v.mean()) / sd).to_numpy()})
            else:
                v = s.astype(object).where(s.notna(), "missing").astype(str).to_numpy()
                keep = set(solid(v)) | {
                    "missing"
                }  # every other group is rare, also one never seen on the deciding rows
                v = np.where(np.isin(v, list(keep)), v, "other (rare)")
                terms = solid(v)  # now with the pool as one group; a small pool or a small "missing" gets no term
                ref = terms[0] if terms else pd.Series(v[decide]).value_counts().index[0]
                self.kind[c] = "cat"
                self.raw[c] = v
                self.ref[c] = ref
                self.design[c] = pd.DataFrame(
                    {f"{c}={lv}": (v == lv).astype(float) for lv in terms if lv != ref}, index=range(self.n)
                )

    def X(self, cols: list[str]) -> pd.DataFrame:
        if not cols:
            return pd.DataFrame(index=range(self.n))
        return pd.concat([self.design[c] for c in cols], axis=1)

    def who(self, rows: np.ndarray) -> np.ndarray | None:
        """The patient label of each of these rows (None when every patient has one row)."""
        return None if self.patients is None else self.patients[rows]

    def group(self, c: str, focus: str) -> pd.DataFrame:
        """One 0/1 column: in the group "column=level" or not. Works for every level, the most common one too
        (it is the reference in `design`, so it has no column there)."""
        return pd.DataFrame({focus: (self.raw[c] == focus[len(c) + 1 :]).astype(float)})


# ---------------------------------------------------------------- model fits


class _Fit:
    def __init__(self, params, bse, llf, kept=None, cov=None):
        self.params, self.bse, self.llf = params, bse, llf
        self.kept = kept  # which columns of X were really fitted (False = an exact copy of others)
        self.cov = cov  # full covariance of the fitted columns (only kept when patients are given)


RANK_TOL = 1e-8  # a column explained this exactly by the others (1 - R squared) carries nothing


def _independent(G: np.ndarray) -> np.ndarray:
    """Which columns of a design are not exact combinations of the others, from its cross-products G = X'X.

    Columns are taken in this order: the constant, then every other column, and the focus term (column 1) LAST.
    So a spare copy among the other columns is simply dropped, and the fit is the same as before; but when the
    FOCUS term is itself a combination of the others (for example the outlier rule removed every row of the
    reference group, so the group columns add up to the constant) it is the focus that is dropped, and the
    caller reports "could not be fitted". Before this check such a design was inverted anyway and returned
    numbers that were pure rounding noise, different on every machine (review, 18 Nov 2026: a pair was graded
    C on one machine and B on another)."""
    from scipy.linalg import solve_triangular

    k = G.shape[0]
    d = np.sqrt(np.clip(np.diag(G), 0, None))
    alive = d > 0
    d = np.where(alive, d, 1.0)
    C = G / d[:, None] / d[None, :]
    if alive.all():
        try:  # the usual case: every column carries something of its own
            if np.min(np.diag(np.linalg.cholesky(C))) ** 2 > RANK_TOL:
                return alive
        except np.linalg.LinAlgError:
            pass
    order = [0] + list(range(2, k)) + ([1] if k > 1 else [])
    kept: list[int] = []
    L = np.zeros((k, k))
    out = np.zeros(k, bool)
    for j in order:
        if not alive[j]:
            continue
        m = len(kept)
        row = solve_triangular(L[:m, :m], C[kept, j], lower=True) if m else np.zeros(0)
        left = C[j, j] - row @ row
        if left > RANK_TOL:
            L[m, :m], L[m, m] = row, np.sqrt(left)
            kept.append(j)
            out[j] = True
    return out


def _fit(y: np.ndarray, X: np.ndarray, linear: bool = False, patients: np.ndarray | None = None) -> _Fit | None:
    """Logistic regression (Newton steps) or linear-probability model with robust (HC1) errors.

    Written in plain numpy: statsmodels' GLM used about 1 GB per fit on the full table. Columns that are exact
    combinations of others are left out (coefficient 0, no standard error), see `_independent`.

    `patients` (one label per row): the standard errors then count patients, not rows (cluster-robust). Ten
    stays of one person are not ten independent patients, and treating them so makes chance look certain."""
    Xc = np.column_stack([np.ones(len(y)), X]) if X.shape[1] else np.ones((len(y), 1))
    y = y.astype(float)
    G = Xc.T @ Xc
    ind = _independent(G)
    if not ind[0]:
        return None
    res = _fit_core(y, Xc[:, ind] if not ind.all() else Xc, G[np.ix_(ind, ind)], linear, patients)
    if res is None:
        return None
    params, bse = np.zeros(Xc.shape[1]), np.full(Xc.shape[1], np.nan)
    params[ind], bse[ind] = res.params, res.bse
    cov = None
    if res.cov is not None:
        cov = np.full((Xc.shape[1], Xc.shape[1]), np.nan)
        cov[np.ix_(ind, ind)] = res.cov
    return _Fit(params, bse, res.llf, ind[1:], cov)


def _by_patient(Xc: np.ndarray, resid: np.ndarray, patients: np.ndarray) -> tuple[np.ndarray, float]:
    """The "meat" of the cluster-robust covariance: each patient's rows are added up first, then squared.
    Returns it with the usual small-sample factor (patients / (patients - 1))."""
    from scipy import sparse

    codes = np.unique(patients, return_inverse=True)[1]
    g = int(codes.max()) + 1
    add = sparse.csr_matrix((np.ones(len(codes)), (codes, np.arange(len(codes)))), shape=(g, len(codes)))
    S = add @ (Xc * resid[:, None])
    return S.T @ S, g / max(g - 1, 1)


def _fit_core(
    y: np.ndarray, Xc: np.ndarray, G: np.ndarray, linear: bool, patients: np.ndarray | None = None
) -> _Fit | None:
    n, k = Xc.shape
    try:
        if linear:
            XtX_inv = np.linalg.inv(G)
            beta = XtX_inv @ (Xc.T @ y)
            e = y - Xc @ beta
            if patients is not None:
                meat, factor = _by_patient(Xc, e, patients)
                cov = XtX_inv @ meat @ XtX_inv * factor * (n - 1) / max(n - k, 1)
                return _Fit(beta, np.sqrt(np.clip(np.diag(cov), 0, None)), np.nan, cov=cov)
            meat = (Xc * (e**2)[:, None]).T @ Xc
            cov = XtX_inv @ meat @ XtX_inv * n / max(n - k, 1)
            return _Fit(beta, np.sqrt(np.clip(np.diag(cov), 0, None)), np.nan)

        def loglik(b: np.ndarray) -> float:
            eta = Xc @ b
            return float(np.sum(y * eta - np.logaddexp(0, eta)))

        beta = np.zeros(k)
        beta[0] = np.log(y.mean() / (1 - y.mean()))
        ll = loglik(beta)
        for _ in range(100):
            eta = np.clip(Xc @ beta, -30, 30)
            p = 1 / (1 + np.exp(-eta))
            w = p * (1 - p)
            H = (Xc * w[:, None]).T @ Xc
            step = np.linalg.solve(H, Xc.T @ (y - p))
            for _ in range(40):  # step halving: never let the fit get worse
                new = loglik(beta + step)
                if np.isfinite(new) and new >= ll - 1e-10:
                    break
                step = step / 2
            beta, ll = beta + step, new
            if np.max(np.abs(step)) < 1e-8:
                break
        else:
            return None  # did not converge
        if np.max(np.abs(beta)) > 25:
            return None  # separation: a cell with all 0 or all 1
        eta = np.clip(Xc @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        H = (Xc * (p * (1 - p))[:, None]).T @ Xc
        H_inv = np.linalg.inv(H)
        llf = float(np.sum(y * np.log(np.clip(p, 1e-15, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-15, 1))))
        if patients is not None:
            meat, factor = _by_patient(Xc, y - p, patients)
            cov = H_inv @ meat @ H_inv * factor
            return _Fit(beta, np.sqrt(np.clip(np.diag(cov), 0, None)), llf, cov=cov)
        return _Fit(beta, np.sqrt(np.clip(np.diag(H_inv), 0, None)), llf)
    except np.linalg.LinAlgError:  # singular design
        return None


def _wald_p(res: _Fit, which: np.ndarray) -> float:
    """p that all of these columns of X have no effect, from the fit's covariance (X column i is parameter i + 1)."""
    use = np.asarray(which)[res.kept[np.asarray(which)]] + 1
    if len(use) == 0 or res.cov is None:
        return np.nan
    b, V = res.params[use], res.cov[np.ix_(use, use)]
    try:
        stat = float(b @ np.linalg.solve(V, b))
    except np.linalg.LinAlgError:
        return np.nan
    return float(stats.chi2.sf(max(stat, 0.0), len(use))) if np.isfinite(stat) else np.nan


def _drop_separated(y: np.ndarray, X: np.ndarray, protect: int = 1) -> np.ndarray:
    """Columns to keep: drop constant columns and any column whose non-zero rows are all 0 or all 1 on the
    outcome (that cell has no events, so its coefficient runs off to infinity). The first `protect` columns
    are never dropped: if the focus term itself is separated, the fit fails and the finding says so."""
    keep = X.std(axis=0) > 0
    nz = X != 0
    cnt = nz.sum(axis=0)
    ev = (nz & (y[:, None] == 1)).sum(axis=0)
    keep &= ~((cnt < len(y)) & ((ev == 0) | (ev == cnt)))
    keep[:protect] = True
    return keep


def _focus(res, k: int = 0) -> tuple[float, float, float]:
    """Coefficient, standard error and two-sided p of the k-th column after the intercept."""
    if res is None:
        return np.nan, np.nan, np.nan
    b, se = float(res.params[1 + k]), float(res.bse[1 + k])
    if not np.isfinite(se) or se <= 0:
        return np.nan, np.nan, np.nan
    return b, se, float(2 * stats.norm.sf(abs(b / se)))


def _llf0(y: np.ndarray) -> float:
    p = y.mean()
    if p in (0, 1):
        return 0.0
    return float(len(y) * (p * np.log(p) + (1 - p) * np.log(1 - p)))


def _one_sided(b: float, se: float, sign: float) -> float:
    if not np.isfinite(b) or not np.isfinite(se) or se <= 0:
        return np.nan
    return float(stats.norm.sf(sign * b / se))


def _power(size_in_se: float, one_sided_p: float) -> float:
    """Chance that a true effect of this size (in standard errors of the unseen rows) comes out under this
    one-sided p on those rows."""
    if not np.isfinite(size_in_se):
        return np.nan
    return float(stats.norm.cdf(size_in_se - stats.norm.ppf(1 - one_sided_p)))


def _needed_p(q: list[float]) -> float:
    """The one-sided p the next finding had to reach on the unseen rows, given the corrected q-values of all the
    findings tested there: 0.10 x (k + 1) / m, with m tested and k of them under the line (never above 0.10)."""
    tested = int(np.isfinite(q).sum())
    under = int(sum(np.isfinite(x) and x < REPL_P for x in q))
    return REPL_P * min(under + 1, tested) / tested if tested else REPL_P


def bh(p: list[float], extra: int = 0) -> list[float]:
    """Benjamini-Hochberg q-values (nan stays nan and is not counted).

    `extra`: tests that were run but whose p-values we do not have (for example the pairs EBM screened and
    dropped). They are counted as p = 1, which keeps the correction honest and only makes it stricter."""
    p = np.asarray(p, float)
    ok = np.isfinite(p)
    q = np.full(len(p), np.nan)
    m = ok.sum()
    if m and extra:
        full = bh(list(p[ok]) + [1.0] * extra)
        q[ok] = full[:m]
        return q.tolist()
    if m == 0:
        return q.tolist()
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(ranked, 1.0)
    q[ok] = out
    return q.tolist()


def e_value(or_: float, lo: float, hi: float, rate: float = 0.0) -> tuple[float, float]:
    """E-value (VanderWeele and Ding 2017) for an odds ratio. With an outcome under 15% the OR stands in for
    the risk ratio; at 15% or more the square root of the OR is used, as VanderWeele and Ding advise.

    How strong a hidden third factor would have to be, linked to both sides, to explain the link away.
    Second number: the same for the confidence limit closest to 1 (1 means the interval already holds 1)."""

    def ev(rr: float) -> float:
        rr = 1 / rr if rr < 1 else rr
        return float(rr + np.sqrt(rr * (rr - 1)))

    if or_ is None or lo is None or hi is None or not np.isfinite(or_):
        return None, None
    if rate >= 0.15:
        or_, lo, hi = np.sqrt(or_), np.sqrt(lo), np.sqrt(hi)
    bound = lo if or_ >= 1 else hi
    near = 1.0 if (lo <= 1 <= hi) else ev(bound)
    return round(ev(or_), 3), round(near, 3)


# ---------------------------------------------------------------- one finding


class Finding:
    """A main link (column -> outcome) or a pair (does column A change the link of column B?)."""

    def __init__(self, T: Table, cols: list[str], source: str, ml_info: dict | None = None):
        self.T, self.cols, self.source, self.ml = T, cols, source, ml_info or {}
        self.kind = "main" if len(cols) == 1 else "pair"
        self.focus_name = None  # chosen on the learn rows, then fixed
        self.inter_cols: list[str] = []
        self.inter: pd.DataFrame | None = None
        self.adjustment_contrasts: dict[str, str] = {}
        # rules of 21 and 22 Nov 2026: a number column is judged as a line or bent (outside the middle half)
        self.shape = "line"
        self.shape_p: dict[str, float] = {}
        self.discovery_p: float | None = None
        self._term: pd.DataFrame | None = None
        self._bent_cuts: tuple[float, float] | None = None

    def adjustment_design(self, covariates: list[str]) -> pd.DataFrame:
        if not covariates or not self.adjustment_contrasts:
            return self.T.X(covariates)
        return pd.concat(
            [
                self.T.group(c, self.adjustment_contrasts[c]) if c in self.adjustment_contrasts else self.T.design[c]
                for c in covariates
            ],
            axis=1,
        )

    # design of the focus model: focus term first, then the rest (others), then covariates
    def _main_parts(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        c = self.cols[0]
        T = self.T
        if T.kind[c] == "num":
            return (self._term if self._term is not None else T.design[c]), pd.DataFrame(index=range(T.n))
        return T.group(c, self.focus_name), pd.DataFrame(index=range(T.n))

    def _pair_parts(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        a, b = self.cols
        rest = [x for x in self.inter_cols if x != self.focus_name]
        mains = pd.concat([self.T.design[a], self.T.design[b], self.inter[rest]], axis=1)
        return self.inter[[self.focus_name]], mains

    def parts(self):
        return self._main_parts() if self.kind == "main" else self._pair_parts()

    def setup(self, learn: np.ndarray) -> str | None:
        """Pick the focus term on the learn rows. Returns a reason if there is not enough data."""
        T, y = self.T, self.T.y
        if len(learn) < MIN_N:
            return f"only {len(learn)} rows"
        if self.kind == "main":
            c = self.cols[0]
            if T.kind[c] == "num":
                return self._choose_shape(learn)
            # Which group is the finding about? The one whose difference from everyone else we can be most sure
            # is large: the end of its 95% range nearest "no difference", on the learn rows. Picking the largest
            # odds ratio outright favoured tiny, noisy groups (age 10 to 20 with 365 rows over age 50 to 60 with
            # thousands). Every group can be picked, the most common one too.
            two_level = T.design[c].shape[1] == 1
            names = list(T.design[c].columns) + ([] if two_level else [f"{c}={T.ref[c]}"])
            best, best_sure, only_missing = None, -np.inf, False
            known = self.recorded(learn)  # the comparison is with everyone else who has a value
            yk = y[known]
            for lv_col in names:
                if lv_col.endswith("=missing"):  # "no value recorded" is not a group anyone can act on, and
                    only_missing = True  # when missingness follows the outcome it looks like a huge link
                    continue
                m = T.group(c, lv_col)[lv_col].to_numpy()[known] == 1
                ev_in, ev_out = yk[m].sum(), yk[~m].sum()
                n_in, n_out = m.sum(), (~m).sum()
                if min(n_in, n_out) < MIN_LEVEL or min(ev_in, ev_out, n_in - ev_in, n_out - ev_out) < MIN_EVENTS:
                    continue
                lor = abs(np.log((ev_in / (n_in - ev_in)) / (ev_out / (n_out - ev_out))))
                se = np.sqrt(1 / ev_in + 1 / (n_in - ev_in) + 1 / ev_out + 1 / (n_out - ev_out))
                sure = np.inf if two_level else lor - 1.96 * se  # two groups: always report the smaller one
                if sure > best_sure:
                    best, best_sure = lv_col, sure
            if best is None and only_missing and T.design[c].shape[1] == 1:
                return "the only group that differs is 'missing' (no value recorded), which is not a group to judge"
            if best is None:
                return "no group big enough (needs 100 rows and 10 events on each side)"
            self.focus_name = best
            return None
        a, b = self.cols
        da, db = T.design[a], T.design[b]
        cols = {}
        for ca in da.columns:
            for cb in db.columns:
                prod = da[ca].to_numpy() * db[cb].to_numpy()
                binary = T.kind[a] == "cat" or T.kind[b] == "cat"
                if binary:
                    m = prod[learn] != 0
                    if m.sum() < MIN_LEVEL or y[learn][m].sum() < MIN_EVENTS:
                        continue
                cols[f"{ca} x {cb}"] = prod
        if not cols:
            return "no pair cell big enough (needs 100 rows and 10 events)"
        self.inter = pd.DataFrame(cols)
        self.inter_cols = list(cols)
        # focus = the pair term whose effect we can be most sure is large, on the learn rows
        X = pd.concat([da, db, self.inter], axis=1).to_numpy()[learn]
        res = _fit(y[learn], X, patients=T.who(learn))  # cells already need 10 events, so no separation here
        if res is None:
            return "model could not be fitted (too few rows in some cells)"
        k0 = da.shape[1] + db.shape[1]
        coefs = np.asarray(res.params[1 + k0 :])
        ses = np.asarray(res.bse[1 + k0 :])
        real = np.array(["=missing" not in name for name in self.inter_cols])  # see the single-link rule above
        sure = np.where(real & np.isfinite(ses), np.abs(coefs) - 1.96 * ses, np.nan)  # same rule as for single links
        if not np.isfinite(sure).any():
            return "model could not be fitted" if real.any() else "the only pair cells big enough involve 'missing'"
        self.focus_name = self.inter_cols[int(np.nanargmax(sure))]
        return None

    def estimate(
        self,
        rows: np.ndarray,
        covs: list[str] | None = None,
        linear: bool = False,
        trim: bool = False,
        context: pd.DataFrame | None = None,
    ) -> tuple[float, float, float, int]:
        """(b, se, p, n) of the focus term on these rows."""
        f, rest = self.parts()
        parts = [f, rest] + ([self.adjustment_design(covs)] if covs else [])
        if context is not None:
            parts.append(context)
        X = pd.concat(parts, axis=1).to_numpy()
        rows = self.recorded(rows)
        rows = self._trim(rows) if trim else rows
        X = X[rows]
        keep = _drop_separated(self.T.y[rows], X)
        b, se, p = _focus(_fit(self.T.y[rows], X[:, keep], linear=linear, patients=self.T.who(rows)))
        return b, se, p, len(rows)

    def quarters(self, learn: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float] | None:
        """For a number column: who is in the bottom quarter and who is in the top quarter (cut-offs from the
        learn rows). When most rows share one value (a count that is usually 0), it is that value against
        everything above it. None for other findings."""
        c = self.cols[0]
        if self.kind != "main" or self.T.kind[c] != "num":
            return None
        v = self.T.raw[c]
        lo, hi = np.quantile(v[learn], [0.25, 0.75])
        if lo == hi:
            above = v[learn][v[learn] > lo]
            hi = float(above.min()) if len(above) else hi
            return v <= lo, v > lo, float(lo), float(hi)
        return v <= lo, v >= hi, float(lo), float(hi)

    def halves(self, learn: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float]:
        """For a number column: at or below the middle value of the learn rows, and above it."""
        v = self.T.raw[self.cols[0]]
        mid = float(np.quantile(v[learn], 0.5))
        above = v[learn][v[learn] > mid]
        return v <= mid, v > mid, mid, float(above.min()) if len(above) else mid

    def size_groups(self, learn: np.ndarray, unseen: np.ndarray):
        """The two groups the size check compares, and their name. Top quarter against bottom quarter when both
        hold enough patients with and without the outcome, on the unseen rows and on all rows. Otherwise top half
        against bottom half (rule of 19 Nov 2026): with a rare outcome or a small table a quarter can hold fewer than 10 events,
        and the size of a strong link then could not be measured at all. Halves are the milder contrast, so a link
        that clears the size floor on halves would clear it on quarters too. None for other findings."""
        q = self.quarters(learn)
        if q is None:
            return None
        if self.shape == "bent":  # rule of 21 Nov 2026: outside the middle half against inside it
            outer = self._term.to_numpy()[:, 0] == 1
            lo, hi = self._bent_cuts
            return ~outer, outer, lo, hi, "outside the middle half against inside it"
        allr = np.arange(self.T.n)
        for g, name in (
            (q, "top quarter against bottom quarter"),
            (self.halves(learn), "top half against bottom half"),
        ):
            if all(np.isfinite(self.quarter_or(r, learn, g)[0]) for r in (unseen, allr)):
                return (*g, name)
        return (*q, "top quarter against bottom quarter")

    def quarter_or(self, rows: np.ndarray, learn: np.ndarray, groups=None) -> tuple[float, float]:
        """(log odds ratio, standard error) of the outcome, top group against bottom group, on these rows."""
        q = groups if groups is not None else self.quarters(learn)
        if q is None:
            return np.nan, np.nan
        y = self.T.y[rows]
        top, bottom = y[q[1][rows]], y[q[0][rows]]
        cells = np.array([top.sum(), len(top) - top.sum(), bottom.sum(), len(bottom) - bottom.sum()], float)
        if min(len(top), len(bottom)) < MIN_LEVEL or cells.min() < MIN_EVENTS:
            return np.nan, np.nan
        b = float(np.log(cells[0] / cells[1]) - np.log(cells[2] / cells[3]))
        se = float(np.sqrt((1 / cells).sum()))
        who = self.T.who(rows)
        if who is not None:
            # fix of 20 Nov (fault 5): several rows of one patient are not several patients. The standard error comes from
            # the same patient-level fit the other estimates use; the odds ratio itself is the one above.
            used = q[1][rows] | q[0][rows]
            fit = _fit(y[used], q[1][rows][used].astype(float).reshape(-1, 1), patients=who[used])
            se_patients = _focus(fit)[1] if fit is not None else np.nan
            se = float(se_patients) if np.isfinite(se_patients) else np.nan
            if not np.isfinite(se):
                return np.nan, np.nan
        return b, se

    def recorded(self, rows: np.ndarray) -> np.ndarray:
        """For a group finding: only rows where the group column has a value. The finding is "this group against
        everyone else", and someone with no value recorded is not known to be "someone else". Left in, they
        made a real group look different whenever missing values followed the outcome."""
        if self.kind == "main" and self.T.kind[self.cols[0]] == "cat":
            return rows[self.T.raw[self.cols[0]][rows] != "missing"]
        return rows

    def _trim(self, rows: np.ndarray) -> np.ndarray:
        """Outlier rule: drop the top and bottom 1% of each number column; drop 'missing' and rare groups."""
        ok = np.ones(self.T.n, bool)
        for c in self.cols:
            v = self.T.raw[c]
            if self.T.kind[c] == "num":
                lo, hi = np.quantile(v[rows], [0.01, 0.99])
                ok &= (v >= lo) & (v <= hi)
            else:
                drop = [lv for lv in ("missing", "other (rare)") if f"{c}={lv}" not in (self.focus_name or "")]
                ok &= ~np.isin(v, drop)
        return rows[ok[rows]]

    def _shape_terms(self, learn: np.ndarray) -> dict[str, pd.DataFrame]:
        """The focus terms a number column can take, built from the learn rows only (rule of 21 Nov 2026)."""
        c = self.cols[0]
        T, y = self.T, self.T.y
        v = T.raw[c]
        terms = {"line": T.design[c]}
        lo, hi = np.quantile(v[learn], [0.25, 0.75])
        if lo < hi:
            outer = (v <= lo) | (v >= hi)
            o, yl = outer[learn], y[learn]
            sides = [(o.sum(), yl[o].sum()), ((~o).sum(), yl[~o].sum())]
            if all(n >= MIN_LEVEL and MIN_EVENTS <= e <= n - MIN_EVENTS for n, e in sides):
                terms["bent"] = pd.DataFrame({f"{c}{SHAPE_LABEL['bent']}": outer.astype(float)})
                self._bent_cuts = (float(lo), float(hi))
        return terms

    def _term_p(self, rows: np.ndarray, X: np.ndarray) -> float:
        """Likelihood-ratio p (Wald with patient-level errors when patients repeat) of all columns of X on these rows."""
        y, who = self.T.y[rows], self.T.who(rows)
        X = X[rows]
        X = X[:, _drop_separated(y, X, protect=0)]
        full = _fit(y, X, patients=who)
        if full is None or X.shape[1] == 0 or not full.kept.any():
            return np.nan
        if who is not None:
            return _wald_p(full, np.arange(X.shape[1]))
        return float(stats.chi2.sf(2 * (full.llf - _llf0(y)), int(full.kept.sum())))

    def _choose_shape(self, learn: np.ndarray) -> None:
        """Pick the shape with the smallest weighted p on the learn rows. The column's many-tests p is the weighted
        Bonferroni p over the shapes offered, because picking the best shape on these rows is itself a search."""
        c = self.cols[0]
        terms = self._shape_terms(learn)
        self.shape_p = {k: self._term_p(learn, t.to_numpy()) for k, t in terms.items()}
        usable = {k: p for k, p in self.shape_p.items() if np.isfinite(p)}
        if len(terms) == 1 or not usable:
            self.shape, self._term, self.focus_name = "line", None, c
            self.discovery_p = None
            return None
        weighted = {k: p / SHAPE_WEIGHTS[k] for k, p in usable.items()}
        best = min(weighted, key=lambda k: (weighted[k], list(SHAPE_WEIGHTS).index(k)))
        self.shape = best
        self._term = None if best == "line" else terms[best]
        self.focus_name = c if best == "line" else f"{c}{SHAPE_LABEL[best]}"
        self.discovery_p = float(min(1.0, weighted[best]))
        return None

    def lr_p(self, rows: np.ndarray) -> float:
        """p of the whole column (main) or of all pair terms together (pair): a likelihood-ratio test, or, when
        patients can have several rows, a Wald test with errors that count patients (the likelihood-ratio test
        would count every stay as a new patient)."""
        T, y = self.T, self.T.y[rows]
        who = T.who(rows)
        if self.kind == "main":
            c = self.cols[0]
            # a group column is tested as a whole (all its levels); a number column through its chosen shape (21 Nov)
            X = (self._main_parts()[0] if T.kind[c] == "num" else T.design[c]).to_numpy()[rows]
            X = X[:, _drop_separated(y, X, protect=0)]
            full = _fit(y, X, patients=who)
            if full is None or X.shape[1] == 0 or not full.kept.any():
                return np.nan
            if who is not None:
                return _wald_p(full, np.arange(X.shape[1]))
            stat, df = 2 * (full.llf - _llf0(y)), int(full.kept.sum())  # columns that carry something of their own
        else:
            a, b = self.cols
            base = pd.concat([T.design[a], T.design[b]], axis=1).to_numpy()[rows]
            base = base[:, _drop_separated(y, base, protect=0)]
            inter = self.inter.to_numpy()[rows]
            inter = inter[:, _drop_separated(y, inter, protect=0)]
            full = _fit(y, np.column_stack([base, inter]), patients=who)
            if full is None or inter.shape[1] == 0:
                return np.nan
            if who is not None:
                return _wald_p(full, base.shape[1] + np.arange(inter.shape[1]))
            red = _fit(y, base)
            if red is None:
                return np.nan
            stat, df = 2 * (full.llf - red.llf), int(full.kept.sum() - red.kept.sum())
            if df <= 0:
                return np.nan
        return float(stats.chi2.sf(max(stat, 0.0), df))

    def label(self) -> str:
        return self.cols[0] if self.kind == "main" else f"{self.cols[0]} x {self.cols[1]}"


# ---------------------------------------------------------------- which columns go together


class _Links:
    """How closely two columns go together on the learn rows, from 0 (not at all) to 1 (one fixes the other).
    Two number columns: rank correlation. Two group columns: Cramer's V. One of each: the share of the number's
    spread that the groups explain (as a square root, so all three are on the same scale)."""

    def __init__(self, T: Table, rows: np.ndarray):
        self.T, self.rows = T, rows
        self.y = T.y[rows].astype(float)
        self._rank: dict = {}
        self._code: dict = {}
        self._pair: dict = {}
        self._out: dict = {}

    def _r(self, c: str) -> np.ndarray:
        if c not in self._rank:
            self._rank[c] = stats.rankdata(self.T.raw[c][self.rows])
        return self._rank[c]

    def _c(self, c: str) -> np.ndarray:
        if c not in self._code:
            self._code[c] = np.unique(self.T.raw[c][self.rows], return_inverse=True)[1]
        return self._code[c]

    @staticmethod
    def _corr(a: np.ndarray, b: np.ndarray) -> float:
        if a.std() == 0 or b.std() == 0:
            return 0.0
        return abs(float(np.corrcoef(a, b)[0, 1]))

    @staticmethod
    def _eta(v: np.ndarray, codes: np.ndarray) -> float:
        n = np.bincount(codes)
        mean = np.bincount(codes, weights=v) / np.maximum(n, 1)
        total = float(((v - v.mean()) ** 2).sum())
        return 0.0 if total == 0 else float(np.sqrt((n * (mean - v.mean()) ** 2).sum() / total))

    @staticmethod
    def _cramer(a: np.ndarray, b: np.ndarray) -> float:
        tab = np.zeros((a.max() + 1, b.max() + 1))
        np.add.at(tab, (a, b), 1)
        if min(tab.shape) < 2:
            return 0.0
        expected = tab.sum(1, keepdims=True) @ tab.sum(0, keepdims=True) / tab.sum()
        chi2 = float(((tab - expected) ** 2 / np.where(expected > 0, expected, 1)).sum())
        return float(np.sqrt(chi2 / (tab.sum() * (min(tab.shape) - 1))))

    def pair(self, a: str, b: str) -> float:
        key = (a, b) if a <= b else (b, a)
        if key not in self._pair:
            ka, kb = self.T.kind[a], self.T.kind[b]
            if ka == "num" and kb == "num":
                v = self._corr(self._r(a), self._r(b))
            elif ka == "cat" and kb == "cat":
                v = self._cramer(self._c(a), self._c(b))
            else:
                num, cat = (a, b) if ka == "num" else (b, a)
                v = self._eta(self._r(num), self._c(cat))
            self._pair[key] = v
        return self._pair[key]

    def outcome(self, c: str) -> float:
        if c not in self._out:
            self._out[c] = self._corr(self._r(c), self.y) if self.T.kind[c] == "num" else self._eta(self.y, self._c(c))
        return self._out[c]


def _third_factors(F: Finding, links: _Links, candidates: list[str], basics: list[str]) -> tuple[list[str], list[str]]:
    """(third factors to adjust this finding for, columns that are the same measurement as it).

    A third factor can only explain a link away if it goes with BOTH sides: the finding's column and the
    outcome. So the candidates are ranked by (how closely they go with the column) x (how closely they go with
    the outcome) and the top few are used, plus the basics (age, sex ...). The old default, the explorer's three
    strongest drivers for every finding, missed a third factor that sat fourth (red team, 18 Nov 2026).
    A column that goes with the finding's column almost perfectly (hours and days of the same stay) is the same
    measurement, not a third factor: adjusting for it would only erase both. It is listed, not adjusted for."""
    scored, same = [], []
    for z in candidates:
        if z in F.cols:
            continue
        with_x = max(links.pair(z, c) for c in F.cols)
        if with_x >= SAME_THING:
            same.append(z)
            continue
        scored.append((with_x * links.outcome(z), z))
    top = [z for score, z in sorted(scored, reverse=True)[:THIRD_FACTORS] if score > 0]
    keep = [c for c in basics if c not in F.cols and c not in same]
    return list(dict.fromkeys(keep + top)), same


def _same_group(group: np.ndarray, other: np.ndarray) -> bool:
    """Require agreement within both membership classes, including reversed encodings."""
    positive, negative = group.sum(), (~group).sum()
    if min(positive, negative) < MIN_LEVEL:
        return False
    for contrast in (other, ~other):
        matched_positive = np.count_nonzero(group & contrast)
        matched_negative = np.count_nonzero(~group & ~contrast)
        if matched_positive >= SAME_GROUP * max(positive, contrast.sum()) and matched_negative >= (
            SAME_GROUP * max(negative, (~contrast).sum())
        ):
            return True
    return False


def _equivalent_groups(findings: list[Finding], learn: np.ndarray, candidates: list[str]) -> dict[str, list[str]]:
    """Rank copies of each learning contrast by the number of recorded categories."""
    groups = []
    for finding in findings:
        if finding.kind != "main" or not finding.focus_name:
            continue
        (column,) = finding.cols
        table = finding.T
        if column not in candidates or table.kind[column] != "cat":
            continue
        raw = table.raw[column][learn]
        if np.isin(raw, ["missing", "other (rare)"]).any():
            continue
        focus = raw == finding.focus_name[len(column) + 1 :]
        groups.append((column, focus, len(np.unique(raw))))
    ordered = sorted(groups, key=lambda item: (-item[2], item[0]))
    related = {column: [] for column, _, _ in ordered}
    for index, (column, group, _) in enumerate(ordered):
        for other, contrast, _ in ordered[index + 1 :]:
            if _same_group(group, contrast):
                related[column].append(other)
                related[other].append(column)
    return related


def _separate_group(
    finding: Finding, aliases: list[str], links: _Links, candidates: list[str], basics: list[str]
) -> str | None:
    """Learn whether there is a separate, supported contrast outside a shared group."""
    (column,) = finding.cols
    table, learn = finding.T, links.rows
    original = finding.focus_name
    raw = table.raw[column]
    # Removing the represented group is always needed, including for a complement-coded copy.
    excluded = raw[learn] == original[len(column) + 1 :]
    if excluded.sum() > len(learn) / 2:
        excluded = ~excluded
    unshared = learn[~excluded]
    covs, _ = _third_factors(finding, links, [c for c in candidates if c not in aliases], basics)
    choices = []
    for level, count in zip(*np.unique(raw[unshared], return_counts=True)):
        if min(count, len(unshared) - count) < MIN_LEVEL:
            continue
        events = table.y[unshared[raw[unshared] == level]]
        others = table.y[unshared[raw[unshared] != level]]
        if min(events.sum(), len(events) - events.sum(), others.sum(), len(others) - others.sum()) < MIN_EVENTS:
            continue
        focus = f"{column}={level}"
        finding.focus_name = focus
        _, _, p, _ = finding.estimate(unshared, covs)
        if np.isfinite(p):
            choices.append((p, focus))
    finding.focus_name = original
    if not choices:
        return None
    # Two levels left are the same contrast seen from each side: their p-values agree up to solver noise (about 1e-11
    # relative), so compare at 8 significant digits and let the level name break the tie. The same table then names the
    # same group on every machine.
    p, focus = min(choices, key=lambda choice: (float(f"{choice[0]:.8g}"), choice[1]))
    return focus if p * len(choices) < FDR_Q else None


def _shared_representatives(equivalence: dict[str, list[str]], separate: dict[str, str]) -> dict[str, str]:
    """Select at most one report for each directly overlapping contrast."""
    representatives = {}
    for column, aliases in equivalence.items():
        if column in separate or column in representatives:
            continue
        for other in aliases:
            if other not in separate and other not in representatives:
                representatives[other] = column
    return representatives


# ---------------------------------------------------------------- DoWhy refuters


def dowhy_refute(F: Finding, rows: np.ndarray, covs: list[str], seed: int) -> dict:
    """Fake-cause tests with DoWhy on a linear-probability model of the focus term."""
    from dowhy import CausalModel

    rng = np.random.default_rng(seed)
    if len(rows) > DOWHY_ROWS:
        rows = rng.choice(rows, DOWHY_ROWS, replace=False)
    f, _ = F.parts()
    C = F.adjustment_design(covs).to_numpy()[rows]
    C = C[:, C.std(axis=0) > 0]
    data = pd.DataFrame(C, columns=[f"c{i}" for i in range(C.shape[1])])
    data["treat"] = f.to_numpy()[rows, 0]
    data["y"] = F.T.y[rows]
    model = CausalModel(
        data=data, treatment="treat", outcome="y", common_causes=[c for c in data.columns if c.startswith("c")]
    )
    # Every covariate is a named common cause, so the adjustment set is all of them. DoWhy's default search
    # for other valid subsets cost 42% of the whole run and its result was never used; "maximal-adjustment"
    # returns the same set at once (checked: same effect and same refuter values).
    est_id = model.identify_effect(proceed_when_unidentifiable=True, method_name=IDENTIFY)
    est = model.estimate_effect(est_id, method_name="backdoor.linear_regression")
    orig = float(est.value)
    out = {"rows": int(len(rows)), "effect": round(orig, 5), "simulations_per_refuter": DOWHY_SIMS}
    runs = [
        ("fake_cause", "placebo_treatment_refuter", {"placebo_type": "permute"}),
        ("random_extra_factor", "random_common_cause", {}),
        ("row_subsets", "data_subset_refuter", {"subset_fraction": 0.8}),
    ]
    ok = True
    for key, method, kw in runs:
        r = model.refute_estimate(est_id, est, method_name=method, num_simulations=DOWHY_SIMS, random_seed=seed, **kw)
        new = float(r.new_effect)
        if key == "fake_cause":
            passed = abs(new) <= 0.2 * abs(orig)
        elif key == "random_extra_factor":
            passed = abs(new - orig) <= 0.1 * abs(orig)
        else:
            passed = np.sign(new) == np.sign(orig) and abs(new - orig) <= 0.2 * abs(orig)
        out[key] = {"new_effect": round(new, 5), "pass": bool(passed)}
        ok &= bool(passed)
    out["pass"] = ok
    return out


# ---------------------------------------------------------------- the judge


def _trial_log_odds(y: np.ndarray, X: np.ndarray) -> tuple[float, float, float]:
    keep = _drop_separated(y, X)
    return _focus(_fit(y, X[:, keep]))


def _trial_finding(column: str, tests: list[dict]) -> dict:
    best = min(tests, key=lambda test: (not test["pass"], test["p"] is None, test["p_holm"]))
    fitted = best["p"] is not None
    grade = "B" if best["pass"] else "C" if fitted else "?"
    contrast = f"{best['arm']} versus {best['control']}"
    if grade == "B":
        why = (
            f"The planned randomized comparison of {contrast} passed Holm correction. "
            "Both partitions pointed in the same direction."
        )
    elif grade == "C":
        why = "The planned randomized comparisons did not meet the corrected evidence and direction checks."
    else:
        why = "The planned randomized comparisons lacked enough data for a fitted model."
    return {
        "finding": column,
        "kind": "main",
        "columns": [column],
        "source": "randomized_trial",
        "focus": f"{column}={best['arm']}",
        "direction": ("higher" if best["log_odds_ratio"] > 0 else "lower") if fitted else None,
        "odds_ratio": _or(best["log_odds_ratio"], best["standard_error"]) if fitted else None,
        "grade": grade,
        "why": why,
        "exit": "Planned randomized comparison",
        "checks": {"planned_trial": {"pass": best["pass"], "selected": best["arm"], "comparisons": tests}},
        "path": [{"step": "Planned randomized comparison", "pass": best["pass"]}],
    }


def matches_outcome_rate(values: pd.Series, y: pd.Series) -> bool:
    """Detect stored rates that reproduce the outcomes of the same rows at several distinct levels."""
    if not pd.api.types.is_numeric_dtype(values):
        return False
    rates = y.groupby(values).agg(["size", "mean"])
    supported = rates.loc[rates["size"] >= 10]
    if len(supported) < 5 or supported["size"].sum() < 0.9 * rates["size"].sum():
        return False
    recorded = supported.index.to_numpy(dtype=float)
    observed = supported["mean"].to_numpy()
    # Three decimal places for a proportion, or one decimal place for a percentage.
    return any(np.all(np.abs(recorded / scale - observed) <= 0.0005 + 1e-12) for scale in (1, 100))


def _comparison_context(df: pd.DataFrame, outcome: str) -> tuple[list[str], pd.DataFrame] | None:
    """Build within-period or within-site-and-period comparisons from explicit table context."""
    columns = {c.lower(): c for c in df.columns if c != outcome and df[c].notna().all()}
    site = next((columns[name] for name in ("site", "hospital", "ward", "unit") if name in columns), None)
    date = next((columns[name] for name in sorted(ENCOUNTER_DATES) if name in columns), None)
    parts: dict[str, pd.Series] = {}
    if date is not None:
        texts = df[date].astype(str)
        formats = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y")
        parsed = [pd.to_datetime(texts, format=fmt, errors="coerce") for fmt in formats]
        valid = [value for value in parsed if value.notna().all()]
        if valid and all(value.equals(valid[0]) for value in valid):
            parts[date] = valid[0].dt.to_period("M")
    if not parts and site is not None:
        for key in ("year", "quarter", "month", "period"):
            if key in columns and df[columns[key]].nunique() > 1:
                parts[columns[key]] = df[columns[key]]
    if not parts:
        return None
    if site is not None and df[site].nunique() > 1:
        parts[site] = df[site]
    levels = pd.DataFrame(parts).groupby(list(parts), sort=False, observed=True).ngroup()
    if not 2 <= levels.nunique() <= MAX_CONTEXT_LEVELS:
        return None
    return list(parts), pd.get_dummies(levels, prefix="stratum", drop_first=True, dtype=float)


def judge(
    df: pd.DataFrame,
    outcome: str,
    ml: dict | None = None,
    pairs: list[tuple[str, str]] | None = None,
    adjust: list[str] | None = None,
    controls: int = CONTROLS,
    use_dowhy: bool = True,
    seed: int | None = None,
    patient: str | None = None,
    trial_design: dict | None = None,
) -> dict:
    """Evaluate findings against the Judge's evidence checks and return their grades."""
    if trial_design is not None and df[outcome].isna().any():
        raise ValueError("Planned randomized comparisons require a recorded outcome for each participant")
    if use_dowhy:
        import dowhy  # noqa: F401  a missing library must stop the run, not quietly lower every grade
    t0 = time.time()
    df = df[df[outcome].notna()].reset_index(drop=True)
    if set(df[outcome].unique()) - {0, 1}:
        raise ValueError(f"{outcome} must be 0/1")
    df, cleaning = common.clean(df, outcome)  # the explorer does the same, so both split the same rows
    if seed is None:  # split the way the explorer did, whatever seed it was given
        seed = int(ml["seed"]) if ml and "seed" in ml else SEED
    if ml:
        # The explorer file must be about this very table and this very split. Otherwise the "unseen" rows
        # could be rows the explorer learned from, and "repeats on unseen rows" would mean nothing.
        for name, mine in (("outcome", outcome), ("rows", len(df)), ("seed", seed)):
            if name in ml and ml[name] != mine:
                raise ValueError(
                    f"the explorer file is not about this table: its {name} is {ml[name]!r}, "
                    f"the Judge has {mine!r}. Run the explorer again on this table."
                )
    left_out = dict((ml or {}).get("columns_left_out", {}))
    if patient is None and ml:  # keep patients together the way the explorer did
        patient = ml.get("patient_column")
    who = common.patient_labels(df, patient)  # None unless some patient has more than one row
    # a patient number that repeats, with no --patient given: the run goes ahead as "one row = one patient", and says so
    repeated = [c for c in df.columns if c not in (outcome, patient) and common.repeating_id(c, df[c])]
    if ml:
        cols = list(ml["columns_used"])
    else:  # no explorer file: every column that is not an ID or a constant
        cols = []
        for c in df.columns:
            if c == outcome or df[c].nunique() <= 1:
                continue
            if c == patient:
                left_out[c] = "the patient column: used only to keep one patient's stays together, never tested"
            elif common.id_like(c, df[c]):
                left_out[c] = common.id_like(c, df[c])
            else:
                cols.append(c)
    # negative controls: shuffled copies of real columns (links broken on purpose)
    rng = np.random.default_rng(seed)
    drivers = [d["column"] for d in ml["drivers"]] if ml else cols
    ctrl = []
    for c in drivers[:controls]:
        name = f"shuffled_{c}"
        while name in df.columns:  # never overwrite a real column that happens to have this name
            name = "_" + name
        df[name] = rng.permutation(df[c].to_numpy())
        ctrl.append(name)
    unknown = [c for c in (adjust or []) + [c for pr in (pairs or []) for c in pr] if c not in df.columns]
    if unknown:
        raise ValueError(f"not columns of the table: {', '.join(sorted(set(unknown)))}")
    y = df[outcome].astype(int).to_numpy()
    learn, unseen = (np.sort(part) for part in common.split_rows(y, who, seed))
    theirs = (ml or {}).get("held_back_rows_fingerprint")
    if theirs and theirs != common.rows_fingerprint(unseen):
        raise ValueError(
            "the Judge's unseen rows are not the rows the explorer held back (same row count, "
            "other rows). Run the explorer again on this table."
        )
    # Possible leak of the answer: one column alone separates the outcome suspiciously well, on rows it did not
    # learn from. Such a column fails data quality (so it can reach B at most, never Act) and is kept out of
    # the default third factors, where it would wrongly "explain away" real links.
    leaky = {}
    for c in cols:
        a = common.alone_auc(df[c], df[outcome], fit=learn, score=unseen)
        if a >= common.LEAK_WARN:
            leaky[c] = round(a, 3)
    encoded_rates = {c for c in cols if matches_outcome_rate(df[c], df[outcome])}
    disallowed_adjustments = leaky.keys() | encoded_rates
    randomized = {}
    if trial_design is not None:
        from trial_evidence import planned_comparisons

        if who is not None:
            raise ValueError("Planned randomized comparisons require one row per participant")
        randomized = planned_comparisons(
            df,
            outcome,
            trial_design,
            learn,
            unseen,
            _trial_log_odds,
            minimum_rows=MIN_LEVEL,
            minimum_events=MIN_EVENTS,
            alpha=FDR_Q,
        )
        if (set(trial_design["pretreatment"]) | randomized.keys()) & disallowed_adjustments:
            raise ValueError("The planned randomized design contains a column flagged for possible outcome leakage")
    named = adjust is not None  # third factors named by the user always win
    basics = [c for c in cols if c.lower() in BASICS and c not in disallowed_adjustments]
    prediction = None
    if who is None and len(unseen) >= 2 * MIN_LEVEL:
        from split_evidence import learning_risk

        prediction = learning_risk(df.drop(columns=[*ctrl, *encoded_rates]), outcome, learn, patient)
    adjust = list(adjust) if named else basics
    pair_cols = [c for pr in (pairs or []) for c in pr]
    site_time = [c for c in df.columns if c.lower() in SITE_TIME_NAMES and c != outcome]
    context = _comparison_context(df, outcome)
    # fix of 20 Nov: the learn rows decide which groups are rare; the unseen rows have no say (fault 1)
    T = Table(df, outcome, list(dict.fromkeys(cols + ctrl + adjust + pair_cols + site_time)), who, learn)
    links = _Links(T, learn)
    candidates = [c for c in cols if c not in disallowed_adjustments]
    splits = common.half_splits(y, who, N_SPLITS)

    # candidates
    ml_driver = {d["column"]: d for d in (ml or {}).get("drivers", [])}
    findings = [Finding(T, [c], "ml_driver" if c in ml_driver else "all_columns", ml_driver.get(c)) for c in cols]
    findings += [Finding(T, [c], "negative_control") for c in ctrl]
    seen = set()
    for i, it in enumerate((ml or {}).get("interactions", [])):
        key = frozenset(it["columns"])
        seen.add(key)
        findings.append(
            Finding(T, list(it["columns"]), "ml_pair", {"ebm_pair_rank": i + 1, "ebm_importance": it["ebm_importance"]})
        )
    for a, b in pairs or []:
        if frozenset((a, b)) in seen:
            for F in findings:
                if F.kind == "pair" and set(F.cols) == {a, b}:
                    F.source = "ml_pair_and_chosen"
            continue
        seen.add(frozenset((a, b)))
        findings.append(Finding(T, [a, b], "chosen"))

    # step 1 and the many-tests family
    reasons, lr = [], []
    for F in findings:
        r = F.setup(learn)
        reasons.append(r)
        lr.append((F.discovery_p if F.discovery_p is not None else F.lr_p(learn)) if r is None else np.nan)
    # EBM looked at every pair of columns and kept a few; the ones it dropped still count as tests run
    n_ml_pairs = len((ml or {}).get("interactions", []))
    k = len((ml or {}).get("columns_used", []))
    looked_at = (ml or {}).get("pairs_screened", k * (k - 1) // 2)  # older explorer files looked at every pair
    screened = max(looked_at - n_ml_pairs, 0) if n_ml_pairs else 0
    q = bh(lr, extra=screened)

    out = []
    equivalence = _equivalent_groups(findings, learn, candidates) if not named else {}
    separate = {}
    for F in findings:
        if F.kind != "main":
            continue
        (column,) = F.cols
        aliases = equivalence.get(column, [])
        if aliases:
            focus = _separate_group(F, aliases, links, candidates, basics)
            if focus:
                separate[column] = focus
                F.focus_name = focus
    representatives = _shared_representatives(equivalence, separate)
    for F, reason, p_lr, q_lr in zip(findings, reasons, lr, q):
        column = F.cols[0]
        aliases = equivalence.get(column, []) if F.kind == "main" and column not in separate else []
        excluded = set(aliases) - separate.keys()
        chosen, same = _third_factors(F, links, [c for c in candidates if c not in excluded], basics)
        same.extend(c for c in aliases if c in excluded)
        F.adjustment_contrasts = {c: separate[c] for c in aliases if c in separate and c in chosen}
        projection = None
        if prediction is not None and reason is None and F.kind == "main" and T.kind[F.cols[0]] == "cat":
            original_column = df[F.cols[0]].dropna()
            if original_column.nunique() == 2 and "other (rare)" not in T.raw[F.cols[0]]:
                from split_evidence import projected_log_odds

                group = T.group(F.cols[0], F.focus_name).to_numpy().ravel()
                projection = projected_log_odds(
                    y,
                    group,
                    F.recorded(learn),
                    F.recorded(unseen),
                    prediction,
                    minimum_rows=MIN_LEVEL,
                    minimum_events=MIN_EVENTS,
                )
        rec = _check(
            F,
            reason,
            p_lr,
            q_lr,
            learn,
            unseen,
            splits,
            adjust if named else chosen,
            left_out,
            use_dowhy,
            seed,
            site_time,
            leaky,
            ctrl,
            projection,
            encoded_rates,
            context,
        )
        rec["same_measurement_as"] = same
        if F.kind == "main" and column in representatives:
            rec["shared_contrast_represented_by"] = representatives[column]
        out.append(rec)
    # step 3 uses q too: correct the one-sided unseen p-values of every finding that reached it, then regrade
    reach = [r for r in out if r["checks"].get("many_tests", {}).get("pass")]
    q3 = bh(
        [
            r["checks"]["unseen_rows"]["p_one_sided"]
            if r["checks"]["unseen_rows"]["p_one_sided"] is not None
            else np.nan
            for r in reach
        ]
    )
    # fix of 20 Nov (fault 7): the power is worked out at the threshold a finding really had to meet. With m findings
    # tested here and k of them under the corrected line, the next one needed a one-sided p of 0.10 x (k + 1) / m.
    needed_p = _needed_p(q3)
    for r, qq in zip(reach, q3):
        u = r["checks"]["unseen_rows"]
        u["q"] = _r(qq)
        u["pass"] = bool(np.isfinite(qq) and qq < REPL_P and u["same_direction"])
        u["power"] = _r(_power(r.get("_size_in_se", np.nan), needed_p))
        u["power_at_one_sided_p"] = _r(needed_p, 6)
        _grade(r)
    for r in out:
        r.pop("_size_in_se", None)
    if randomized:
        out = [r for r in out if r["kind"] != "main" or r["finding"] not in randomized]
        out.extend(_trial_finding(column, tests) for column, tests in randomized.items())
    out.sort(
        key=lambda r: (
            {"A": 0, "B": 1, "C": 2, "?": 3}[r["grade"]],
            r["kind"] != "main",
            (r["checks"].get("many_tests") or {}).get("q")
            if (r["checks"].get("many_tests") or {}).get("q") is not None
            else 9,
        )
    )
    counts = {g: sum(r["grade"] == g for r in out) for g in "ABC?"}
    dowhy_errors = [
        f"{r['finding']}: {d['error']}"
        for r in out
        for d in [(r["checks"].get("third_factor") or {}).get("dowhy")]
        if isinstance(d, dict) and "error" in d
    ]
    return {
        "part": "judge",
        "version": "0.2",
        "outcome": outcome,
        "seed": seed,
        "rows": int(len(df)),
        "unseen_rows_fingerprint": common.rows_fingerprint(unseen),
        "unseen_rows_checked_against_explorer": bool(theirs),
        "library_versions": common.versions(),
        "patient_column": patient,
        "patients": None if who is None else int(len(np.unique(who))),
        "split_by_patient": who is not None,
        "repeated_id_columns": repeated,
        "rows_learn": int(len(learn)),
        "rows_unseen": int(len(unseen)),
        "outcome_rate": round(float(y.mean()), 4),
        "tests_in_family": int(np.isfinite(lr).sum()) + screened,
        "pairs_screened_by_ml_not_kept": screened,
        "adjusted_for": adjust,
        "third_factors": "named" if named else "chosen per finding",
        "site_or_time_columns": site_time,
        "negative_controls": ctrl,
        "grade_counts": counts,
        "dowhy_errors": dowhy_errors,
        "cleaning": cleaning,
        "possible_leaks": leaky,
        **({"possible_outcome_rate_encodings": sorted(encoded_rates)} if encoded_rates else {}),
        "flowchart": [label for _, label in STEPS],
        "rules": {
            "fdr_q": FDR_Q,
            "replication_q_one_sided": REPL_P,
            "power_ok": POWER_OK,
            "or_floor": OR_FLOOR,
            "confounding_keep": CONF_KEEP,
            "multiverse_sign": MV_SIGN,
            "multiverse_sig": MV_SIG,
            "splits": N_SPLITS,
            "split_sig": SPLIT_SIG,
            "max_missing": MAX_MISSING,
            "min_n": MIN_N,
            "min_level": MIN_LEVEL,
            "min_events": MIN_EVENTS,
        },
        "prediction_check": _prediction_check(ml) if ml and "performance_on_held_back" in ml else None,
        "findings": out,
        **({"trial_design_source": trial_design["source"]} if randomized else {}),
        "seconds": round(time.time() - t0, 1),
        "note": "Links in this table, never proven causes. Totals and rates only; no row-level output.",
    }


def _check(
    F: Finding,
    reason,
    p_lr,
    q_lr,
    learn,
    unseen,
    splits,
    adjust,
    left_out,
    use_dowhy,
    seed,
    site_time=(),
    leaky=None,
    controls=(),
    projection: tuple[float, float] | None = None,
    encoded_rates=(),
    context=None,
) -> dict:
    T, y = F.T, F.T.y
    rec = {
        "finding": F.label(),
        "kind": F.kind,
        "columns": F.cols,
        "source": F.source,
        "ml": F.ml,
        "focus": F.focus_name,
        "checks": {},
        "path": [],
    }
    ch = rec["checks"]
    if reason:
        ch["enough_data"] = {"pass": False, "why": reason}
        return _grade(rec)
    b_l, se_l, p_l, n_l = F.estimate(learn)
    if not np.isfinite(p_lr) or not np.isfinite(b_l):
        ch["enough_data"] = {"pass": False, "why": "the model could not be fitted on the learn rows"}
        return _grade(rec)
    ch["enough_data"] = {"pass": True}

    # 2 many-tests
    ch["many_tests"] = {"pass": bool(q_lr < FDR_Q), "p": _r(p_lr), "q": _r(q_lr)}
    if F.discovery_p is not None:  # rule of 21 Nov 2026: the shapes offered, their own p, and the one chosen
        ch["many_tests"]["shape"] = F.shape
        ch["many_tests"]["p_by_shape"] = {k: _r(v) for k, v in F.shape_p.items()}
        ch["many_tests"]["p_weighted_bonferroni"] = _r(F.discovery_p)
        if F.shape != "line":
            rec["shape"] = F.shape

    # Reuse identical learn-row fits while preserving each specification in the audit trail.
    learn_fits = {((), False, False): (b_l, se_l, p_l, n_l)}

    def fit_learn(covs, *, linear=False, trim=False):
        key = (tuple(covs), linear, trim)
        if key not in learn_fits:
            learn_fits[key] = F.estimate(learn, covs, linear=linear, trim=trim)
        return learn_fits[key]

    # effect on learn rows (sets the direction), on all rows (for display)
    sign = float(np.sign(b_l)) if np.isfinite(b_l) else 0.0
    rec["direction"] = "higher" if sign > 0 else "lower"
    allr = np.arange(T.n)
    b_a, se_a, _, _ = F.estimate(allr)
    rec["odds_ratio"] = _or(b_a, se_a)
    F.groups = F.size_groups(learn, unseen)
    rec["rates"] = _rates(F, learn)

    # 3 unseen rows
    b_u, se_u, _, n_u = F.estimate(unseen)
    raw_unseen = b_u, se_u
    if projection is not None:
        b_u, se_u = projection
    p1 = _one_sided(b_u, se_u, sign)
    # Power: how often these unseen rows would show an effect of the size seen on the learn rows. Here at the
    # plain threshold; judge() works it out again at the threshold that really applies after the correction
    # for many tests (fix of 20 Nov, fault 7) and keeps this one as "power_uncorrected".
    rec["_size_in_se"] = float(abs(b_l) / se_u) if np.isfinite(se_u) and se_u > 0 else np.nan
    power = _power(rec["_size_in_se"], REPL_P)
    ch["unseen_rows"] = {
        "pass": bool(np.isfinite(p1) and p1 < REPL_P),
        "rows": int(n_u),
        "p_one_sided": _r(p1),
        "odds_ratio": _or(b_u, se_u),
        "same_direction": bool(np.isfinite(b_u) and np.sign(b_u) == sign),
        "fitted": bool(np.isfinite(b_u)),
        "power": _r(power),
        "power_uncorrected": _r(power),
    }
    if projection is not None:
        ch["unseen_rows"]["estimate"] = "covariate-assisted marginal odds"
        ch["unseen_rows"]["raw_odds_ratio"] = _or(*raw_unseen)

    # 4 big enough. Measured on the unseen rows, because the learn rows picked the group or pair term and so
    # flatter it. But the unseen rows are one draw of 30%: a link that sits at the floor clears it on one draw
    # and misses it on the next ("not on a diabetes medicine" cleared 0.77 in about half of 40 re-draws; its
    # odds ratio on all rows is 0.785). So it must clear the floor on all rows too. All rows can only flatter
    # a link, never shrink it, so asking for both cannot let a small link through; it stops a lucky draw.
    #
    # For a number column the size is "top quarter against bottom quarter" (v0.4, the project owner, 18 Nov 2026). Per
    # standard deviation, a count that is 0 for most patients could never clear the floor: inpatient stays in
    # the past year was 1.23 per standard deviation and about 2.0 for "any against none".
    size_u, size_a, measure = b_u, b_a, "this group against everyone else" if F.kind == "main" else "the pair term"
    if F.groups is not None:
        (size_u, se_qu), (size_a, _) = F.quarter_or(unseen, learn, F.groups), F.quarter_or(allr, learn, F.groups)
        measure = F.groups[4]
        ch["unseen_rows"]["odds_ratio_quarters"] = _or(size_u, se_qu)
    big_u = bool(np.isfinite(size_u) and np.sign(size_u) == sign and abs(size_u) >= np.log(OR_FLOOR))
    big_a = bool(np.isfinite(size_a) and np.sign(size_a) == sign and abs(size_a) >= np.log(OR_FLOOR))
    unmeasured = [w for w, s in (("the unseen rows", size_u), ("all rows", size_a)) if not np.isfinite(s)]
    at_floor = big_u != big_a and not unmeasured
    ch["big_enough"] = {
        "pass": big_u and big_a,
        "measure": measure,
        "odds_ratio_unseen": _r(float(np.exp(size_u))) if np.isfinite(size_u) else None,
        "odds_ratio_all_rows": _r(float(np.exp(size_a))) if np.isfinite(size_a) else None,
        "odds_ratio_learn": _r(float(np.exp(b_l))),
        "floor": f"{OR_FLOOR} or {round(1 / OR_FLOOR, 2)}",
        "at_the_floor": at_floor,
        "could_not_be_measured_on": unmeasured,
        "issues": (
            [
                f"at the size floor: odds ratio {np.exp(size_u):.2f} on the unseen rows and "
                f"{np.exp(size_a):.2f} on all rows, and it must be {OR_FLOOR} or more, or "
                f"{1 / OR_FLOOR:.2f} or less, on both"
            ]
            if at_floor
            else [
                f"its size could not be measured on {' or '.join(unmeasured)}: one of the two "
                f"groups compared has fewer than {MIN_EVENTS} patients with the outcome, or "
                f"fewer than {MIN_EVENTS} without"
            ]
            if unmeasured
            else []
        ),
    }

    # 5 third factor
    covs = [c for c in adjust if c not in F.cols]

    def fit_adjusted(covs, *, linear=False, trim=False):
        b, se, p, n = fit_learn(covs, linear=linear, trim=trim)
        if projection is None or not covs:
            return b, se, p, n
        from split_evidence import pooled_estimate

        held_b, held_se, _, held_n = F.estimate(unseen, covs, linear=linear, trim=trim)
        if all(np.isfinite((b, se, held_b, held_se))):
            if np.sign(b) != sign:
                return b, se, 1.0, n + held_n
            if np.sign(held_b) != sign:
                return held_b, held_se, 1.0, n + held_n
        pooled_b, pooled_se, pooled_p = pooled_estimate(b, se, held_b, held_se, sign)
        return pooled_b, pooled_se, pooled_p, n + held_n

    b_c, se_c, p_c, _ = fit_adjusted(covs)
    fitted = bool(np.isfinite(b_c))
    compare = b_l
    if projection is not None and covs and np.isfinite(b_a) and np.sign(b_a) == sign and abs(b_a) > abs(b_l):
        compare = b_a
    keep = (b_c / compare) if (compare and fitted) else np.nan
    same = bool(fitted and np.sign(b_c) == sign)
    conf_ok = same and np.isfinite(p_c) and p_c < 0.05 and (keep >= CONF_KEEP or abs(b_c) >= CONF_FLOOR)
    flipped = fitted and not same
    vanished = fitted and same and (not np.isfinite(p_c) or p_c >= 0.05) and keep < 0.25
    b_ca, se_ca, _, _ = F.estimate(allr, covs)
    adj_or = _or(b_ca, se_ca)
    ev, ev_ci = e_value(adj_or["or"], adj_or["lo"], adj_or["hi"], float(y.mean()))
    third = {
        "adjusted_for": covs,
        "fitted": fitted,
        "odds_ratio_adjusted": adj_or,
        "share_kept": _r(keep),
        "p_adjusted": _r(p_c),
        "same_direction": same,
        "e_value": ev,
        "e_value_ci": ev_ci,
    }
    if projection is not None and covs:
        third["odds_ratio_pooled"] = _or(b_c, se_c) if same else None
        third["estimate"] = "inverse-variance pooling of disjoint fits with agreement in direction"
    if F.adjustment_contrasts:
        third["adjusted_contrasts"] = F.adjustment_contrasts.copy()
    reached = ch["many_tests"]["pass"] and ch["unseen_rows"]["pass"]
    if F.kind == "main" and use_dowhy and reached:
        try:
            third["dowhy"] = dowhy_refute(F, learn, covs, seed)
            conf_ok = conf_ok and third["dowhy"]["pass"]
        except Exception as e:  # report, do not hide; never a pass
            third["dowhy"] = {"error": f"{type(e).__name__}: {e}"[:200], "pass": False}
            conf_ok = False
    elif F.kind == "pair":
        third["dowhy"] = "not applicable to pairs (DoWhy estimates one cause at a time)"
    elif not reached:
        third["dowhy"] = "not run: failed an earlier must-pass check"
    else:
        third["dowhy"] = "switched off, so this check cannot pass"
        conf_ok = False
    if not fitted:
        third["note"] = "the adjusted model could not be fitted, so this check could not pass"
    third["pass"] = bool(conf_ok)
    third["fails_badly"] = bool(flipped or vanished)
    third["how_it_failed"] = "direction flipped" if flipped else ("disappeared" if vanished else None)
    ch["third_factor"] = third

    # 6 analysis choices (12 specifications on the learn rows)
    specs, signs, sigs = [], [], []
    for covname, cv in [
        ("none", []),
        (
            "age and sex",
            [c for c in covs if c.lower() in ("age", "gender", "sex")],
        ),  # fix of 20 Nov: any capitals (fault 6)
        ("full", covs),
    ]:
        for trim in (False, True):
            for linear in (False, True):
                fit_spec = fit_adjusted if covname == "full" else fit_learn
                b, se, p, n = fit_spec(cv, linear=linear, trim=trim)
                if not np.isfinite(b):
                    continue
                signs.append(np.sign(b) == sign)
                sigs.append(p < 0.05)
                specs.append(
                    {
                        "adjust": covname,
                        "outliers_dropped": trim,
                        "model": "linear probability" if linear else "logistic",
                        "same_direction": bool(signs[-1]),
                        "p": _r(p),
                        "rows": int(n),
                    }
                )
    s_share = float(np.mean(signs)) if signs else 0.0
    p_share = float(np.mean(sigs)) if sigs else 0.0
    enough_specs = len(specs) >= 8
    ch["analysis_choices"] = {
        "pass": bool(enough_specs and s_share >= MV_SIGN and p_share >= MV_SIG),
        "specs": len(specs),
        "same_direction_share": _r(s_share),
        "significant_share": _r(p_share),
        "fails_badly": bool(specs) and (s_share < 0.5 or p_share < 0.2),
        "how_it_failed": (
            "direction flipped" if specs and s_share < 0.5 else "disappeared" if specs and p_share < 0.2 else None
        ),
        "detail": specs,
    }

    # 7 random splits
    halves = []
    for a, b in splits:
        for h in (a, b):
            bb, ss, pp, _ = F.estimate(h)
            if np.isfinite(bb):
                halves.append((bool(np.sign(bb) == sign), bool(pp < 0.05)))
    s_sh = float(np.mean([s for s, _ in halves])) if halves else 0.0
    sig_share = float(np.mean([g for _, g in halves])) if halves else 0.0
    ch["random_splits"] = {
        "pass": bool(len(halves) == 2 * N_SPLITS and s_sh == 1.0 and sig_share >= SPLIT_SIG),
        "halves_fitted": len(halves),
        "same_direction_share": _r(s_sh),
        "significant_share": _r(sig_share),
        "fails_badly": bool(halves) and (s_sh < 0.5 or sig_share == 0.0),
        "how_it_failed": (
            "direction flipped" if halves and s_sh < 0.5 else "disappeared" if halves and sig_share == 0.0 else None
        ),
    }

    # 8 data quality
    issues = []
    for c in F.cols:
        if c in controls:
            continue
        if T.missing.get(c, 0) > MAX_MISSING:
            issues.append(f"{c} is {T.missing[c]:.0%} missing")
        if c in (leaky or {}):
            issues.append(
                f"{c} alone predicts the outcome suspiciously well (AUC {leaky[c]:.2f} on unseen rows): "
                f"possible leak of the answer, check that it is known before the outcome"
            )
        if c in encoded_rates:
            issues.append(f"{c} closely matches outcome rates calculated from these same rows across several values")
        if c in left_out:
            issues.append(f"{c}: {left_out[c]}")
    blocks = _leave_one_block_out(F, learn, sign, [c for c in site_time if c not in F.cols])
    if blocks is None:
        site_note = "not applicable: the table has no site or time column"
    else:
        site_note = blocks
        for b in blocks:
            if not b["holds"]:
                issues.append(f"vanishes without {b['column']} = {b['block']}")
    ch["data_quality"] = {"pass": not issues, "issues": issues, "site_or_time_check": site_note}
    if context is not None and all(check["pass"] for check in ch.values()):
        labels, design = context
        if not set(F.cols).intersection(labels):
            estimates = [F.estimate(rows, context=design) for rows in (learn, unseen)]
            if all(np.isfinite(p) for _, _, p, _ in estimates):
                retains = [bool(np.sign(b) == sign and p < 0.05) for b, _, p, _ in estimates]
                ch["data_quality"]["within_context"] = {
                    "columns": labels,
                    "p_learn": _r(estimates[0][2]),
                    "p_unseen": _r(estimates[1][2]),
                    "retains_signal": retains,
                }
                if not any(retains):
                    issues.append(f"the link disappears within groups defined by {', '.join(labels)}")
                    ch["data_quality"]["pass"] = False
    return _grade(rec)


def _leave_one_block_out(F: Finding, learn: np.ndarray, sign: float, cols: list[str]) -> list[dict] | None:
    """Drop one site or time block at a time; the link must keep its direction and p < 0.05 each time."""
    if not cols:
        return None
    out = []
    for c in cols:
        v = F.T.raw[c]
        if F.T.kind[c] == "num" and len(np.unique(v)) > 12:
            v = np.digitize(v, np.quantile(v, [0.25, 0.5, 0.75]))  # quarters of time
        levels = np.unique(v[learn])[:MAX_BLOCKS]
        for lv in levels:
            rows = learn[v[learn] != lv]
            b, se, p, _ = F.estimate(rows)
            out.append(
                {"column": c, "block": str(lv), "holds": bool(np.isfinite(b) and np.sign(b) == sign and p < 0.05)}
            )
    return out


def _grade(rec: dict) -> dict:
    ch = rec["checks"]
    path = []
    for key, label in STEPS:
        if key in ch:
            path.append({"step": label, "pass": ch[key]["pass"]})
    rec["path"] = path
    exit_step = next((p["step"] for p in path if not p["pass"]), None)
    rec["exit"] = exit_step or "passed every check"
    if not ch["enough_data"]["pass"]:
        rec["grade"], rec["why"] = "?", f"Not enough data to judge: {ch['enough_data']['why']}."
        return rec
    if not ch["many_tests"]["pass"]:
        rec["grade"], rec["why"] = (
            "C",
            (
                f"Could be chance: after correcting for the many tests run, "
                f"q = {ch['many_tests']['q']} (needs below {FDR_Q})."
            ),
        )
        return rec
    u = ch["unseen_rows"]
    if not u["pass"]:
        if not u.get("fitted", True):
            rec["grade"], rec["why"] = (
                "?",
                "Not enough data to judge: the model could not be fitted on the unseen rows.",
            )
        elif u["same_direction"] and u["power"] is not None and u["power"] < POWER_OK:
            # "needs more data" is only honest when more data is all that is missing. These four checks do not
            # use the unseen rows, so a failure there would still stand with more of them.
            names = {k: lab for k, lab in STEPS}
            also = [
                k
                for k in ("third_factor", "analysis_choices", "random_splits", "data_quality")
                if k in ch and not ch[k]["pass"]
            ]
            if also:
                rec["grade"], rec["why"] = (
                    "C",
                    (
                        "Did not repeat on the unseen rows, and it also failed "
                        + ", ".join(names[k].lower() for k in also)
                        + ", so more data alone would not settle it."
                    ),
                )
            else:
                rec["grade"], rec["why"] = (
                    "?",
                    (
                        f"Needs more data: it did not repeat on the unseen rows, but those "
                        f"rows could see an effect this size only "
                        f"{round(100 * u['power'])}% of the time."
                    ),
                )
        else:
            rec["grade"], rec["why"] = (
                "C",
                (
                    "Did not repeat on the rows the explorer never saw"
                    + (" (it went the other way)." if not u["same_direction"] else ".")
                ),
            )
        return rec
    others = ["big_enough", "third_factor", "analysis_choices", "random_splits", "data_quality"]
    failed = [k for k in others if not ch[k]["pass"]]
    bad = [k for k in failed if ch[k].get("fails_badly")]
    names = {k: lab for k, lab in STEPS}
    if not failed:
        rec["grade"], rec["why"] = (
            "A",
            "Passed every check. Still a link, not a proven cause; a person gives the final verdict.",
        )
    elif len(failed) == 1 and not bad:
        detail = "; ".join(ch[failed[0]].get("issues") or [])
        rec["grade"], rec["why"] = (
            "B",
            (
                f"Real and repeated, but one check failed: {names[failed[0]].lower()}"
                + (f" ({detail})." if detail else ".")
            ),
        )
    else:
        rec["grade"] = "C"
        rec["why"] = (
            "Repeated, but failed "
            + ", ".join(names[k].lower() for k in failed)
            + (f" (badly: {ch[bad[0]].get('how_it_failed')} in {names[bad[0]].lower()})." if bad else ".")
        )
    representative = rec.get("shared_contrast_represented_by")
    if representative and rec["grade"] in ("A", "B"):
        rec["grade"], rec["exit"] = "C", "Shared group contrast"
        rec["why"] = f"The shared group contrast is represented by {representative}."
    return rec


def _r(x, k: int = 4):
    return None if x is None or not np.isfinite(x) else round(float(x), k)


def _or(b: float, se: float) -> dict:
    if not np.isfinite(b) or not np.isfinite(se):
        return {"or": None, "lo": None, "hi": None}
    return {
        "or": round(float(np.exp(b)), 3),
        "lo": round(float(np.exp(b - 1.96 * se)), 3),
        "hi": round(float(np.exp(b + 1.96 * se)), 3),
    }


def _rates(F: Finding, learn: np.ndarray) -> dict:
    """Plain rates for the brief (totals only)."""
    T, y = F.T, F.T.y
    if F.kind == "main":
        c = F.cols[0]
        if T.kind[c] == "cat":
            m = F.T.group(c, F.focus_name)[F.focus_name].to_numpy() == 1
            rest = ~m & (T.raw[c] != "missing")  # everyone else with a recorded value
            if common.small(int(m.sum())) or common.small(int(rest.sum())):
                return {}
            return {
                "group": F.focus_name,
                "rate_in_group": _r(y[m].mean(), 6),
                "n_in_group": int(m.sum()),
                "rate_rest": _r(y[rest].mean(), 6),
                "n_rest": int(rest.sum()),
            }
        a, b, lo, hi = (getattr(F, "groups", None) or F.quarters(learn))[:4]  # the two groups the size check compares
        if common.small(int(a.sum())) or common.small(int(b.sum())):
            return {}  # no rate for a group under 10 patients
        if F.shape == "bent":
            return {
                "shape": "bent",
                "lowest_quarter": f"values between {lo:g} and {hi:g}",
                "rate_lowest_quarter": _r(y[a].mean(), 6),
                "n_lowest": int(a.sum()),
                "highest_quarter": f"values at or below {lo:g} or at or above {hi:g}",
                "rate_highest_quarter": _r(y[b].mean(), 6),
                "n_highest": int(b.sum()),
            }
        return {
            "lowest_quarter": f"<= {lo:g}",
            "rate_lowest_quarter": _r(y[a].mean(), 6),
            "n_lowest": int(a.sum()),
            "highest_quarter": f">= {hi:g}",
            "rate_highest_quarter": _r(y[b].mean(), 6),
            "n_highest": int(b.sum()),
        }
    return {}


def _prediction_check(ml: dict) -> dict:
    """Calibration of the ML explorer's predictions on held-back rows, and which group prediction to use."""
    out = {}
    for name, perf in ml["performance_on_held_back"].items():
        bins = perf["calibration"]
        if not bins:  # too few held-back rows for bins of 10 patients
            out[name] = {"auc": perf["auc"], "calibration_error_points": None, "calibration_slope": None, "pass": False}
            continue
        n = np.array([b["n"] for b in bins], float)
        pr = np.array([b["predicted"] for b in bins])
        ob = np.array([b["observed"] for b in bins])
        ece = float((n * np.abs(pr - ob)).sum() / n.sum())
        W = np.sqrt(n)
        slope, icpt = np.linalg.lstsq(np.column_stack([np.ones_like(pr), pr]) * W[:, None], ob * W, rcond=None)[0][::-1]
        ok = ece <= 0.01 and 0.8 <= slope <= 1.2
        out[name] = {
            "auc": perf["auc"],
            "calibration_error_points": round(100 * ece, 2),
            "calibration_slope": round(float(slope), 3),
            "pass": bool(ok),
        }
    g = ml.get("group_prediction")
    if g:
        err = g["weighted_error"]
        noise = g.get("noise_floor") or 0.0
        best = min(err, key=err.get)
        plain = min(v for k, v in err.items() if k != "ebm")
        # a method is only "better" when it wins by more than chance alone would move the number
        out["group_prediction"] = {
            "weighted_error_points": {k: round(100 * v, 2) for k, v in err.items()},
            "noise_floor_points": round(100 * noise, 2),
            "use_in_brief": best if err["logistic"] - err[best] > noise else "logistic",
            "ml_beats_plain": bool(plain - err["ebm"] > noise),
        }
    out["rule"] = "pass = average gap between predicted and real rate at most 1 point, and slope between 0.8 and 1.2"
    return out


# ---------------------------------------------------------------- plain report


def _fmt_or(o: dict) -> str:
    return "n/a" if not o or o.get("or") is None else f"{o['or']:.2f} ({o['lo']:.2f} to {o['hi']:.2f})"


def write_report(res: dict, path: Path) -> None:
    """report.md: every finding, its grade, where it left the flowchart, and why. Totals and rates only."""
    L = [
        f"# Judge report: {res['outcome']}",
        "",
        f"{res['rows']:,} rows. Learn rows {res['rows_learn']:,}, unseen rows {res['rows_unseen']:,} "
        f"(the same split the ML explorer used, so the unseen rows stay unseen). "
        f"{res['tests_in_family']} tests counted in the many-tests correction. {res['seconds']} s.",
        "",
        "Grades: " + ", ".join(f"{g} {n}" for g, n in res["grade_counts"].items()),
        "",
        f"Pairs EBM screened but did not keep, counted as tests with p = 1: {res['pairs_screened_by_ml_not_kept']}.",
        "",
        "Flowchart, in order: " + " > ".join(res["flowchart"]) + ".",
        "",
        (
            "Third factors adjusted for (named): " + ", ".join(res["adjusted_for"]) + "."
            if res.get("third_factors", "named") == "named"
            else f"Third factors: chosen per finding (the {THIRD_FACTORS} columns that go most closely with both the "
            f"finding's column and the outcome), plus: " + (", ".join(res["adjusted_for"]) or "none") + ". "
            "Each finding's own list is in judge_findings.json."
        ),
        "",
        "Odds ratio (OR): how much the odds of the outcome change. 1 = no change, 1.5 = half again as likely "
        "(roughly), 0.67 = a third less. For a number column it is per one standard deviation (the size check "
        "uses top quarter against bottom quarter instead); for a group it is that group against everyone else; "
        "for a pair it is how much one column changes the other's OR.",
        "",
        "| Grade | Finding | Kind | Direction | OR (95% CI), unseen rows | OR all rows | OR adjusted, all rows | E-value | Exit | Why |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in res["findings"]:
        if r["source"] == "randomized_trial":
            continue
        th = r["checks"].get("third_factor", {})
        focus = r["focus"] if r["focus"] and r["focus"] != r["finding"] else ""
        name = r["finding"] + (f" [{focus}]" if focus else "")
        kind = (
            {"main": "link", "pair": "pair"}[r["kind"]]
            + (" (control)" if r["source"] == "negative_control" else "")
            + (" (chosen)" if "chosen" in r["source"] else "")
        )
        un = (r["checks"].get("unseen_rows") or {}).get("odds_ratio")
        L.append(
            f"| {r['grade']} | {name} | {kind} | {r.get('direction', '')} | {_fmt_or(un)} | {_fmt_or(r.get('odds_ratio'))} | "
            f"{_fmt_or(th.get('odds_ratio_adjusted'))} | {th.get('e_value', '') or ''} | {r['exit']} | {r['why']} |"
        )
    if res.get("trial_design_source"):
        L += [
            "",
            "## Planned randomized comparisons",
            "",
            f"Design source: {res['trial_design_source']}.",
            "Each comparison uses all participants in its allocated arm and control group, with adjustment for "
            "the declared baseline covariates and other allocated factors. Holm correction covers all planned "
            "comparisons. The two partitions are checked for direction only.",
            "",
            "| Factor | Arm | Control | Adjusted OR (95% CI) | Holm p | Supported |",
            "|---|---|---|---|---|---|",
        ]
        for r in res["findings"]:
            if r["source"] != "randomized_trial":
                continue
            for test in r["checks"]["planned_trial"]["comparisons"]:
                ratio = "-"
                if test["log_odds_ratio"] is not None:
                    ratio = _fmt_or(_or(test["log_odds_ratio"], test["standard_error"]))
                passed = "Yes" if test["pass"] else "No"
                L.append(
                    f"| {r['finding']} | {test['arm']} | {test['control']} | {ratio} | {test['p_holm']:.4g} | {passed} |"
                )
    pc = res.get("prediction_check")
    if pc:
        L += [
            "",
            "## Prediction check (calibration on held-back rows)",
            "",
            "| Model | AUC | Average gap, points | Slope | Pass |",
            "|---|---|---|---|---|",
        ]
        for k, v in pc.items():
            if isinstance(v, dict) and "auc" in v:
                L.append(
                    f"| {k} | {v['auc']:.3f} | {v['calibration_error_points']} | {v['calibration_slope']} | "
                    f"{'Pass' if v['pass'] else ('Fail' if v['calibration_slope'] is not None else 'too few rows')} |"
                )
        if "group_prediction" in pc:
            g = pc["group_prediction"]
            L += [
                "",
                "Group prediction, weighted error in points: "
                + ", ".join(f"{k} {v}" for k, v in g["weighted_error_points"].items())
                + f". Chance alone would give about {g['noise_floor_points']}. "
                + f"Use in the brief: {g['use_in_brief']}.",
                "",
                pc["rule"],
            ]
    L += ["", res["note"]]
    path.write_text("\n".join(L) + "\n")


# ---------------------------------------------------------------- command line

read_table = common.read_table


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", type=Path)
    ap.add_argument("--outcome", required=True)
    ap.add_argument("--ml", type=Path, help="findings file from the ML explorer (part 2)")
    ap.add_argument("--pairs", default="", help="pairs chosen on purpose, a:b,c:d")
    ap.add_argument("--adjust", default="", help="third factors to adjust for, comma separated")
    ap.add_argument("--no-dowhy", action="store_true")
    ap.add_argument("--trial-design", type=Path, help="JSON protocol for prespecified randomized comparisons")
    ap.add_argument(
        "--patient",
        default=None,
        help="patient number column: keeps one patient's stays together in "
        "every split and in the error bars; never tested, never written "
        "out (default: the explorer's)",
    )
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    ml = json.loads(a.ml.read_text()) if a.ml else None
    pairs = [tuple(p.split(":")) for p in a.pairs.split(",") if p]
    adjust = [c for c in a.adjust.split(",") if c] or None
    trial_design = json.loads(a.trial_design.read_text()) if a.trial_design else None
    res = judge(
        read_table(a.csv),
        a.outcome,
        ml,
        pairs,
        adjust,
        use_dowhy=not a.no_dowhy,
        patient=a.patient,
        trial_design=trial_design,
    )
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "judge_findings.json").write_text(json.dumps(res, indent=1))
    write_report(res, a.out / "report.md")
    print(f"{res['rows']:,} rows, {len(res['findings'])} findings, {res['tests_in_family']} tests, {res['seconds']} s")
    print("grades", res["grade_counts"])
    if res["split_by_patient"]:
        print(f"split by patient: {res['patients']:,} patients, every stay of a patient on one side")
    for c in res["repeated_id_columns"]:
        print(
            f"WARNING: {c} looks like a patient number that repeats. This run treated every row as a different "
            f"patient. If one patient can have several rows, run again with --patient {c}.",
            file=sys.stderr,
        )
    for r in res["findings"]:
        print(f"  {r['grade']}  {r['finding']:<45} exit: {r['exit']}")
    if res["dowhy_errors"]:
        # a refuter that crashed counts as a failed check, so the grades above may be too low: say so, loudly
        print(
            f"ERROR: the DoWhy check crashed for {len(res['dowhy_errors'])} finding(s); their grades cannot be "
            f"trusted until it runs:",
            file=sys.stderr,
        )
        for e in res["dowhy_errors"]:
            print("  " + e, file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
