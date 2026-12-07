"""Is the control chart's verdict right? Made-up monthly series with a known answer, scored.

  python tests/hidden_kit/chart_kit.py              # prints the score
  python tests/hidden_kit/chart_kit.py --out DIR    # also writes chart_kit.json and chart_kit.md

Made-up data only, as the rules require for this folder. Two kinds of series, 200 of each:
  steady   the true rate never changes: "real change" here is a false alarm
  changed  the true rate changes: a step up by half at the midpoint (100 series), or a slow rise to double
           over the whole period (100 series): "normal variation" here is a miss
Series differ in length (24, 36 or 60 months), size (100 to 800 patients a month) and rate (3% to 30%).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SERIES = 200


def series(rng: np.random.Generator, kind: str) -> pd.DataFrame:
    months = int(rng.choice([24, 36, 60]))
    per_month = int(rng.integers(100, 801))
    rate = float(rng.uniform(0.03, 0.30))
    t = np.arange(months)
    if kind == "step":
        true = np.where(t >= months // 2, rate * 1.5, rate)
    elif kind == "drift":
        true = rate * (1 + t / (months - 1))
    else:
        true = np.full(months, rate)
    dates = pd.period_range("2020-01", periods=months, freq="M").to_timestamp().strftime("%Y-%m-%d")
    outcomes = rng.random((months, per_month)) < np.minimum(true, 0.95)[:, None]
    return pd.DataFrame({"admitted": np.repeat(dates.to_numpy(), per_month), "y": outcomes.ravel().astype(int)})


def run(seed: int = 7) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
    import brief

    rng = np.random.default_rng(seed)
    res = {"steady": [], "step": [], "drift": []}
    for kind, n in (("steady", SERIES), ("step", SERIES // 2), ("drift", SERIES // 2)):
        for _ in range(n):
            df = series(rng, kind)
            c = brief.control_chart(df, "y", "admitted")
            res[kind].append(
                {
                    "months": c["n_points"],
                    "verdict": c["verdict"],
                    "outside": c["outside_limits"],
                    "run": c["longest_run_points"],
                }
            )
    steady = res["steady"]
    alarms = [s for s in steady if s["verdict"] == "real change"]
    by_len = {
        m: {"series": sum(s["months"] == m for s in steady), "false_alarms": sum(s["months"] == m for s in alarms)}
        for m in (24, 36, 60)
    }
    return {
        "part": "chart_kit",
        "seed": seed,
        "steady_series": len(steady),
        "false_alarms": len(alarms),
        "false_alarms_from_one_point_only": sum(a["outside"] == 1 and a["run"] == 0 for a in alarms),
        "false_alarms_from_a_run_only": sum(a["outside"] == 0 for a in alarms),
        "false_alarms_by_length": by_len,
        "step_series": len(res["step"]),
        "step_found": sum(s["verdict"] == "real change" for s in res["step"]),
        "drift_series": len(res["drift"]),
        "drift_found": sum(s["verdict"] == "real change" for s in res["drift"]),
    }


def to_markdown(r: dict) -> str:
    L = [
        '# Chart kit: is "real change or noise" right?',
        "",
        "Made-up monthly series with a known answer (`python tests/hidden_kit/chart_kit.py`).",
        "",
        '| Series | Count | Called "real change" | Right answer |',
        "|---|---|---|---|",
        f"| Steady (nothing changes) | {r['steady_series']} | {r['false_alarms']} | 0 |",
        f"| Step up by half at the midpoint | {r['step_series']} | {r['step_found']} | {r['step_series']} |",
        f"| Slow rise to double | {r['drift_series']} | {r['drift_found']} | {r['drift_series']} |",
        "",
        f"False alarms that rest on a single point outside the limits: {r['false_alarms_from_one_point_only']}. "
        f"On a run of points only: {r['false_alarms_from_a_run_only']}.",
        "False alarms by length: "
        + "; ".join(f"{m} months {v['false_alarms']} of {v['series']}" for m, v in r["false_alarms_by_length"].items())
        + ".",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    r = run()
    print(to_markdown(r))
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "chart_kit.json").write_text(json.dumps(r, indent=1))
        (a.out / "chart_kit.md").write_text(to_markdown(r))
