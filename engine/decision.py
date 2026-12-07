"""TGX part 4, the Decision layer: turns the Judge's grades into Act, Watch or Ignore.

Act means priority for human review of an exploratory association.

  python engine/decision.py reports/judge/diabetes130/judge_findings.json \
      --false-alarms 0.2 --steadiness reports/decision/diabetes130/steadiness.json \
      --out reports/decision/diabetes130

  (--steadiness gives the committed Diabetes 130 result, Act 3 and Watch 14. Without it the same command gives
  Act 6 and Watch 11. The file is written by engine/stability.py --steadiness-out; the one-command pipeline
  makes the same re-runs itself.)

The one question
  "How many false alarms would you accept per genuine association prioritized for review?"
  The answer is a number K. K = 0.2 means one false alarm for every five genuine associations.
  K = 1 means one false alarm for every genuine association.

How false alarms are measured (a group figure, not one finding's own chance)
  The Judge checked every finding again on the 30% of rows the explorer never saw and corrected that
  check for the many findings tested (one-sided q-value, Benjamini-Hochberg). A q-value of 0.06 says:
  among ALL findings at least this strong, at most about 6% are false alarms. It is not the chance that
  this one finding is false; the weakest finding in such a group is the likeliest to be the false one.
  So "false alarms per real catch" = q / (1 - q) is read the same way: among findings at least this
  strong. No new statistics are computed here.

What the answer can and cannot change
  The Judge only gives an A when q is under 0.10, so every grade A is already under 0.111 false alarms
  per catch. Any answer above that gives the same list on any table. The report prints the exact answers
  at which the Act list would change (computed from the findings, not a fixed grid), and says so plainly
  when the answer in use changes nothing. This part is left out when --steadiness or --previous is given
  (so the one-command pipeline, which uses the re-runs on other splits by default, does not print it).

The rules (checked in this order; the first rule that applies decides)
  Ignore  a shuffled column (negative control). Its link is broken on purpose. If one ever reaches A or B
          an alarm is raised, because the Judge let something fake through.
  Ignore  grade C: failed the checks. The Judge's reason is kept.
  Ignore  grade ? with no repeat on unseen rows: too little data to say anything (kept apart from
          "failed", never mixed).
  Watch   grade ? that went the same way on unseen rows but those rows were too few to be sure.
  Watch   grade B: real and repeated, but one check failed. It stays on Watch until it repeats as A
          on new data.
  Watch   grade A whose comparison pools several rare codes ("other (rare)").
  Watch   grade A whose 95% range on the unseen rows still includes 1 (no effect). The Judge's repeat check
          is one-sided at 0.10, so a finding can pass it with a range like 0.32 to 1.07; that is good enough
          for a grade, not for the Act list.
  Watch   grade A above the Act line: q / (1 - q) is more false alarms per catch than K allows.
  Watch   grade A that is not steady (rule of 19 Nov 2026; only when the same table was also run on other splits, that is
          with --steadiness or in the one-command pipeline). A finding about the same column must be on Act
          in at least 4 of 5 other splits. Otherwise it waits on Watch with the reason "not steady".
  Watch   grade A that measures the same thing as a stronger Act candidate (the Judge found the two columns
          go together almost perfectly, for example hours and days of the same stay). One signal, one place.
  Watch   grade A pair that is a detail of a single link already competing for Act (same group, for example
          "rehab discharge x number of diagnoses" next to "rehab discharge"). It is shown with that item as
          a note and does not take a place of its own on the Act list.
  Act     grade A, a single clear group, a range that excludes no effect, and under the Act line. There is
          no limit on how many (the project owner, 19 Nov 2026; --cap N sets one if ever wanted). A first-time A can go straight to Act: it has already repeated once, on the unseen rows.
          Ordered by the size we can be sure of: the end of the unseen-row range nearest 1, furthest from 1
          first (so a big but shaky link does not outrank a solid one). When a cap is set, items past it go
          to Watch with the reason "over the cap".

Watch until it repeats (only when --previous is given, that is a second run on newer data; the same
Judge run, a run on another outcome, or a file that is not a decisions.json is refused)
  A finding on Watch last run that is graded A now (and passes the line, and the cap if one is set) moves to Act.
  A finding on Watch or Act last run that is C now, or flipped direction, moves to Ignore with
  "did not hold up on new data". A finding that was Act last run and is still A stays Act.
  Each finding carries how many runs in a row it has been graded A or B the same way.

A finding is a link in the table, never a proven cause. Only totals and rates are written out,
never a row or a per-patient score. Numbers come only from code; no language model runs here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import common
import known_at_start as kas

DEFAULT_FALSE_ALARMS = 0.2  # one false alarm for every five genuine associations
DEFAULT_CAP = None  # no limit on the Act list (the project owner, 19 Nov 2026); a number sets one
A_CEILING = 0.1 / 0.9  # the Judge gives an A only when q < 0.10, so every A is under this many per catch

# order inside Watch and Ignore: closest to Act first; failed before too-little-data before fake columns
# an item that would be on Act but waits on Watch for a rule of its own still stands for its twin and its pairs
WAITING_BY_RULE = ("not_steady", "not_known_at_start")

ORDER = {
    "detail_of_act_item": 0,
    "same_measurement": 0,
    "over_cap": 1,
    "detail_of_watch_item": 2,
    "not_steady": 2,
    "not_known_at_start": 2,
    "above_line": 3,
    "range_includes_no_effect": 4,
    "pooled_group": 5,
    "grade_b": 6,
    "needs_more_data": 7,
    "did_not_hold": 8,
    "failed_checks": 9,
    "too_little_data": 10,
    "negative_control": 11,
}

QUESTION = "How many false alarms would you accept per genuine association prioritized for review?"


def key(f: dict) -> str:
    """Stable name of a finding across runs: the columns plus the group it is about."""
    return f"{f['finding']}|{f.get('focus') or ''}"


def claim_key(finding: str, focus: str | None, direction: str | None) -> str:
    """Encode a claim without collisions when a column or group name contains separators."""
    return json.dumps([finding, focus, direction], ensure_ascii=False, separators=(",", ":"))


def held_count(steadiness: dict, finding: dict) -> int:
    """In how many other splits this very link was on Act: same column (or pair), same group, same direction.
    A steadiness file that counts by column only (made before the fixes of 20 Nov 2026) is refused (fault 3)."""
    if "on_act_by_claim" in steadiness:
        name = claim_key(finding["finding"], finding.get("focus"), finding.get("direction"))
        return steadiness["on_act_by_claim"].get(name, 0)
    seen = steadiness["on_act"].get(finding["finding"], [])
    if isinstance(seen, list):  # the 1.0 file form: the group and direction of every split where it was on Act
        return sum(
            x.get("group") == finding.get("focus") and x.get("direction") == finding.get("direction") for x in seen
        )
    raise ValueError(
        "this steadiness file was made before the fixes of 20 Nov 2026 (it counts by column only). "
        "Make it again with engine/stability.py --steadiness-out."
    )


def false_alarm_q(f: dict) -> float | None:
    """The Judge's q on the unseen rows. Anything that is not a number from 0 to 1 counts as unknown,
    and an unknown q can never reach the Act list."""
    u = (f.get("checks") or {}).get("unseen_rows") or {}
    q = u.get("q")
    try:
        q = float(q)
    except (TypeError, ValueError):
        return None
    return q if math.isfinite(q) and 0 <= q <= 1 else None


def fingerprint(judge: dict) -> dict:
    """Enough to tell two Judge runs apart: outcome, rows and a hash of every finding."""
    body = json.dumps(judge.get("findings"), sort_keys=True, default=str).encode()
    return {"outcome": judge.get("outcome"), "rows": judge.get("rows"), "sha256": hashlib.sha256(body).hexdigest()[:16]}


def per_catch(q: float | None) -> float | None:
    """False alarms per real catch for a finding with false-alarm share q."""
    if q is None:
        return None
    return math.inf if q >= 1 else q / (1 - q)


def adjusted_or(f: dict) -> float | None:
    """Return the finding's adjusted odds ratio, when available."""
    if f.get("source") == "randomized_trial":
        return (f.get("odds_ratio") or {}).get("or")
    t = (f.get("checks") or {}).get("third_factor") or {}
    o = (t.get("odds_ratio_adjusted") or {}).get("or")
    if o is None:
        o = (((f.get("checks") or {}).get("unseen_rows") or {}).get("odds_ratio") or {}).get("or")
    return None if o is None else float(o)


