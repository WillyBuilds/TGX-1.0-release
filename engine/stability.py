"""How steady is each grade? Runs the explorer, the Judge and the Decision layer on several different splits of the
same table and counts, per finding, how often it gets each grade and how often it lands on the Act list.

  python engine/stability.py datasets/diabetes130/cohort.csv --outcome readmit_30d --splits 20 \
      --pairs a1c_tested:diag_1_group,discharge_disposition_id:time_in_hospital,gender:number_diagnoses \
      --adjust age,race,admission_source_id,discharge_disposition_id,diag_1_group,medical_specialty,time_in_hospital,gender \
      --out reports/judge/diabetes130

Why: one run splits the rows once (70% to learn, 30% unseen). A finding that is A on that split and B on the next
is not the same as one that is A every time, and one run cannot tell them apart. Each split here uses another
seed for everything: which rows are unseen, the explorer's models, the Judge's shuffled columns.

A long run (about 4 minutes per split on Diabetes 130) can be split into parts (--part 1/4 ...), and `--merge`
puts the parts together. Results contain totals. GitHub Actions runs tests without patient data.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

import common
import decision
import judge
import ml_explore

GRADES = "ABC?"


def one_split(
    df: pd.DataFrame,
    outcome: str,
    seed: int,
    group: str | None = None,
    pairs: list[tuple[str, str]] | None = None,
    adjust: list[str] | None = None,
    patient: str | None = None,
    trial_design: dict | None = None,
    false_alarms: float = decision.DEFAULT_FALSE_ALARMS,
    cap: int | None = decision.DEFAULT_CAP,
) -> dict:
    """Grade, group and decision of every finding on one split. The Act line (`false_alarms`) and the cap are the
    ones of the main run: a split judged by another line would say "not steady" about items that line lets through
    (found in the review of 22 Nov 2026)."""
    ml = ml_explore.run(df, outcome, seed=seed, patient=patient, candidates_only=True)
    j = judge.judge(df, outcome, ml, pairs, adjust, seed=seed, patient=patient, trial_design=trial_design)
    d = {r["finding"]: r["decision"] for r in decision.decide(j, false_alarms, cap)["decisions"]}
    return {
        "seed": seed,
        "grade_counts": j["grade_counts"],
        "controls": {c: next(r["grade"] for r in j["findings"] if r["finding"] == c) for c in j["negative_controls"]},
        "findings": {
            r["finding"]: {
                "grade": r["grade"],
                "group": r.get("focus"),
                "direction": r.get(
                    "direction"
                ),  # fix of 20 Nov: steadiness is matched by group and direction (fault 3)
                "decision": d.get(r["finding"]),
            }
            for r in j["findings"]
            if r["source"] != "negative_control"
        },
    }


def summarise(splits: list[dict]) -> dict:
    """Per finding: in how many splits it was there at all, and how often each grade and each decision."""
    n = len(splits)
    names = sorted({f for s in splits for f in s["findings"]})
    rows = []
    for f in names:
        seen = [s["findings"][f] for s in splits if f in s["findings"]]
        grades = {g: sum(x["grade"] == g for x in seen) for g in GRADES}
        groups: dict = {}
        for x in seen:
            groups[x["group"]] = groups.get(x["group"], 0) + 1
        top_group = max(groups, key=groups.get)
        rows.append(
            {
                "finding": f,
                "splits_present": len(seen),
                "grades": grades,
                "act": sum(x["decision"] == "Act" for x in seen),
                "watch": sum(x["decision"] == "Watch" for x in seen),
                "most_common_group": top_group,
                "splits_with_that_group": groups[top_group],
                "different_groups": len(groups),
            }
        )
    rows.sort(key=lambda r: (-r["act"], -r["grades"]["A"], -r["grades"]["B"], r["finding"]))
    shuffled_ab = sum(g in ("A", "B") for s in splits for g in s["controls"].values())
    return {
        "part": "stability",
        "splits": n,
        "seeds": [s["seed"] for s in splits],
        "grade_counts_per_split": [s["grade_counts"] for s in splits],
        "shuffled_columns_graded_a_or_b": shuffled_ab,
        "shuffled_columns_checked": sum(len(s["controls"]) for s in splits),
        "findings": rows,
    }


def to_markdown(res: dict, outcome: str) -> str:
    """Render a summary of grades and decisions across splits."""
    n = res["splits"]
    steady = [r for r in res["findings"] if r["act"] == n]
    L = [
        f"# How steady are the grades? ({outcome}, {n} different splits)",
        "",
        "Each split uses another seed for everything: which 30% of rows are unseen, the explorer's models and the "
        "Judge's shuffled columns. Made by `python engine/stability.py`.",
        "",
        f"On the Act list in every one of the {n} splits: "
        + (", ".join(f"{r['finding']} ({r['most_common_group']})" for r in steady) or "nothing")
        + ".",
        f"Shuffled (fake) columns graded A or B: {res['shuffled_columns_graded_a_or_b']} of "
        f"{res['shuffled_columns_checked']}.",
        "",
        'Only findings that were A or B at least once are listed. "Present" is in how many splits the finding '
        "existed at all: a pair exists only when the explorer keeps it or it was named on purpose.",
        "",
        "| Finding | Group picked most often (splits) | Present | A | B | C | ? | On Act | On Watch |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in res["findings"]:
        g = r["grades"]
        if g["A"] + g["B"] == 0:
            continue
        L.append(
            f"| {r['finding']} | {r['most_common_group']} ({r['splits_with_that_group']}) | {r['splits_present']} | "
            f"{g['A']} | {g['B']} | {g['C']} | {g['?']} | {r['act']} | {r['watch']} |"
        )
    counts = res["grade_counts_per_split"]
    L += [
        "",
        "Grade counts per split: A "
        + ", ".join(str(c["A"]) for c in counts)
        + "; B "
        + ", ".join(str(c["B"]) for c in counts)
        + ".",
        "",
        "Links in this table, never proven causes. Totals and rates only; no row-level output.",
        "",
    ]
    return "\n".join(L)


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", type=Path, nargs="?")
    ap.add_argument("--outcome", required=True)
    ap.add_argument("--splits", type=int, default=20)
    ap.add_argument("--part", default="1/1", help="run only one part of the splits, for example 2/4")
    ap.add_argument("--group", default=None)
    ap.add_argument("--pairs", default="")
    ap.add_argument("--adjust", default="")
    ap.add_argument("--patient", default=None)
    ap.add_argument("--merge", type=Path, nargs="*", help="part files (stability_part_*.json) to put together")
    ap.add_argument(
        "--steadiness-out",
        type=Path,
        help="run --splits OTHER splits (not the usual one) and write how often each finding was on Act, "
        "for engine/decision.py --steadiness",
    )
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.steadiness_out:
        df = common.read_table(a.csv)
        pairs = [tuple(p.split(":")) for p in a.pairs.split(",") if p]
        adjust = [c for c in a.adjust.split(",") if c] or None
        runs = []
        for i in range(1, a.splits + 1):  # the same seeds the one-command pipeline uses
            runs.append(one_split(df, a.outcome, common.SEED + i, a.group, pairs, adjust, a.patient))
            print(f"other split {i}: grades {runs[-1]['grade_counts']}", flush=True)
        a.steadiness_out.write_text(json.dumps(decision.steadiness_of(runs, match_claim=True), indent=1))
        return
    if a.merge is not None:
        splits = [s for f in sorted(a.merge) for s in json.loads(f.read_text())]
        splits.sort(key=lambda s: s["seed"])
    else:
        k, of = (int(x) for x in a.part.split("/"))
        seeds = [common.SEED + i for i in range(a.splits) if i % of == k - 1]  # the first split is the usual run
        df = common.read_table(a.csv)
        pairs = [tuple(p.split(":")) for p in a.pairs.split(",") if p]
        adjust = [c for c in a.adjust.split(",") if c] or None
        splits = []
        for seed in seeds:
            splits.append(one_split(df, a.outcome, seed, a.group, pairs, adjust, a.patient))
            print(f"split with seed {seed}: grades {splits[-1]['grade_counts']}", flush=True)
        if of > 1:
            (a.out / f"stability_part_{k}.json").write_text(json.dumps(splits))
            return
    res = summarise(splits)
    (a.out / "stability.json").write_text(json.dumps(res, indent=1))
    (a.out / "stability.md").write_text(to_markdown(res, a.outcome))
    print(to_markdown(res, a.outcome))


if __name__ == "__main__":
    main()
