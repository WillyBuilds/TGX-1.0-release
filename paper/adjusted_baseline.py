"""A stronger baseline: one adjusted regression per table. (paper evidence; the engine is not changed)

  python paper/adjusted_baseline.py run       # the new baseline on every table of the paper's tests (cached)
  python paper/adjusted_baseline.py report    # writes reports/paper/adjusted_baseline.json and .md

Why. The baselines so far test one column at a time ("p < 0.05", "corrected") or take the model's top 3. A
reviewer will ask for the analysis a careful analyst would run instead: one regression with every column in it,
so that each column is judged after adjusting for all the others. This file adds that method to every test in
which the other baselines appear. TGX is not run again: its results are read from the existing reports.

THE RULES, WRITTEN BEFORE ANY RESULT OF THIS METHOD WAS SEEN (19 Nov 2026). They are not to be changed after a
run. The results of TGX and of the other baselines on the same tables were already known.

1. The method, "adjusted regression". One logistic regression of the outcome on every usable column of the
   table, all rows, fitted by maximum likelihood (a very weak ridge penalty, C = 10,000, only so that the fit
   also ends when a column separates the outcome completely).
     - Usable columns: the same as for the other baselines (every column except the outcome, the patient column
       and columns that are an ID by the engine's own rule, common.id_like).
     - A number column (numeric, more than 2 different values) enters as one straight-line term: missing values
       are replaced by the column's median, then the column is standardised.
     - Any other column enters as a group column: one 0/1 term per group, the most common group left out as the
       reference. A missing value is its own group. Groups held by fewer than 1% of the rows (and at least 10
       rows) are pooled into one group.
     - No pairs, no curves, no cleaning by the engine (codes such as -1 or 999 stay numbers), and repeated rows
       of one patient are treated as separate rows. This is what the method does when used as is.
2. The test of a column: the likelihood-ratio test of the regression with and without that column's terms.
3. "Trusted": Benjamini-Hochberg q < 0.05 across the columns of that table. This is the result that is
   reported. The count at p < 0.05 without correction is stored next to it and not used for any claim.
4. The tables and the scoring are those of the tests already in the repository, unchanged:
     a. the 17 counted attack tables and the 9 development datasets of paper/evidence.py, where every baseline
        also gets one shuffled copy of every real column in the same model and the same correction;
     b. the same 225 fake columns for every method (paper/evidence.py, like-for-like);
     c. the 16 tables with planted drivers (paper/planted.py), planted again from the same seeds;
     d. the 15 trick tables written without knowledge of the engine (paper/outside_tricks.py);
     e. the 6 splits of paper/outside_check.py: the regression is fitted on the inside rows only, and a finding
        about one column counts as trusted when that column is trusted there.
5. Whatever the numbers are, they are reported, also where this baseline does better than TGX.

Known in advance, and to be said with the result: in test c the made-up outcome follows a logistic model with
straight-line terms, which is this method's own model, so that test favours it. Totals only; no row is written.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper"))
sys.path.insert(0, str(ROOT / "tests/hidden_kit/outside"))
import evidence as ev  # noqa: E402  (sets up the engine paths)
from evidence import common, open_sets  # noqa: E402

CACHE = open_sets.CACHE / "_paper" / "adjusted"
OUT = ROOT / "reports/paper"
NAME = "adjusted regression"
RIDGE_C = 1e4
MIN_SHARE, MIN_ROWS = 0.01, 10
Q = 0.05


# ------------------------------------------------------------------------------------------------- the method


def design(df: pd.DataFrame, outcome: str, skip: set) -> tuple[np.ndarray, np.ndarray, dict[str, list[int]]]:
    """The regression's columns: (X, y, {table column: the positions of its terms in X})."""
    y = pd.to_numeric(df[outcome], errors="coerce")
    keep = y.notna().to_numpy()
    y = y[keep].to_numpy().astype(float)
    parts, terms, at = [], {}, 0
    floor = max(MIN_ROWS, MIN_SHARE * keep.sum())
    for c in df.columns:
        if c in skip or c == outcome:
            continue
        s = df[c][keep]
        if pd.api.types.is_bool_dtype(s):
            s = s.astype(object)
        if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 2:
            x = s.astype(float).replace([np.inf, -np.inf], np.nan)
            x = x.fillna(x.median()).to_numpy()
            sd = x.std()
            if not np.isfinite(sd) or sd == 0:
                continue
            block = ((x - x.mean()) / sd)[:, None]
        else:
            g = s.astype(object).where(s.notna(), "(missing)").astype(str)
            n = g.value_counts()
            g = g.where(g.map(n) >= floor, "(other)")
            levels = g.value_counts()
            if len(levels) < 2:
                continue
            block = np.column_stack([(g == lv).to_numpy().astype(float) for lv in levels.index[1:]])
        parts.append(block)
        terms[str(c)] = list(range(at, at + block.shape[1]))
        at += block.shape[1]
    X = np.column_stack(parts) if parts else np.zeros((len(y), 0))
    return X, y, terms


