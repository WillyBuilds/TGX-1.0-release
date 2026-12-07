"""TGX against the Q-Finder rules, on the same tables.

  python paper/qfinder_compare.py collect    # the Q-Finder rules on the 6 outside-check splits and the attack tables
  python paper/qfinder_compare.py report     # writes reports/paper/qfinder_compare.json and qfinder_compare.md

Q-Finder (Esnault et al. 2020, Frontiers in Artificial Intelligence, doi:10.3389/frai.2020.559927) is the closest
published method: it searches a clinical table with no starting question, ranks every subgroup by a ladder of
credibility rules, and tests the top 10 on later data. Its code is not public (none is named in the paper), so
THIS IS A REBUILD OF ITS RULES FROM THE PAPER, NOT THE AUTHORS' SOFTWARE. Every place where the rebuild is not
the paper is listed in rule 8. TGX 1.0 is not changed or re-tuned here (first run on 18 Nov; run again with the rules untouched).

THE RULES, WRITTEN BEFORE ANY RESULT WAS SEEN (19 Nov 2026). They are not to be changed after a run.

1. The tables. (a) The 6 splits of paper/outside_check.py, with the same inside and outside rows.
   (b) The made-up attack tables of tests/hidden_kit/attack_kit.py (17 counted, 1 known limit shown apart), each
   cut once at random 70 / 30 (seed 7) into Q-Finder's discovery and test rows.
   The rebuild gets the table as a usual user would hand it over: no TGX cleaning. It gets the same columns TGX
   may use, minus the outcome, the patient column, the split column, and columns that are an ID.

2. Basic patterns (paper, 2.2). A number column with more than 10 values is cut into 10 equal-frequency bins;
   each cut gives "column <= cut" and "column >= cut". Any other column gives "column = value" for each value.
   A missing value is in no pattern.

3. Subgroups. Every basic pattern, and every pair of basic patterns from two different columns.

4. The target. The paper looks for subgroups where one target is more likely. Here both are run: the outcome,
   and the absence of the outcome (so a protective subgroup can be found, as TGX can). Top 10 for each.

5. The seven credibility rules, with the paper's default thresholds for prognostic factors (2.3.1, 3.3.1):
     1 coverage at least 10% of the rows
     2 odds ratio at least 1.2
     3 each basic pattern adds at least 0.2 to the odds ratio, and the largest addition is at most 5 times
       the smallest (a single pattern: its addition is the odds ratio minus 1)
     4 p < 0.05 (logistic model, the subgroup alone)
     5 odds ratio at least 1.2 after adjusting for confounders
     6 p < 0.05 after adjusting for confounders
     7 that p still < 0.05 after Bonferroni correction over every subgroup generated
   The rank of a subgroup is the paper's ladder (2.3.2): rank 1 needs rule 1, rank 2 also rule 2, rank 3 also
   rule 3, rank 4 also rule 4, rank 5 is rank 3 or 4 plus rule 5, rank 6 also rule 6, rank 7 also rule 7.
   Confounders: the paper names them by hand. Here they are named by the same fixed rule TGX uses for its
   "basics": the columns called age, sex, gender or race, when the table has them.

6. Top 10 (2.4). Subgroups are sorted by rank (highest first), then by the adjusted p (smallest first). They
   are taken in that order, skipping any subgroup that is redundant with one already taken. Two basic patterns
   are redundant when they are about the same column and, for a number column, cut the same way (<= or >=).
   Two subgroups are redundant when as many of their patterns are redundant as the smaller subgroup has.

7. What is compared.
   (a) On the 6 splits: the share of the top 10 that REPEATS on the outside rows, with the very definition of
       paper/outside_check.py (same direction, one-sided p < 0.05, the subgroup against everyone else, no
       adjustment; fewer than 10 with or 10 without the outcome on either side is "could not be tested").
       Reported for all top-10 subgroups and for those of rank 7, next to TGX grade A and TGX Act.
       Also reported: Q-Finder's own test (2.6): adjusted odds ratio at least 1.2 and adjusted p < 0.05 after
       Benjamini-Hochberg over the top 10, on the outside rows.
   (b) On the attack tables: the number of tables where a wrong item (as the attack kit defines it) is
       "trusted". For Q-Finder "trusted" is: in the top 10 AND passes Q-Finder's own test on its test rows
       (the paper's "highly credible"). Also shown: wrong item anywhere in the top 10. Next to TGX grade A or B,
       TGX Act, p < 0.05 and corrected p, from reports/paper/evidence.json.
   Whatever the numbers are, they are reported.

8. Where this rebuild is not the paper. (i) Subgroups of up to 2 patterns, not 3 (the paper's setting), to keep
   the run short; (ii) the top-10 step is the plain greedy rule above, not the paper's Algorithm 3 with its
   effect-size swap step; (iii) confounders are named by rule, not by a clinician; (iv) no clinician reviews
   the top 10 (the paper allows it); (v) the paper's own software may differ in details the paper does not give.
   So a result here is about "the Q-Finder rules as published", and must be worded that way.

9. Added on 19 Nov 2026, in the last pass, before its run. The same rebuild, unchanged, on the 15 trick tables
   of tests/hidden_kit/outside (written without knowledge of the engine), each cut once 70 / 30 as in rule 1b.
   A table counts as "fooled" when a column its author named as wrong is in a highly credible subgroup (top 10
   and passes Q-Finder's own test). An obvious driver counts as "missed" when it is in no highly credible
   subgroup. Shown next to the other methods, from reports/paper/outside_tricks.json.
   Rules 1 to 8 had been run before this rule was written, and the results of TGX and of the other methods on
   these 15 tables were already known. Only the Q-Finder result on them was not.

Totals only: no row is written. Made-up data stays in the hidden kit and the cache.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
for p in ("engine", "datasets", "tests/hidden_kit", "paper"):
    sys.path.insert(0, str(ROOT / p))

import common  # noqa: E402
import open_sets  # noqa: E402
import outside_check as oc  # noqa: E402

CACHE = open_sets.CACHE / "_paper" / "qfinder"
OUT = ROOT / "reports/paper"
SEED = 7
BINS = 10
COVERAGE, EFFECT, CONTRIB, RATIO, ALPHA, TOP_K = 0.10, 1.2, 0.2, 5.0, 0.05, 10
CONFOUNDERS = {"age", "sex", "gender", "race"}
MIN_CELL = oc.MIN_CELL


# ------------------------------------------------------------------------------------------- basic patterns


def patterns(df: pd.DataFrame, cols: list[str]) -> list[dict]:
    """Rule 2, made on the discovery rows. Each pattern: column, selector (<=, >=, =), value."""
    out = []
    for c in cols:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s) and s.nunique(dropna=True) > BINS:
            cuts = np.unique(np.quantile(s.dropna().astype(float), np.arange(1, BINS) / BINS))
            for v in cuts:
                out += [{"column": c, "sel": "<=", "value": float(v)}, {"column": c, "sel": ">=", "value": float(v)}]
        else:
            for v in sorted(s.dropna().unique(), key=str):
                out.append({"column": c, "sel": "=", "value": v.item() if hasattr(v, "item") else v})
    return out


def mask(df: pd.DataFrame, pat: dict) -> np.ndarray:
    s = df[pat["column"]]
    if pat["sel"] == "=":
        return (s == pat["value"]).fillna(False).to_numpy(bool)
    v = pd.to_numeric(s, errors="coerce").to_numpy(float)
    with np.errstate(invalid="ignore"):
        return (v <= pat["value"]) if pat["sel"] == "<=" else (v >= pat["value"])


def name(pats: list[dict]) -> str:
    return " AND ".join(
        f"{p['column']} {p['sel']} {p['value']:g}" if p["sel"] != "=" else f"{p['column']} = {p['value']}" for p in pats
    )


# ---------------------------------------------------------------------------------------------- the models


def logit(y: np.ndarray, X: np.ndarray) -> tuple[float, float]:
    """Logistic model by Newton steps. Returns (coefficient, standard error) of the first column of X."""
    X = np.column_stack([X, np.ones(len(y))])
    b = np.zeros(X.shape[1])
    for _ in range(30):
        mu = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        w = mu * (1 - mu)
        H = X.T @ (X * w[:, None]) + 1e-8 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, X.T @ (y - mu))
        except np.linalg.LinAlgError:
            return np.nan, np.nan
        b += step
        if np.abs(step).max() < 1e-8:
            break
    try:
        se = math.sqrt(np.linalg.inv(H)[0, 0])
    except (np.linalg.LinAlgError, ValueError):
        return np.nan, np.nan
    return float(b[0]), se


def confounder_matrix(df: pd.DataFrame, cols: list[str]) -> dict[str, np.ndarray]:
    """One block of model columns per confounder: a number is centred (missing = middle), a group is 0/1 columns."""
    out = {}
    for c in cols:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 2:
            v = s.astype(float).fillna(s.median())
            out[c] = ((v - v.mean()) / (v.std() or 1.0)).to_numpy()[:, None]
        else:
            d = pd.get_dummies(s.astype(object).where(s.notna(), "missing").astype(str), drop_first=True)
            d = d.loc[:, d.sum() >= MIN_CELL]
            out[c] = d.to_numpy(float)
    return out


def adjusted(y: np.ndarray, m: np.ndarray, conf: dict[str, np.ndarray], used: set[str]) -> tuple[float, float]:
    blocks = [m.astype(float)[:, None]] + [X for c, X in conf.items() if c not in used and X.shape[1]]
    return logit(y, np.column_stack(blocks))


def crude(y: np.ndarray, m: np.ndarray) -> tuple[float, float] | None:
    """(log odds ratio, standard error) of the subgroup against everyone else; None when a cell is under 10."""
    cells = np.array([y[m].sum(), (1 - y[m]).sum(), y[~m].sum(), (1 - y[~m]).sum()], float)
    if cells.min() < MIN_CELL:
        return None
    return float(np.log(cells[0] * cells[3] / (cells[1] * cells[2]))), float(np.sqrt((1 / cells).sum()))


# ------------------------------------------------------------------------------------------ rules 3 to 6


def discover(df: pd.DataFrame, y: np.ndarray, cols: list[str]) -> dict:
    """The Q-Finder rules on the discovery rows, for one target `y` (0/1). Returns the top 10 and the counts."""
    pats = patterns(df, cols)
    P = np.column_stack([mask(df, p) for p in pats]).astype(np.float32)
    n, m = P.shape
    col_of = np.array([cols.index(p["column"]) for p in pats])
    n1 = float(y.sum())

    def odds(cnt, ev):
        a, b, c, d = ev, cnt - ev, n1 - ev, (n - cnt) - (n1 - ev)
        with np.errstate(divide="ignore", invalid="ignore"):
            return (a * d) / (b * c), np.minimum(np.minimum(a, b), np.minimum(c, d))

    cnt1, ev1 = P.sum(0).astype(float), (P * y[:, None]).sum(0).astype(float)
    or1, _ = odds(cnt1, ev1)
    cnt2 = (P.T @ P).astype(float)
    ev2 = ((P * y[:, None].astype(np.float32)).T @ P).astype(float)
    or2, _ = odds(cnt2, ev2)

    cands = []  # (patterns, odds ratio), rules 1 to 3 passed
    generated = int((cnt1 > 0).sum())
    for i in range(m):
        if cnt1[i] / n >= COVERAGE and np.isfinite(or1[i]) and or1[i] >= EFFECT:
            cands.append(((i,), float(or1[i])))
    iu, ju = np.triu_indices(m, 1)
    pair = col_of[iu] != col_of[ju]
    iu, ju = iu[pair], ju[pair]
    c2, o2 = cnt2[iu, ju], or2[iu, ju]
    generated += int((c2 > 0).sum())
    with np.errstate(invalid="ignore"):
        ca, cb = o2 - or1[ju], o2 - or1[iu]  # what pattern i adds, what pattern j adds
        ok = (
            (c2 / n >= COVERAGE)
            & np.isfinite(o2)
            & (o2 >= EFFECT)
            & (ca >= CONTRIB)
            & (cb >= CONTRIB)
            & (np.maximum(ca, cb) <= RATIO * np.minimum(ca, cb))
        )
    for k in np.flatnonzero(ok):
        cands.append(((int(iu[k]), int(ju[k])), float(o2[k])))

    conf = confounder_matrix(df, [c for c in df.columns if c.lower() in CONFOUNDERS])
    rows = []
    for idx, o in cands:
        mk = P[:, idx[0]] > 0 if len(idx) == 1 else (P[:, idx[0]] > 0) & (P[:, idx[1]] > 0)
        cr = crude(y, mk)
        p4 = float(2 * stats.norm.sf(abs(cr[0] / cr[1]))) if cr else np.nan
        b, se = adjusted(y, mk, conf, {pats[i]["column"] for i in idx})
        or_adj = float(np.exp(b)) if np.isfinite(b) else np.nan
        p6 = float(2 * stats.norm.sf(abs(b / se))) if np.isfinite(b) and se > 0 else np.nan
        rank = 4 if (np.isfinite(p4) and p4 < ALPHA) else 3
        if np.isfinite(or_adj) and or_adj >= EFFECT:
            rank = 5
            if np.isfinite(p6) and p6 < ALPHA:
                rank = 6
                if p6 * generated < ALPHA:
                    rank = 7
        rows.append(
            {
                "patterns": [pats[i] for i in idx],
                "rank": rank,
                "odds_ratio": round(o, 3),
                "odds_ratio_adjusted": round(or_adj, 3) if np.isfinite(or_adj) else None,
                "p_adjusted": p6 if np.isfinite(p6) else None,
                "coverage": round(float(mk.mean()), 3),
            }
        )
    rows.sort(key=lambda r: (-r["rank"], r["p_adjusted"] if r["p_adjusted"] is not None else 2.0, -r["odds_ratio"]))

    def redundant(a, b):
        same = sum(
            any(
                x["column"] == z["column"] and (x["sel"] == z["sel"]) and (x["sel"] != "=" or x["value"] == z["value"])
                for z in b
            )
            for x in a
        )
        return same >= min(len(a), len(b))

    top = []
    for r in rows:
        if len(top) == TOP_K:
            break
        if not any(redundant(r["patterns"], t["patterns"]) for t in top):
            top.append(r)
    return {
        "patterns": m,
        "generated": generated,
        "passed_rules_1_to_3": len(cands),
        "by_rank": {str(k): sum(r["rank"] == k for r in rows) for k in range(3, 8)},
        "top": top,
        "confounders": list(conf),
    }


def test(top: list[dict], df_in: pd.DataFrame, df_out: pd.DataFrame, y_out: np.ndarray) -> None:
    """Rule 7a on the outside (or test) rows, written into each top subgroup."""
    conf = confounder_matrix(
        pd.concat([df_in, df_out], ignore_index=True), [c for c in df_in.columns if c.lower() in CONFOUNDERS]
    )
    conf = {c: X[len(df_in) :] for c, X in conf.items()}
    ps = []
    for r in top:
        mk = np.logical_and.reduce([mask(df_out, p) for p in r["patterns"]])
        cr = crude(y_out, mk)
        r["name"] = name(r["patterns"])
        r["tested"] = cr is not None
        if cr is None:
            ps.append(np.nan)
            continue
        p1 = float(stats.norm.sf(cr[0] / cr[1]))
        b, se = adjusted(y_out, mk, conf, {p["column"] for p in r["patterns"]})
        r |= {
            "same_direction": bool(cr[0] > 0),
            "repeats": bool(cr[0] > 0 and p1 < oc.OUTSIDE_P),
            "odds_ratio_outside": round(float(np.exp(cr[0])), 3),
            "p_one_sided_outside": round(p1, 6),
            "odds_ratio_adjusted_outside": round(float(np.exp(b)), 3) if np.isfinite(b) else None,
        }
        ps.append(float(2 * stats.norm.sf(abs(b / se))) if np.isfinite(b) and se > 0 else np.nan)
    ps = np.array(ps, float)
    okp = np.isfinite(ps)
    q = np.full(len(ps), np.nan)
    if okp.any():
        order = np.argsort(ps[okp])
        k = okp.sum()
        adj = np.minimum.accumulate((ps[okp][order] * k / np.arange(1, k + 1))[::-1])[::-1]
        tmp = np.empty(k)
        tmp[order] = np.minimum(adj, 1)
        q[okp] = tmp
    for r, qq in zip(top, q):
        if r["tested"]:
            oa = r["odds_ratio_adjusted_outside"]
            r["own_test"] = bool(oa is not None and oa >= EFFECT and np.isfinite(qq) and qq < ALPHA)
        for pth in r["patterns"]:
            pth["value"] = pth["value"] if isinstance(pth["value"], (int, float, str, bool)) else str(pth["value"])


def columns(df: pd.DataFrame, outcome: str, drop: set[str]) -> list[str]:
    return [
        c
        for c in df.columns
        if c != outcome and c not in drop and df[c].nunique(dropna=True) > 1 and not common.id_like(c, df[c])
    ]


def run_table(df_in: pd.DataFrame, df_out: pd.DataFrame, outcome: str, drop: set[str]) -> dict:
    cols = columns(df_in, outcome, drop)
    res = {"rows_discovery": int(len(df_in)), "rows_test": int(len(df_out)), "columns": len(cols), "targets": {}}
    for target, flip in (("outcome", False), ("no outcome", True)):
        y_in = df_in[outcome].to_numpy(int)
        y_out = df_out[outcome].to_numpy(int)
        if flip:
            y_in, y_out = 1 - y_in, 1 - y_out
        d = discover(df_in, y_in, cols)
        test(d["top"], df_in, df_out, y_out)
        for r in d["top"]:
            r["target"] = target
        res["targets"][target] = d
    return res


# ---------------------------------------------------------------------------------------------------- collect


def collect(only: list[str] | None = None) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for sname, kind in oc.RUNS:
        tag = f"{sname}_{kind}"
        f = CACHE / f"split_{tag}.json"
        if f.exists() or (only and tag not in only):
            continue
        s = open_sets.SETS[sname]
        table = open_sets.CACHE / sname / "table.csv"
        if not table.exists():
            open_sets.build(sname)
        df = common.read_table(table)
        m, col, _ = oc.split(sname, kind, df)
        drop = {col} | ({s["patient"]} if s.get("patient") else set())
        res = run_table(df[m].reset_index(drop=True), df[~m].reset_index(drop=True), s["outcome"], drop)
        f.write_text(json.dumps(res | {"run": tag}, indent=1, default=str))
        print(tag, {t: (d["generated"], d["by_rank"]) for t, d in res["targets"].items()}, flush=True)
    import attack_kit

    for aname, a in attack_kit.ATTACKS.items():
        f = CACHE / f"attack_{aname}.json"
        if f.exists() or (only and aname not in only):
            continue
        df = a["build"]().reset_index(drop=True)
        inside = np.random.default_rng(SEED).random(len(df)) < oc.INSIDE
        patient = a["options"].get("patient")
        res = run_table(
            df[inside].reset_index(drop=True),
            df[~inside].reset_index(drop=True),
            attack_kit.OUTCOME,
            {patient} if patient else set(),
        )
        f.write_text(json.dumps(res | {"attack": aname}, indent=1, default=str))
        print(aname, {t: d["by_rank"] for t, d in res["targets"].items()}, flush=True)
    sys.path.insert(0, str(ROOT / "tests/hidden_kit/outside"))
    import outside_kit

    for tname, a in outside_kit.TABLES.items():  # rule 9
        f = CACHE / f"tricks_{tname}.json"
        if f.exists() or (only and tname not in only):
            continue
        df = a["build"]().reset_index(drop=True)
        inside = np.random.default_rng(SEED).random(len(df)) < oc.INSIDE
        res = run_table(
            df[inside].reset_index(drop=True),
            df[~inside].reset_index(drop=True),
            "outcome",
            {a["patient"]} if a.get("patient") else set(),
        )
        f.write_text(json.dumps(res | {"table": tname}, indent=1, default=str))
        print(tname, {t: d["by_rank"] for t, d in res["targets"].items()}, flush=True)


# ----------------------------------------------------------------------------------------------------- report


def _share(k: int, n: int) -> str:
    if not n:
        return "none tested"
    lo, hi = oc.wilson(k, n)
    return f"{k} of {n} ({100 * k / n:.0f}%, {100 * lo:.0f} to {100 * hi:.0f})"


def report() -> None:
    import attack_kit
    import evidence

    splits = [json.loads((CACHE / f"split_{s}_{k}.json").read_text()) for s, k in oc.RUNS]
    tgx = json.loads((OUT / "outside_check.json").read_text())
    ev = json.loads((OUT / "evidence.json").read_text())
    res = {
        "made": "paper/qfinder_compare.py",
        "rules": "THE RULES" + __doc__.split("THE RULES")[1].rstrip(),
        "splits": [],
        "attacks": [],
    }

    tops = [(s["run"], r) for s in splits for d in s["targets"].values() for r in d["top"]]

    def tally(sel):
        t = [r for _, r in tops if sel(r) and r["tested"]]
        return {
            "selected": sum(sel(r) for _, r in tops),
            "tested": len(t),
            "repeats": sum(r["repeats"] for r in t),
            "own_test": sum(r["own_test"] for r in t),
        }

    res["pooled"] = {
        "top 10": tally(lambda r: True),
        "top 10, rank 7": tally(lambda r: r["rank"] == 7),
        "top 10, below rank 7": tally(lambda r: r["rank"] < 7),
    }
    for s in splits:
        rs = [r for d in s["targets"].values() for r in d["top"]]
        t = [r for r in rs if r["tested"]]
        res["splits"].append(
            {
                "run": s["run"],
                "columns": s["columns"],
                "generated": sum(d["generated"] for d in s["targets"].values()),
                "rank_7_before_top_10": sum(d["by_rank"]["7"] for d in s["targets"].values()),
                "top": len(rs),
                "tested": len(t),
                "repeats": sum(r["repeats"] for r in t),
                "own_test": sum(r["own_test"] for r in t),
                "columns_in_top": sorted({p["column"] for r in rs for p in r["patterns"]}),
                "subgroups": [
                    {
                        k: r.get(k)
                        for k in (
                            "target",
                            "name",
                            "rank",
                            "odds_ratio",
                            "odds_ratio_outside",
                            "tested",
                            "repeats",
                            "own_test",
                        )
                    }
                    for r in rs
                ],
            }
        )

    def as_findings(rs, sel):
        return list(dict.fromkeys(" x ".join(p["column"] for p in r["patterns"]) for r in rs if sel(r)))

    for aname, a in attack_kit.ATTACKS.items():
        d = json.loads((CACHE / f"attack_{aname}.json").read_text())
        rs = [r for t in d["targets"].values() for r in t["top"]]
        top = evidence.attack_wrong(a, as_findings(rs, lambda r: True), as_findings(rs, lambda r: True))
        cred = evidence.attack_wrong(
            a,
            as_findings(rs, lambda r: r["tested"] and r["own_test"]),
            as_findings(rs, lambda r: r["tested"] and r["own_test"]),
        )
        res["attacks"].append(
            {
                "attack": aname,
                "known_limit": a["known_limit"],
                "what": a["what"],
                "top": len(rs),
                "highly_credible": sum(r["tested"] and r["own_test"] for r in rs),
                "wrong_in_top": top["trusted"],
                "wrong_highly_credible": cred["trusted"],
                "missed_in_highly_credible": cred["missed"],
            }
        )
    counted = [r for r in res["attacks"] if not r["known_limit"]]
    res["attack_totals"] = {
        "tables": len(counted),
        "wrong_in_top": sum(bool(r["wrong_in_top"]) for r in counted),
        "wrong_highly_credible": sum(bool(r["wrong_highly_credible"]) for r in counted),
        "true_driver_missed": sum(bool(r["missed_in_highly_credible"]) for r in counted),
    }
    sys.path.insert(0, str(ROOT / "tests/hidden_kit/outside"))
    import outside_kit

    res["tricks"] = []
    for tname, a in outside_kit.TABLES.items():  # rule 9
        f = CACHE / f"tricks_{tname}.json"
        if not f.exists():
            continue
        rs = [r for t in json.loads(f.read_text())["targets"].values() for r in t["top"]]
        used = {p["column"] for r in rs if r["tested"] and r["own_test"] for p in r["patterns"]}
        res["tricks"].append(
            {
                "table": tname,
                "highly_credible": sum(r["tested"] and r["own_test"] for r in rs),
                "top": len(rs),
                "wrong": bool(a["wrong"]),
                "must_find": bool(a["must_find"]),
                "wrong_highly_credible": [c for c in a["wrong"] if c in used],
                "driver_missed": [c for c in a["must_find"] if c not in used],
            }
        )
    K = res["tricks"]
    res["tricks_totals"] = {
        "tables": len(K),
        "trap_tables": sum(r["wrong"] for r in K),
        "fooled": sum(bool(r["wrong_highly_credible"]) for r in K),
        "miss_tables": sum(r["must_find"] for r in K),
        "driver_missed": sum(bool(r["driver_missed"]) for r in K),
    }
    (OUT / "qfinder_compare.json").write_text(json.dumps(res, indent=1, allow_nan=False, default=str))

    P, T = res["pooled"], tgx["pooled"]

    def tg(k):
        return _share(T[k]["repeats"]["k"], T[k]["repeats"]["n"])

    L = [
        "# TGX against the Q-Finder rules",
        "",
        "Made by `paper/qfinder_compare.py`. **The Q-Finder side is a rebuild of its published rules (Esnault et "
        "al. 2020), not the authors' software, which is not public.** Where the rebuild is not the paper is "
        "listed in rule 8 below. The rules were written and committed before any result was seen. TGX 1.0 is "
        "not changed here. Totals only.",
        "",
        "## 1. Do the trusted findings repeat on patients never seen?",
        "",
        'Same 6 splits, same outside rows and same definition of "repeats" as `outside_check.md`.',
        "",
        "| Method | What it trusts | Selected | Tested | **Repeats** (count, %, 95% interval) |",
        "|---|---|---|---|---|",
        f"| TGX | Act list | {T['Act']['findings']} | {T['Act']['tested']} | **{tg('Act')}** |",
        f"| TGX | Grade A | {T['Grade A']['findings']} | {T['Grade A']['tested']} | **{tg('Grade A')}** |",
        f"| Q-Finder rules | Top 10 per target, top rank (7) | {P['top 10, rank 7']['selected']} | "
        f"{P['top 10, rank 7']['tested']} | **{_share(P['top 10, rank 7']['repeats'], P['top 10, rank 7']['tested'])}** |",
        f"| Q-Finder rules | Top 10 per target, any rank | {P['top 10']['selected']} | {P['top 10']['tested']} | "
        f"**{_share(P['top 10']['repeats'], P['top 10']['tested'])}** |",
        f"| Q-Finder rules | Top 10, below rank 7 | {P['top 10, below rank 7']['selected']} | "
        f"{P['top 10, below rank 7']['tested']} | "
        f"**{_share(P['top 10, below rank 7']['repeats'], P['top 10, below rank 7']['tested'])}** |",
        "",
        f"Q-Finder's own, stricter test (adjusted odds ratio 1.2 or more and corrected p < 0.05 on the outside "
        f"rows): {_share(P['top 10']['own_test'], P['top 10']['tested'])} of its top-10 subgroups pass.",
        "",
        "| Run | Subgroups generated | Top rank (7) before the top-10 step | Top 10 tested | Repeats | Pass Q-Finder's own test | Columns in the top 10 |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in res["splits"]:
        L.append(
            f"| {s['run']} | {s['generated']:,} | {s['rank_7_before_top_10']:,} | {s['tested']} of {s['top']} | "
            f"{s['repeats']} | {s['own_test']} | {len(s['columns_in_top'])} of {s['columns']} |"
        )
    A = res["attack_totals"]
    L += [
        "",
        "## 2. Is a wrong item trusted on the made-up attack tables?",
        "",
        f"{A['tables']} tables built to fool an analysis (one more, a known limit, is left out).",
        "",
        "| Method | Attack tables with a wrong item trusted |",
        "|---|---|",
    ]
    for k, v in _evidence_rows(ev):
        L.append(f"| {k} | {v} |")
    L += [
        f"| Q-Finder rules: in the top 10 | {A['wrong_in_top']} of {A['tables']} |",
        f'| Q-Finder rules: top 10 and passes its own test ("highly credible") | {A["wrong_highly_credible"]} of {A["tables"]} |',
        "",
        f"Tables where a true driver was not among Q-Finder's highly credible subgroups: {A['true_driver_missed']}.",
        "",
        "| Attack table | Q-Finder highly credible | Wrong items among them |",
        "|---|---|---|",
    ]
    for r in res["attacks"]:
        w = ", ".join(r["wrong_highly_credible"][:4]) + (" ..." if len(r["wrong_highly_credible"]) > 4 else "")
        L.append(
            f"| {r['attack']}{' (known limit, not counted)' if r['known_limit'] else ''} | "
            f"{r['highly_credible']} of {r['top']} | {w or 'none'} |"
        )
    kinds = {
        "pure noise with copied rows or repeated stays (anything trusted is wrong)": lambda n: "noise" in n,
        "a leak of the answer": lambda n: n.startswith("leak"),
        "other (a two-pattern subgroup that uses a column the kit says not to act on)": lambda n: (
            "noise" not in n and not n.startswith("leak")
        ),
    }
    L += [
        "",
        "The tables where a wrong item is highly credible for the Q-Finder rules, by kind. The first two "
        "kinds are clear-cut. The third depends on how a two-pattern subgroup is matched to the kit's list "
        "of wrong columns, and is softer:",
        "",
    ]
    L += [
        f"- {sum(bool(r['wrong_highly_credible']) and f(r['attack']) for r in counted)}: {k}" for k, f in kinds.items()
    ]
    if K:
        tr = json.loads((OUT / "outside_tricks.json").read_text())["methods"]
        KT = res["tricks_totals"]
        L += [
            "",
            "## 3. The trick tables written without knowledge of the engine (rule 9)",
            "",
            f"{KT['tables']} made-up tables by an author who never saw the engine. Other rows from "
            "`outside_tricks.md`.",
            "",
            "| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |",
            "|---|---|---|",
        ]
        for m, v in tr.items():
            L.append(
                f"| {m} | {len(v['fooled_on'])} of {v['trap_tables']} | {len(v['driver_missed_on'])} of "
                f"{v['miss_tables']} |"
            )
        L += [
            f'| Q-Finder rules: top 10 and passes its own test ("highly credible") | {KT["fooled"]} of '
            f"{KT['trap_tables']} | {KT['driver_missed']} of {KT['miss_tables']} |",
            "",
            "| Trick table | Q-Finder highly credible | Wrong columns among them | Obvious driver missed |",
            "|---|---|---|---|",
        ]
        for r in K:
            L.append(
                f"| {r['table']} | {r['highly_credible']} of {r['top']} | "
                f"{', '.join(r['wrong_highly_credible']) or 'none'} | "
                f"{', '.join(r['driver_missed']) or ('none' if r['must_find'] else 'not a miss test')} |"
            )
    L += [
        "",
        "## How to read this",
        "",
        "- On repeating (section 1) the two methods are level: the intervals overlap fully. TGX is not better "
        "at finding links that repeat.",
        "- The gap is in section 2: links that repeat and still should not be trusted. Copied rows, repeated "
        "stays of one patient and leaks of the answer are not checked by the published Q-Finder rules.",
        "- This is a comparison with Q-Finder's published rules as rebuilt here, with subgroups of up to 2 "
        "patterns. It is not a verdict on the authors' software.",
        "- The two methods do not trust the same kind of thing: TGX grades one finding per column or pair; "
        "Q-Finder returns 10 subgroups per target, often several cuts of the same few columns.",
        "- The TGX Act list in sections 1 and 2 is that of a single run, without the re-runs on five other "
        "splits that the one-command pipeline adds.",
        "- Section 1 asks only whether a trusted item repeats. Section 2 asks whether a trusted item is one "
        "that should not be trusted even though it repeats (a leak, a missing-value code, a third factor).",
        "",
        "## The rules (written before any result)",
        "",
        "```",
        res["rules"],
        "```",
        "",
    ]
    (OUT / "qfinder_compare.md").write_text("\n".join(L))
    print("\n".join(L[: L.index("## The rules (written before any result)")]))


def _evidence_rows(ev: dict) -> list[tuple[str, str]]:
    """The attack-table counts of the other methods, as reports/paper/evidence.json holds them."""
    out = []
    for k, v in ev["baseline_comparison"].items():
        wrong = v["attacks_wrong_acted"] if k == "TGX Act list" else v["attacks_wrong_trusted"]
        out.append((k, f"{len(wrong)} of {v['attacks']}"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["collect", "report"])
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    collect(a.only) if a.what == "collect" else report()


if __name__ == "__main__":
    main()