def unseen_or(f: dict) -> dict:
    """Odds ratio on the rows the explorer never saw, with its 95% range: {"or", "lo", "hi"} (None if unknown)."""
    u = (f.get("checks") or {}).get("unseen_rows") or {}
    # a number column: top quarter against bottom quarter, the same measure its size was judged on, so that number
    # columns and groups are ranked on one scale
    o = u.get("odds_ratio_quarters") or u.get("odds_ratio") or {}
    return {k: (None if o.get(k) is None else float(o[k])) for k in ("or", "lo", "hi")}


def is_pooled(f: dict) -> bool:
    """True when the group the finding is about is the Judge's pool of rare codes."""
    return any(part.endswith("=other (rare)") for part in str(f.get("focus") or "").split(" x "))


def _base(f: dict, control: bool = False) -> tuple[str, str, str]:
    """(decision, reason code, plain reason) from this run alone, before the line and the cap."""
    g = f.get("grade")
    if control or f.get("source") == "negative_control":
        return "Ignore", "negative_control", "A shuffled column, fake on purpose: a safety check, never acted on."
    if g == "C":
        return "Ignore", "failed_checks", f"Failed the checks. {f.get('why', '')}".strip()
    if g == "?":
        if false_alarm_q(f) is not None:
            return (
                "Watch",
                "needs_more_data",
                (
                    "Went the same way on the unseen rows, but those rows were too few "
                    "to be sure. Watch until there is more data."
                ),
            )
        return "Ignore", "too_little_data", "Too little data to say anything yet (not the same as failed)."
    if g == "B":
        if f.get("source") == "randomized_trial":
            return "Watch", "grade_b", f"{f.get('why', '')} Watch for independent replication.".strip()
        return "Watch", "grade_b", f"{f.get('why', '')} Watch until it repeats as A on new data.".strip()
    if g == "A":
        if is_pooled(f):
            return (
                "Watch",
                "pooled_group",
                (
                    "Passed every check. The comparison pools several rare codes. Review the groups separately "
                    "when there is more data."
                ),
            )
        return "Act", "grade_a", "Passed every check."
    return "Ignore", "unknown_grade", f"Grade {g!r} is not one the Decision layer knows."


