"""After-outcome filter v0 (REMOVED from the engine on 22 Nov 2026 by the project owner; kept here only so the evaluation in
evaluate.py can be re-run). It was: keeps off the Act list any finding about a column that may
have been recorded after the outcome, such as a discharge status, a cause of death or a treatment given during
the stay. Such a column can pass every statistical check and still be useless, because it is the outcome seen
from the other side.

A column is flagged when any of these holds (thresholds fixed 22 Nov 2026, before any run):
1. its name contains a word that usually means "after" (death, discharge, status, follow-up, Apgar ...);
2. whether it is filled in tells the outcome apart (missing on 5% to 95% of rows, and the missing pattern alone
   separates the outcome with AUC 0.75 or more), as for a cause of death filled in only for the dead;
3. it alone separates the outcome with AUC 0.85 or more (stronger than a cause known at the start usually is).
Columns named in `known_at_start` are never flagged. A flag does not delete anything: the finding moves from
Act to Watch, and the page said why. It was turned on with `pipeline.py --guard-after` (option removed).
"""

from __future__ import annotations

import re

import pandas as pd

import common

CUES = (
    "death", "dead", "died", "mort", "alive", "discharg", "dsch", "outcome", "status", "follow", "readmi",
    "surviv", "cause", "apgar", "postop", "intraop", "complic", "transfus", "icu",
)  # fmt: skip
SHORT_CUES = {"dth", "fu", "los"}  # matched as whole parts of the name only
MISSING_AUC = 0.75
ALONE_AUC = 0.85
REASON = (
    "Passed every check, but one of its columns may have been recorded after the outcome (for example at "
    "discharge or follow-up), so it waits on Watch until someone confirms the column was known at the start."
)


def _parts(name: str) -> set[str]:
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name))
    return {p for p in re.split(r"[^a-z]+", s.lower()) if p}


def flags(df: pd.DataFrame, outcome: str, patient: str | None = None, known_at_start=()) -> dict[str, str]:
    """Column -> why it is flagged. Only columns not named in `known_at_start`."""
    y = df[outcome]
    out = {}
    for c in df.columns:
        if c in (outcome, patient) or c in set(known_at_start):
            continue
        low = str(c).lower()
        if any(k in low for k in CUES) or _parts(c) & SHORT_CUES:
            out[c] = "name"
            continue
        miss = df[c].isna()
        if 0.05 <= miss.mean() <= 0.95 and common.alone_auc(miss.astype(int), y) >= MISSING_AUC:
            out[c] = "missing pattern"
            continue
        if df[c].nunique(dropna=True) > 1 and common.alone_auc(df[c], y) >= ALONE_AUC:
            out[c] = "too strong alone"
    return out


def apply(decisions: dict, columns_of: dict[str, list[str]], flagged: dict[str, str]) -> list[str]:
    """Moves every Act item with a flagged column to Watch. Returns the keys moved."""
    moved = []
    for r in decisions["decisions"]:
        if r["decision"] != "Act":
            continue
        if any(c in flagged for c in columns_of.get(r["finding"], [])):
            r["decision"], r["reason_code"], r["reason"], r["reason_facts"] = "Watch", "after_outcome", REASON, {}
            moved.append(r["key"])
    decisions["counts"] = {
        d: sum(r["decision"] == d for r in decisions["decisions"]) for d in ("Act", "Watch", "Ignore")
    }
    decisions["after_outcome_guard"] = {"flagged": flagged, "moved_off_act": moved}
    return moved
