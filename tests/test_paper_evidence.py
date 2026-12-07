"""The paper's one-gate-off test must not change what it measures."""

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper"))
import evidence  # noqa: E402

J = json.loads((ROOT / "reports/judge/diabetes130/judge_findings.json").read_text())


def test_grading_again_with_nothing_switched_off_gives_the_same_grades():
    for r in J["findings"]:
        assert evidence.judge._grade(copy.deepcopy(r))["grade"] == r["grade"]


def test_a_gate_switched_off_only_ever_loosens_and_leaves_the_original_untouched():
    before = json.dumps(J, sort_keys=True)
    order = {"A": 3, "B": 2, "C": 1, "?": 0}
    for g in evidence.GATES:
        j2 = evidence.gate_off(J, g)
        assert sum(j2["grade_counts"].values()) == len(J["findings"])
        if g not in ("many_tests", "random_splits"):  # these two can turn a C into "needs more data"
            assert all(order[b["grade"]] >= order[a["grade"]] for a, b in zip(J["findings"], j2["findings"]))
    assert json.dumps(J, sort_keys=True) == before