STEADY_SHARE = 0.8  # an Act item must be on Act in this share of the other splits (4 of 5)


def steadiness_of(other_runs: list[dict], *, match_claim: bool = True) -> dict:
    """Count Act findings across splits. An item counts as held only where the same column, group and direction is on
    Act (fix of 20 Nov, fault 3). `on_act` keeps the count by column for display; `match_claim=False` is only for
    reading results made before that fix."""
    on: dict = {}
    by_claim: dict = {}
    for run in other_runs:
        for name, result in run["findings"].items():
            if result["decision"] == "Act":
                on[name] = on.get(name, 0) + 1
                if match_claim:
                    claim = claim_key(name, result["group"], result["direction"])
                    by_claim[claim] = by_claim.get(claim, 0) + 1
    n = len(other_runs)
    counts = {"splits": n, "need": math.ceil(STEADY_SHARE * n), "on_act": on}
    if match_claim:
        counts["on_act_by_claim"] = by_claim
    return counts


def decide(
    judge: dict,
    false_alarms: float = DEFAULT_FALSE_ALARMS,
    cap: int | None = DEFAULT_CAP,
    previous: dict | None = None,
    steadiness: dict | None = None,
    not_known: set[str] | None = None,
) -> dict:
    """Act / Watch / Ignore for every finding of one Judge run, plus the answers at which the list would change.

    `steadiness` (rule of 19 Nov 2026): how often each finding was on Act when the same table was split differently. One run
    splits the rows once, and a finding near a threshold is on Act on one split and not on the next. With it, an
    item is on Act only if it was also on Act in at least 4 of 5 other splits; otherwise it waits on Watch.

    `not_known` (22 Nov 2026, optional): columns that were not named as known at the start (`--known-at-start`). A
    finding about any of them waits on Watch. It is applied here, before the twin and pair pass, so a pair that
    belongs to such an item is shown as waiting with it, not as a detail of an Act item that is no longer there."""
    global OUTCOME_WORDS
    OUTCOME_WORDS = common.outcome_words(judge.get("outcome", "readmission"))
    if not isinstance(false_alarms, (int, float)) or not math.isfinite(false_alarms) or false_alarms < 0:
        raise ValueError("false alarms per real catch must be a number, 0 or more")
    if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap < 0):
        raise ValueError("cap must be a whole number, 0 or more, or None for no limit")
    if not isinstance(judge.get("findings"), list) or judge.get("part", "judge") != "judge":
        raise ValueError("not a Judge file: expected judge_findings.json from engine/judge.py")
    if any("finding" not in f for f in judge["findings"]):
        raise ValueError("not a Judge file: a finding has no name")
    fp = fingerprint(judge)
    if previous is not None:
        if previous.get("part") != "decision" or not isinstance(previous.get("decisions"), list):
            raise ValueError("--previous must be the decisions.json of the last run")
        old = previous.get("judge_fingerprint") or {}
        if old.get("sha256") == fp["sha256"]:
            raise ValueError(
                "--previous is the same Judge run as this one: watch-until-it-repeats needs a run on "
                "newer data, the same data twice is not a repeat"
            )
        if old.get("outcome") not in (None, fp["outcome"]):
            raise ValueError(f"--previous was about {old.get('outcome')!r}, this run is about {fp['outcome']!r}")
    res = _decide_core(judge, false_alarms, cap, previous, steadiness, not_known)
    res["judge_fingerprint"] = fp
    res["steadiness"] = (
        None if steadiness is None else {"other_splits": steadiness["splits"], "needed_on_act": steadiness["need"]}
    )
    res["sensitivity"] = (
        sensitivity(judge, cap, false_alarms, not_known) if previous is None and steadiness is None else None
    )
    res["answer"] = _answer(res, false_alarms)
    return res


