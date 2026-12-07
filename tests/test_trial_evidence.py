"""The randomized path corrects all planned arms and stays on Watch."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import brief  # noqa: E402
import decision  # noqa: E402
import judge  # noqa: E402


@pytest.fixture
def trial():
    rng = np.random.default_rng(404)
    n = 3600
    age = rng.normal(50, 10, n)
    assigned = rng.choice(["none", "low", "high", "upper"], n, p=[0.5, 0.25, 0.2, 0.05])
    risk = 0.23 + 0.16 * (assigned == "low") + 0.003 * (age - 50)
    frame = pd.DataFrame({"allocated": assigned, "age": age, "event": (rng.random(n) < risk).astype(int)})
    return frame, {
        "source": "Synthetic protocol",
        "pretreatment": ["age"],
        "factors": {"allocated": {"control": "none", "active": ["low", "high"], "aliases": {"upper": "high"}}},
    }


def test_randomized_comparisons_report_all_arms_and_keep_evidence_on_watch(trial, tmp_path):
    frame, design = trial
    report = judge.judge(frame, "event", controls=0, use_dowhy=False, trial_design=design)
    finding = next(row for row in report["findings"] if row["finding"] == "allocated")
    tests = finding["checks"]["planned_trial"]["comparisons"]

    assert finding["grade"] == "B"
    assert finding["focus"] == "allocated=low"
    assert tests[1]["n_arm"] == int(frame["allocated"].isin(["upper", "high"]).sum())
    assert [test["p_holm"] for test in tests] == pytest.approx(
        multipletests([test["p"] for test in tests], method="holm")[1]
    )
    allocated = next(row for row in decision.decide(report)["decisions"] if row["finding"] == "allocated")
    assert allocated["decision"] == "Watch"
    assert allocated["odds_ratio_unseen"]["or"] is None
    assert allocated["odds_ratio_adjusted"] == finding["odds_ratio"]["or"]
    assert "independent replication" in allocated["reason"]
    item = brief.item(allocated, {})
    assert "planned randomized comparison passed" in item["line"]["text"]
    path = tmp_path / "report.md"
    judge.write_report(report, path)
    assert "Planned randomized comparisons" in path.read_text()


def test_randomized_design_rejects_unmapped_assignments(trial):
    frame, design = trial
    frame.loc[0, "allocated"] = "unknown"
    with pytest.raises(ValueError, match="declared, recorded assignment"):
        judge.judge(frame, "event", controls=0, use_dowhy=False, trial_design=design)
