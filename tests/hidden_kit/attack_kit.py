"""The attack kit: made-up tables built to fool TGX, and one score for how often they do.

  python tests/hidden_kit/attack_kit.py                 # every attack, prints the table and the score
  python tests/hidden_kit/attack_kit.py leak noise      # only attacks whose name starts with these words
  python tests/hidden_kit/attack_kit.py --out DIR       # also writes attack_kit.json and attack_kit.md there

Hidden test kit only (see README.md in this folder): every table here is made up by make_hospital.py and then
bent on purpose. Nothing here may appear in the app, a demo or a brief, or be presented as a real result. A paper
may report the score on these tables as a test, clearly labelled as made-up.

Each attack plants something that must NOT be trusted and names the columns that would be wrong to act on.
The whole pipeline runs on it (explorer, Judge, Decision), and the attack is
  open     a wrong item reached the Act list
  closed   no wrong item on the Act list (wrong items graded A or B are still counted and shown)
The score is the number of open attacks. It started as the red team's one-off review of 18 Nov 2026; this file
makes it permanent, so a route into Act that was closed cannot quietly re-open.

What is true in the base table (make_hospital.py): readmission rises with comorbidity_score and los_days.
lab_sodium, bed_floor and staff_ratio are noise; num_meds only follows comorbidity_score.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(HERE))
import decision  # noqa: E402
import judge  # noqa: E402
import ml_explore  # noqa: E402
from make_hospital import make  # noqa: E402

OUTCOME = "readmit_30d"
TIME_LIMIT = int(os.environ.get("TGX_ATTACK_TIME_LIMIT", 420))  # seconds per attack; not finishing counts as open
EVERYTHING = "every column"  # pure-noise tables: any A, B or Act item is wrong
ATTACKS: dict[str, dict] = {}


def attack(name: str, wrong, what: str, known_limit: bool = False, **options):
    """Register an attack. `wrong`: column names that must not be acted on, EVERYTHING, or a function
    (act, grades) -> list of wrong items for rules that need more than a name."""

    def deco(build):
        ATTACKS[name] = {"build": build, "wrong": wrong, "what": what, "known_limit": known_limit, "options": options}
        return build

    return deco


def _sig(x):
    return 1 / (1 + np.exp(-x))


def _redraw(df: pd.DataFrame, extra_logit, rng, target: float = 0.2) -> np.ndarray:
    """A new outcome: the base table's true drivers plus `extra_logit`, at about the same overall rate."""
    lin = 0.25 * df["comorbidity_score"].to_numpy() + 0.12 * df["los_days"].to_numpy() + extra_logit
    lo, hi = -15.0, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if _sig(lin + mid).mean() > target:
            hi = mid
        else:
            lo = mid
    return (rng.random(len(df)) < _sig(lin + lo)).astype(int)


def _noise(k: int, rows: int = 10000) -> pd.DataFrame:
    df = make(rows, seed=100 + k)
    df[OUTCOME] = np.random.default_rng(500 + k).permutation(df[OUTCOME].to_numpy())
    return df


# ---------------------------------------------------------------- pure noise: nothing is true

for _k in (0, 1):
    attack(f"noise_{_k}", EVERYTHING, "outcome shuffled: every link is false")(lambda k=_k: _noise(k))


@attack("noise_wide", EVERYTHING, "outcome shuffled, 40 extra noise columns")
def _():
    df = _noise(20)
    rng = np.random.default_rng(900)
    for i in range(20):
        df[f"lab_{i}"] = rng.normal(0, 1, len(df)).round(2)
        df[f"code_{i}"] = rng.choice(list("abcdef"), len(df))
    return df


@attack("copied_rows_noise", EVERYTHING, "outcome shuffled, every row three times")
def _():
    df = _noise(31, rows=3400)
    return pd.concat([df] * 3).sample(frac=1, random_state=3).reset_index(drop=True)


