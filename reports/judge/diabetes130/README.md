# Judge on Diabetes 130 (first run 17 Nov 2026; result files last made 19 Nov 2026)

`judge_findings.json` and `report.md` were last committed on 19 Nov 2026 (commit `1bba214`). Parts of this page
are a dated record of 18 Nov and say so. "PR" means pull request, one batch of changes on GitHub; PR 9 and PR 10
were both merged on 18 Nov.

Command: see the Judge section of the top-level README. 69,973 patients (first stay each), outcome
readmission within 30 days (9.0%). 62 findings: 42 single links from the ML explorer, 3 shuffled
negative controls, 15 pairs learned by EBM, the explorer's readable model (1 of them also chosen on purpose),
and 2 more pairs chosen on purpose
(HbA1c testing x main diagnosis; sex x number of diagnoses). 83 tests counted in the many-tests correction
(it was 897, of which 846 were pairs EBM looked at and dropped). About 4 minutes.

Files: `report.md` (every finding with grade, exit point and reason), `judge_findings.json` (every
number), `answer_key.md` (Strack 2014 re-run), `stability.md` (the grades over 20 different splits, run again on
version 1.1 on 19 Nov). Totals and rates only; no row or patient appears.

## Grades

| Grade | Now | After PR 9 | Meaning |
|---|---|---|---|
| A | 8 | 4 | Passed every check |
| B | 9 | 10 | Real and repeated, one check failed (7: too small to matter, 4 of them at the size floor; 1: a third factor; 1: payer is 43% missing) |
| C | 36 | 37 | Do not trust yet |
| ? | 9 | 10 | Not enough data (9 rarely used medicines) |

## The eight A findings (links, not proven causes)

The Decision column is today's (`reports/decision/diabetes130/report.md`). The Act list has no size limit since
19 Nov. Since version 1.1 an item stays on Act only if a finding about the same column is on Act in at least 4
of 5 other splits of the table.

| Finding | Readmission | OR on unseen rows (95% range) | Decision |
|---|---|---|---|
| Discharged to another rehab facility (code 22) | 26.3 vs 8.6 out of 100 for everyone else (1,410 patients) | 4.23 (3.41 to 5.26) | Act 1 (on Act in 5 of 5 other splits) |
| Inpatient stays in the past year | 15.4 out of 100 with 1 or more (8,191 patients) vs 8.1 with none | 1.99 (1.76 to 2.25) | Act 2 (5 of 5) |
| Emergency visits in the past year | 12.0 out of 100 with 1 or more (5,100 patients) vs 8.7 with none | 1.34 (1.13 to 1.58) | Act 3 (5 of 5) |
| Age 50 to 59 | 7.1 vs 9.4 out of 100 (12,349 patients) | 0.71 (0.62 to 0.81) | Watch: not steady (on Act in 3 of 5 other splits) |
| Number of lab tests | 10.1 out of 100 with 57 or more vs 7.7 with 31 or fewer | 1.31 (1.15 to 1.50) | Watch: not steady (2 of 5) |
| Number of diagnoses | 10.0 out of 100 with 9 or more vs 7.5 with 6 or fewer | 1.31 (1.17 to 1.46) | Watch: not steady (0 of 5) |
| Rare discharge types x days in hospital | the paper's pair (p < 0.001 there) | 0.60 (0.36 to 0.99) | Watch: pools rare codes |
| HbA1c testing x main diagnosis (diabetes) | the paper's K4 pair, tested on purpose | 0.73 (0.49 to 1.09) | Watch: range includes no effect |

