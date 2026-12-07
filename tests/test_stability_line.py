"""The re-runs on other splits are judged by the same Act line and cap as the main run (review of 22 Nov 2026)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import decision  # noqa: E402
import stability  # noqa: E402


def test_one_split_uses_the_false_alarm_line_and_cap_it_is_given(monkeypatch):
    seen = {}

    def fake_decide(j, false_alarms=None, cap=None, **kw):
        seen["line"], seen["cap"] = false_alarms, cap
        return {"decisions": []}

    monkeypatch.setattr(stability.ml_explore, "run", lambda *a, **k: {})
    monkeypatch.setattr(
        stability.judge,
        "judge",
        lambda *a, **k: {"grade_counts": {}, "negative_controls": [], "findings": []},
    )
    monkeypatch.setattr(stability.decision, "decide", fake_decide)
    stability.one_split(None, "y", 8, false_alarms=1.5, cap=4)
    assert (seen["line"], seen["cap"]) == (1.5, 4)
    stability.one_split(None, "y", 8)
    assert seen["line"] == decision.DEFAULT_FALSE_ALARMS and seen["cap"] == decision.DEFAULT_CAP
