"""Trick tables that we did not write: 15 made-up tables by an agent that never saw the engine. (paper evidence)

  python paper/outside_tricks.py run       # each table once, on the engine as frozen (cached)
  python paper/outside_tricks.py report    # writes reports/paper/outside_tricks.json and outside_tricks.md

The tables are in tests/hidden_kit/outside/outside_kit.py. Their author was told only what TGX claims, was
barred from the engine, the tests, the docs and the reports, and did not run the tool. Each table names the
columns that must not be acted on ("wrong"), the columns that truly drive the outcome, and, for three tables,
a driver so strong that missing it counts as a failure.

Rules, fixed before the first run: every table is run once; nothing in the engine is changed afterwards because
of a result here; every table where a wrong column reaches the Act list is listed. The Act list is the one of a
single run (no re-runs on other splits), as in the attack kit. The same three baselines as in paper/evidence.py
get the same tables. Totals only; made-up data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "paper"))
sys.path.insert(0, str(ROOT / "tests/hidden_kit/outside"))
import evidence as ev  # noqa: E402
import outside_kit  # noqa: E402
from evidence import common, judge, open_sets  # noqa: E402

CACHE = open_sets.CACHE / "_paper" / "outside"
OUT = ROOT / "reports/paper"
OUTCOME = "outcome"


def _hits(items: list[str], cols: list[str]) -> list[str]:
    return [f for f in items if any(c in f.split(" x ") for c in cols)]


def run() -> None:
    import ml_explore

    for name, a in outside_kit.TABLES.items():
        out = CACHE / f"{name}.json"
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        df = a["build"]()
        extra = {"patient": a["patient"]} if a.get("patient") else {}
        res = {
            "table": name,
            "what": a["what"],
            "rows": len(df),
            "columns": df.shape[1] - 1,
            "wrong": a["wrong"],
            "true": a["true"],
            "must_find": a["must_find"],
        }
        try:
            ml = ml_explore.run(df, OUTCOME, **extra)
            j = judge.judge(df, OUTCOME, ml, **extra)
        except Exception as e:  # a crash is a result too
            res["crashed"] = f"{type(e).__name__}: {e}"[:300]
            out.write_text(json.dumps(res, indent=1))
            print(f"{name:<34} CRASHED {res['crashed'][:80]}", flush=True)
            continue
        trusted, acted = ev.tgx_lists(j)
        grade = {r["finding"]: r["grade"] for r in j["findings"] if r["source"] != "negative_control"}
        skip = {OUTCOME} | ({a["patient"]} if a.get("patient") else set())
        skip |= {c for c in df.columns if c not in skip and common.id_like(c, df[c])}
        p = ev.usual_tests(df, OUTCOME, skip)
        q = pd.Series(ev._bh(p.to_numpy()), index=p.index)
        top = [d["column"] for d in sorted(ml["drivers"], key=lambda d: d["ebm_rank"])][:3]
        fake, fake_n = ev.fake_trusted(j)
        res |= {
            "grades_of_wrong": {c: grade.get(c, "not tested") for c in a["wrong"]},
            "grades_of_must_find": {c: grade.get(c, "not tested") for c in a["must_find"]},
            "pairs_with_must_find_at_a_or_b": [f for f in trusted if " x " in f and _hits([f], a["must_find"])],
            "methods": {
                "TGX Act list": acted,
                "TGX grade A or B": trusted,
                "p < 0.05": list(p.index[p < 0.05]),
                "corrected": list(q.index[q < 0.05]),
                "top 3 by the model": top,
            },
            "shuffled_at_a_or_b": fake,
            "shuffled_checked": fake_n,
            "grade_counts": j["grade_counts"],
        }
        out.write_text(json.dumps(res, indent=1))
        print(
            f"{name:<34} wrong on Act {len(_hits(acted, a['wrong']))}  wrong at A or B "
            f"{len(_hits(trusted, a['wrong']))}  Act {len(acted)}",
            flush=True,
        )


def report() -> dict:
    runs = [json.loads((CACHE / f"{n}.json").read_text()) for n in outside_kit.TABLES if (CACHE / f"{n}.json").exists()]
    methods = ["p < 0.05", "corrected", "top 3 by the model", "TGX grade A or B", "TGX Act list"]
    res = {
        "part": "outside_trick_tables",
        "tables": len(runs),
        "crashed": [r["table"] for r in runs if "crashed" in r],
        "methods": {},
        "per_table": [],
    }
    ok = [r for r in runs if "crashed" not in r]
    for m in methods:
        fooled = [r["table"] for r in ok if r["wrong"] and _hits(r["methods"][m], r["wrong"])]
        missed = [
            r["table"] for r in ok if r["must_find"] and not all(_hits(r["methods"][m], [c]) for c in r["must_find"])
        ]
        res["methods"][m] = {
            "trap_tables": sum(bool(r["wrong"]) for r in ok),
            "fooled_on": fooled,
            "miss_tables": sum(bool(r["must_find"]) for r in ok),
            "driver_missed_on": missed,
        }
    for r in runs:
        if "crashed" in r:
            res["per_table"].append({"table": r["table"], "what": r["what"], "result": "crashed: " + r["crashed"]})
            continue
        res["per_table"].append(
            {
                "table": r["table"],
                "what": r["what"],
                "rows": r["rows"],
                "wrong_on_act": _hits(r["methods"]["TGX Act list"], r["wrong"]),
                "wrong_at_a_or_b": _hits(r["methods"]["TGX grade A or B"], r["wrong"]),
                "must_find": r["grades_of_must_find"],
                "act": r["methods"]["TGX Act list"],
                "p_under_0_05_wrong": _hits(r["methods"]["p < 0.05"], r["wrong"]),
            }
        )
    res["shuffled_at_a_or_b"] = sum(r["shuffled_at_a_or_b"] for r in ok)
    res["shuffled_checked"] = sum(r["shuffled_checked"] for r in ok)
    return res


def to_markdown(r: dict) -> str:
    L = [
        "# Trick tables we did not write (15 made-up tables by an agent that never saw the engine)",
        "",
        "Made by `python paper/outside_tricks.py`. Each table was run once; nothing was changed afterwards because "
        "of a result here. The Act list is that of a single run.",
        "",
        "| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |",
        "|---|---|---|",
    ]
    for m, s in r["methods"].items():
        L.append(
            f"| {m} | {len(s['fooled_on'])} of {s['trap_tables']} | {len(s['driver_missed_on'])} of "
            f"{s['miss_tables']} |"
        )
    L += [
        "",
        f"Tables that crashed the engine: {len(r['crashed'])}"
        + (f" ({', '.join(r['crashed'])})" if r["crashed"] else "")
        + ". Shuffled columns at grade A or B: "
        f"{r['shuffled_at_a_or_b']} of {r['shuffled_checked']}.",
        "",
        "## Each table",
        "",
        "| Table | The trap | Wrong column on Act | Wrong column at A or B | Obvious driver "
        "| p < 0.05 trusts a wrong column |",
        "|---|---|---|---|---|---|",
    ]
    for t in r["per_table"]:
        if "result" in t:
            L.append(f"| {t['table']} | {t['what']} | {t['result']} | | | |")
            continue
        must = ", ".join(f"{c}: {g}" for c, g in t["must_find"].items()) or "not a miss test"
        L.append(
            f"| {t['table']} | {t['what']} | {', '.join(t['wrong_on_act']) or 'none'} | "
            f"{', '.join(t['wrong_at_a_or_b']) or 'none'} | {must} | "
            f"{'yes' if t['p_under_0_05_wrong'] else 'no'} |"
        )
    L += ["", "A pair counts as wrong when one of its two columns is a wrong column. Links, never proven causes.", ""]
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
        (OUT / "outside_tricks.json").write_text(json.dumps(r, indent=1))
        (OUT / "outside_tricks.md").write_text(to_markdown(r))
        print(to_markdown(r))
