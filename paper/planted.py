"""What does TGX find, and what does it miss, when the truth is known? (paper evidence; engine not changed)

  python paper/planted.py run       # plants and runs; results cached per table (about 40 minutes)
  python paper/planted.py report    # writes reports/paper/planted.json and planted.md

The open real datasets (never the locked ones) keep every real column with its real values and its real links
to the other columns. Only the outcome is replaced: it is simulated from six chosen columns with a known
strength, and from nothing else. So the truth is known on realistic tables:

  true driver   one of the six columns the simulated outcome was made from
  no effect     every other column. Many of them go together with a true driver in the real data, so they
                show a link to the outcome that is not their own. Trusting one of those is the error.

Strength, as fixed in paper/bars.md before this file was written: the odds ratio between the top and the bottom
quarter of a number column, or between a group and the rest. Strong 2.0, medium 1.5, weak 1.2. Two of each.

Methods compared on the same tables: TGX grade A or B, TGX Act list, "p < 0.05", "corrected", "top 3 by the
model" (as in paper/evidence.py). The Act list here is the one of a single run, without the re-runs on other
splits. Totals only; the simulated tables stay in the cache.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper"))
import evidence as ev  # noqa: E402  (sets up the engine paths)
from evidence import common, judge, open_sets  # noqa: E402

CACHE = open_sets.CACHE / "_paper" / "planted"
OUT = ROOT / "reports/paper"
STRENGTH = {"strong": 2.0, "medium": 1.5, "weak": 1.2}
REPLICATES = 2
TARGET_RATE = 0.15
SETS = [n for n, s in open_sets.SETS.items() if not s["locked"]]


def _signal(s: pd.Series, rng: np.random.Generator):
    """A column as a planted driver: (values on a 0-centred scale, what was planted). None if it cannot carry one.
    Number column: its rank from 0 to 1, minus one half (top quarter against bottom quarter are 0.75 apart).
    Group column: one group that holds 10% to 60% of the rows, against the rest."""
    if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 10:
        u = s.rank(pct=True) - 0.5
        return u.fillna(0.0).to_numpy(), {"kind": "number", "scale": 0.75}
    share = s.value_counts(normalize=True, dropna=True)
    ok = share[(share >= 0.10) & (share <= 0.60)]
    if len(ok) == 0:
        return None
    level = ok.index[int(rng.integers(len(ok)))]
    return (s == level).astype(float).to_numpy(), {"kind": "group", "group": str(level), "scale": 1.0}


def plant(df: pd.DataFrame, outcome: str, skip: set, seed: int) -> tuple[pd.DataFrame, dict]:
    """The same table with a simulated outcome made from six columns. Returns (table, {column: strength})."""
    rng = np.random.default_rng(seed)
    cols = [c for c in df.columns if c not in skip and c != outcome and not common.id_like(c, df[c])]
    can = [(c, sig) for c in rng.permutation(cols) if (sig := _signal(df[c], rng)) is not None]
    chosen = can[:6]
    truth, logit = {}, np.zeros(len(df))
    for (c, (z, info)), name in zip(chosen, ["strong", "strong", "medium", "medium", "weak", "weak"]):
        sign = 1.0 if rng.random() < 0.5 else -1.0
        logit += sign * np.log(STRENGTH[name]) / info["scale"] * z
        truth[str(c)] = {"strength": name, "direction": "higher" if sign > 0 else "lower", **info}
    lo, hi = -10.0, 10.0
    for _ in range(60):  # the intercept that gives the target outcome rate
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if (1 / (1 + np.exp(-(logit + mid)))).mean() < TARGET_RATE else (lo, mid)
    out = df.copy()
    out[outcome] = (rng.random(len(df)) < 1 / (1 + np.exp(-(logit + lo)))).astype(int)
    return out, truth


def run() -> None:
    import ml_explore

    for name in SETS:
        s = open_sets.SETS[name]
        df = common.read_table(open_sets.CACHE / name / "table.csv")
        patient = s.get("patient")
        for rep in range(REPLICATES):
            out = CACHE / f"{name}_{rep}.json"
            if out.exists():
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            big, truth = plant(df, s["outcome"], {patient} if patient else set(), seed=1000 + 17 * rep + len(name))
            extra = {"patient": patient} if patient else {}
            ml = ml_explore.run(big, s["outcome"], **extra)
            j = judge.judge(big, s["outcome"], ml, **extra)
            trusted, acted = ev.tgx_lists(j)
            skip = {s["outcome"]} | ({patient} if patient else set())
            skip |= {c for c in big.columns if c not in skip and common.id_like(c, big[c])}
            p = ev.usual_tests(big, s["outcome"], skip)
            q = pd.Series(ev._bh(p.to_numpy()), index=p.index)
            top = [d["column"] for d in sorted(ml["drivers"], key=lambda d: d["ebm_rank"])][:3]
            fake, fake_n = ev.fake_trusted(j)
            grade = {r["finding"]: r["grade"] for r in j["findings"] if r["source"] != "negative_control"}
            res = {
                "set": name,
                "replicate": rep,
                "rows": len(big),
                "outcome_rate": round(float(big[s["outcome"]].mean()), 4),
                "columns": [c for c in p.index],
                "truth": truth,
                "grades": grade,
                "methods": {
                    "TGX grade A or B": trusted,
                    "TGX Act list": acted,
                    "p < 0.05": list(p.index[p < 0.05]),
                    "corrected": list(q.index[q < 0.05]),
                    "top 3 by the model": top,
                },
                "shuffled_at_a_or_b": fake,
                "shuffled_checked": fake_n,
            }
            out.write_text(json.dumps(res, indent=1))
            found = [c for c in truth if grade.get(c) in ("A", "B")]
            print(
                f"{name}_{rep}: rows {len(big)}  true drivers at A or B {len(found)} of {len(truth)}  Act {len(acted)}",
                flush=True,
            )


def report() -> dict:
    runs = [json.loads(f.read_text()) for f in sorted(CACHE.glob("*.json"))]
    methods = ["p < 0.05", "corrected", "top 3 by the model", "TGX grade A or B", "TGX Act list"]
    res = {
        "part": "planted_drivers",
        "tables": len(runs),
        "sets": sorted({r["set"] for r in runs}),
        "strength_odds_ratio": STRENGTH,
        "methods": {},
        "per_table": [],
    }
    for m in methods:
        found = {k: [0, 0] for k in STRENGTH}
        items = true_items = false_cols = none_cols = 0
        for r in runs:
            truth = r["truth"]
            trusted = r["methods"][m]
            singles = {f for f in trusted if " x " not in f}
            for c, t in truth.items():
                found[t["strength"]][1] += 1
                found[t["strength"]][0] += c in singles
            items += len(trusted)
            true_items += sum(any(part in truth for part in f.split(" x ")) for f in trusted)
            nones = [c for c in r["columns"] if c not in truth]
            none_cols += len(nones)
            false_cols += sum(c in singles for c in nones)
        res["methods"][m] = {
            "found": {k: {"found": a, "planted": b} for k, (a, b) in found.items()},
            "items_trusted": items,
            "items_that_involve_a_true_driver": true_items,
            "no_effect_columns": none_cols,
            "no_effect_columns_trusted": false_cols,
        }
    for r in runs:
        g = r["grades"]
        res["per_table"].append(
            {
                "set": r["set"],
                "replicate": r["replicate"],
                "rows": r["rows"],
                "outcome_rate": r["outcome_rate"],
                "true_drivers": {
                    c: {
                        "strength": t["strength"],
                        "grade": g.get(c, "not tested"),
                        "on_act": c in r["methods"]["TGX Act list"],
                    }
                    for c, t in r["truth"].items()
                },
                "act_items_with_no_true_driver": [
                    f for f in r["methods"]["TGX Act list"] if not any(p in r["truth"] for p in f.split(" x "))
                ],
            }
        )
    res["shuffled_at_a_or_b"] = sum(r["shuffled_at_a_or_b"] for r in runs)
    res["shuffled_checked"] = sum(r["shuffled_checked"] for r in runs)
    return res


def to_markdown(r: dict) -> str:
    pct = lambda a, b: "none" if not b else f"{a} of {b} ({100 * a / b:.0f}%)"  # noqa: E731
    L = [
        "# Planted drivers: what TGX finds and misses when the truth is known",
        "",
        f"Made by `python paper/planted.py`. {r['tables']} tables: {len(r['sets'])} open real datasets (not the "
        f"locked ones), each planted {REPLICATES} times. Real columns and real links between them; the outcome is "
        f"simulated from six columns (two strong, two medium, two weak) and from nothing else.",
        "Strength = odds ratio between the top and bottom quarter of a number column, or a group and the rest: "
        + ", ".join(f"{k} {v}" for k, v in r["strength_odds_ratio"].items())
        + ".",
        "",
        "| Method | Strong found | Medium found | Weak found | No-effect columns trusted "
        "| Trusted items that involve a true driver |",
        "|---|---|---|---|---|---|",
    ]
    for m, s in r["methods"].items():
        f = s["found"]
        L.append(
            f"| {m} | "
            + " | ".join(pct(f[k]["found"], f[k]["planted"]) for k in ("strong", "medium", "weak"))
            + f" | {pct(s['no_effect_columns_trusted'], s['no_effect_columns'])} | "
            f"{pct(s['items_that_involve_a_true_driver'], s['items_trusted'])} |"
        )
    L += [
        "",
        '"Found" = the column itself is trusted (flagged, grade A or B, or on Act). A no-effect column can '
        "still show a real link to the outcome, because it goes together with a true driver in the real data; "
        "trusting it is the error a third-factor check is meant to stop.",
        f"Shuffled columns at grade A or B in these runs: {r['shuffled_at_a_or_b']} of {r['shuffled_checked']}.",
        "",
        "## Each table",
        "",
        "| Table | Rows | Strong | Medium | Weak | Act items with no true driver |",
        "|---|---|---|---|---|---|",
    ]

    def cell(t: dict, k: str) -> str:
        return ", ".join(
            f"{d['grade']}{'*' if d['on_act'] else ''}" for d in t["true_drivers"].values() if d["strength"] == k
        )

    for t in r["per_table"]:
        L.append(
            f"| {t['set']} #{t['replicate'] + 1} | {t['rows']:,} | {cell(t, 'strong')} | {cell(t, 'medium')} | "
            f"{cell(t, 'weak')} | {len(t['act_items_with_no_true_driver'])} |"
        )
    L += [
        "",
        "Grades of the two planted drivers of each strength; * = on the Act list.",
        "Limits: the outcome follows a plain logistic model with no pairs; one usual split per table; the Act list "
        "is that of a single run, without the re-runs on other splits.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["run", "report"])
    a = ap.parse_args()
    if a.step == "run":
        run()
    else:
        r = report()
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "planted.json").write_text(json.dumps(r, indent=1))
        (OUT / "planted.md").write_text(to_markdown(r))
        print(to_markdown(r))
