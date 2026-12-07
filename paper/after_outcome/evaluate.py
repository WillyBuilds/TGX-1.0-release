"""Score the after-outcome guard against BARS.md, on the finished arm R runs of the Clean go/no-go test.

python paper/after_outcome/evaluate.py     -> reports/paper/after_outcome.md and .json
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "engine", ROOT / "datasets", ROOT / "paper" / "clean_gonogo", HERE):
    sys.path.insert(0, str(p))

import filter_v0 as after_outcome  # noqa: E402  (the removed filter)
import key  # noqa: E402
import raw_sets  # noqa: E402

import common  # noqa: E402
import open_sets  # noqa: E402

WORK = open_sets.CACHE / "_paper" / "clean_gonogo"
OUT = ROOT / "reports/paper"


def cols_of(run: Path) -> dict[str, list[str]]:
    j = json.loads((run / "judge/judge_findings.json").read_text())
    return {f["finding"]: f["columns"] for f in j["findings"]}


def act_sets(dec: dict, columns_of: dict, rename: dict) -> list[tuple[str, frozenset, list[str]]]:
    return [
        (r["key"], frozenset(rename.get(c, c) for c in columns_of[r["finding"]]), columns_of[r["finding"]])
        for r in dec["decisions"]
        if r["decision"] == "Act"
    ]


def main() -> None:
    rows, g1_hit, g1_n, g2_lost, g2_n = [], 0, 0, 0, 0
    detail = {}
    for name in raw_sets.SETS:
        s = open_sets.SETS[name]
        r_dir, p_dir = WORK / f"R_{name}", WORK / f"P_{name}"
        table = common.read_table(r_dir / "table.csv")
        after = key.after(name, list(table.columns))
        flagged = after_outcome.flags(table, s["outcome"], raw_sets.PATIENT.get(name))
        rename = raw_sets.RENAME[name]
        dec = json.loads((r_dir / "run/decision/decisions.json").read_text())
        before = act_sets(dec, cols_of(r_dir / "run"), rename)
        guarded = copy.deepcopy(dec)
        after_outcome.apply(guarded, cols_of(r_dir / "run"), flagged)
        still = {k for k, _, _ in act_sets(guarded, cols_of(r_dir / "run"), {})}
        p_dec = json.loads((p_dir / "run/decision/decisions.json").read_text())
        p_act = {cs for _, cs, _ in act_sets(p_dec, cols_of(p_dir / "run"), {})}
        is_after = [(k, raw) for k, _, raw in before if any(c in after for c in raw)]
        is_real = [(k, cs) for k, cs, _ in before if cs in p_act]
        g1_n += len(is_after)
        g1_hit += sum(k not in still for k, _ in is_after)
        g2_n += len(is_real)
        g2_lost += sum(k not in still for k, _ in is_real)
        tp = sum(c in after for c in flagged)
        rows.append(
            f"| {name} | {len(before)} | {len(still)} | {sum(k not in still for k, _ in is_after)} of {len(is_after)} | "
            f"{sum(k not in still for k, _ in is_real)} of {len(is_real)} | {len(flagged)} | {tp} | {len(after)} |"
        )
        detail[name] = {
            "act_before": [k for k, _, _ in before],
            "act_after_guard": sorted(still),
            "after_items_still_on_act": [k for k, _ in is_after if k in still],
            "real_items_moved_off": [k for k, _ in is_real if k not in still],
            "flagged": flagged,
            "flagged_but_key_says_before": sorted(c for c in flagged if c not in after),
            "key_after_not_flagged": sorted(c for c in after if c not in flagged),
        }
    g1 = g1_n > 0 and g1_hit / g1_n >= 0.80
    g2 = g2_lost <= 2
    L = [
        "# After-outcome guard: result",
        "",
        "Rules and pass lines: `paper/after_outcome/BARS.md` (committed before any run). Applied to the arm R",
        "runs (raw tables) of the Clean go/no-go test. G3 (guard off changes nothing) is checked by the tests.",
        "",
        "| Check | Pass line | Result | Pass |",
        "|---|---|---|---|",
        f"| G1 Catches after-outcome items | at least 80% leave Act | {g1_hit} of {g1_n} | {'Pass' if g1 else 'Fail'} |",
        f"| G2 Keeps real items | at most 2 of P's items leave Act | {g2_lost} of {g2_n} left | {'Pass' if g2 else 'Fail'} |",
        "",
        "## Per table",
        "",
        "| Table | Act before | Act with guard | After-items moved off | Real items moved off | Columns flagged | "
        "of them after (key) | After columns (key) |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## Detail",
        "",
    ]
    for n, d in detail.items():
        L.append(
            f"- **{n}**: after-items still on Act: {', '.join(d['after_items_still_on_act']) or 'none'}. "
            f"Real items moved off: {', '.join(d['real_items_moved_off']) or 'none'}. "
            f"Flagged but the key says before: {', '.join(d['flagged_but_key_says_before']) or 'none'}."
        )
    (OUT / "after_outcome.md").write_text("\n".join(L) + "\n")
    (OUT / "after_outcome.json").write_text(
        json.dumps({"g1": [g1_hit, g1_n, g1], "g2": [g2_lost, g2_n, g2], "detail": detail}, indent=1)
    )
    print("\n".join(L))


if __name__ == "__main__":
    main()