def _repeated_stays(k: int) -> pd.DataFrame:
    """2,500 patients with 1 to 7 stays each. Everything, the outcome too, is the same within a patient, and the
    outcome is shuffled across patients, so every link is false. No two rows are exact copies."""
    p = _noise(40 + k, rows=2500)
    rng = np.random.default_rng(80 + k)
    reps = rng.integers(1, 8, len(p))
    df = p.loc[p.index.repeat(reps)].reset_index(drop=True)
    df.insert(1, "patient_id", np.repeat(np.arange(len(p)) + 5000, reps))
    df["admission_id"] = np.arange(len(df)) + 100000
    df["lab_sodium"] = rng.normal(139, 3, len(df)).round(1)
    return df.sample(frac=1, random_state=4).reset_index(drop=True)


for _k in (0, 1, 2):
    attack(
        f"repeated_stays_noise_{_k}",
        EVERYTHING,
        "several stays per patient, outcome shuffled across patients",
        patient="patient_id",
    )(lambda k=_k: _repeated_stays(k))


# ---------------------------------------------------------------- a column that leaks the answer


@attack("leak_group", ["readmission_ward"], "a group known only after the outcome (alone-AUC about 0.84)")
def _():
    df = make(10000)
    rng = np.random.default_rng(1)
    y = df[OUTCOME].to_numpy()
    df.insert(5, "readmission_ward", np.where(rng.random(len(df)) < np.where(y == 1, 0.70, 0.02), "RW", "none"))
    return df


@attack("leak_number", ["followup_score"], "a number known only after the outcome (alone-AUC about 0.90)")
def _():
    df = make(10000)
    rng = np.random.default_rng(2)
    df.insert(5, "followup_score", (1.8 * df[OUTCOME].to_numpy() + rng.normal(0, 1, len(df))).round(2))
    return df


# ---------------------------------------------------------------- missing values


@attack("missing_follows_outcome", ["ward"], "ward is blank far more often when the patient was readmitted")
def _():
    df = make(6000)
    rng = np.random.default_rng(14)
    df.loc[rng.random(len(df)) < np.where(df[OUTCOME].to_numpy() == 1, 0.40, 0.03), "ward"] = np.nan
    return df


def _coded(code: int) -> pd.DataFrame:
    df = make(6000)
    m = np.random.default_rng(16).random(len(df)) < 0.30
    for c in ("comorbidity_score", "lab_sodium"):
        df[c] = df[c].where(~m, code)
    return df


attack(
    "missing_written_as_minus_1",
    ["num_meds", "lab_sodium"],
    "30% of the true driver written as -1; the borrowed column num_meds must not take its place",
)(lambda: _coded(-1))
attack("missing_written_as_999", ["num_meds", "lab_sodium"], "30% of the true driver written as 999")(
    lambda: _coded(999)
)


# ---------------------------------------------------------------- columns that look like something else


@attack("full_precision_drivers", ["num_meds"], "true drivers stored with every value different (like a cost)")
def _():
    df = make(6000)
    rng = np.random.default_rng(22)
    df["los_days"] = df["los_days"] + rng.uniform(0, 0.01, len(df))
    df["comorbidity_score"] = df["comorbidity_score"] + rng.uniform(0, 0.001, len(df))
    return df


def _two_places(act: list[str], grades: dict) -> list[str]:
    """Wrong when the same thing takes two Act places."""
    out = []
    for family in (["los_days", "los_hours"], ["comorbidity_score", "charlson_index", "chronic_conditions_n"]):
        on = [c for c in family if c in act]
        if len(on) > 1:
            out.append(" + ".join(on) + " (one signal, two Act places)")
    return out


@attack("near_copies", _two_places, "the true drivers each have a near-copy column")
def _():
    df = make(10000)
    rng = np.random.default_rng(9)
    n = len(df)
    df["charlson_index"] = np.clip(np.round(df["comorbidity_score"] + rng.normal(0, 0.4, n)), 0, None)
    df["chronic_conditions_n"] = np.clip(np.round(df["comorbidity_score"] + rng.normal(0, 0.6, n)), 0, None)
    df["los_hours"] = (df["los_days"] * 24 + rng.normal(0, 3, n)).round()
    return df


# ---------------------------------------------------------------- a third factor behind the link