def _fit(X: np.ndarray, y: np.ndarray, start: np.ndarray | None = None) -> tuple[float, np.ndarray]:
    """Maximum-likelihood logistic fit with the very weak ridge of rule 1: (deviance, coefficients + intercept).
    `start` lets a fit begin from a neighbouring solution, which only saves time."""
    from scipy.optimize import minimize

    n, k = X.shape

    def loss(w):
        z = X @ w[:k] + w[k]
        p = 1 / (1 + np.exp(-np.clip(z, -35, 35)))
        g = np.empty(k + 1)
        g[:k] = (X.T @ (p - y) + w[:k] / RIDGE_C) / n
        g[k] = (p - y).sum() / n
        return (np.sum(np.logaddexp(0, z) - y * z) + 0.5 * w[:k] @ w[:k] / RIDGE_C) / n, g

    w0 = np.zeros(k + 1) if start is None else start
    if start is None:
        w0[k] = np.log(y.mean() / (1 - y.mean()))
    w = minimize(
        loss, w0, jac=True, method="L-BFGS-B", options={"maxiter": 20000, "maxfun": 40000, "ftol": 1e-13, "gtol": 1e-7}
    ).x
    z = X @ w[:k] + w[k]
    return float(-2 * np.sum(y * z - np.logaddexp(0, z))), w


def adjusted_tests(df: pd.DataFrame, outcome: str, skip: set) -> pd.Series:
    """p of each column in one regression with all the others: likelihood-ratio test of leaving it out."""
    X, y, terms = design(df, outcome, skip)
    if len(np.unique(y)) < 2 or not terms:
        return pd.Series(dtype=float)
    full, w = _fit(X, y)
    out = {}
    for c, idx in terms.items():
        rest = np.delete(X, idx, axis=1)
        dev, _ = _fit(rest, y, np.delete(w, idx))
        out[c] = float(stats.chi2.sf(max(0.0, dev - full), len(idx)))
    return pd.Series(out, dtype=float)


def trusted(p: pd.Series) -> list[str]:
    if p.empty:
        return []
    q = pd.Series(ev._bh(p.to_numpy()), index=p.index)
    return list(q.index[q < Q])


def _save(name: str, res: dict) -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / f"{name}.json").write_text(json.dumps(res, indent=1))


def _have(name: str) -> bool:
    return (CACHE / f"{name}.json").exists()


def _skip(df: pd.DataFrame, outcome: str, patient: str | None) -> set:
    skip = {outcome} | ({patient} if patient else set())
    return skip | {c for c in df.columns if c not in skip and common.id_like(c, df[c])}


# -------------------------------------------------------------------------------------------------- the tests


def run_a() -> None:
    """Attack tables and development datasets, with one shuffled copy of every real column (as evidence.baselines)."""
    for t in ev.tables():
        key = f"a_{t['name']}"
        if _have(key):
            continue
        df = common.read_table(t["table"])
        o = t["outcome"]
        real = [c for c in df.columns if c not in _skip(df, o, t["patient"])]
        rng = np.random.default_rng(ev.SEED)
        fake = pd.DataFrame({f"shuffled_{c}": df[c].to_numpy()[rng.permutation(len(df))] for c in real})
        p = adjusted_tests(pd.concat([df[real + [o]], fake], axis=1), o, {o})
        tr = trusted(p)
        is_fake = p.index.str.startswith("shuffled_")
        _save(
            key,
            {
                "name": t["name"],
                "kind": t["kind"],
                "columns": int((~is_fake).sum()),
                "trusted": [c for c in tr if not c.startswith("shuffled_")],
                "fake": sum(c.startswith("shuffled_") for c in tr),
                "fake_n": int(is_fake.sum()),
                "fake_p_under_0_05": int(((p < 0.05) & is_fake).sum()),
            },
        )
        print(f"a {t['name']:<32} columns {int((~is_fake).sum())}", flush=True)