def _answer(res: dict, false_alarms: float) -> dict:
    """Does the answer in use change anything? From which answer up is the Act list the same as now?"""
    out = {"every_grade_a_is_under": round(A_CEILING, 3), "same_list_from": None, "stricter_change": None}
    sens = res.get("sensitivity")
    if not sens:
        return out
    now = next(s["act_findings"] for s in sens if s["false_alarms_per_catch"] == false_alarms)
    same_from = false_alarms
    for s in sorted(
        (s for s in sens if s["false_alarms_per_catch"] < false_alarms), key=lambda s: -s["false_alarms_per_catch"]
    ):
        if s["act_findings"] != now:
            out["stricter_change"] = {
                "at_or_below": s["false_alarms_per_catch"],
                "leave": [x for x in now if x not in s["act_findings"]],
                "enter": [x for x in s["act_findings"] if x not in now],
            }
            break
        same_from = s["false_alarms_per_catch"]
    out["same_list_from"] = same_from
    out["looser_changes"] = any(s["act_findings"] != now for s in sens if s["false_alarms_per_catch"] > false_alarms)
    return out


def _decide_core(
    judge: dict,
    false_alarms: float,
    cap: int | None,
    previous: dict | None,
    steadiness: dict | None = None,
    not_known: set[str] | None = None,
) -> dict:
    prev = {d["key"]: d for d in (previous or {}).get("decisions", [])}
    prev_by_name = {d["finding"]: d for d in (previous or {}).get("decisions", [])}
    controls = set(judge.get("negative_controls") or [])
    alarms = []
    rows = []
    seen_before = set()
    for f in judge["findings"]:
        k = key(f)
        control = f.get("source") == "negative_control" or f["finding"] in controls
        dec, code, reason = _base(f, control)
        # the numbers this layer itself put into the reason ({} = none). None = the text quotes the Judge's own
        # sentence, which the brief copies as written instead of checking it against facts.
        facts = None if code in ("failed_checks", "grade_b") else {}
        q = false_alarm_q(f)
        pc = per_catch(q)
        # same finding as last run; if the Judge picked another group this time, it is still the same finding
        before = prev.get(k) or prev_by_name.get(f["finding"])
        if before is not None:
            seen_before.add(before["key"])
        direction = f.get("direction")
        if control and f.get("grade") in ("A", "B"):
            alarms.append(
                f"Negative control {f['finding']} reached grade {f['grade']}"
                + (
                    " (must never happen: the Judge let something fake through)."
                    if f["grade"] == "A"
                    else " (a shuffled column can look linked by chance now and then; check if it repeats)."
                )
            )
        # the range on the unseen rows must exclude "no effect"
        rng = unseen_or(f)
        if dec == "Act" and (rng["lo"] is None or rng["hi"] is None or rng["lo"] <= 1 <= rng["hi"]):
            dec, code = "Watch", "range_includes_no_effect"
            shown = (
                "is not known"
                if rng["lo"] is None or rng["hi"] is None
                else (f"({rng['lo']:.2f} to {rng['hi']:.2f}) still includes 1, which means no effect")
            )
            reason = (
                f"Passed every check, but on the rows the explorer never saw its odds-ratio range {shown}. "
                f"Watch until it repeats on new data."
            )
            facts = {"lo": rng["lo"], "hi": rng["hi"], "no_effect": 1}
        # the Act line
        if dec == "Act" and (pc is None or pc > false_alarms):
            dec, code = "Watch", "above_line"
            shown = "unknown" if pc is None else f"{pc:.3f}"
            reason = (
                f"Passed every check, but about {shown} false alarms per real catch is more than the "
                f"{false_alarms:g} you said you would accept."
            )
            facts = {"per_catch": pc, "accepted": false_alarms}
        # steady: on Act on the other splits of the same table too
        held = None
        if dec == "Act" and steadiness is not None:
            held = held_count(steadiness, f)
            if held < steadiness["need"]:
                dec, code = "Watch", "not_steady"
                subject = "the same link (same group, same direction) was on the Act list"
                reason = (
                    f"Passed every check on this split of the rows, but {subject} in only {held} of "
                    f"{steadiness['splits']} other splits of the same table. It waits on Watch until it holds."
                )
                facts = {"held": held, "splits": steadiness["splits"]}
        # known at the start: a finding about a column nobody named as known at the start waits on Watch
        if dec == "Act" and not_known and any(c in not_known for c in f.get("columns") or []):
            dec, code, reason, facts = "Watch", "not_known_at_start", kas.REASON, {}
        # watch until it repeats: a Watch item from last run must come back as A to move up
        if before is not None:
            same_way = before.get("direction") is None or direction is None or before.get("direction") == direction
            if before["decision"] in ("Act", "Watch") and (f.get("grade") == "C" or not same_way):
                dec, code = "Ignore", "did_not_hold"
                reason = (
                    "Did not hold up on new data: "
                    + ("it went the other way." if not same_way else "it was graded C this time.")
                    + (" " + f.get("why", "") if f.get("why") else "")
                )
                facts = None
        streak = 0
        if f.get("grade") in ("A", "B") and not control:
            streak = 1
            if (
                before is not None
                and before.get("grade") in ("A", "B")
                and (before.get("direction") is None or before.get("direction") == direction)
            ):
                streak = int(before.get("runs_in_a_row", 1)) + 1
        rows.append(
            {
                "key": k,
                "finding": f["finding"],
                "focus": f.get("focus"),
                "kind": f.get("kind"),
                "source": f.get("source"),
                "grade": f.get("grade"),
                "direction": direction,
                "decision": dec,
                "reason_code": code,
                "reason": reason,
                "reason_facts": facts,
                "false_alarm_share": None if q is None else round(q, 4),
                "false_alarms_per_catch": None if pc is None else (None if math.isinf(pc) else round(pc, 4)),
                "odds_ratio_adjusted": adjusted_or(f),
                "odds_ratio_unseen": rng,
                "detail_of": None,
                "same_measurement_as": f.get("same_measurement_as") or [],
                "held_in_other_splits": held,
                "other_splits": None if held is None else steadiness["splits"],
                "rates": f.get("rates") or {},
                "judge_why": f.get("why"),
                "runs_in_a_row": streak,
                "last_run": None if before is None else before["decision"],
                "last_run_group": None if before is None or before["key"] == k else before.get("focus"),
            }
        )
    order = lambda r: (0 if r["last_run"] == "Act" else 1, -strength_of(r), r["false_alarm_share"] or 0.0)  # noqa: E731
    # fix of 20 Nov (fault 4): an item that would be on Act but waits as "not steady" still stands for its twin and for
    # its pairs. Before, the steadiness rule ran first and the twin or the pair could take the place it left.
    cand = sorted([r for r in rows if r["decision"] == "Act" or r["reason_code"] in WAITING_BY_RULE], key=order)
    parent_of = {}
    # two columns that are one measurement (hours and days of the same stay) share one Act entry:
    # the stronger one keeps the place and the other is shown with it
    copy_of = {}
    kept = []
    for r in cand:
        if r["kind"] == "pair":
            continue
        twin = next(
            (
                k
                for k in kept
                if r["finding"] in (k.get("same_measurement_as") or [])
                or k["finding"] in (r.get("same_measurement_as") or [])
            ),
            None,
        )
        if twin is None:
            kept.append(r)
        else:
            parent_of[r["key"]] = copy_of[r["key"]] = twin
    # a pair that only says how a single link changes is a detail of that link
    singles = {r["focus"]: r for r in kept}
    for r in cand:
        if r["kind"] == "pair":
            parent = next((singles[part] for part in str(r["focus"] or "").split(" x ") if part in singles), None)
            if parent is not None:
                parent_of[r["key"]] = parent
    # the order (and the cap, if one is set): items already on Act last run first, then the size we can be sure of
    act = [r for r in cand if r["key"] not in parent_of and r["decision"] == "Act"]
    limit = math.inf if cap is None else cap
    for i, r in enumerate(act):
        r["act_rank"] = i + 1 if i < limit else None
        if i >= limit:
            r["decision"], r["reason_code"] = "Watch", "over_cap"
            r["reason"] = (
                f"Passed every check and is under the Act line, but the Act list is capped at {cap}; "
                f"it waits on Watch (number {i + 1} by the size we can be sure of)."
            )
            r["reason_facts"] = {"cap": cap, "rank": i + 1}
    for r in cand:
        parent = parent_of.get(r["key"])
        if parent is None or r["reason_code"] in WAITING_BY_RULE:  # such an item already waits for its own reason
            continue
        r["decision"], r["detail_of"] = "Watch", parent["key"]
        if r["key"] in copy_of:
            r["reason_code"] = "same_measurement"
            where = (
                f"Act item {parent['act_rank']}"
                if parent["decision"] == "Act"
                else "a stronger item that waits on Watch"
            )
            r["reason"] = (
                f"Passed every check, but it measures the same thing as {where}, so it does not take a "
                f"second place on the Act list."
            )
            r["reason_facts"] = {"item": parent["act_rank"]} if parent["decision"] == "Act" else {}
            if parent["decision"] == "Act":
                parent.setdefault("same_measurement", []).append(r["key"])
        elif parent["decision"] == "Act":
            r["reason_code"] = "detail_of_act_item"
            r["reason"] = (
                f"Passed every check. It says how Act item {parent['act_rank']} changes with a second "
                f"column, so it is shown with that item and does not take its own place on the Act list."
            )
            r["reason_facts"] = {"item": parent["act_rank"]}
            parent.setdefault("details", []).append(r["key"])
        else:
            r["reason_code"] = "detail_of_watch_item"
            waits = (
                "waiting on Watch as not steady"
                if parent["reason_code"] == "not_steady"
                else "waiting on Watch as not known at the start"
                if parent["reason_code"] == "not_known_at_start"
                else "waiting over the cap"
            )
            r["reason"] = (
                "Passed every check. It says how another link changes with a second column, and that "
                f"link is itself {waits}, so this waits with it."
            )
            r["reason_facts"] = {}
    counts = {d: sum(r["decision"] == d for r in rows) for d in ("Act", "Watch", "Ignore")}
    acted = [r for r in rows if r["decision"] == "Act"]
    # What the q-values do support: among ALL findings at least as strong as the weakest Act item, at most
    # about (their number x that q) are chance links. Adding up the q of hand-picked items would not be valid.
    guarantee = None
    if acted and all(r["false_alarm_share"] is not None for r in acted):
        worst = max(r["false_alarm_share"] for r in acted)
        m = sum(r["false_alarm_share"] is not None and r["false_alarm_share"] <= worst for r in rows)
        guarantee = {
            "weakest_q_on_act_list": worst,
            "findings_at_least_this_strong": m,
            "chance_links_at_most": round(m * worst, 2),
        }
    gone = [d for kk, d in prev.items() if kk not in seen_before and d.get("decision") in ("Act", "Watch")]
    return {
        "part": "decision",
        "version": "0.2",
        "outcome": judge.get("outcome"),
        "rows": judge.get("rows"),
        "outcome_rate": judge.get("outcome_rate"),
        "adjusted_for": judge.get("adjusted_for"),
        "third_factors": judge.get("third_factors", "named"),
        "split_by_patient": bool(judge.get("split_by_patient")),
        "patients": judge.get("patients"),
        "repeated_id_columns": judge.get("repeated_id_columns") or [],
        "question": QUESTION,
        "false_alarms_per_catch_accepted": false_alarms,
        "act_cap": cap,
        "second_look": previous is not None,
        "counts": counts,
        "act_list_guarantee": guarantee,
        "alarms": alarms,
        "not_seen_this_run": [{"key": d["key"], "last_run": d["decision"]} for d in gone],
        "sensitivity": None,
        "decisions": sorted(
            rows,
            key=lambda r: (
                {"Act": 0, "Watch": 1, "Ignore": 2}[r["decision"]],
                r.get("act_rank") or 99,
                ORDER.get(r["reason_code"], 99),
                -strength_of(r),
                -size_of(r),
            ),
        ),
        "note": "Links in this table, never proven causes. Totals and rates only; no row-level output.",
    }