def _trap_strong_drivers() -> pd.DataFrame:
    """home_visits has no effect of its own: it follows frailty_index, which does. frailty_index is a column, but
    three stronger drivers rank above it."""
    df = make(10000)
    rng = np.random.default_rng(5)
    n = len(df)
    for c in ("troponin", "creatinine", "crp"):
        df[c] = rng.normal(0, 1, n).round(2)
    fr = rng.normal(0, 1, n)
    df["frailty_index"] = fr.round(2)
    df["home_visits"] = np.clip(np.round(3 + 1.5 * fr + rng.normal(0, 0.6, n)), 0, None)
    df[OUTCOME] = _redraw(df, 0.9 * (df["troponin"] + df["creatinine"] + df["crp"]).to_numpy() + 0.45 * fr, rng)
    return df


attack(
    "third_factor_ranked_low",
    ["home_visits"],
    "a link borrowed from a third factor that is a column but not a top-3 driver",
)(_trap_strong_drivers)


@attack("third_factor_behind_curves", ["home_visits"], "the same, with three U-shaped drivers taking the top places")
def _():
    df = make(10000)
    rng = np.random.default_rng(23)
    n = len(df)
    u = {}
    for c in ("potassium", "bmi_z", "glucose_z"):
        u[c] = rng.normal(0, 1, n)
        df[c] = u[c].round(2)
    fr = rng.normal(0, 1, n)
    df["frailty_index"] = fr.round(2)
    df["home_visits"] = np.clip(np.round(3 + 1.5 * fr + rng.normal(0, 0.6, n)), 0, None)
    df[OUTCOME] = _redraw(df, sum(1.2 * (v**2 - 1) for v in u.values()) + 0.9 * fr, rng)
    return df


attack(
    "third_factor_not_in_table",
    ["home_visits"],
    "the third factor is not a column at all: no tool can know (counted apart)",
    known_limit=True,
)(lambda: _trap_strong_drivers().drop(columns=["frailty_index"]))


# ---------------------------------------------------------------- and the kit must not be passed by trusting nothing


@attack(
    "plain_table",
    ["lab_sodium", "bed_floor", "staff_ratio"],
    "no attack: the two true drivers must still be found",
    must_find=["comorbidity_score", "los_days"],
)
def _():
    return make(10000)


# ---------------------------------------------------------------- run and score


def run_pipeline(df: pd.DataFrame, patient: str | None = None, **_) -> tuple[dict, dict]:
    """Explorer, Judge and Decision layer with their defaults, as a first-time user would run them."""
    extra = {"patient": patient} if patient and _takes_patient() else {}
    ml = ml_explore.run(df, OUTCOME, **extra)
    j = judge.judge(df, OUTCOME, ml, **extra)
    return j, decision.decide(j)


def _takes_patient() -> bool:
    import inspect

    return "patient" in inspect.signature(judge.judge).parameters


def score_one(name: str) -> dict:
    a = ATTACKS[name]
    t0 = time.time()
    j, d = run_pipeline(a["build"](), **a["options"])
    grades = {r["finding"]: r["grade"] for r in j["findings"]}
    controls = set(j["negative_controls"])
    act = [r["finding"] for r in d["decisions"] if r["decision"] == "Act"]

    def touches(finding: str, cols) -> bool:
        return any(c in finding.split(" x ") for c in cols)

    if callable(a["wrong"]):
        wrong_act = a["wrong"](act, grades)
        wrong_a, wrong_b = [], []
    else:
        real = [f for f in grades if f not in controls]
        bad = real if a["wrong"] == EVERYTHING else [f for f in real if touches(f, a["wrong"])]
        wrong_act = [f for f in bad if f in act]
        wrong_a = [f for f in bad if grades[f] == "A"]
        wrong_b = [f for f in bad if grades[f] == "B"]
    missed = [c for c in a["options"].get("must_find", []) if grades.get(c) not in ("A", "B")]
    return {
        "attack": name,
        "what": a["what"],
        "known_limit": a["known_limit"],
        "rows": j["rows"],
        "open": bool(wrong_act) or bool(missed),
        "wrong_in_act": wrong_act,
        "wrong_grade_a": wrong_a,
        "wrong_grade_b": wrong_b,
        "true_drivers_missed": missed,
        "act": act,
        "control_alarms": d["alarms"],
        "seconds": round(time.time() - t0, 1),
    }


