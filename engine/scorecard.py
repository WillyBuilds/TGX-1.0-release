"""The scorecard: TGX on every open dataset in datasets/open_sets.py, one row each.

  python engine/scorecard.py                      # every set
  python engine/scorecard.py --only rhc crash2    # some
  python engine/scorecard.py --no-locked          # what an improvement loop is allowed to see

Per set: did it run, how long, the three models' AUC, grades, the Act list, the grade of the shuffled (fake)
columns, the brief's number check, and every alarm. Writes reports/scorecard/scorecard.json and scorecard.md.
The full output of each run stays in datasets/_cache/NAME/run/ (not committed).

Each set runs in its own process with a time limit (TGX_SCORECARD_TIME_LIMIT seconds, default 3600), so one
table that hangs cannot take the others with it. Totals and rates only: no row is written.

What the scorecard can and cannot say: on a table with no known answer it checks safety (it runs, fake columns
never pass, the page's numbers are traced), not whether the Act list is right.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "datasets"))
import importlib.util  # noqa: E402

import open_sets  # noqa: E402

_spec = importlib.util.spec_from_file_location("answer_keys_open_sets", ROOT / "answer_keys/open_sets.py")
keys = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(keys)

OUT = ROOT / "reports/scorecard"
TIME_LIMIT = int(os.environ.get("TGX_SCORECARD_TIME_LIMIT", "3600"))


def steadiness(name: str, splits: int) -> dict:
    """The same table on `splits` other splits (another seed for the unseen rows, the models and the shuffled
    columns): how often each finding is on the Act list, and how often a shuffled column is graded A or B."""
    import common
    import decision
    import stability

    s = open_sets.SETS[name]
    df = common.read_table(open_sets.CACHE / name / "table.csv")
    # seeds 101 and up: not the splits the pipeline itself uses to decide what stays on Act (seeds 1 to 5 above
    # the usual one), so this measures the finished Act list on splits it has never been checked against
    runs = [
        stability.one_split(df, s["outcome"], common.SEED + 100 + i, s.get("group"), patient=s.get("patient"))
        for i in range(1, splits + 1)
    ]
    counts = decision.steadiness_of(runs, match_claim=True)
    return {
        "other_splits": splits,
        "on_act": dict(sorted(counts["on_act"].items(), key=lambda kv: -kv[1])),
        "on_act_by_claim": counts["on_act_by_claim"],
        "shuffled_a_or_b": sum(g in ("A", "B") for r in runs for g in r["controls"].values()),
        "shuffled_checked": sum(len(r["controls"]) for r in runs),
    }


def held(r: dict, key: str) -> int:
    """In how many of the other splits this Act item (key = "finding|group") was on Act again as the same link:
    same column, same group, same direction (fix of 20 Nov, fault 3; before, the column alone was matched)."""
    claim = dict(zip(r["act"], r.get("act_claims", []))).get(key)
    return r["steadiness"].get("on_act_by_claim", {}).get(claim, 0)


def _steady_cell(r: dict) -> str:
    """Of the Act items of the usual run: how many are on Act in at least 4 of 5 other splits (80%)."""
    st = r.get("steadiness")
    if not st:
        return "not run"
    need = 0.8 * st["other_splits"]
    if "on_act_by_claim" in st and "act_claims" in r:
        names = r["act_claims"]
        return f"{sum(st['on_act_by_claim'].get(n, 0) >= need for n in names)} of {len(names)}"
    names = [k.split("|")[0] for k in r["act"]]
    return f"{sum(st['on_act'].get(n, 0) >= need for n in names)} of {len(names)}"


def run_one(name: str) -> dict:
    """Run the pipeline and check its results against the answer key for one dataset."""
    s = open_sets.SETS[name]
    row = {"set": name, "title": s["title"], "locked": s["locked"], "outcome": s["outcome"], "status": "ran"}
    try:
        table = open_sets.build(name)
    except BaseException as e:  # a download or a file check that failed
        return row | {"status": "could not build the table", "error": str(e)[:300]}
    run_dir = table.parent / "run"
    cmd = [
        sys.executable,
        str(ROOT / "engine/pipeline.py"),
        str(table),
        "--outcome",
        s["outcome"],
        "--out",
        str(run_dir),
        "--dataset",
        s["title"],
    ]
    for opt in ("group", "patient", "date"):
        if s.get(opt):
            cmd += [f"--{opt}", s[opt]]
    for stale in ("decision/decisions.json", "brief/brief.html"):  # a crashed run must not be read as the last one
        (run_dir / stale).unlink(missing_ok=True)
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        log, _ = p.communicate(timeout=TIME_LIMIT)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return row | {"status": f"no result after {TIME_LIMIT} s", "seconds": TIME_LIMIT}
    row["seconds"] = round(time.time() - t0)
    (table.parent / "run.log").write_text(log)
    if not (run_dir / "decision/decisions.json").exists():
        last = [x for x in log.strip().splitlines() if x.strip()][-1:] or ["no output"]
        return row | {"status": "crashed", "error": last[0][:300]}
    ml = json.loads((run_dir / "ml_findings.json").read_text())
    j = json.loads((run_dir / "judge/judge_findings.json").read_text())
    d = json.loads((run_dir / "decision/decisions.json").read_text())
    grade = {r["finding"]: r["grade"] for r in j["findings"]}
    import decision

    row |= {
        "rows": ml["rows"],
        "columns": len(ml["columns_used"]),
        "outcome_rate": round(ml["outcome_rate"], 4),
        "split_by_patient": ml.get("split_by_patient", False),
        "auc": {m: round(v["auc"], 3) for m, v in j["prediction_check"].items() if isinstance(v, dict) and "auc" in v},
        "tests": j["tests_in_family"],
        "grades": j["grade_counts"],
        "decisions": d["counts"],
        "act": [r["key"] for r in d["decisions"] if r["decision"] == "Act"],
        "act_claims": [
            decision.claim_key(r["finding"], r["focus"], r["direction"])
            for r in d["decisions"]
            if r["decision"] == "Act"
        ],
        "shuffled_columns": {c: grade[c] for c in j["negative_controls"]},
        "alarms": d["alarms"],
        "dowhy_errors": len(j["dowhy_errors"]),
        "number_check": "Pass" if (run_dir / "brief/brief.html").exists() else "Fail",
    }
    if p.returncode != 0:
        row["status"] = "ran, with an alarm"
    import pandas as pd

    row["answer_key"] = keys.check(name, j, ml, pd.read_csv(table, low_memory=False))
    row["control_chart"] = _chart(run_dir)
    row["details"] = _details(run_dir, s.get("patient"))
    return row


def recheck(row: dict) -> dict:
    """The answer key again, from the run already in the cache (no new run)."""
    import pandas as pd

    d = open_sets.CACHE / row["set"]
    if "grades" in row and (d / "run/judge/judge_findings.json").exists():
        row["answer_key"] = keys.check(
            row["set"],
            json.loads((d / "run/judge/judge_findings.json").read_text()),
            json.loads((d / "run/ml_findings.json").read_text()),
            pd.read_csv(d / "table.csv", low_memory=False),
        )
        row["control_chart"] = _chart(d / "run")
        row["details"] = _details(d / "run", open_sets.SETS[row["set"]].get("patient"))
    return row


def _chart(run_dir: Path) -> str:
    """What section 1 of the brief says about change over time, or why it says nothing."""
    f = run_dir / "brief/brief.json"
    if not f.exists():
        return "no brief"
    c = json.loads(f.read_text()).get("control_chart") or {}
    if not c.get("n_points"):
        return "no dates"
    return (
        f"{c['verdict']} ({c['n_points']} {c['basis']}s, {c['outside_limits']} outside the limits, "
        f"{c['longest_run_points']} points in a run)"
    )


COUNT_KEY = re.compile(r"^(n|n_.*|.*_n|rows|rows_.*|patients|stays)$")


def _small_groups(o, found: list, key: str = "") -> list:
    """Every group size from 1 to 9 written anywhere in a run's output (there must be none)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool) and COUNT_KEY.match(k) and k != "n_points":
                if 0 < v < 10:
                    found.append(f"{k}={v}")
            else:
                _small_groups(v, found, k)
    elif isinstance(o, list):
        for x in o:
            _small_groups(x, found, key)
    return found