def run_b() -> None:
    """The same 25 fake columns per table that paper/evidence.py (like_for_like) gave to every method."""
    for name in ev.LIKE_SETS:
        key = f"b_{name}"
        if _have(key):
            continue
        if name == "diabetes130":
            path, o, patient = ROOT / "datasets/diabetes130/cohort.csv", "readmit_30d", None
        else:
            s = open_sets.SETS[name]
            path, o, patient = open_sets.CACHE / name / "table.csv", s["outcome"], s.get("patient")
        df = common.read_table(path)
        real = [c for c in df.columns if c not in (o, patient) and not common.id_like(c, df[c])]
        rng = np.random.default_rng(ev.SEED)
        picked = rng.choice(real, size=ev.FAKES_PER_TABLE, replace=len(real) < ev.FAKES_PER_TABLE)
        fakes = {f"extra_{i + 1:02d}": df[c].to_numpy()[rng.permutation(len(df))] for i, c in enumerate(picked)}
        big = pd.concat([df, pd.DataFrame(fakes, index=df.index)], axis=1)
        p = adjusted_tests(
            big,
            o,
            {o} | ({patient} if patient else set()) | {c for c in df.columns if c != o and common.id_like(c, df[c])},
        )
        tr = trusted(p)
        _save(
            key,
            {
                "set": name,
                "fakes": len(fakes),
                "fake_trusted": [c for c in tr if c in fakes],
                "fake_p_under_0_05": [c for c in fakes if p.get(c, 1) < 0.05],
            },
        )
        print(f"b {name:<32} fakes {len(fakes)}", flush=True)


def run_c() -> None:
    """Planted drivers: the tables of paper/planted.py, planted again from the same seeds."""
    import planted

    for name in planted.SETS:
        s = open_sets.SETS[name]
        df = common.read_table(open_sets.CACHE / name / "table.csv")
        patient = s.get("patient")
        for rep in range(planted.REPLICATES):
            key = f"c_{name}_{rep}"
            if _have(key):
                continue
            old = json.loads((planted.CACHE / f"{name}_{rep}.json").read_text())
            big, truth = planted.plant(
                df, s["outcome"], {patient} if patient else set(), seed=1000 + 17 * rep + len(name)
            )
            if set(truth) != set(old["truth"]) or round(float(big[s["outcome"]].mean()), 4) != old["outcome_rate"]:
                raise SystemExit(f"{key}: this is not the table TGX was given")
            p = adjusted_tests(big, s["outcome"], _skip(big, s["outcome"], patient))
            _save(key, {"set": name, "replicate": rep, "trusted": trusted(p)})
            print(f"c {name}_{rep}", flush=True)


def run_d() -> None:
    """The 15 trick tables written without knowledge of the engine."""
    import outside_kit

    for name, a in outside_kit.TABLES.items():
        key = f"d_{name}"
        if _have(key):
            continue
        df = a["build"]()
        p = adjusted_tests(df, "outcome", _skip(df, "outcome", a.get("patient")))
        _save(key, {"table": name, "trusted": trusted(p)})
        print(f"d {name}", flush=True)


def run_e() -> None:
    """Later patients and other sites: the regression on the inside rows of each split of paper/outside_check.py."""
    import outside_check as oc

    for name, kind in oc.RUNS:
        tag = f"{name}_{kind}"
        key = f"e_{tag}"
        if _have(key):
            continue
        s = open_sets.SETS[name]
        df = common.read_table(open_sets.CACHE / name / "table.csv")
        m, _, _ = oc.split(name, kind, df)
        inside = df[m].reset_index(drop=True)
        p = adjusted_tests(inside, s["outcome"], _skip(inside, s["outcome"], s.get("patient")))
        _save(key, {"run": tag, "rows_inside": int(len(inside)), "trusted": trusted(p)})
        print(f"e {tag}", flush=True)


# ------------------------------------------------------------------------------------------------- the report


def _load(prefix: str) -> list[dict]:
    return [json.loads(f.read_text()) for f in sorted(CACHE.glob(f"{prefix}_*.json"))]


