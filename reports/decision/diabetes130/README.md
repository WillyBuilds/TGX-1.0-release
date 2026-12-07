# Decision layer on Diabetes 130 (first run 18 Nov 2026; result files last made 19 Nov 2026)

`decisions.json`, `report.md` and `steadiness.json` were last committed on 19 Nov 2026 (commit `5037249`, the
commit at which the engine was frozen for version 1.1). "PR" below means pull request, one batch of changes on
GitHub; PR 9 and PR 10 were both merged on 18 Nov.

Command:

```
python engine/decision.py reports/judge/diabetes130/judge_findings.json \
    --steadiness reports/decision/diabetes130/steadiness.json --out reports/decision/diabetes130
```

Defaults: 0.2 false alarms accepted per genuine association (an unverified guess), and no limit on the Act list
(since 19 Nov 2026; `--cap N` sets one). It takes under a second: it reads only the Judge's file and the
steadiness file, never the table.

`steadiness.json` says in how many of 5 other splits of the same table (seeds 8 to 12) each finding was on the
Act list. `engine/stability.py` writes it when run with `--splits 5 --steadiness-out FILE` and the same `--pairs`
and `--adjust` as the Judge command (the full command is in `paper/reproduce.sh`). That is five more runs of the
explorer and the Judge, a long job. The one-command pipeline (`engine/pipeline.py`) does the same re-runs itself
and needs no file. Without `--steadiness` the command above gives Act 6, Watch 11.

Result: Act 3, Watch 14, Ignore 45, no alarms (all 3 shuffled columns are Ignore).

| Act | Readmission | OR on unseen rows (95% range) | On Act in other splits |
|---|---|---|---|
| 1 Discharged to another rehab facility (code 22) | 26.3 vs 8.6 out of 100 (1,410 patients) | 4.23 (3.41 to 5.26) | 5 of 5 |
| 2 Inpatient stays in the past year | 15.4 out of 100 with 1 or more (8,191 patients) vs 8.1 with none | 1.99 (1.76 to 2.25) | 5 of 5 |
| 3 Emergency visits in the past year | 12.0 out of 100 with 1 or more (5,100 patients) vs 8.7 with none | 1.34 (1.13 to 1.58) | 5 of 5 |

Watch (14): five grade A findings and the 9 B findings. Three of the five passed every check on this split but
are "not steady": age 50 to 59 (on Act in 3 of 5 other splits), number of lab tests (2 of 5) and number of
diagnoses (0 of 5). The other two: HbA1c testing x main diagnosis (its range includes no effect) and rare
discharge types x days in hospital (pools rare codes).
Ignore (45): 33 C (failed), 9 rarely used medicines with too little data (kept apart from "failed"), and the 3
shuffled columns.

## What moved on 19 Nov, and why

| Step | Act / Watch / Ignore | Why |
|---|---|---|
| After PR 10 (18 Nov) | 3 / 14 / 45 | The Act list had a limit of three: rehab discharge, inpatient stays, age 50 to 59. Emergency visits, lab tests and number of diagnoses waited on Watch "over the cap" |
| No limit on the Act list (v0.5, 19 Nov) | 6 / 11 / 45 | The three that waited over the cap joined the Act list |
| Steady across splits (v1.1, 19 Nov) | 3 / 14 / 45 | An item stays on Act only if it is on Act in at least 4 of 5 other splits. Age 50 to 59, lab tests and number of diagnoses moved to Watch as "not steady" |

## What moved in PR 10, and why (a record of 18 Nov)

Before PR 10 (after PR 9) the result was Act 2, Watch 12, Ignore 47. The column "After PR 10" is the result of
18 Nov, with the limit of three of that day. It is not today's result.

| Finding | After PR 9 | After PR 10 | Why |
|---|---|---|---|
| Rehab discharge (code 22) | Act 1 | Act 1 | unchanged |
| Inpatient stays in the past year | Watch (B) | Act 2 | rule A: a number column's size is top quarter against bottom quarter; 1.99 instead of 1.23 per standard deviation |
| Age 50 to 59 | Act 2 | Act 3 | unchanged finding; ranked by size on the unseen rows |
| Emergency visits, lab tests, number of diagnoses | Watch (B) | Watch (A, over the cap) | rule A; the Act list held three |
| Days in hospital | Ignore (C) | Watch (B) | rule A; it now fails only the third-factor check |
| Metformin = No; days in hospital x number of medicines | Ignore (C) | Watch (B) | rule B: 83 tests counted instead of 897, so they pass the many-tests step; both too small to matter |

New in PR 10 and not triggered on this table: two Act candidates that are one measurement (for example hours
and days of the same stay) take one Act place; the other is shown under it.

## About the one question

The Judge gives an A only when q is under 0.10, so every grade A is already under 0.111 false alarms per catch,
and any answer above that changes nothing on any table. The default of 0.2 was therefore never a working
setting. "False alarms per catch" is a group figure (among all findings at least this strong), not one finding's
own chance.

The committed report does not print the section "If the answer to the question were different": the code skips
it when a steadiness file is used. So whether a stricter answer would change today's list of three is not shown.

Files: `report.md` (every finding, its decision and why), `decisions.json` (every number), `steadiness.json`
(how often each finding was on Act in the 5 other splits). Totals and rates only.
