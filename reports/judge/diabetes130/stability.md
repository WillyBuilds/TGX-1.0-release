# How steady are the grades? (readmit_30d, 20 different splits)

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../../paper/verified-results.md) for the rerun figures.

Each split uses another seed for everything: which 30% of rows are unseen, the explorer's models and the Judge's shuffled columns. Made by `python engine/stability.py`.

On the Act list in every one of the 20 splits: discharge_disposition_id (discharge_disposition_id=code_22), number_inpatient (number_inpatient).
Shuffled (fake) columns graded A or B: 0 of 60.

Only findings that were A or B at least once are listed. "Present" is in how many splits the finding existed at all: a pair exists only when the explorer keeps it or it was named on purpose.

| Finding | Group picked most often (splits) | Present | A | B | C | ? | On Act | On Watch |
|---|---|---|---|---|---|---|---|---|
| discharge_disposition_id | discharge_disposition_id=code_22 (20) | 20 | 20 | 0 | 0 | 0 | 20 | 0 |
| number_inpatient | number_inpatient (20) | 20 | 20 | 0 | 0 | 0 | 20 | 0 |
| number_emergency | number_emergency (20) | 20 | 19 | 1 | 0 | 0 | 19 | 1 |
| age | age=[50-60) (13) | 20 | 10 | 3 | 7 | 0 | 10 | 3 |
| discharge_disposition_id x diag_1_group | discharge_disposition_id=code_2 x diag_1_group=other (10) | 10 | 10 | 0 | 0 | 0 | 10 | 0 |
| age x discharge_disposition_id | age=[90-100) x discharge_disposition_id=code_3 (15) | 15 | 12 | 0 | 3 | 0 | 9 | 3 |
| num_medications | num_medications (20) | 20 | 8 | 12 | 0 | 0 | 8 | 12 |
| num_lab_procedures | num_lab_procedures (20) | 20 | 7 | 12 | 1 | 0 | 7 | 12 |
| discharge_disposition_id x number_diagnoses | discharge_disposition_id=code_22 x number_diagnoses (11) | 16 | 13 | 2 | 0 | 1 | 3 | 12 |
| number_diagnoses | number_diagnoses (20) | 20 | 3 | 17 | 0 | 0 | 3 | 17 |
| a1c_tested x diag_1_group | a1c_tested=1 x diag_1_group=diabetes (10) | 20 | 4 | 1 | 14 | 1 | 1 | 5 |
| discharge_disposition_id x time_in_hospital | discharge_disposition_id=other (rare) x time_in_hospital (14) | 20 | 6 | 1 | 10 | 3 | 0 | 10 |
| discharge_disposition_id x admission_source_id | discharge_disposition_id=code_3 x admission_source_id=code_5 (1) | 2 | 2 | 0 | 0 | 0 | 0 | 2 |
| diabetesMed | diabetesMed=No (20) | 20 | 0 | 20 | 0 | 0 | 0 | 20 |
| insulin | insulin=No (11) | 20 | 0 | 20 | 0 | 0 | 0 | 20 |
| time_in_hospital | time_in_hospital (20) | 20 | 0 | 20 | 0 | 0 | 0 | 20 |
| diag_1_group | diag_1_group=respiratory (19) | 20 | 0 | 19 | 1 | 0 | 0 | 19 |
| discharge_disposition_id x payer_code | discharge_disposition_id=code_3 x payer_code=MC (15) | 16 | 0 | 15 | 1 | 0 | 0 | 15 |
| medical_specialty | medical_specialty=ObstetricsandGynecology (11) | 20 | 0 | 12 | 8 | 0 | 0 | 12 |
| change | change=Ch (20) | 20 | 0 | 3 | 17 | 0 | 0 | 3 |
| metformin | metformin=No (18) | 20 | 0 | 2 | 17 | 1 | 0 | 3 |
| repaglinide | repaglinide=Steady (20) | 20 | 0 | 2 | 18 | 0 | 0 | 2 |
| number_inpatient x diabetesMed | number_inpatient x diabetesMed=No (20) | 20 | 0 | 1 | 18 | 1 | 0 | 2 |
| payer_code | payer_code=MC (10) | 20 | 0 | 1 | 19 | 0 | 0 | 1 |
| time_in_hospital x medical_specialty | time_in_hospital x medical_specialty=PhysicalMedicineandRehabilitation (12) | 13 | 0 | 1 | 12 | 0 | 0 | 1 |
| time_in_hospital x num_medications | time_in_hospital x num_medications (1) | 1 | 0 | 1 | 0 | 0 | 0 | 1 |

Grade counts per split: A 8, 8, 6, 8, 5, 7, 8, 7, 7, 5, 6, 6, 5, 4, 6, 7, 7, 8, 7, 9; B 9, 8, 8, 8, 9, 8, 8, 6, 9, 8, 8, 11, 10, 8, 10, 7, 7, 8, 8, 8.

Links in this table, never proven causes. Totals and rates only; no row-level output.

Source: GitHub Actions run 44589713434 of 19 Nov 2026 (code at commit 9cf1b54; the engine is the one frozen for version 1.1), run in four parts. The last job, which joins the four parts into this table, did not start on GitHub. The table was built on 20 Nov 2026 from the four downloaded parts with `python engine/stability.py --merge` (each part matched the SHA-256 fingerprint GitHub lists for it). The first split (seed 7) is the usual run. "On Act" and "On Watch" are those of each split on its own, without the steadiness rule and with no limit on the Act list. The grade columns (A, B, C, ?) are the same as in the first table of 18 Nov (run 44314978291, commit d453ad7); only "On Act" and "On Watch" differ, because that table still had a limit of three Act items.
