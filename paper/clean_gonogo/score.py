"""Score the Clean go/no-go test against BARS.md. Writes reports/paper/clean_gonogo.md and .json."""

from __future__ import annotations

import json
import math

import raw_sets
from run import DIRT_SETS, ROOT, WORK, _ab_shuffled, _act

import common

OUT = ROOT / "reports/paper"


def wilson(k: int, n: int) -> str:
    if not n:
        return ""
    z, p = 1.96, k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return f"{max(0, c - h):.0%} to {min(1, c + h):.0%}"


def load(arm: str, name: str) -> dict:
    d = WORK / f"{arm}_{name}"
    r = json.loads((d / "result.json").read_text()) if (d / "result.json").exists() else {"status": "not run"}
    if r["status"] == "ran":
        rename = raw_sets.RENAME[name] if arm in ("R", "C") else {}
        r["act"], r["watch"], j = _act(d / "run", rename)
        r["shuffled_ab"] = _ab_shuffled(j)
        r["grades"] = j["grade_counts"]
        r["findings"] = j["findings"]
    return r


def main() -> None:
    res = {arm: {n: load(arm, n) for n in raw_sets.SETS} for arm in ("P", "R", "C")}
    for arm in ("D0", "D1"):
        res[arm] = {n: load(arm, n) for n in DIRT_SETS}
    ran = {arm: [n for n, r in v.items() if r["status"] == "ran"] for arm, v in res.items()}

    # Q1
    q1 = len(ran["C"]) >= 6 and len(ran["C"]) >= len(ran["R"]) + 2

    # Q2
    both = [n for n in ran["P"] if n in ran["C"]]
    p_act = sum(len(res["P"][n]["act"]) for n in both)
    held = sum(sum(a in res["C"][n]["act"] for a in res["P"][n]["act"]) for n in both)
    new_per = {}
    for n in both:
        known = set(res["P"][n]["act"]) | set(res["P"][n]["watch"])
        new_per[n] = [sorted(a) for a in res["C"][n]["act"] if a not in known]
    q2_share = held / p_act if p_act else float("nan")
    q2 = bool(both) and p_act > 0 and q2_share >= 0.80 and all(len(v) <= 1 for v in new_per.values())
    # same measure for R, for comparison only
    both_r = [n for n in ran["P"] if n in ran["R"]]
    p_act_r = sum(len(res["P"][n]["act"]) for n in both_r)
    held_r = sum(sum(a in res["R"][n]["act"] for a in res["P"][n]["act"]) for n in both_r)
    new_r = {
        n: [sorted(a) for a in res["R"][n]["act"] if a not in set(res["P"][n]["act"]) | set(res["P"][n]["watch"])]
        for n in both_r
    }

    # Q3
    def kept(arm):
        k = t = 0
        for n in DIRT_SETS:
            if n in ran["P"]:
                t += len(res["P"][n]["act"])
                if n in ran[arm]:
                    k += sum(a in res[arm][n]["act"] for a in res["P"][n]["act"])
        return k, t

    k0, t0 = kept("D0")
    k1, t1 = kept("D1")
    planted_ab = {}
    for n in DIRT_SETS:
        if n not in ran["D1"]:
            continue
        clean_tab = common.read_table(WORK / f"P_{n}" / "table.csv")
        bad = []
        for f in res["D1"][n]["findings"]:
            if f["grade"] not in ("A", "B") or not f.get("focus"):
                continue
            for part in str(f["focus"]).split(" x "):  # a pair focus reads "a=1 x b=2"
                if "=" in part:
                    c, v = part.split("=", 1)
                    if c in clean_tab and v not in set(clean_tab[c].dropna().astype(str)) and v != "other (rare)":
                        bad.append(f["finding"] + " | " + f["focus"])
        planted_ab[n] = bad
    s0 = k0 / t0 if t0 else float("nan")
    s1 = k1 / t1 if t1 else float("nan")
    q3 = t1 > 0 and s1 >= 0.90 and (s1 - s0) >= 0.10 and not any(planted_ab.values())

    # Q4
    rate = {}
    for arm in ("P", "R", "C"):
        k = n = 0
        for tag in raw_sets.OUTSIDE:
            f = WORK / "outside" / f"{arm}_{tag}" / "outside.json"
            if f.exists():
                recs = json.loads(f.read_text())["findings"]
                a = [x for x in recs if x["grade"] == "A" and x["tested"]]
                n += len(a)
                k += sum(x["repeats"] for x in a)
        rate[arm] = (k, n)
    rp = rate["P"][0] / rate["P"][1] if rate["P"][1] else float("nan")
    rc = rate["C"][0] / rate["C"][1] if rate["C"][1] else float("nan")
    q4_done = all(
        (WORK / "outside" / f"{a}_{t}" / "outside.json").exists() for a in ("P", "C") for t in raw_sets.OUTSIDE
    )
    q4 = q4_done and rate["C"][1] > 0 and abs(rc - rp) <= 0.05 and rc >= 0.80

    # guards
    shuffled = {f"{arm}_{n}": r.get("shuffled_ab", 0) for arm, v in res.items() for n, r in v.items()}
    for f in (WORK / "outside").glob("*/outside.json"):
        o = json.loads(f.read_text())
        shuffled[f"outside_{f.parent.name}"] = sum(g in ("A", "B") for g in o["shuffled_columns"].values())
    guards = sum(shuffled.values()) == 0

    if q1 and q2 and q3 and q4 and guards:
        verdict = "Go"
    elif q1 and q2 and not q3 and q4 and guards:
        verdict = "Partial"
    else:
        verdict = "No-go"

    def pct(x):
        return "n/a" if x != x else f"{x:.0%}"

    L = [
        "# Clean go/no-go test: result",
        "",
        "Rules and pass lines: `paper/clean_gonogo/BARS.md` (committed before any run). Runs: one-command pipeline,",
        "`--steady 0`. Development tables only; hold-out tables not used. Clean v0 is a throwaway, outside the engine.",
        "",
        f"**Verdict: {verdict}.**",
        "",
        "| Question | Pass line | Result | Pass |",
        "|---|---|---|---|",
        f"| Q1 Does it run? | C at least 6 of 8, and 2 more than R | C {len(ran['C'])} of 8, R {len(ran['R'])} of 8"
        f" (P {len(ran['P'])} of 8) | {'Pass' if q1 else 'Fail'} |",
        f"| Q2 Same answer as the hand prep? | at least 80% of P's Act items; at most 1 new Act item per table | "
        f"C holds {held} of {p_act} ({pct(q2_share)}; 95% {wilson(held, p_act)}); most new per table "
        f"{max((len(v) for v in new_per.values()), default=0)}. For comparison R holds {held_r} of {p_act_r}, most new "
        f"{max((len(v) for v in new_r.values()), default=0)} | {'Pass' if q2 else 'Fail'} |",
        f"| Q3 Does it fix dirt? | D1 at least 90%, 10 points above D0, 0 planted at A/B | D1 {k1} of {t1} "
        f"({pct(s1)}), D0 {k0} of {t0} ({pct(s0)}); planted at A/B: {sum(len(v) for v in planted_ab.values())} | "
        f"{'Pass' if q3 else 'Fail'} |",
        f"| Q4 Repeat rate | C within 5 points of P, not below 80% | grade A repeats: P {rate['P'][0]} of "
        f"{rate['P'][1]} ({pct(rp)}), C {rate['C'][0]} of {rate['C'][1]} ({pct(rc)}), R {rate['R'][0]} of "
        f"{rate['R'][1]}{'' if q4_done else ' (stopped after the verdict was fixed: see BARS.md notes)'} | "
        f"{'Pass' if q4 else ('Fail' if q4_done else 'Not done')} |",
        f"| Guards | 0 shuffled columns at A or B | {sum(shuffled.values())} | {'Pass' if guards else 'Fail'} |",
        "",
        "## Per table",
        "",
        "| Table | Arm | Status | Seconds | Rows | Columns | Grades | Act |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for n in raw_sets.SETS:
        for arm in ("P", "R", "C", "D0", "D1"):
            r = res.get(arm, {}).get(n)
            if r is None:
                continue
            g = r.get("grades", {})
            L.append(
                f"| {n} | {arm} | {r['status']} | {r.get('seconds', '')} | {r.get('rows', '')} | {r.get('cols', '')} | "
                f"{' '.join(f'{k} {v}' for k, v in g.items())} | {len(r.get('act', []))} |"
            )
    L += ["", "## New Act items in C (not on P's Act or Watch list)", ""]
    for n, v in new_per.items():
        L.append(f"- {n}: {', '.join(' x '.join(a) for a in v) or 'none'}")
    L += ["", "## New Act items in R (not on P's Act or Watch list), for comparison", ""]
    for n, v in new_r.items():
        L.append(f"- {n}: {', '.join(' x '.join(a) for a in v) or 'none'}")
    L += ["", "## P's Act items missed by C", ""]
    for n in both:
        miss = [sorted(a) for a in res["P"][n]["act"] if a not in res["C"][n]["act"]]
        L.append(f"- {n}: {', '.join(' x '.join(a) for a in miss) or 'none'}")
    L += ["", "## What Clean v0 changed (counts)", ""]
    for n in raw_sets.SETS:
        f = WORK / f"C_{n}" / "clean_log.json"
        if f.exists():
            lg = json.loads(f.read_text())
            dropped = "; ".join(f"{c} ({w})" for c, w in lg["columns_dropped"].items()) or "none"
            rest = ", ".join(f"{k} {v}" for k, v in lg.items() if k != "columns_dropped")
            L.append(f"- {n}: {rest}. Columns dropped: {dropped}")
    if any(planted_ab.values()):
        L += ["", "## Planted values at grade A or B in D1", ""]
        for n, v in planted_ab.items():
            L += [f"- {n}: {x}" for x in v]
    (OUT / "clean_gonogo.md").write_text("\n".join(L) + "\n")
    js = {
        "verdict": verdict,
        "q1": {"pass": q1, "ran": {k: len(v) for k, v in ran.items()}},
        "q2": {"pass": q2, "held": held, "of": p_act, "new_per_table": new_per, "r_held": held_r, "r_of": p_act_r},
        "q3": {"pass": q3, "d1": [k1, t1], "d0": [k0, t0], "planted_ab": planted_ab},
        "q4": {"pass": q4, "done": q4_done, "grade_a_repeats": rate},
        "guards": {"pass": guards, "shuffled_ab": shuffled},
    }
    (OUT / "clean_gonogo.json").write_text(json.dumps(js, indent=1, default=str))
    print("\n".join(L[:16]))


if __name__ == "__main__":
    main()