def _details(run_dir: Path, patient: str | None) -> dict:
    """Per-part numbers for the feature map, read from one run's files."""
    j = json.loads((run_dir / "judge/judge_findings.json").read_text())
    d = json.loads((run_dir / "decision/decisions.json").read_text())
    ml_cols = json.loads((run_dir / "ml_findings.json").read_text())["columns_used"]
    found: list = []
    for f in sorted(run_dir.rglob("*.json")):
        _small_groups(json.loads(f.read_text()), found)
    real = [r for r in j["findings"] if r["source"] != "negative_control"]
    issues = lambda r, k: " ".join(r["checks"].get(k, {}).get("issues") or [])  # noqa: E731
    act = [r for r in d["decisions"] if r["decision"] == "Act"]
    rng = [r.get("odds_ratio_unseen") or {} for r in act]
    models = [v for v in j["prediction_check"].values() if isinstance(v, dict) and "pass" in v]
    return {
        "group_sizes_under_10_written": len(found),
        "patient_column_tested": bool(
            patient and (patient in ml_cols or any(patient in r["finding"].split(" x ") for r in j["findings"]))
        ),
        "held_as_possible_leak": sorted(r["finding"] for r in real if "possible leak" in issues(r, "data_quality")),
        "size_could_not_be_measured": sorted(
            r["finding"] for r in real if "could not be measured" in issues(r, "big_enough")
        ),
        "grade_b_for_data_quality_only": sum(r["grade"] == "B" and "data quality" in r["why"] for r in real),
        "act_items_whose_range_includes_no_effect": sum(
            1 for o in rng if o.get("lo") is not None and o["lo"] <= 1 <= o["hi"]
        ),
        "models_passing_calibration": f"{sum(m['pass'] for m in models)} of {len(models)}",
    }