OR = odds ratio: 1 means no change, 4.2 means about four times the odds. "Unseen rows" are the 30% the
ML explorer never saw. For a number column the odds ratio compares the top quarter with the bottom quarter
(when most patients share one value, that value against everything above it). Every finding is also adjusted
for age, race, admission source, discharge type, main diagnosis, specialty, days in hospital and sex (the
paper's list, named on purpose).

## What PR 10 changed here, and what moved (a record of 18 Nov)

On 18 Nov the Act list still had a limit of three, so "Act 2" and "over the cap" below are the decisions of that
day. Today's decisions are in the table above.

| Change | What moved |
|---|---|
| Splits by patient when a patient column is given; error bars count patients | Nothing on this table (one row per patient). On the every-stay file (99,343 stays, 69,990 patients) it runs and the shuffled columns stay C; not committed as a report |
| Third factors chosen per finding when none are named | Nothing here (they are named). The Judge notes that `a1c_tested` and `A1Cresult` are one measurement |
| A group is compared with everyone else who has a recorded value | Payer: the group is now MC instead of BC, still C |
| Rule A (approved 18 Nov): a number column's size is top quarter against bottom quarter, not per standard deviation | Inpatient stays 1.23 to 1.99, B to A, Act 2. Emergency visits, lab tests, number of diagnoses: B to A, on Watch (over the cap). Days in hospital: C to B. Lab tests and number of diagnoses clear the 1.30 bar by a hair (1.31) |
| Rule B (approved 18 Nov): pairs are looked for among the 10 strongest drivers only | Tests counted 897 to 83. 7 of the 15 pairs replaced (all 7 new ones are C). Metformin = No and days in hospital x number of medicines: C to B. No new A |

Shuffled negative controls: all three C, before and after.

## What the review changed here (PR 9), and what moved (a record of 18 Nov)

| Change | What moved |
|---|---|
| The group a finding is about is the one we can be most sure differs, not the one with the largest odds ratio | Age: C (age 10 to 20, 365 learn rows) to A (age 50 to 59). The K4 pair now points at the diabetes group, the contrast the paper names (it was injury). Rehab x number of diagnoses: A to B (now the code 3 term) |
| "Big enough" must hold on the unseen rows and on all rows | Not on any diabetes medicine: A to B (0.76 unseen, 0.79 all rows, bar 0.77). Main diagnosis respiratory: at the floor too (0.71 and 0.77), stays B |
| DoWhy refuters run 20 times each, not 5 | Respiratory no longer fails the fake-cause run by chance (its only failure before) |
| "?" only when more data is all that is missing | Discharge type x payer: ? to C (then B, see the next row) |
| A refit that cannot be solved says so instead of returning rounding noise | Discharge type x payer: C to B. Three of its 12 analysis-choice refits had returned noise; all 12 are now solved and agree. Its one failed check is data quality (payer is 43% missing) |
| "None" read as an answer, not as missing | The glucose-test column is judged (C, could be chance); tests 855 to 897 |
| Leak screen, "missing" never the group, codes for missing, copied rows | Nothing on this table (2 identical rows found and kept; no leak, no codes) |

Shuffled negative controls: all three C, before and after.

## How steady are these grades? (20 different splits, `stability.md`)

`stability.md` was first made on 18 Nov and was run again on version 1.1 on 19 Nov (GitHub run 44589713434, the
table joined on 20 Nov). The grade counts are the same in both runs. "On Act" is different: on 18 Nov the Act
list still had a limit of three. In `stability.md`, "On Act" is that of each split on its own, without the
steadiness rule.

The usual run is one split. Over 20 splits, each with its own unseen rows and model seeds:

| Finding | Grade A in | On Act in (each split on its own) | Reading |
|---|---|---|---|
| Rehab discharge (code 22) | 20 of 20 | 20 of 20 | Steady |
| Inpatient stays in the past year | 20 of 20 | 20 of 20 | Steady |
| Emergency visits in the past year | 19 of 20 (B 1) | 19 of 20 | Steady |
| Age 50 to 59 | 10 of 20 (B 3, C 7; this age group picked in 13) | 10 of 20 | Not steady |
| Number of lab tests | 7 of 20 (B 12, C 1) | 7 of 20 | Not steady |
| Number of diagnoses | 3 of 20 (B 17) | 3 of 20 | Not steady |

- No shuffled column was graded A or B in any split (0 of 60).
- The three steady findings are the three items of the committed Act list. The three that are not steady are the
  ones the steadiness rule of version 1.1 moved to Watch: they were on Act in 3, 2 and 0 of the pipeline's 5
  other splits.
- In the 10 splits where the explorer kept the pair "discharge code 2 x main diagnosis other", it was grade A and
  on Act every time; the usual run's explorer did not keep that pair.
- K4 (HbA1c testing x main diagnosis) is A in 4 of 20 and C in 14: its A in the usual run is not steady either.
- The target set on 18 Nov, "every Act item is A in at least 18 of 20 splits", is met by all three items of the
  committed Act list.

## Prediction check (calibration)

All three models pass (average gap 0.29 to 0.68 points, slope 0.88 to 0.97). These gaps are inside what
chance gives for bins of about 2,100 patients, so they do not rank the models. For group predictions no
method is clearly better than another (see the ML explorer's README); the brief shows logistic regression.

## Does it come out the same on another machine? (measured on 18 Nov, not re-measured on 1.1)

- The Judge: yes. With 1 thread and with 4 threads every one of its 9,507 numbers is identical. Before the
  last fix it was not: a refit that could not be solved returned rounding noise, and GitHub graded one pair B
  where this machine graded it C.
- The explorer: almost. Which 15 pairs EBM keeps can differ by one between machines. On GitHub it kept
  "emergency visits x inpatient stays" where this machine kept "age x number of diagnoses" (both grade C).
  The full-run check lists such a pair and allows it only when it is grade C or ?; the A findings and the Act
  list must be identical.

## Honest notes

- K4 passes the answer key (grade A), but its range on the unseen rows includes "no effect" (0.49 to 1.09): it
  passed because the Judge's repeat check is one-sided at 0.10. The Decision layer keeps it on Watch for that
  reason. The paper found it on these same rows, so the unseen rows are not independent evidence for it.
- K3 (HbA1c testing alone, a small real link) is still graded C, now close: q 0.067 against the 0.05 bar with
  83 tests (it was far off with 897). Partial, and the right side to err on.
- Four B findings sit at the size floor, and two A findings clear it by a hair (1.31 against 1.30). Whether
  1.3 / 0.77 is the right bar is a rule question for the project owner, not settled by this run. `stability.md` shows how
  often each grade held on 20 other splits. Those two A findings (number of lab tests, number of
  diagnoses) now wait on Watch as "not steady".
- "Inpatient stays in the past year" and "emergency visits in the past year" compare patients with any such
  visit against patients with none, because most patients have none.
- "Rare discharge types" pools discharge codes with too few patients or events; that A is hard to act on.
- No site or time column in this table, so the leave-one-site-out check is not applicable.
- Discharge to rehab (code 22) at 26.3 out of 100 may partly be transfers recorded as readmissions. Not checked.