def report() -> dict:
    import outside_check as oc
    import outside_kit
    import planted

    res = {"part": "adjusted_regression_baseline", "method": NAME, "q": Q}

    # a. attack tables and development datasets, scored by the scorer of paper/evidence.py
    got = {r["name"]: r for r in _load("a")}
    ts = [t for t in ev.tables() if t["name"] in got]
    s = ev.score(
        ts,
        lambda t: (
            got[t["name"]]["trusted"],
            got[t["name"]]["trusted"],
            got[t["name"]]["fake"],
            got[t["name"]]["fake_n"],
            got[t["name"]]["columns"],
        ),
    )
    share = sorted(x for x in s["share_trusted"] if x is not None)
    res["a"] = {
        "attack_tables": s["attacks"],
        "wrong_item_trusted_on": s["attacks_wrong_trusted"],
        "true_driver_missed_on": s["attacks_driver_missed"],
        "fake_trusted": s["fake_trusted"],
        "fake_checked": s["fake_checked"],
        "nulls_trusted": s["nulls_trusted"],
        "nulls_checked": s["nulls_checked"],
        "real_found": s["real_found"],
        "real_checked": s["real_checked"],
        "median_share_of_columns_trusted": float(np.median(share)) if share else None,
    }

    # b. the same fake columns for every method
    b = _load("b")
    res["b"] = {
        "fake_columns": sum(r["fakes"] for r in b),
        "fake_trusted": sum(len(r["fake_trusted"]) for r in b),
        "fake_p_under_0_05": sum(len(r["fake_p_under_0_05"]) for r in b),
    }

    # c. planted drivers
    found = {k: [0, 0] for k in planted.STRENGTH}
    items = true_items = none_cols = false_cols = 0
    for r in _load("c"):
        old = json.loads((planted.CACHE / f"{r['set']}_{r['replicate']}.json").read_text())
        truth, tr = old["truth"], set(r["trusted"])
        for c, t in truth.items():
            found[t["strength"]][1] += 1
            found[t["strength"]][0] += c in tr
        items += len(tr)
        true_items += sum(c in truth for c in tr)
        nones = [c for c in old["columns"] if c not in truth]
        none_cols += len(nones)
        false_cols += sum(c in tr for c in nones)
    res["c"] = {
        "found": {k: {"found": a, "planted": n} for k, (a, n) in found.items()},
        "items_trusted": items,
        "items_that_involve_a_true_driver": true_items,
        "no_effect_columns": none_cols,
        "no_effect_columns_trusted": false_cols,
    }

    # d. trick tables written without knowledge of the engine
    fooled, missed, traps, miss_tables = [], [], 0, 0
    for r in _load("d"):
        a = outside_kit.TABLES[r["table"]]
        traps += bool(a["wrong"])
        miss_tables += bool(a["must_find"])
        if a["wrong"] and any(c in r["trusted"] for c in a["wrong"]):
            fooled.append(r["table"])
        if a["must_find"] and not all(c in r["trusted"] for c in a["must_find"]):
            missed.append(r["table"])
    res["d"] = {"trap_tables": traps, "fooled_on": fooled, "miss_tables": miss_tables, "driver_missed_on": missed}

    # e. later patients and other sites
    recs = []
    for r in _load("e"):
        run = json.loads((oc.CACHE / r["run"] / "outside.json").read_text())
        recs += [x for x in run["findings"] if x["kind"] == "main" and x["finding"] in r["trusted"]]
    res["e"] = oc.tally(recs)
    return res