def _key_cell(r: dict) -> str:
    k = [x for x in r.get("answer_key", []) if x["verdict"] != "Info"]
    return f"{sum(x['verdict'] == 'Pass' for x in k)} of {len(k)}" if k else "no key yet"


def to_markdown(rows: list[dict]) -> str:
    """Render the dataset scorecard as Markdown."""
    ran = [r for r in rows if "grades" in r]
    fake = [g for r in ran for g in r["shuffled_columns"].values()]
    L = [
        "# Scorecard: TGX on open datasets",
        "",
        "Made by `python engine/scorecard.py`. Sources and licences: `python datasets/open_sets.py --list`."
        + (
            " The rows were made on GitHub Actions and copied here. The `engine` field of each row in the JSON "
            "file was added by hand and says which version made it."
            if any("engine" in r for r in rows)
            else ""
        ),
        "",
        f"- Sets that ran to the end: {len(ran)} of {len(rows)}.",
        f"- Shuffled (fake) columns graded A or B: {sum(g in 'AB' for g in fake)} of {len(fake)}.",
        f"- Number check on the brief: {sum(r['number_check'] == 'Pass' for r in ran)} of {len(ran)} pass.",
        "- Answer keys (what the paper found, read in its abstract): "
        + ", ".join(
            f"{sum(x['verdict'] == v for r in ran for x in r.get('answer_key', []))} {v}"
            for v in ("Pass", "Partial", "Fail")
        )
        + f"; {sum(not r.get('answer_key') for r in ran)} sets have no key yet (not checked).",
        "",
        "| Set | Rows | Columns | Outcome rate | AUC (EBM / LightGBM / logistic) | A | B | C | ? | Act | Fake columns "
        "| Number check | Answer key | Act items that are steady | Seconds | Status |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        name = r["set"] + (" (locked)" if r["locked"] else "")
        if "grades" not in r:
            L.append(
                f"| {name} | | | | | | | | | | | | | | {r.get('seconds', '')} | {r['status']}: {r.get('error', '')} |"
            )
            continue
        g, a = r["grades"], r["auc"]
        L.append(
            f"| {name} | {r['rows']:,} | {r['columns']} | {100 * r['outcome_rate']:.1f}% | "
            f"{a.get('ebm')} / {a.get('lightgbm')} / {a.get('logistic')} | {g['A']} | {g['B']} | {g['C']} | "
            f"{g['?']} | {r['decisions']['Act']} | {' '.join(r['shuffled_columns'].values())} | "
            f"{r['number_check']} | {_key_cell(r)} | {_steady_cell(r)} | {r['seconds']} | {r['status']} |"
        )
    L += ["", "## Act lists (links, never proven causes)", ""]
    for r in ran:
        L.append(f"- **{r['set']}** ({r['outcome']}): " + ("; ".join(k.split("|")[-1] for k in r["act"]) or "nothing"))
    st = [r for r in ran if r.get("steadiness")]
    if st:
        n = st[0]["steadiness"]["other_splits"]
        L += [
            "",
            f"## How steady is each Act list? ({n} other splits per set)",
            "",
            f"Steady = on the Act list, as the same link (same group, same direction), in at least "
            f"{int(-(-0.8 * n // 1))} of {n} other splits. Shuffled columns "
            f"graded A or B on those splits: {sum(r['steadiness']['shuffled_a_or_b'] for r in st)} of "
            f"{sum(r['steadiness']['shuffled_checked'] for r in st)}.",
            "",
        ]
        for r in st:
            mine = set(r.get("act_claims", []))
            other: dict = {}  # links on Act on another split that are not an Act item of the usual run
            for claim, count in r["steadiness"].get("on_act_by_claim", {}).items():
                if claim not in mine:
                    finding, group, _ = json.loads(claim)
                    other[group or finding] = other.get(group or finding, 0) + count
            L.append(
                f"- **{r['set']}**: "
                + "; ".join(f"{k.split('|')[-1]} {held(r, k)}/{n}" for k in r["act"])
                + (
                    "."
                    if not other
                    else ". On Act on other splits only: " + "; ".join(f"{f} {c}/{n}" for f, c in other.items()) + "."
                )
            )
    L += ["", "## Real change or noise (control chart, only where the table has dates)", ""]
    L += [f"- **{r['set']}**: {r['control_chart']}" for r in ran if r.get("control_chart", "no dates") != "no dates"]
    det = [r for r in ran if r.get("details")]
    if det:
        leak = [
            f"{r['set']}: {', '.join(r['details']['held_as_possible_leak'])}"
            for r in det
            if r["details"]["held_as_possible_leak"]
        ]
        size = [
            f"{r['set']}: {', '.join(r['details']['size_could_not_be_measured'])}"
            for r in det
            if r["details"]["size_could_not_be_measured"]
        ]
        L += [
            "",
            "## Per-part numbers (for docs/feature-map.md)",
            "",
            f"- Group sizes under 10 written anywhere in the output: "
            f"{sum(r['details']['group_sizes_under_10_written'] for r in det)} (in {len(det)} runs).",
            f"- Runs where the patient column was tested as a finding: "
            f"{sum(r['details']['patient_column_tested'] for r in det)}.",
            f'- Act items whose range on the unseen rows includes "no effect": '
            f"{sum(r['details']['act_items_whose_range_includes_no_effect'] for r in det)}.",
            f"- Findings at grade B for data quality only: "
            f"{sum(r['details']['grade_b_for_data_quality_only'] for r in det)}.",
            "- Columns held back as a possible leak: " + ("; ".join(leak) or "none") + ".",
            "- Findings whose size could not be measured: " + ("; ".join(size) or "none") + ".",
            "- Models passing the calibration check: "
            + "; ".join(f"{r['set']} {r['details']['models_passing_calibration']}" for r in det)
            + ".",
        ]
    L += [
        "",
        "## Answer keys",
        "",
        "| Set | What the paper found | Paper says | TGX says | Verdict |",
        "|---|---|---|---|---|",
    ]
    for r in ran:
        for x in r.get("answer_key", []):
            L.append(f"| {r['set']} | {x['key']} | {x['paper']} | {x['tgx']} | {x['verdict']} |")
    L += [
        "",
        "Papers: " + "; ".join(f"{k}: {v}" for k, v in keys.PAPERS.items()) + ".",
        "Pass: the paper's link at grade A or B in the same direction, or a count, a rate (within 0.25 points), "
        "a ranking or a null result of the paper found again. Partial: same direction, but TGX grades it C or ?. "
        "Info rows are not counted. Links, never proven causes.",
    ]
    alarms = [(r["set"], x) for r in ran for x in r["alarms"]]
    if alarms:
        L += ["", "## Alarms", ""] + [f"- **{s}**: {x}" for s, x in alarms]
    L += ["", "Locked sets are never shown to an improvement loop. Totals and rates only; no row-level output.", ""]
    return "\n".join(L)


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--no-locked", action="store_true")
    ap.add_argument("--locked-only", action="store_true", help="the hold-out run: only the locked sets")
    ap.add_argument("--splits", type=int, default=0, help="also run this many other splits per set (steadiness)")
    ap.add_argument("--fresh", action="store_true", help="do not keep rows from the scorecard already on disk")
    ap.add_argument("--rows-out", type=Path, help="write only the rows of this run here (for a run in parts)")
    ap.add_argument("--merge", type=Path, nargs="*", help="row files from a run in parts, to put together")
    ap.add_argument("--recheck", action="store_true", help="only redo the answer keys, from the runs in the cache")
    ap.add_argument("--out", type=Path, help="write the scorecard here instead of reports/scorecard (a check run)")
    a = ap.parse_args()
    global OUT
    if a.out:
        OUT = a.out
    if a.merge is not None:
        got = {r["set"]: r for f in a.merge for r in json.loads(f.read_text())}
        rows = [got[k] for k in open_sets.SETS if k in got]
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "scorecard.json").write_text(json.dumps(rows, indent=1))
        (OUT / "scorecard.md").write_text(to_markdown(rows))
        print(to_markdown(rows))
        return
    if a.recheck:
        rows = [recheck(r) for r in json.loads((OUT / "scorecard.json").read_text())]
        (OUT / "scorecard.json").write_text(json.dumps(rows, indent=1))
        (OUT / "scorecard.md").write_text(to_markdown(rows))
        print(to_markdown(rows))
        return
    names = [
        n
        for n, s in open_sets.SETS.items()
        if (not a.only or n in a.only) and not (a.no_locked and s["locked"]) and not (a.locked_only and not s["locked"])
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    old = {}
    if (
        a.only and not a.fresh and (OUT / "scorecard.json").exists()
    ):  # a partial run updates its rows and keeps the rest
        old = {r["set"]: r for r in json.loads((OUT / "scorecard.json").read_text())}
    for n in names:
        old[n] = run_one(n)
        r = old[n]
        if a.splits and "grades" in r:
            r["steadiness"] = steadiness(n, a.splits)
        print(
            f"{n:<20} {r['status']:<22} {r.get('seconds', '')} s  grades {r.get('grades', '')}  "
            f"act {len(r.get('act', []))}  fake {r.get('shuffled_columns', '')}",
            flush=True,
        )
        rows = [old[k] for k in open_sets.SETS if k in old]
        (OUT / "scorecard.json").write_text(json.dumps(rows, indent=1))
        (OUT / "scorecard.md").write_text(to_markdown(rows))
        if a.rows_out:
            a.rows_out.parent.mkdir(parents=True, exist_ok=True)
            a.rows_out.write_text(json.dumps([old[k] for k in names if k in old]))


if __name__ == "__main__":
    main()
