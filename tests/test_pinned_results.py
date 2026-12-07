"""Pins the committed Diabetes 130 results (open data, CC BY 4.0), so a change in what TGX says is never silent.

Fast tests: the reports in reports/ still say what PINNED says, and the Decision report can be rebuilt from the
committed aggregate results. The brief check requires the real Diabetes 130 cohort and skips in GitHub Actions.

Full research run (TGX_FULL=1, about 5 minutes): explorer, Judge, Decision and brief on all patients,
compared with the committed reports. Time and peak memory are printed. The 5 minutes come
from the committed result files: 40 seconds for the explorer and 235 for the Judge; the other two steps take
about a second or less each. The five other splits are not re-run here: the Decision step reads the saved
steadiness.json.

Attack kit (TGX_ATTACK=1, about 6 minutes; GitHub runs it on every pull request): every made-up attack table in
tests/hidden_kit/attack_kit.py goes through the pipeline. The attacks that still put a wrong item on the Act list
must be exactly ATTACKS_STILL_OPEN: a closed route cannot re-open unseen, and pure noise must stay clean.

When a fix changes a grade or the Act list on purpose: rerun the pipeline, commit the new reports, and
update PINNED in the same commit, with what moved and why in the commit message.
"""

import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

COHORT = ROOT / "datasets/diabetes130/cohort.csv"
REP = ROOT / "reports"
D130 = "Diabetes 130-US hospitals, 1999 to 2008 (UCI, CC BY 4.0), first stay per patient"

PINNED = {
    "patients": 69973,
    "tests_in_family": 83,
    "grades": {"A": 8, "B": 9, "C": 36, "?": 9},
    "grade_a": [
        "a1c_tested x diag_1_group|a1c_tested=1 x diag_1_group=diabetes",
        "age|age=[50-60)",
        "discharge_disposition_id x time_in_hospital|discharge_disposition_id=other (rare) x time_in_hospital",
        "discharge_disposition_id|discharge_disposition_id=code_22",
        "num_lab_procedures|num_lab_procedures",
        "number_diagnoses|number_diagnoses",
        "number_emergency|number_emergency",
        "number_inpatient|number_inpatient",
    ],
    # Rule of 19 Nov 2026: an item stays on Act only if it is on Act in 4 of 5 other splits. Age 50 to 59 (3 of
    # 5), number of diagnoses (0) and lab tests (2) moved to Watch; it was Act 6, Watch 11 with no limit and no
    # steadiness check. The three left are grade A in 20, 20 and 19 of 20 splits (stability.md).
    "counts": {"Act": 3, "Watch": 14, "Ignore": 45},
    "act": [
        "discharge_disposition_id|discharge_disposition_id=code_22",
        "number_inpatient|number_inpatient",
        "number_emergency|number_emergency",
    ],
    "auc": {"ebm": 0.648, "lightgbm": 0.655, "logistic": 0.647},
}

# The attack kit (tests/hidden_kit/attack_kit.py): made-up tables built to fool TGX. These attacks still end with
# a wrong item on the Act list. A fix that closes one removes it from this list; nothing may be added without
# saying why in the commit message.
ATTACKS_STILL_OPEN = []  # none open since the pass after PR 9

# Since 19 Nov 2026 the Diabetes 130 decisions are made with the saved result of 5 other splits (who stayed on Act)
_STEADY_FILE = REP / "decision/diabetes130/steadiness.json"
STEADY = ["--steadiness", str(_STEADY_FILE)] if _STEADY_FILE.exists() else []

# the pipeline, one place: (name, script, arguments with {out} for the output folder)
STEPS = [
    (
        "ml",
        "engine/ml_explore.py",
        [
            "datasets/diabetes130/cohort.csv",
            "--outcome",
            "readmit_30d",
            "--group",
            "diag_1_group",
            "--out",
            "{out}/ml/ml_findings.json",
        ],
    ),
    (
        "judge",
        "engine/judge.py",
        [
            "datasets/diabetes130/cohort.csv",
            "--outcome",
            "readmit_30d",
            "--ml",
            "{out}/ml/ml_findings.json",
            "--pairs",
            "a1c_tested:diag_1_group,discharge_disposition_id:time_in_hospital,gender:number_diagnoses",
            "--adjust",
            "age,race,admission_source_id,discharge_disposition_id,diag_1_group,medical_specialty,"
            "time_in_hospital,gender",
            "--out",
            "{out}/judge",
        ],
    ),
    ("decision", "engine/decision.py", ["{out}/judge/judge_findings.json", "--out", "{out}/decision"] + STEADY),
    (
        "brief",
        "engine/brief.py",
        [
            "datasets/diabetes130/cohort.csv",
            "--outcome",
            "readmit_30d",
            "--decisions",
            "{out}/decision/decisions.json",
            "--ml",
            "{out}/ml/ml_findings.json",
            "--codes",
            "datasets/diabetes130/IDS_mapping.csv",
            "--raw",
            "datasets/diabetes130/diabetic_data.csv",
            "--dataset",
            D130,
            "--out",
            "{out}/brief",
        ],
    ),
]