def strength_of(r: dict) -> float:
    """The size we can be sure of: the end of the unseen-row 95% range nearest 1, as a distance from 1 on the
    log scale. 0 when the range includes 1 or is unknown. A big but shaky link does not outrank a solid one."""
    u = r.get("odds_ratio_unseen") or {}
    lo, hi = u.get("lo"), u.get("hi")
    if not lo or not hi or lo <= 0 or lo <= 1 <= hi:
        return 0.0
    return min(abs(math.log(lo)), abs(math.log(hi)))


def size_of(r: dict) -> float:
    """Size of the adjusted link (distance of the odds ratio from 1 on the log scale); orders Watch and Ignore."""
    o = r.get("odds_ratio_adjusted")
    return 0.0 if not o or o <= 0 else abs(math.log(o))


def sensitivity(judge: dict, cap: int | None, false_alarms: float, not_known: set[str] | None = None) -> list[dict]:
    """The Act list at every answer where it could change: the strictest answer (0), each candidate's own
    false-alarms-per-catch (the list can only change when the answer crosses one of them), and the answer in use."""
    loose = _decide_core(judge, math.inf, cap, None, None, not_known)
    could = [
        r
        for r in loose["decisions"]
        if r["decision"] == "Act"
        or r["reason_code"] in ("over_cap", "detail_of_act_item", "detail_of_watch_item", "same_measurement")
    ]
    points = {0.0, float(false_alarms)}
    for r in could:
        pc = per_catch(r["false_alarm_share"])
        if pc is not None and math.isfinite(pc):
            points.add(math.ceil(pc * 1e4) / 1e4)  # rounded up, so the printed answer really lets it through
    out = []
    for k in sorted(points):
        res = _decide_core(judge, k, cap, None, None, not_known)
        out.append(
            {
                "false_alarms_per_catch": k,
                "in_use": k == false_alarms,
                "act": res["counts"]["Act"],
                "under_line": sum(
                    r["decision"] == "Act"
                    or r["reason_code"]
                    in ("over_cap", "detail_of_act_item", "detail_of_watch_item", "same_measurement")
                    for r in res["decisions"]
                ),
                "act_findings": [r["key"] for r in res["decisions"] if r["decision"] == "Act"],
            }
        )
    return out


