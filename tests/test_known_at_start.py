"""Known at the start: which columns count as not listed, and that only Act items move to Watch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import known_at_start as kas  # noqa: E402


def test_not_listed_skips_outcome_patient_and_known():
    cols = ["id", "age", "sex", "discharge_status", "died"]
    assert kas.not_listed(cols, "died", "id", ["age", "sex"]) == {"discharge_status"}
    assert kas.not_listed(cols, "died", None, ["age", "sex", "discharge_status"]) == {"id"}


def _decisions():
    row = {"reason": "", "reason_facts": {}}
    return {
        "decisions": [
            {"key": "a", "finding": "a", "decision": "Act", "reason_code": "grade_a", **row},
            {"key": "b", "finding": "b", "decision": "Act", "reason_code": "grade_a", **row},
            {"key": "ab", "finding": "ab", "decision": "Act", "reason_code": "grade_a", **row},
            {"key": "c", "finding": "c", "decision": "Ignore", "reason_code": "x", **row},
        ]
    }


def test_apply_moves_only_act_items_with_an_unlisted_column():
    d = _decisions()
    cols = {"a": ["status"], "b": ["age"], "ab": ["age", "status"], "c": ["status"]}
    moved = kas.apply(d, cols, {"status"})
    assert moved == ["a", "ab"]
    assert d["counts"] == {"Act": 1, "Watch": 2, "Ignore": 1}
    assert d["decisions"][0]["reason_code"] == "not_known_at_start"
    assert d["decisions"][0]["reason"] == kas.REASON
    assert d["decisions"][3]["decision"] == "Ignore"
    assert d["known_at_start"] == {"not_listed": ["status"], "moved_off_act": ["a", "ab"]}


def test_apply_with_everything_listed_changes_no_decision():
    d = _decisions()
    before = [r["decision"] for r in d["decisions"]]
    assert kas.apply(d, {"a": ["status"], "b": ["age"]}, set()) == []
    assert [r["decision"] for r in d["decisions"]] == before