def _key(r: dict) -> str:
    return f"{r['finding']}|{r.get('focus') or ''}"


def _load(base: Path, sub: str = "") -> dict:
    """The four result files, from a full-run folder (sub = "") or from reports/ (sub = "diabetes130")."""
    return {
        "ml": json.loads((base / "ml" / sub / "ml_findings.json").read_text()),
        "judge": json.loads((base / "judge" / sub / "judge_findings.json").read_text()),
        "decision": json.loads((base / "decision" / sub / "decisions.json").read_text()),
        "brief": json.loads((base / "brief" / sub / "brief.json").read_text()),
    }


def _committed() -> dict:
    return _load(REP, "diabetes130")


def summary(r: dict) -> dict:
    """The numbers a reader would notice if they changed."""
    j, d = r["judge"], r["decision"]
    return {
        "patients": j["rows"],
        "tests_in_family": j["tests_in_family"],
        "grades": j["grade_counts"],
        "grade_a": sorted(_key(f) for f in j["findings"] if f["grade"] == "A"),
        "counts": d["counts"],
        "act": [x["key"] for x in d["decisions"] if x["decision"] == "Act"],
        "auc": {k: round(v["auc"], 3) for k, v in r["ml"]["performance_on_held_back"].items()},
    }


def test_committed_reports_say_what_is_pinned():
    assert summary(_committed()) == PINNED


def test_committed_reports_agree_with_each_other():
    r = _committed()
    assert r["brief"]["counts"] == r["decision"]["counts"]
    assert [i["key"] for i in r["brief"]["act"]] == PINNED["act"]
    assert r["brief"]["number_check"]["result"] == "Pass"
    assert r["brief"]["patients"] == r["judge"]["rows"] == r["ml"]["rows"]
    controls = set(r["judge"]["negative_controls"])
    assert len(controls) == 3
    for f in r["judge"]["findings"]:
        if f["finding"] in controls:
            assert f["grade"] not in ("A", "B"), f["finding"]


def test_decision_report_rebuilds_from_the_judge_file(tmp_path):
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "engine/decision.py"),
            str(REP / "judge/diabetes130/judge_findings.json"),
            "--out",
            str(tmp_path),
        ]
        + STEADY,
        check=True,
        capture_output=True,
    )
    for name in ("decisions.json", "report.md"):
        assert (tmp_path / name).read_bytes() == (REP / "decision/diabetes130" / name).read_bytes(), name


@pytest.mark.skipif(not COHORT.exists(), reason="requires the real Diabetes 130 cohort")
def test_brief_rebuilds_from_the_decision_file(tmp_path):
    name, script, args = STEPS[3]
    args = [
        a.replace("{out}/decision", str(REP / "decision/diabetes130"))
        .replace("{out}/ml", str(REP / "ml/diabetes130"))
        .replace("{out}/brief", str(tmp_path))
        for a in args
    ]
    subprocess.run([sys.executable, str(ROOT / script), *args], check=True, capture_output=True, cwd=ROOT)
    for name in ("brief.json", "brief.md", "brief.html"):
        assert (tmp_path / name).read_bytes() == (REP / "brief/diabetes130" / name).read_bytes(), name