def answer_line(res: dict) -> str | None:
    """One plain sentence: does the answer in use change the Act list?"""
    a = res.get("answer") or {}
    if a.get("same_list_from") is None:
        return None
    k = res["false_alarms_per_catch_accepted"]
    if a["same_list_from"] == 0 and not a.get("looser_changes"):
        rest = "The other rules decide." if res.get("act_cap") is None else "The other rules and the cap decide."
        return (
            "The answer does not change the Act list on this run: even the strictest answer (0) gives the "
            "same list. " + rest
        )
    if not a.get("looser_changes"):
        return (
            f"The answer in use ({k:g}) does not change the Act list on this run: any answer from "
            f"{a['same_list_from']:g} up gives the same list."
        )
    return f"The Act list is the same for answers from {a['same_list_from']:g} up to {k:g}; a looser answer adds to it."


# ---------------------------------------------------------------- plain report


def _fmt_pc(pc) -> str:
    if pc is None:
        return "n/a"
    return "under 0.001" if pc < 0.001 else f"{pc:.3f}"


def _fmt_small(x: float) -> str:
    return "fewer than 0.01" if x < 0.01 else f"at most about {x:.2f}"


def _pct(x) -> str:
    return "n/a" if x is None else common.per100(x)


OUTCOME_WORDS = common.outcome_words("readmission")  # set for the table at hand by decide()


