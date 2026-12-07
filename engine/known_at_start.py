"""Known at the start (optional, off by default): the user names the columns that were recorded at the start
(admission, randomisation, the visit itself). A finding about any other column cannot be on the Act list: it
moves to Watch, and the page says why. A column recorded after the outcome (a discharge status, a treatment
given during the stay) can pass every statistical check and still be the outcome seen from the other side, and
the data alone cannot tell when a column was recorded (tested 22 Nov 2026: `paper/after_outcome/`).

Used by `pipeline.py --known-at-start a,b,c`. Without that option nothing changes.
"""

from __future__ import annotations

from collections.abc import Iterable

REASON = (
    "Passed every check, but its column was not named as known at the start, so it may have been recorded "
    "after the outcome. It waits on Watch until someone confirms the column was known at the start."
)


def not_listed(columns: Iterable[str], outcome: str, patient: str | None, known: Iterable[str]) -> set[str]:
    """Columns that are not the outcome, not the patient column and not named as known at the start."""
    return {c for c in columns if c not in set(known) | {outcome, patient}}


def apply(decisions: dict, columns_of: dict[str, list[str]], unknown: set[str]) -> list[str]:
    """Moves every Act item with a column in `unknown` to Watch. Returns the keys moved."""
    moved = []
    for r in decisions["decisions"]:
        if r["decision"] == "Act" and any(c in unknown for c in columns_of.get(r["finding"], [])):
            r["decision"], r["reason_code"], r["reason"], r["reason_facts"] = "Watch", "not_known_at_start", REASON, {}
            moved.append(r["key"])
    decisions["counts"] = {
        d: sum(r["decision"] == d for r in decisions["decisions"]) for d in ("Act", "Watch", "Ignore")
    }
    decisions["known_at_start"] = {"not_listed": sorted(unknown), "moved_off_act": moved}
    return moved
