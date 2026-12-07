"""The outside check: how often does each grade repeat on patients the engine never saw?

  python paper/outside_check.py collect    # grades on the inside rows, then tests on the outside rows (about 20 minutes)
  python paper/outside_check.py report     # writes reports/paper/outside_check.json and outside_check.md

TGX 1.0 (first run on the state of 18 Nov, run again on 19 and 20 Nov with the rules below untouched). The engine is not changed and not re-tuned here: this is a test of it, not a part of it.

THE RULES, WRITTEN BEFORE ANY RESULT WAS SEEN (19 Nov 2026). They are not to be changed after a run.

1. The tables. Every open set of datasets/open_sets.py that has a real date, or a real site, is used:
     time: ist (month of randomisation), crash2 (date of randomisation), rhc (date of admission)
     site: ist (country), china_diabetes (site), maternity_ke_ug (facility)
   icu2012 is left out: its sets a and b are a random cut of the same hospitals, not another place.
   The other sets have no date and no site.

2. The split.
     time: the rows are put in date order. The inside rows are the earliest 70%; every row with the same date as
           the last of them goes inside too, so no date sits on both sides. The outside rows are all later rows.
     site: the sites are put in name order, shuffled once with seed 7, and added to the inside one by one until
           the inside holds at least 70% of the rows. The outside rows are every other site.

3. The grades are fixed first. The whole engine (explorer, Judge, Decision) runs on the inside rows only, with
   the same call the scorecard uses. Its grades and its Act / Watch / Ignore list are saved before the outside
   rows are opened. Each side is cleaned on its own by the engine's cleaning (engine/common.py).

4. The outside test, the same for every finding whatever its grade. The link is measured on the outside rows
   with the Judge's own plain measurement (no adjustment): for a group, that group against everyone else with a
   value; for a number column, the column itself; for a pair, the pair term the Judge named. The group, the pair
   term and the direction are the ones fixed on the inside rows.
     "same direction"  the link points the same way on the outside rows.
     "REPEATS"         same direction, and one-sided p < 0.05 on the outside rows. THIS IS THE MAIN RESULT.
     "repeats and is big enough"  repeats, and the odds ratio on the outside rows is 1.3 or more (or 0.77 or
                       less), measured the way the Judge measures size: top quarter against bottom quarter for a
                       number column (cut-offs from the inside rows), the group or the pair term otherwise.

5. What cannot be tested is counted apart, never as a failure and never as a success:
     - a finding the engine graded without naming a direction (grade ?, "not enough data");
     - a finding about the split column itself (the date, or the site), and for a site split any group that
       does not exist outside;
     - a group the engine pooled from rare values ("other (rare)"): it is not one nameable group;
     - a group or pair cell with fewer than 10 patients with the outcome, or fewer than 10 without, on the
       outside rows;
     - a model that cannot be fitted on the outside rows.
   The shuffled (fake) columns the Judge adds are not real findings: they are left out and counted apart.

6. The result is the share that repeats, per grade (A, B, C) and per decision (Act, Watch, Ignore), over all runs
   together and per run, with a 95% Wilson interval. For comparison, the same share for what a usual analysis
   would have trusted on the inside rows: p < 0.05, corrected p (q < 0.05), and the explorer's top 3.

7. Whatever the rates are, they are reported.

Known limits, also written first. ist is used twice (time and country), so its findings are not independent
across those two runs. A repeat on later patients of the same trial or other sites of the same study is weaker
than a repeat in another hospital system. A link that repeats is still a link, not a proven cause. A grade C
finding can repeat (many are real but small, or explained by a third factor): the grades are about trust for a
decision, not only about repeating. Totals only: no row is written.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
for p in ("engine", "datasets"):
    sys.path.insert(0, str(ROOT / p))

import common  # noqa: E402
import decision  # noqa: E402
import judge  # noqa: E402
import open_sets  # noqa: E402

CACHE = open_sets.CACHE / "_paper" / "outside"
OUT = ROOT / "reports/paper"
SEED = 7
INSIDE = 0.70
OUTSIDE_P = 0.05
MIN_CELL = 10
RUNS = [
    ("ist", "time"),
    ("crash2", "time"),
    ("rhc", "time"),
    ("ist", "site"),
    ("china_diabetes", "site"),
    ("maternity_ke_ug", "site"),
]
SITE = {"ist": "COUNTRY", "china_diabetes": "site", "maternity_ke_ug": "facility"}
POOLED = "other (rare)"


# ------------------------------------------------------------------------------------------------- the split


def time_split(dates: pd.Series) -> np.ndarray:
    """True for the inside rows: the earliest 70%, plus every row sharing the date of the last of them."""
    d = pd.to_datetime(dates)
    if d.isna().any():
        raise ValueError("a row has no date")
    cut = d.sort_values(kind="stable").iloc[math.ceil(INSIDE * len(d)) - 1]
    return (d <= cut).to_numpy()


def site_split(sites: pd.Series) -> tuple[np.ndarray, list[str]]:
    """True for the inside rows, and the inside sites: name order, one shuffle with seed 7, added until 70%."""
    if sites.isna().any():
        raise ValueError("a row has no site")
    s = sites.astype(str)
    names = sorted(s.unique())
    order = [names[i] for i in np.random.default_rng(SEED).permutation(len(names))]
    size = s.value_counts()
    inside, rows = [], 0
    for name in order:
        if rows >= INSIDE * len(s):
            break
        inside.append(name)
        rows += int(size[name])
    return s.isin(inside).to_numpy(), inside


def split(name: str, kind: str, df: pd.DataFrame) -> tuple[np.ndarray, str, dict]:
    s = open_sets.SETS[name]
    if kind == "time":
        col = s["date"]
        m = time_split(df[col])
        d = pd.to_datetime(df[col])
        return (
            m,
            col,
            {
                "inside": f"{d[m].min():%Y-%m-%d} to {d[m].max():%Y-%m-%d}",
                "outside": f"{d[~m].min():%Y-%m-%d} to {d[~m].max():%Y-%m-%d}",
            },
        )
    col = SITE[name]
    m, inside = site_split(df[col])
    return (
        m,
        col,
        {
            "inside": f"{len(inside)} of {df[col].nunique()} sites",
            "outside": f"{df[col].nunique() - len(inside)} sites",
        },
    )


# ----------------------------------------------------------------------------------------- the outside test


def _cell_ok(y: np.ndarray, m: np.ndarray) -> bool:
    """At least 10 with and 10 without the outcome, in the group and outside it."""
    return min(y[m].sum(), (1 - y[m]).sum(), y[~m].sum(), (1 - y[~m]).sum()) >= MIN_CELL


def T_y(df: pd.DataFrame, outcome: str) -> np.ndarray:
    """The outcome as the Judge reads it (0/1 whole numbers)."""
    return df[outcome].astype(int).to_numpy()


def outside_test(j: dict, inside: pd.DataFrame, outside: pd.DataFrame, split_col: str) -> list[dict]:
    """Every real finding of the Judge file `j` (made on `inside`), measured on `outside`. See rule 4 and 5."""
    outcome = j["outcome"]
    both = pd.concat([inside, outside], ignore_index=True)
    rows_in, rows_out = np.arange(len(inside)), np.arange(len(inside), len(both))
    ctrl = set(j["negative_controls"])
    real = [r for r in j["findings"] if r["finding"] not in ctrl]
    cols = list(dict.fromkeys(c for r in real for c in r["columns"]))
    # fix of 20 Nov (fault 1): which groups are rare is decided on the learn rows of the inside run, the same rows the
    # Judge used, so the outside rows (and the inside rows the Judge kept unseen) have no say in the pooling
    who = common.patient_labels(inside, j.get("patient_column"))
    learn, unseen = (np.sort(part) for part in common.split_rows(T_y(inside, outcome), who, j["seed"]))
    if common.rows_fingerprint(unseen) != j["unseen_rows_fingerprint"]:
        raise SystemExit("the inside rows are not split the way the Judge split them")
    T = judge.Table(both, outcome, cols, learn=learn)
    y_out = T.y[rows_out]
    dec = {d["finding"]: d["decision"] for d in decision.decide(j)["decisions"]}
    out = []
    for r in real:
        mt = r["checks"].get("many_tests") or {}
        rec = {
            "finding": r["finding"],
            "kind": r["kind"],
            "grade": r["grade"],
            "decision": dec.get(r["finding"]),
            "p_inside": mt.get("p"),
            "q_inside": mt.get("q"),
            "tested": False,
        }
        out.append(rec)
        focus, direction = r.get("focus"), r.get("direction")
        if focus is None or direction is None:
            rec["why_not"] = "the engine named no direction (not enough data)"
            continue
        if split_col in r["columns"]:
            rec["why_not"] = "about the split column itself"
            continue
        if POOLED in focus:
            rec["why_not"] = "a group pooled from rare values"
            continue
        F = judge.Finding(T, list(r["columns"]), r["source"])
        if F.setup(rows_in) is not None:
            rec["why_not"] = "the group or pair does not exist in this form on all rows"
            continue
        if r["kind"] == "main":
            c = r["columns"][0]
            if T.kind[c] == "cat":
                if focus[len(c) + 1 :] not in set(T.raw[c][rows_out]):
                    rec["why_not"] = "the group does not exist outside, or is too rare there to stand alone"
                    continue
                F.focus_name = focus
                known = F.recorded(rows_out)
                m = T.raw[c][known] == focus[len(c) + 1 :]
                if not _cell_ok(T.y[known], m):
                    rec["why_not"] = "too few outside rows in the group"
                    continue
            elif focus != c:
                rec["why_not"] = "the column is a number outside and was a group inside"
                continue
        else:
            if focus not in F.inter_cols:
                rec["why_not"] = "the group or pair does not exist in this form on all rows"
                continue
            F.focus_name = focus
            cell = F.inter[focus].to_numpy()[rows_out] != 0
            if "=" in focus and not _cell_ok(y_out, cell):
                rec["why_not"] = "too few outside rows in the pair cell"
                continue
        sign = 1.0 if direction == "higher" else -1.0
        b, se, _, n = F.estimate(rows_out)
        p1 = judge._one_sided(b, se, sign)
        if not np.isfinite(p1):
            rec["why_not"] = "the model could not be fitted on the outside rows"
            continue
        size = b
        if F.quarters(rows_in) is not None:
            size, _ = F.quarter_or(rows_out, rows_in)
        same = bool(np.sign(b) == sign)
        repeats = bool(same and p1 < OUTSIDE_P)
        big = bool(np.isfinite(size) and np.sign(size) == sign and abs(size) >= np.log(judge.OR_FLOOR))
        rec |= {
            "tested": True,
            "rows_outside": int(n),
            "same_direction": same,
            "repeats": repeats,
            "repeats_and_big": bool(repeats and big),
            "p_one_sided_outside": round(p1, 6),
            "odds_ratio_inside": (r.get("odds_ratio") or {}).get("or"),
            "odds_ratio_outside": round(float(np.exp(b)), 3),
            "size_odds_ratio_outside": round(float(np.exp(size)), 3) if np.isfinite(size) else None,
        }
    return out


# ---------------------------------------------------------------------------------------------------- collect


def collect(only: list[str] | None = None) -> None:
    import ml_explore

    for name, kind in RUNS:
        tag = f"{name}_{kind}"
        if only and tag not in only:
            continue
        d = CACHE / tag
        if (d / "outside.json").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        s = open_sets.SETS[name]
        table = open_sets.CACHE / name / "table.csv"
        if not table.exists():
            open_sets.build(name)
        df = common.read_table(table)
        m, col, span = split(name, kind, df)
        inside, outside = df[m].reset_index(drop=True), df[~m].reset_index(drop=True)
        extra = {"patient": s["patient"]} if s.get("patient") else {}
        if not (d / "judge.json").exists():  # the grades are saved before the outside is opened
            ml = ml_explore.run(inside, s["outcome"], s.get("group"), **extra)
            j = judge.judge(inside, s["outcome"], ml, **extra)
            (d / "ml.json").write_text(json.dumps({"drivers": ml["drivers"]}))
            (d / "judge.json").write_text(json.dumps(j))
        j = json.loads((d / "judge.json").read_text())
        ml = json.loads((d / "ml.json").read_text())
        inside_c, _ = common.clean(inside, s["outcome"])
        outside_c, _ = common.clean(outside, s["outcome"])
        if len(inside_c) != j["rows"]:
            raise SystemExit(f"{tag}: the inside rows are not the rows the Judge graded")
        recs = outside_test(j, inside_c, outside_c, col)
        grade = {r["finding"]: r["grade"] for r in j["findings"]}
        run = {
            "run": tag,
            "set": name,
            "split": kind,
            "split_column": col,
            "outcome": s["outcome"],
            "span": span,
            "rows_inside": int(len(inside_c)),
            "rows_outside": int(len(outside_c)),
            "outcome_rate_inside": round(float(inside_c[s["outcome"]].mean()), 4),
            "outcome_rate_outside": round(float(outside_c[s["outcome"]].mean()), 4),
            "grades": j["grade_counts"],
            "shuffled_columns": {c: grade[c] for c in j["negative_controls"]},
            "top3": [x["column"] for x in ml["drivers"][:3]],
            "findings": recs,
        }
        (d / "outside.json").write_text(json.dumps(run, indent=1))
        t = [r for r in recs if r["tested"]]
        print(
            f"{tag:<26} inside {len(inside_c):>6} outside {len(outside_c):>6}  tested {len(t)} of {len(recs)}  "
            f"repeat {sum(r['repeats'] for r in t)}",
            flush=True,
        )


# ----------------------------------------------------------------------------------------------------- report


def wilson(k: int, n: int) -> tuple[float, float] | None:
    """95% Wilson interval of k out of n."""
    if n == 0:
        return None
    z = 1.959964
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def tally(recs: list[dict]) -> dict:
    t = [r for r in recs if r["tested"]]
    n = len(t)
    out = {"findings": len(recs), "tested": n}
    for key in ("same_direction", "repeats", "repeats_and_big"):
        k = sum(r[key] for r in t)
        ci = wilson(k, n)
        out[key] = {
            "k": k,
            "n": n,
            "share": round(k / n, 3) if n else None,
            "ci95": [round(ci[0], 3), round(ci[1], 3)] if ci else None,
        }
    return out


def groups(recs: list[dict], top3: dict[str, list[str]] | None = None) -> dict:
    """The tallies of rule 6. `recs` carry "run" when several runs are pooled."""

    def is_top3(r):
        return r["kind"] == "main" and r["finding"] in (top3 or {}).get(r.get("run"), [])

    sel = {
        "Grade A": lambda r: r["grade"] == "A",
        "Grade B": lambda r: r["grade"] == "B",
        "Grade C": lambda r: r["grade"] == "C",
        "Grade ?": lambda r: r["grade"] == "?",
        "Act": lambda r: r["decision"] == "Act",
        "Watch": lambda r: r["decision"] == "Watch",
        "Ignore": lambda r: r["decision"] == "Ignore",
        "p < 0.05": lambda r: r["p_inside"] is not None and r["p_inside"] < 0.05,
        "corrected p (q < 0.05)": lambda r: r["q_inside"] is not None and r["q_inside"] < 0.05,
        "explorer's top 3": is_top3,
        "every finding": lambda r: True,
    }
    return {k: tally([r for r in recs if f(r)]) for k, f in sel.items()}


def _cell(t: dict, key: str = "repeats") -> str:
    x = t[key]
    if not x["n"]:
        return "none tested"
    lo, hi = wilson(
        x["k"], x["n"]
    )  # from k and n, not from the stored 3-decimal values: rounding twice gave 100 for 99.46
    return f"{x['k']} of {x['n']} ({100 * x['k'] / x['n']:.0f}%, {100 * lo:.0f} to {100 * hi:.0f})"


def report() -> None:
    runs = []
    for name, kind in RUNS:
        f = CACHE / f"{name}_{kind}" / "outside.json"
        if not f.exists():
            raise SystemExit(f"{f} is missing: run `python paper/outside_check.py collect` first")
        runs.append(json.loads(f.read_text()))
    pooled = [r | {"run": run["run"]} for run in runs for r in run["findings"]]
    top3 = {run["run"]: run["top3"] for run in runs}
    res = {
        "made": "paper/outside_check.py",
        "engine": "TGX 1.0 (with the fixes of 20 Nov 2026)",
        "rules": "THE RULES" + __doc__.split("THE RULES")[1].rstrip(),
        "pooled": groups(pooled, top3),
        "by_split": {k: groups([r for r in pooled if r["run"].endswith(k)], top3) for k in ("time", "site")},
        "not_tested": {},
        "shuffled_columns": {},
        "runs": [],
    }
    for r in pooled:
        if not r["tested"]:
            res["not_tested"][r["why_not"]] = res["not_tested"].get(r["why_not"], 0) + 1
    for run in runs:
        for g in run["shuffled_columns"].values():
            res["shuffled_columns"][g] = res["shuffled_columns"].get(g, 0) + 1
        recs = [r | {"run": run["run"]} for r in run["findings"]]
        res["runs"].append(
            {k: v for k, v in run.items() if k != "findings"}
            | {"results": groups(recs, top3), "findings": run["findings"]}
        )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "outside_check.json").write_text(json.dumps(res, indent=1, allow_nan=False))

    P = res["pooled"]
    L = [
        "# The outside check: how often does each grade repeat?",
        "",
        "Made by `paper/outside_check.py` on TGX 1.0 (first run on 18 Nov; run again with the rules untouched). The rules below were written and committed "
        "before any result was seen. Totals only.",
        "",
        "## What was done",
        "",
        "The engine graded each table using only the earlier patients (or only some of the sites). Then every "
        "finding, whatever its grade, was measured on the later patients (or the other sites), which the engine "
        'never saw. "Repeats" means: same direction, and one-sided p < 0.05 on those outside rows.',
        "",
        "## Result, all runs together",
        "",
        "Share that repeats on the outside rows (count, %, 95% interval).",
        "",
        "| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |",
        "|---|---|---|---|---|---|",
    ]
    for k in ("Grade A", "Grade B", "Grade C", "Grade ?"):
        L.append(
            f"| {k} | {P[k]['findings']} | {P[k]['tested']} | {_cell(P[k], 'same_direction')} | "
            f"**{_cell(P[k])}** | {_cell(P[k], 'repeats_and_big')} |"
        )
    L += [
        "",
        "By decision:",
        "",
        "| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |",
        "|---|---|---|---|---|---|",
    ]
    for k in ("Act", "Watch", "Ignore"):
        L.append(
            f"| {k} | {P[k]['findings']} | {P[k]['tested']} | {_cell(P[k], 'same_direction')} | "
            f"**{_cell(P[k])}** | {_cell(P[k], 'repeats_and_big')} |"
        )
    L += [
        "",
        "For comparison, what a usual analysis would have trusted on the same inside rows:",
        "",
        "| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |",
        "|---|---|---|---|---|---|",
    ]
    for k in ("p < 0.05", "corrected p (q < 0.05)", "explorer's top 3", "every finding"):
        L.append(
            f"| {k} | {P[k]['findings']} | {P[k]['tested']} | {_cell(P[k], 'same_direction')} | "
            f"**{_cell(P[k])}** | {_cell(P[k], 'repeats_and_big')} |"
        )
    L += [
        "",
        "## How to read this",
        "",
        "- The grades were fixed before the outside rows were opened, so this is a measured promise, not a "
        "score the engine gave itself.",
        "- The counts are small (see the intervals). Grade A against grade C is a clear gap. Grade A against "
        '"corrected p" and against the explorer\'s top 3 is not: their intervals overlap.',
        "- Repeating is not the whole job of a grade. A grade C finding can repeat and still be explained by a "
        "third factor; that is tested by the attack tables in `evidence.md`, not here.",
        "- ist is used twice (time and country), so its findings are counted in two runs.",
        "- Note added on 19 Nov 2026, after the run: the Act list here is that of a single run on the inside "
        "rows. The re-runs on five other splits that the one-command pipeline adds are not applied.",
        "- Note added on 19 Nov 2026: china_diabetes is one of the hold-out datasets and is used here as well. "
        "The tracheostomy dataset also has a site column. It was added to the catalogue after these rules were "
        "written and after the first run, so it is not part of this check.",
    ]
    L += [
        "",
        "## Later patients against other sites",
        "",
        "| Split | Grade A | Grade B | Grade C | Act | p < 0.05 |",
        "|---|---|---|---|---|---|",
    ]
    for k, label in (("time", "Later patients (3 runs)"), ("site", "Other sites (3 runs)")):
        g = res["by_split"][k]
        L.append(
            f"| {label} | {_cell(g['Grade A'])} | {_cell(g['Grade B'])} | {_cell(g['Grade C'])} | "
            f"{_cell(g['Act'])} | {_cell(g['p < 0.05'])} |"
        )
    L += [
        "",
        "## Each run",
        "",
        "| Run | Inside | Outside | Rows inside / outside | Outcome inside / outside | Grade A | Grade B | Grade C | Act |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for run in res["runs"]:
        g = run["results"]
        L.append(
            f"| {run['set']} ({run['split']}) | {run['span']['inside']} | {run['span']['outside']} | "
            f"{run['rows_inside']:,} / {run['rows_outside']:,} | "
            f"{100 * run['outcome_rate_inside']:.1f}% / {100 * run['outcome_rate_outside']:.1f}% | "
            f"{_cell(g['Grade A'])} | {_cell(g['Grade B'])} | {_cell(g['Grade C'])} | {_cell(g['Act'])} |"
        )
    L += ["", "## Grade A and Act findings that did not repeat", ""]
    miss = [
        (run["run"], r)
        for run in res["runs"]
        for r in run["findings"]
        if r["tested"] and not r["repeats"] and (r["grade"] == "A" or r["decision"] == "Act")
    ]
    if not miss:
        L.append("None.")
    for tag, r in miss:
        L.append(
            f"- {tag}: `{r['finding']}` (grade {r['grade']}, {r['decision']}): odds ratio {r['odds_ratio_inside']} "
            f"inside, {r['odds_ratio_outside']} outside, one-sided p {r['p_one_sided_outside']:.3f}, "
            f"{'same' if r['same_direction'] else 'opposite'} direction."
        )
    L += ["", "## What could not be tested", ""]
    L += [f"- {v}: {k}" for k, v in sorted(res["not_tested"].items(), key=lambda kv: -kv[1])] or ["Nothing."]
    L += [
        "",
        f"Shuffled (fake) columns, left out of every count above, by the grade the Judge gave them on the "
        f"inside rows: {', '.join(f'{g}: {n}' for g, n in sorted(res['shuffled_columns'].items()))}.",
        "",
        "## The rules (written before any result)",
        "",
        "```",
        res["rules"],
        "```",
        "",
    ]
    (OUT / "outside_check.md").write_text("\n".join(L))
    print((OUT / "outside_check.md").read_text())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["collect", "report"])
    ap.add_argument("--only", nargs="*", help="run tags, for example ist_time")
    a = ap.parse_args()
    collect(a.only) if a.what == "collect" else report()


if __name__ == "__main__":
    main()