def plain_line(r: dict) -> str:
    """One sentence a chairman can read. Numbers are copied from the Judge, never recomputed."""
    rt = r.get("rates") or {}
    o = r.get("odds_ratio_adjusted")
    o_txt = "" if o is None else f" (odds ratio after adjusting for third factors {o:.2f})"
    # fix of 20 Nov (fault 8): for a number column the adjusted odds ratio is per standard deviation, not for the two
    # groups whose rates stand beside it
    unit = {"bent": "outside against inside the middle half"}.get(
        rt.get("shape"), "per standard deviation"
    )  # rules of 21 and 22 Nov 2026: the shape of a number column
    o_num = "" if o is None else f" (odds ratio {unit}, after adjusting for third factors, {o:.2f})"
    if "rate_in_group" in rt:
        return (
            f"{rt['group']}: {_pct(rt['rate_in_group'])} out of 100 {OUTCOME_WORDS['did']} vs {_pct(rt['rate_rest'])} "
            f"out of 100 for everyone else ({rt['n_in_group']:,} patients in the group){o_txt}."
        )
    if "rate_lowest_quarter" in rt:
        return (
            f"{r['finding']}: {_pct(rt['rate_highest_quarter'])} out of 100 {OUTCOME_WORDS['did']} at {rt['highest_quarter']} "
            f"vs {_pct(rt['rate_lowest_quarter'])} out of 100 at {rt['lowest_quarter']}{o_num}."
        )
    if r.get("kind") == "pair":
        return f"{r.get('focus') or r['finding']}: the link of one with {OUTCOME_WORDS['noun']} changes with the other{o_txt}."
    return f"{r.get('focus') or r['finding']}{o_txt}."


def _cap_text(cap) -> str:
    return "No limit on the Act list." if cap is None else f"Act list capped at {cap}."


