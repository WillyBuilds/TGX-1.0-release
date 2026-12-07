# ML explorer on Diabetes 130 (first run 17 Nov 2026; this run 18 Nov 2026, after PR 10)

Command: `python datasets/diabetes130/prepare.py` then
`python engine/ml_explore.py datasets/diabetes130/cohort.csv --outcome readmit_30d --group diag_1_group --out reports/ml/diabetes130/ml_findings.json`

69,973 patients (first stay each), 42 columns used, 70% to learn, 30% held back. About 35 seconds.
Nothing here is graded. These are candidates for the Judge (step 4).

Changed by the review (PR 9): the table is read with the shared reader, so "None" (test not done) is an answer,
not a missing value, and the glucose-test column (`max_glu_serum`) is now among the 42 columns (it was dropped as
"95% missing"). No score is written for a group of fewer than 10 patients (82 curve bins held back). The file
records a fingerprint of the held-back rows, which the Judge checks, and the library versions used.

Changed by PR 10: pairs are looked for among the 10 strongest drivers only (45 pairs looked at, 15 kept; it was
all 861 pairs of all columns). The model is fitted once without pairs to rank the drivers, then again with
pairs. An optional `--patient` column keeps all stays of one patient on one side of every split; this table has
one row per patient, so it is not needed here.

## How well the models predict (held-back rows)

| Model | AUC |
|---|---|
| EBM (glass box) | 0.648 |
| LightGBM (black box) | 0.655 |
| Logistic regression (plain) | 0.647 |

All three are close. Readmission is hard to predict from these columns, and about 0.65 is the range other
work reports for this dataset (reviewer's knowledge, not re-checked against a source). ML adds very little over
plain logistic regression here.

## Top drivers (EBM rank, LightGBM rank)

1. discharge disposition (1, 1)
2. medical specialty (2, 3)
3. admissions in the past year (3, 2)
4. payer code (4, 4)
5. age (5, 8)
6. on diabetes medicine (6, 11), the only top-10 driver the models disagree on
7. main diagnosis group (7, 5)
8. number of diagnoses (8, 6)
9. days in hospital (9, 10)
10. number of medicines (10, 9)

The ranking of the lower half is not stable: on 15,000-row samples with three seeds only 5 of EBM's top 10
stayed in the top 10 every time (review; full size not checked).

## Group prediction (rate per main-diagnosis group, never per patient)

Average miss vs the real rate: logistic 0.54 points, each group's own rate on the learn rows 0.57, EBM 0.61.
Chance alone would give about 0.44, so no method is clearly better. The brief shows logistic regression as the
simplest of the three. This is a same-period check (a random 30% of the same table), not a test on a later
period. What used to be called "last period's rate" was never a later period: it is each group's own rate on
the learn rows.

## Answer key checks (Strack 2014, see answer_keys/)

| Key | Expected | Result | Verdict |
|---|---|---|---|
| K4 HbA1c testing x main diagnosis | Found as a pair | Not among EBM's 15 pairs (HbA1c testing is not a top-10 driver, so the pair is not looked at) | Fail here; the Judge tests it on purpose |
| K5 sex not linked | Not a strong driver | Sex ranks 37 of 42 (EBM), 22 (LightGBM) | Pass |
| Paper's discharge disposition x days in hospital (p < 0.001) | Found as a pair | EBM's number 1 pair | Pass |

EBM picks pairs that improve prediction the most. The paper's HbA1c pair is statistically significant but adds
almost nothing to prediction, so the Judge also tests pairs chosen on purpose.
