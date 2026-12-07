# Department brief: readmitted within 30 days

_Diabetes 130-US hospitals, 1999 to 2008 (UCI, CC BY 4.0), first stay per patient_

> Intended use: For aggregate exploratory review by a department or quality team. Act means priority for human review. Findings are associations. They cannot establish cause or guide patient care.

9.0 out of 100 patients were readmitted within 30 days (69,973 patients). 3 findings prioritized for human review, 14 on Watch, 45 on Ignore.

## 1. Real change or noise?

Cannot be judged: the table has no admission dates, so a real change cannot be told from normal variation.

Add the admission date column to get the control chart. The order of the rows in a file is not a calendar, and reading it as one can show a change that never happened.

## 2. Act (priority for human review)

1. **Discharge type: to another rehab facility (code 22)** (grade A). 26.3 out of 100 readmitted vs 8.6 out of 100 for everyone else (1,410 patients in the group). Passed every check. Among findings at least this strong, false alarms per real catch: under 0.001. Steady: on the Act list in 5 of 5 re-runs on other splits of this table.
2. **Inpatient stays in the past year** (grade A). 15.4 out of 100 readmitted at >= 1 vs 8.1 out of 100 at <= 0 (8,191 and 61,782 patients). Passed every check. Among findings at least this strong, false alarms per real catch: under 0.001. Steady: on the Act list in 5 of 5 re-runs on other splits of this table.
3. **Emergency visits in the past year** (grade A). 12.0 out of 100 readmitted at >= 1 vs 8.7 out of 100 at <= 0 (5,100 and 64,873 patients). Passed every check. Among findings at least this strong, false alarms per real catch: under 0.001. Steady: on the Act list in 5 of 5 re-runs on other splits of this table.

## 3. Watch

1. **Age: 50 to 59** (grade A). 7.1 out of 100 readmitted vs 9.4 out of 100 for everyone else (12,349 patients in the group). Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 3 of 5 other splits of the same table. It waits on Watch until it holds. Among findings at least this strong, false alarms per real catch: under 0.001.
2. **Number of diagnoses** (grade A). 10.0 out of 100 readmitted at >= 9 vs 7.5 out of 100 at <= 6 (30,777 and 24,320 patients). Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 0 of 5 other splits of the same table. It waits on Watch until it holds. Among findings at least this strong, false alarms per real catch: under 0.001.
3. **Number of lab tests** (grade A). 10.1 out of 100 readmitted at >= 57 vs 7.7 out of 100 at <= 31 (17,995 and 18,123 patients). Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 2 of 5 other splits of the same table. It waits on Watch until it holds. Among findings at least this strong, false alarms per real catch: under 0.001.

11 more are on Watch. The full list, with every number, is in the Decision report.

## 4. Ignore

45 ignored: 33 failed the checks, 9 had too little data to judge, 3 were shuffled columns that are fake on purpose (none of them reached grade A or B, as it must be).

- **Admitting specialty: Obstetrics and Gynecology**: 3.7 out of 100 readmitted vs 8.8 out of 100 for everyone else (593 patients in the group). Failed the checks. Repeated, but failed not explained by a third factor, data quality.
- **Admission source: Not Mapped (code 20)**: 13.7 out of 100 readmitted vs 9.0 out of 100 for everyone else (153 patients in the group). Failed the checks. Did not repeat on the rows the explorer never saw (it went the other way).
- **glipizide: lowered**: 12.9 out of 100 readmitted vs 8.9 out of 100 for everyone else (371 patients in the group). Failed the checks. Did not repeat on the rows the explorer never saw (it went the other way).

## 5. Expected rate per group (main diagnosis)

Per group only, never per patient.

| Group | Patients checked | Model expected (per 100) | Readmitted (per 100) |
|---|---|---|---|
| Circulatory | 6,494 | 9.6 | 9.8 |
| Diabetes | 1,746 | 9.2 | 9.8 |
| Digestive | 1,918 | 8.3 | 7.4 |
| Genitourinary | 1,054 | 9.0 | 9.6 |
| Injury | 1,403 | 10.6 | 11.6 |
| Musculoskeletal | 1,252 | 8.8 | 7.1 |
| Neoplasms | 733 | 8.7 | 9.5 |
| Other | 3,580 | 8.9 | 9.0 |
| Respiratory | 2,811 | 7.5 | 6.8 |

Average miss per group: 0.54 points for plain logistic regression, 0.61 for EBM and 0.57 for each group's own rate on the rows the models learned from. Chance alone would give about 0.44, so no method is clearly better; the brief shows logistic regression, the simplest of the three.

## 6. Settings (unverified guesses)

- False alarms accepted per genuine association: 0.2 (one false alarm per 5 real catches). This is an unverified guess, not yet confirmed by a chairman.
- No limit on the number of Act items: every item that passes all the checks is on Act, strongest first. Chosen by the project owner; the answer above still sets which items pass.
- False alarms per catch is a group figure: among all findings at least this strong. It is not one finding's own chance, and the weakest finding of a group is the likeliest to be the false one.
- Of the 11 findings at least as strong as the weakest item on the Act list, expect at most about 0.01 to be a chance link.

## 7. Data notes

- The table has no admission dates, so there is no control chart. The order of the rows is not used as a stand-in for time.
- Admitting specialty is missing for 48.1 out of 100 patients.
- Payer is missing for 43.5 out of 100 patients.
- Race is missing for 2.7 out of 100 patients.
- Body weight was left out: missing for 96.9 out of 100 stays.
- "After adjusting for third factors" means these columns were taken into account: age, race, admission source, discharge type, main diagnosis, admitting specialty, days in hospital, sex. Only columns in this table can be taken into account; a cause that is not a column cannot be ruled out.
- There is no ward or unit column, so this page covers every department in the table together.

Number check: Pass (78 sentences checked against their facts, 12 reasons copied as written by the earlier steps; every number on this page comes from code).

Totals and rates only. No row and no per-patient score leaves the engine.