def write_report(res: dict, path: Path) -> None:
    """Write the Decision-layer report to the requested path."""
    k = res["false_alarms_per_catch_accepted"]
    L = [
        f"# Decision: Act / Watch / Ignore ({res['outcome']})",
        "",
        "Act means priority for human review of an exploratory association.",
        "",
        f'The question: "{res["question"]}"',
        f"Answer used: {k:g} false alarms per genuine association. {_cap_text(res['act_cap'])}",
        "",
        f"Act {res['counts']['Act']} | Watch {res['counts']['Watch']} | Ignore {res['counts']['Ignore']}",
        "",
        '"False alarms per catch" is a group figure: among all findings at least this strong, about that many '
        "false alarms per real catch. It is not one finding's own chance, and the weakest finding of a group "
        "is the likeliest to be the false one.",
        "",
    ]
    g = res.get("act_list_guarantee")
    if g:
        L += [
            f"Of the {g['findings_at_least_this_strong']} findings at least as strong as the weakest item on the "
            f"Act list, expect {_fmt_small(g['chance_links_at_most'])} to be a chance link.",
            "",
        ]
    if answer_line(res):
        L += [
            answer_line(res) + f" (Every grade A is under {res['answer']['every_grade_a_is_under']:g} false alarms "
            f"per catch, because the Judge gives an A only when q is under 0.10.)",
            "",
        ]
    if res.get("not_seen_this_run"):
        L += [
            "On Act or Watch last run but not among this run's findings: "
            + "; ".join(f"{d['key'].split('|')[0]} (was {d['last_run']})" for d in res["not_seen_this_run"])
            + ".",
            "",
        ]
    if res["alarms"]:
        L += ["## Alarms", ""] + [f"- {a}" for a in res["alarms"]] + [""]
    for d in ("Act", "Watch", "Ignore"):
        rows = [r for r in res["decisions"] if r["decision"] == d]
        L += [f"## {d} ({len(rows)})", ""]
        if not rows:
            L += ["None.", ""]
            continue
        L += ["| # | Finding | Grade | False alarms per catch | Why |", "|---|---|---|---|---|"]
        for i, r in enumerate(rows, 1):
            pc = r["false_alarms_per_catch"]
            L.append(f"| {i} | {plain_line(r)} | {r['grade']} | {_fmt_pc(pc)} | {r['reason']} |")
        L.append("")
    if res.get("sensitivity"):
        L += [
            "## If the answer to the question were different",
            "",
            "Every answer at which the list could change (0, each candidate's own value, and the answer in use).",
            "",
            "| False alarms accepted per real catch | Pass the Act line | On the Act list |",
            "|---|---|---|",
        ]
        L += [
            f"| {s['false_alarms_per_catch']:g}{' (in use)' if s['in_use'] else ''} | {s['under_line']} | "
            + "; ".join(x.split("|")[1] or x.split("|")[0] for x in s["act_findings"])
            + " |"
            for s in res["sensitivity"]
        ]
        L.append("")
    L += [res["note"], ""]
    path.write_text("\n".join(L))


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("judge", type=Path, help="judge_findings.json from the Judge (part 3)")
    ap.add_argument(
        "--false-alarms",
        type=float,
        default=DEFAULT_FALSE_ALARMS,
        help=f"answer to: {QUESTION} (default {DEFAULT_FALSE_ALARMS})",
    )
    ap.add_argument("--cap", type=int, default=DEFAULT_CAP, help="most items on the Act list (default: no limit)")
    ap.add_argument("--previous", type=Path, help="decisions.json of the last run, for the watch-until-it-repeats rule")
    ap.add_argument(
        "--steadiness",
        type=Path,
        help="steadiness.json: how often each finding was on Act on other splits of the same table "
        "(python engine/stability.py ... --steadiness-out); the one-command pipeline makes it itself",
    )
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    judge = json.loads(a.judge.read_text())
    prev = json.loads(a.previous.read_text()) if a.previous else None
    steady = json.loads(a.steadiness.read_text()) if a.steadiness else None
    res = decide(judge, a.false_alarms, a.cap, prev, steady)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "decisions.json").write_text(json.dumps(res, indent=1, allow_nan=False))
    write_report(res, a.out / "report.md")
    c = res["counts"]
    print(f"Act {c['Act']}  Watch {c['Watch']}  Ignore {c['Ignore']}  alarms {len(res['alarms'])}  -> {a.out}")
    for alarm in res["alarms"]:
        print("ALARM: " + alarm, file=sys.stderr)
    if any("must never happen" in alarm for alarm in res["alarms"]):
        raise SystemExit(3)  # a fake column reached grade A: do not carry on as if nothing happened


if __name__ == "__main__":
    main()
