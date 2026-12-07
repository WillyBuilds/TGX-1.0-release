"""Run the Clean go/no-go test (rules: BARS.md). Throwaway: not part of the engine.

  python paper/clean_gonogo/run.py arms       # P, R, C on the 8 development tables; D0, D1 on 4 of them
  python paper/clean_gonogo/run.py outside    # Q4: the outside check for P, R and C
  python paper/clean_gonogo/run.py score      # Q1 to Q4, guards, verdict -> reports/paper/clean_gonogo.md/.json

Work files go to datasets/_cache/_paper/clean_gonogo/ (not committed). Totals and finding names only.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT / "engine", ROOT / "datasets", ROOT / "paper", HERE):
    sys.path.insert(0, str(p))

import clean_v0  # noqa: E402
import raw_sets  # noqa: E402

import common  # noqa: E402
import open_sets  # noqa: E402

WORK = open_sets.CACHE / "_paper" / "clean_gonogo"
TIME_LIMIT = 3600
DIRT_SETS = ["ist", "crash2", "rhc", "ed_electrolytes"]
WORKERS = int(os.environ.get("GONOGO_WORKERS", "3"))


# --------------------------------------------------------------------------------------------- planted dirt


def plant_dirt(df: pd.DataFrame, outcome: str, patient: str | None, seed: int = 7) -> pd.DataFrame:
    """Arm D dirt, as fixed in BARS.md."""
    rng = np.random.default_rng(seed)
    t = df.copy()
    n = len(t)
    skip = {outcome} | ({patient} if patient else set())
    for c in t.columns:
        if c in skip or not (t[c].dtype == object or pd.api.types.is_string_dtype(t[c])):
            continue
        rows = np.flatnonzero((rng.random(n) < 0.10) & t[c].notna().to_numpy())
        kinds = rng.integers(0, 3, len(rows))
        vals = t[c].to_numpy(dtype=object).copy()
        for r, k in zip(rows, kinds):
            v = str(vals[r])
            vals[r] = v.upper() if k == 0 else v.lower() if k == 1 else v + " "
        t[c] = vals
    nums = [
        c
        for c in t.columns
        if c not in skip
        and pd.api.types.is_numeric_dtype(t[c])
        and not pd.api.types.is_bool_dtype(t[c])
        and t[c].nunique() > 10
        and str(c).lower() != "age"
    ][:2]
    for c in nums:
        rows = rng.random(n) < 0.03
        t[c] = t[c].astype(float).where(~rows, 999.0)
    for c in t.columns:
        if str(c).lower() == "age" and pd.api.types.is_numeric_dtype(t[c]):
            rows = rng.random(n) < 0.01
            t[c] = t[c].astype(float).where(~rows, rng.uniform(150, 300, n).round())
    copies = t.iloc[np.flatnonzero(rng.random(n) < 0.03)]
    return pd.concat([t, copies], ignore_index=True)


# ------------------------------------------------------------------------------------------------ the arms


def tables() -> list[dict]:
    jobs = []
    for name in raw_sets.SETS:
        s = open_sets.SETS[name]
        prepared = common.read_table(open_sets.build(name))
        out, patient = s["outcome"], s.get("patient")
        back = {v: k for k, v in raw_sets.RENAME[name].items()}
        r = raw_sets.raw(name)
        rp = raw_sets.PATIENT.get(name)
        c, log = clean_v0.clean(r, out, rp)
        arms = {
            "P": (prepared, patient, s.get("group")),
            "R": (r, rp, back.get(s.get("group"), s.get("group"))),
            "C": (c, rp, back.get(s.get("group"), s.get("group"))),
        }
        if name in DIRT_SETS:
            d = plant_dirt(prepared, out, patient)
            d1, log_d = clean_v0.clean(d, out, patient)
            arms |= {"D0": (d, patient, s.get("group")), "D1": (d1, patient, s.get("group"))}
            (WORK / f"D1_{name}").mkdir(parents=True, exist_ok=True)
            (WORK / f"D1_{name}" / "clean_log.json").write_text(json.dumps(log_d, indent=1, default=str))
        (WORK / f"C_{name}").mkdir(parents=True, exist_ok=True)
        (WORK / f"C_{name}" / "clean_log.json").write_text(json.dumps(log, indent=1, default=str))
        for arm, (df, pat, group) in arms.items():
            d = WORK / f"{arm}_{name}"
            d.mkdir(parents=True, exist_ok=True)
            df.to_csv(d / "table.csv", index=False)
            jobs.append(
                dict(
                    arm=arm,
                    set=name,
                    dir=d,
                    outcome=out,
                    patient=pat,
                    group=group if group in df.columns else None,
                    rows=len(df),
                    cols=df.shape[1],
                )
            )
        print(f"tables ready: {name}", flush=True)
    return jobs


def run_job(j: dict) -> dict:
    d: Path = j["dir"]
    res = {k: (str(v) if isinstance(v, Path) else v) for k, v in j.items()}
    if (d / "result.json").exists():
        return json.loads((d / "result.json").read_text())
    cmd = [
        sys.executable,
        str(ROOT / "engine/pipeline.py"),
        str(d / "table.csv"),
        "--outcome",
        j["outcome"],
        "--out",
        str(d / "run"),
        "--steady",
        "0",
    ]
    if j["group"]:
        cmd += ["--group", j["group"]]
    if j["patient"]:
        cmd += ["--patient", j["patient"]]
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        log, _ = p.communicate(timeout=TIME_LIMIT)
        status = "ran" if (d / "run/brief/brief.json").exists() else "crashed or no brief"
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        log, _ = p.communicate()
        status = f"no result after {TIME_LIMIT} s"
    (d / "run.log").write_text(log or "")
    res |= {"status": status, "seconds": round(time.time() - t0)}
    if status != "ran":
        res["error"] = ([x for x in (log or "").strip().splitlines() if x.strip()][-1:] or ["no output"])[0][:300]
    (d / "result.json").write_text(json.dumps(res, indent=1))
    print(f"{j['arm']:<3} {j['set']:<18} {status:<22} {res['seconds']:>5} s", flush=True)
    return res


def arms() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    jobs = tables()
    jobs.sort(key=lambda j: -j["rows"] * j["cols"])  # the longest first
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(run_job, jobs))


# ------------------------------------------------------------------------------------------- Q4 outside check


def outside() -> None:
    import judge
    import ml_explore
    import outside_check as oc

    for tag, (name, kind, drop) in raw_sets.OUTSIDE.items():
        s = open_sets.SETS[name]
        out = s["outcome"]
        prepared = common.read_table(open_sets.build(name))
        m, col, _ = oc.split(name, kind, prepared)
        r = raw_sets.raw(name).reset_index(drop=True)
        if len(r) != len(prepared):
            raise SystemExit(f"{tag}: raw and prepared rows do not line up")
        r = r.drop(columns=drop)
        for arm in ("P", "R", "C"):
            d = WORK / "outside" / f"{arm}_{tag}"
            if (d / "outside.json").exists():
                continue
            d.mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            if arm == "P":
                inside, outside_, split_col = prepared[m], prepared[~m], col
            else:
                inside, outside_, split_col = r[m], r[~m], "__none__"
                if arm == "C":
                    plan = clean_v0.fit(inside, out)
                    inside, _ = clean_v0.apply(inside, plan)
                    outside_, _ = clean_v0.apply(outside_, plan)
            inside, outside_ = inside.reset_index(drop=True), outside_.reset_index(drop=True)
            group = s.get("group") if s.get("group") in inside.columns else None
            ml = ml_explore.run(inside, out, group)
            j = judge.judge(inside, out, ml)
            inside_c, _ = common.clean(inside, out)
            outside_c, _ = common.clean(outside_, out)
            recs = oc.outside_test(j, inside_c, outside_c, split_col)
            grade = {x["finding"]: x["grade"] for x in j["findings"]}
            (d / "outside.json").write_text(
                json.dumps(
                    {
                        "run": tag,
                        "arm": arm,
                        "grades": j["grade_counts"],
                        "shuffled_columns": {c: grade[c] for c in j["negative_controls"]},
                        "findings": recs,
                        "seconds": round(time.time() - t0),
                    },
                    indent=1,
                    default=str,
                )
            )
            a = [x for x in recs if x["grade"] == "A" and x["tested"]]
            print(
                f"outside {arm} {tag:<22} grade A tested {len(a)} repeat {sum(x['repeats'] for x in a)}"
                f"  {round(time.time() - t0)} s",
                flush=True,
            )


# ----------------------------------------------------------------------------------------------------- score


def _act(run_dir: Path, rename: dict) -> tuple[list[frozenset], list[frozenset], dict]:
    """Act and Watch items as sets of prepared-table column names; plus the judge findings."""
    j = json.loads((run_dir / "judge/judge_findings.json").read_text())
    cols = {f["finding"]: f["columns"] for f in j["findings"]}
    dec = json.loads((run_dir / "decision/decisions.json").read_text())["decisions"]

    def key(f):
        return frozenset(rename.get(c, c) for c in cols.get(f, [f]))

    act = [key(x["finding"]) for x in dec if x["decision"] == "Act"]
    watch = [key(x["finding"]) for x in dec if x["decision"] == "Watch"]
    return act, watch, j


def _ab_shuffled(j: dict) -> int:
    g = {f["finding"]: f["grade"] for f in j["findings"]}
    return sum(g.get(c) in ("A", "B") for c in j["negative_controls"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["arms", "outside", "score"])
    a = ap.parse_args()
    if a.what == "arms":
        arms()
    elif a.what == "outside":
        outside()
    else:
        import score

        score.main()