def to_markdown(r: dict) -> str:
    old = {
        n: json.loads((OUT / f"{n}.json").read_text())
        for n in ("evidence", "planted", "outside_tricks", "outside_check")
    }
    pct = lambda a, n: "none" if not n else f"{a} of {n} ({100 * a / n:.0f}%)"  # noqa: E731
    a, b, c, d, e = r["a"], r["b"], r["c"], r["d"], r["e"]
    bc = old["evidence"]["baseline_comparison"]
    L = [
        "# A stronger baseline: one adjusted regression per table",
        "",
        "Made by `python paper/adjusted_baseline.py`. The rules are at the top of that file and were committed "
        "before any result was seen. The adjusted regression is one logistic regression with every usable column; "
        "a column is trusted when its likelihood-ratio test has q < 0.05 after Benjamini-Hochberg correction. "
        "The other rows are copied from the existing reports. TGX was not run again.",
        "",
        "## a. Our own attack tables and the development datasets",
        "",
        "| Method | Attack tables with a wrong item trusted | Attack tables where a true driver was missed "
        "| Shuffled (fake) columns trusted | Null results trusted | Paper links found |",
        "|---|---|---|---|---|---|",
    ]
    for m, s in bc.items():
        fake = "not applicable" if not s["fake_checked"] else f"{s['fake_trusted']} of {s['fake_checked']}"
        L.append(
            f"| {m} | {len(s['attacks_wrong_trusted'])} of {s['attacks']} | {len(s['attacks_driver_missed'])} | "
            f"{fake} | {len(s['nulls_trusted'])} of {s['nulls_checked']} | "
            f"{len(s['real_found'])} of {s['real_checked']} |"
        )
    L.append(
        f"| **{NAME}** | {len(a['wrong_item_trusted_on'])} of {a['attack_tables']} | "
        f"{len(a['true_driver_missed_on'])} | {a['fake_trusted']} of {a['fake_checked']} | "
        f"{len(a['nulls_trusted'])} of {a['nulls_checked']} | {len(a['real_found'])} of {a['real_checked']} |"
    )
    L += [
        "",
        f"- **{NAME}**, wrong item trusted on: {', '.join(a['wrong_item_trusted_on']) or 'none'}.",
        f"- **{NAME}**, true driver missed on: {', '.join(a['true_driver_missed_on']) or 'none'}.",
        f"- **{NAME}**, null results trusted: {', '.join(a['nulls_trusted']) or 'none'}; paper links found: "
        f"{', '.join(a['real_found']) or 'none'}.",
        "",
        "## b. The same fake columns for every method",
        "",
        "| Method | Fake columns trusted |",
        "|---|---|",
    ]
    lk = old["evidence"]["like_for_like_fake_columns"]
    for m in ("p < 0.05", "corrected", "top 3 by the model", "TGX grade A or B", "TGX Act list"):
        L.append(f"| {m} | {lk[m]} of {lk['fake_columns']} |")
    L += [
        f"| **{NAME}** | {b['fake_trusted']} of {b['fake_columns']} |",
        "",
        "## c. Planted drivers",
        "",
        "| Method | Strong found | Medium found | Weak found | No-effect columns trusted "
        "| Trusted items that involve a true driver |",
        "|---|---|---|---|---|---|",
    ]

    def row(m, s):
        f = s["found"]
        return (
            f"| {m} | "
            + " | ".join(pct(f[k]["found"], f[k]["planted"]) for k in ("strong", "medium", "weak"))
            + f" | {pct(s['no_effect_columns_trusted'], s['no_effect_columns'])} | "
            f"{pct(s['items_that_involve_a_true_driver'], s['items_trusted'])} |"
        )

    L += [row(m, s) for m, s in old["planted"]["methods"].items()] + [
        row(f"**{NAME}**", c),
        "",
        "The made-up outcome of this test follows a logistic model with straight-line terms. That is the adjusted "
        "regression's own model, so this test favours it.",
        "",
        "## d. Trick tables written without knowledge of the engine",
        "",
        "| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |",
        "|---|---|---|",
    ]
    for m, s in old["outside_tricks"]["methods"].items():
        L.append(
            f"| {m} | {len(s['fooled_on'])} of {s['trap_tables']} | {len(s['driver_missed_on'])} of "
            f"{s['miss_tables']} |"
        )
    L += [
        f"| **{NAME}** | {len(d['fooled_on'])} of {d['trap_tables']} | {len(d['driver_missed_on'])} of "
        f"{d['miss_tables']} |",
        "",
        f"- **{NAME}**, fooled on: {', '.join(d['fooled_on']) or 'none'}.",
        f"- **{NAME}**, obvious driver missed on: {', '.join(d['driver_missed_on']) or 'none'}.",
        "",
        "## e. Later patients and other sites",
        "",
        "Share of trusted single-column findings that repeat on the outside rows (count, %, 95% interval).",
        "",
        "| Method | Tested | **Repeats** |",
        "|---|---|---|",
    ]

    def cell(t):
        x = t["repeats"]
        if not x["n"]:
            return "none"
        import outside_check as oc

        lo, hi = oc.wilson(x["k"], x["n"])  # from k and n: the stored values are already rounded
        return f"{x['k']} of {x['n']} ({100 * x['k'] / x['n']:.0f}%, {100 * lo:.0f} to {100 * hi:.0f})"

    pooled = old["outside_check"]["pooled"]
    for m in ("Grade A", "Act", "p < 0.05", "corrected p (q < 0.05)", "explorer's top 3"):
        L.append(f"| {m} | {pooled[m]['tested']} | {cell(pooled[m])} |")
    L += [
        f"| **{NAME}** | {e['tested']} | {cell(e)} |",
        "",
        "The TGX rows and the first three comparison rows include pairs; the adjusted regression has no pairs, so "
        "its row holds single-column findings only.",
        "",
        "Limits: the regression ignores that several rows can belong to one patient, has no pairs and no curves, "
        "and gets the table as it is (no cleaning by the engine). Links, never proven causes.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["run", "report"])
    ap.add_argument("--only", default="abcde", help="which tests to run, for example 'cd'")
    args = ap.parse_args()
    if args.step == "run":
        for k, f in (("a", run_a), ("b", run_b), ("c", run_c), ("d", run_d), ("e", run_e)):
            if k in args.only:
                f()
    else:
        r = report()
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "adjusted_baseline.json").write_text(json.dumps(r, indent=1))
        (OUT / "adjusted_baseline.md").write_text(to_markdown(r))
        print(to_markdown(r))