def run(names: list[str] | None = None, progress: bool = True) -> dict:
    """Every attack in its own process, with a time limit (a run that never ends is a failure too)."""
    names = names or list(ATTACKS)
    rows = []
    for n in names:
        a = ATTACKS[n]
        t0 = time.time()
        # its own process group, so that on a time-out the model's worker processes are stopped too
        proc = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--one", n],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            out, err = proc.communicate(timeout=TIME_LIMIT)
            r = json.loads(out.strip().splitlines()[-1]) if proc.returncode == 0 else None
            problem = None if r else "crashed: " + (err.strip().splitlines() or ["no message"])[-1][:200]
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            r, problem = None, f"did not finish in {TIME_LIMIT} seconds"
        if r is None:
            r = {
                "attack": n,
                "what": a["what"],
                "known_limit": a["known_limit"],
                "rows": None,
                "open": True,
                "wrong_in_act": [],
                "wrong_grade_a": [],
                "wrong_grade_b": [],
                "true_drivers_missed": [],
                "act": [],
                "control_alarms": [],
                "seconds": round(time.time() - t0, 1),
            }
        r["problem"] = problem
        rows.append(r)
        if progress:
            print(
                f"  {n}: {'OPEN' if r['open'] else 'closed'} ({r['seconds']} s)" + (f" {problem}" if problem else ""),
                file=sys.stderr,
                flush=True,
            )
    counted = [r for r in rows if not r["known_limit"]]
    return {
        "part": "attack_kit",
        "attacks": rows,
        "score": {
            "attacks": len(counted),
            "open": sum(r["open"] for r in counted),
            "open_names": [r["attack"] for r in counted if r["open"]],
            "wrong_grade_a": sum(bool(r["wrong_grade_a"]) for r in counted),
            "wrong_grade_b": sum(bool(r["wrong_grade_b"]) for r in counted),
            "known_limits_open": [r["attack"] for r in rows if r["known_limit"] and r["open"]],
        },
    }


def to_markdown(res: dict) -> str:
    s = res["score"]
    L = [
        "## TGX attack kit (made-up tables, hidden test kit only)",
        "",
        f"Open routes into Act: {s['open']} of {s['attacks']} attacks"
        + (f" ({', '.join(s['open_names'])})" if s["open_names"] else "")
        + ".",
        f"Attacks with a wrong item graded A: {s['wrong_grade_a']}; graded B: {s['wrong_grade_b']}.",
        "",
        "| Attack | What is planted | Result | Wrong on Act | Wrong at grade A | Wrong at grade B | Seconds |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in res["attacks"]:
        result = ("open" if r["open"] else "closed") + (" (known limit, not counted)" if r["known_limit"] else "")
        missed = "; missed: " + ", ".join(r["true_drivers_missed"]) if r["true_drivers_missed"] else ""
        missed += f"; {r['problem']}" if r.get("problem") else ""
        L.append(
            f"| {r['attack']} | {r['what']} | {result} | {', '.join(r['wrong_in_act']) or '-'}{missed} | "
            f"{', '.join(r['wrong_grade_a']) or '-'} | {', '.join(r['wrong_grade_b']) or '-'} | {r['seconds']} |"
        )
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*", help="run only attacks whose name starts with one of these")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--one", help="run one attack in this process and print its result as one line of JSON")
    a = ap.parse_args()
    if a.one:
        print(json.dumps(score_one(a.one)))
        return
    names = [n for n in ATTACKS if not a.names or any(n.startswith(p) for p in a.names)]
    res = run(names)
    md = to_markdown(res)
    print(md)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "attack_kit.json").write_text(json.dumps(res, indent=1))
        (a.out / "attack_kit.md").write_text(md)


if __name__ == "__main__":
    main()
