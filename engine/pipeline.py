"""TGX in one command: explorer, Judge, Decision layer and brief on one table.

  python engine/pipeline.py datasets/diabetes130/cohort.csv --outcome readmit_30d --out reports/run

Writes OUT/ml_findings.json, OUT/judge/, OUT/decision/ and OUT/brief/ (brief.html is the page to open).
Every option is passed on to the part that uses it; each part can still be run on its own.
Totals and rates only; no row and no per-patient number is written.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import brief
import common
import decision
import judge
import known_at_start as kas
import ml_explore
import stability


def run(
    csv: Path,
    outcome: str,
    out: Path,
    group: str | None = None,
    patient: str | None = None,
    pairs: list[tuple[str, str]] | None = None,
    adjust: list[str] | None = None,
    date: str | None = None,
    codes: Path | None = None,
    dataset: str = "",
    false_alarms: float = decision.DEFAULT_FALSE_ALARMS,
    cap: int | None = decision.DEFAULT_CAP,
    use_dowhy: bool = True,
    steady: int = 5,
    trial_design: dict | None = None,
    known_at_start: list[str] | None = None,
) -> dict:
    """Run the analysis from a data file and write the aggregate reports."""
    df = common.read_table(csv)
    out.mkdir(parents=True, exist_ok=True)
    ml = ml_explore.run(df, outcome, group, patient=patient)
    (out / "ml_findings.json").write_text(json.dumps(ml, indent=1))
    j = judge.judge(df, outcome, ml, pairs, adjust, use_dowhy=use_dowhy, patient=patient, trial_design=trial_design)
    (out / "judge").mkdir(exist_ok=True)
    (out / "judge/judge_findings.json").write_text(json.dumps(j, indent=1))
    judge.write_report(j, out / "judge/report.md")
    # since 19 Nov 2026: the same table on `steady` other splits; an item stays on Act only if it is on Act on most of them
    other = [
        stability.one_split(
            df, outcome, common.SEED + i, group, pairs, adjust, patient, trial_design, false_alarms, cap
        )
        for i in range(1, steady + 1)
    ]
    steadiness = decision.steadiness_of(other, match_claim=True) if other else None
    unknown = kas.not_listed(df.columns, outcome, patient, known_at_start) if known_at_start else None
    d = decision.decide(j, false_alarms, cap, steadiness=steadiness, not_known=unknown)
    if unknown is not None:  # optional: only columns named as known at the start may be on the Act list
        d["known_at_start"] = {
            "not_listed": sorted(unknown),
            "moved_off_act": [r["key"] for r in d["decisions"] if r["reason_code"] == "not_known_at_start"],
        }
    (out / "decision").mkdir(exist_ok=True)
    (out / "decision/decisions.json").write_text(json.dumps(d, indent=1, allow_nan=False))
    decision.write_report(d, out / "decision/report.md")
    b = brief.build(df, outcome, d, ml, brief.read_codes(codes), date, dataset or csv.name)
    page_html, page_md = brief.render(b)
    if b["number_check"]["result"] == "Pass":  # a page with an untraced number is never written
        (out / "brief").mkdir(exist_ok=True)
        (out / "brief/brief.json").write_text(json.dumps(b, indent=1))
        (out / "brief/brief.md").write_text(page_md)
        (out / "brief/brief.html").write_text(page_html)
    else:  # and the page of an earlier run must not stand in for it
        for name in ("brief.json", "brief.md", "brief.html"):
            (out / "brief" / name).unlink(missing_ok=True)
    return {
        "grades": j["grade_counts"],
        "counts": d["counts"],
        "alarms": d["alarms"],
        "dowhy_errors": j["dowhy_errors"],
        "number_check": b["number_check"]["result"],
        "act": [r["key"] for r in d["decisions"] if r["decision"] == "Act"],
    }


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", type=Path)
    ap.add_argument("--outcome", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--group", help="column for the per-group prediction (never per patient)")
    ap.add_argument("--patient", help="patient number column, when a patient can have several rows")
    ap.add_argument("--pairs", default="", help="pairs chosen on purpose, a:b,c:d")
    ap.add_argument("--adjust", default="", help="third factors to adjust for (default: chosen per finding)")
    ap.add_argument("--trial-design", type=Path, help="JSON protocol for prespecified randomized comparisons")
    ap.add_argument("--date", help="admission date column, for the control chart")
    ap.add_argument("--codes", type=Path, help="code-to-text table")
    ap.add_argument("--dataset", default="", help="name of the table, printed on the brief")
    ap.add_argument("--false-alarms", type=float, default=decision.DEFAULT_FALSE_ALARMS)
    ap.add_argument(
        "--steady",
        type=int,
        default=5,
        help="re-run on this many other splits and keep on Act only what holds on most (0 = off; "
        "the run takes about six times as long with 5)",
    )
    ap.add_argument(
        "--known-at-start",
        default="",
        help="columns recorded at the start, a,b,c: findings about any other column stay off the Act list",
    )
    ap.add_argument(
        "--cap", type=int, default=decision.DEFAULT_CAP, help="most items on the Act list (default: no limit)"
    )
    a = ap.parse_args()
    res = run(
        a.csv,
        a.outcome,
        a.out,
        a.group,
        a.patient,
        [tuple(p.split(":")) for p in a.pairs.split(",") if p],
        [c for c in a.adjust.split(",") if c] or None,
        a.date,
        a.codes,
        a.dataset,
        a.false_alarms,
        a.cap,
        steady=a.steady,
        trial_design=json.loads(a.trial_design.read_text()) if a.trial_design else None,
        known_at_start=[c for c in a.known_at_start.split(",") if c],
    )
    print(
        f"grades {res['grades']}  Act {res['counts']['Act']}  Watch {res['counts']['Watch']}  "
        f"Ignore {res['counts']['Ignore']}  number check {res['number_check']}  -> {a.out}"
    )
    for alarm in res["alarms"]:
        print("ALARM: " + alarm)
    if res["number_check"] != "Pass" or res["dowhy_errors"] or any("must never happen" in x for x in res["alarms"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