@pytest.mark.skipif(os.environ.get("TGX_FULL") != "1", reason="full research run requires the real Diabetes 130 cohort")
def test_full_run_matches_committed_reports(tmp_path):
    out = Path(os.environ.get("TGX_FULL_OUT") or tmp_path).resolve()
    out.mkdir(parents=True, exist_ok=True)
    timing = {}
    for name, script, args in STEPS:
        t0 = time.time()
        subprocess.run(
            [sys.executable, str(ROOT / script), *[a.replace("{out}", str(out)) for a in args]], check=True, cwd=ROOT
        )
        timing[name] = round(time.time() - t0, 1)
    peak_mb = round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)  # Linux reports kB
    fresh, old = _load(out), _committed()
    got, want = summary(fresh), summary(old)
    grades_new = {_key(f): f["grade"] for f in fresh["judge"]["findings"]}
    grades_old = {_key(f): f["grade"] for f in old["judge"]["findings"]}
    both = sorted(set(grades_old) & set(grades_new))
    moved = {k: (grades_old[k], grades_new[k]) for k in both if grades_old[k] != grades_new[k]}
    dec_new = {x["key"]: x["decision"] for x in fresh["decision"]["decisions"]}
    dec_old = {x["key"]: x["decision"] for x in old["decision"]["decisions"]}
    moved_dec = {k: (dec_old[k], dec_new[k]) for k in both if dec_old[k] != dec_new[k]}
    # Which 15 pairs EBM keeps is not the same on every machine: its pair screen ranks hundreds of near-equal
    # pairs, and another processor can rank one differently (seen on GitHub, 18 Nov 2026). A finding that exists
    # in only one of the two runs is listed, and allowed only when it is grade C or ? there: a pair that
    # matters (A or B) must not come and go with the machine.
    one_run_only = {k: ("committed", grades_old[k]) for k in sorted(set(grades_old) - set(grades_new))}
    one_run_only.update({k: ("this run", grades_new[k]) for k in sorted(set(grades_new) - set(grades_old))})
    lines = [
        "## TGX full run on Diabetes 130",
        "",
        "| | This run | Committed |",
        "|---|---|---|",
        f"| Patients | {got['patients']:,} | {want['patients']:,} |",
        f"| Tests counted | {got['tests_in_family']} | {want['tests_in_family']} |",
        f"| Grades | {got['grades']} | {want['grades']} |",
        f"| Act / Watch / Ignore | {got['counts']} | {want['counts']} |",
        f"| AUC | {got['auc']} | {want['auc']} |",
        f"| Brief number check | {fresh['brief']['number_check']['result']} | "
        f"{old['brief']['number_check']['result']} |",
        "",
        "Act list: " + "; ".join(got["act"]),
        "",
        f"Seconds per step: {timing} (total {round(sum(timing.values()))}). Peak memory: {peak_mb} MB.",
        "",
        f"Grades that differ from the committed reports: {moved or 'none'}",
        "",
        f"Decisions that differ from the committed reports: {moved_dec or 'none'}",
        "",
        f"Findings in only one of the two runs (EBM's marginal pairs): {one_run_only or 'none'}",
        "",
    ]
    (out / "summary.md").write_text("\n".join(lines))
    (out / "summary.json").write_text(
        json.dumps(
            {
                "summary": got,
                "seconds": timing,
                "peak_mb": peak_mb,
                "grades_moved": moved,
                "decisions_moved": moved_dec,
                "one_run_only": one_run_only,
            },
            indent=1,
        )
    )
    print("\n" + "\n".join(lines))
    assert not moved and not moved_dec
    assert all(g in ("C", "?") for _, g in one_run_only.values()), one_run_only
    for k in ("patients", "tests_in_family", "grade_a", "act"):
        assert got[k] == want[k], k
    if not one_run_only:
        assert got["grades"] == want["grades"] and got["counts"] == want["counts"]
    assert all(abs(got["auc"][m] - want["auc"][m]) <= 0.002 for m in want["auc"]), (got["auc"], want["auc"])
    assert fresh["brief"]["number_check"]["result"] == "Pass"


@pytest.mark.skipif(os.environ.get("TGX_ATTACK") != "1", reason="attack kit: set TGX_ATTACK=1 (about 6 minutes)")
def test_attack_kit_no_route_into_act_reopens(tmp_path):
    sys.path.insert(0, str(ROOT / "tests" / "hidden_kit"))
    import attack_kit

    res = attack_kit.run()
    out = Path(os.environ.get("TGX_FULL_OUT") or tmp_path).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "attack_kit.json").write_text(json.dumps(res, indent=1))
    (out / "attack_kit.md").write_text(attack_kit.to_markdown(res))
    print("\n" + attack_kit.to_markdown(res))
    assert res["score"]["open_names"] == ATTACKS_STILL_OPEN
    noise = [a for a in res["attacks"] if a["attack"].startswith("noise")]
    assert noise and all(not a["wrong_grade_a"] and not a["wrong_grade_b"] for a in noise)
    assert not any(a["control_alarms"] for a in res["attacks"])
