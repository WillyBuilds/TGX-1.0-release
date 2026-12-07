# Decision: Act / Watch / Ignore (readmit_30d)

Act means priority for human review of an exploratory association.

The question: "How many false alarms would you accept per genuine association prioritized for review?"
Answer used: 0.2 false alarms per genuine association. No limit on the Act list.

Act 3 | Watch 14 | Ignore 45

"False alarms per catch" is a group figure: among all findings at least this strong, about that many false alarms per real catch. It is not one finding's own chance, and the weakest finding of a group is the likeliest to be the false one.

Of the 11 findings at least as strong as the weakest item on the Act list, expect at most about 0.01 to be a chance link.

## Act (3)

| # | Finding | Grade | False alarms per catch | Why |
|---|---|---|---|---|
| 1 | discharge_disposition_id=code_22: 26.3 out of 100 readmitted vs 8.6 out of 100 for everyone else (1,410 patients in the group) (odds ratio after adjusting for third factors 3.35). | A | under 0.001 | Passed every check. |
| 2 | number_inpatient: 15.4 out of 100 readmitted at >= 1 vs 8.1 out of 100 at <= 0 (odds ratio per standard deviation, after adjusting for third factors, 1.24). | A | under 0.001 | Passed every check. |
| 3 | number_emergency: 12.0 out of 100 readmitted at >= 1 vs 8.7 out of 100 at <= 0 (odds ratio per standard deviation, after adjusting for third factors, 1.08). | A | under 0.001 | Passed every check. |

## Watch (14)

| # | Finding | Grade | False alarms per catch | Why |
|---|---|---|---|---|
| 1 | age=[50-60): 7.1 out of 100 readmitted vs 9.4 out of 100 for everyone else (12,349 patients in the group) (odds ratio after adjusting for third factors 0.83). | A | under 0.001 | Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 3 of 5 other splits of the same table. It waits on Watch until it holds. |
| 2 | number_diagnoses: 10.0 out of 100 readmitted at >= 9 vs 7.5 out of 100 at <= 6 (odds ratio per standard deviation, after adjusting for third factors, 1.08). | A | under 0.001 | Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 0 of 5 other splits of the same table. It waits on Watch until it holds. |
| 3 | num_lab_procedures: 10.1 out of 100 readmitted at >= 57 vs 7.7 out of 100 at <= 31 (odds ratio per standard deviation, after adjusting for third factors, 1.06). | A | under 0.001 | Passed every check on this split of the rows, but the same link (same group, same direction) was on the Act list in only 2 of 5 other splits of the same table. It waits on Watch until it holds. |
| 4 | a1c_tested=1 x diag_1_group=diabetes: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.75). | A | 0.096 | Passed every check, but on the rows the explorer never saw its odds-ratio range (0.49 to 1.09) still includes 1, which means no effect. Watch until it repeats on new data. |
| 5 | discharge_disposition_id=other (rare) x time_in_hospital: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.66). | A | 0.041 | Passed every check. The comparison pools several rare codes. Review the groups separately when there is more data. |
| 6 | discharge_disposition_id=code_3 x payer_code=MC: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.56). | B | under 0.001 | Real and repeated, but one check failed: data quality (payer_code is 43% missing). Watch until it repeats as A on new data. |
| 7 | time_in_hospital: 11.5 out of 100 readmitted at >= 6 vs 7.1 out of 100 at <= 2 (odds ratio per standard deviation, after adjusting for third factors, 1.08). | B | under 0.001 | Real and repeated, but one check failed: not explained by a third factor. Watch until it repeats as A on new data. |
| 8 | diag_1_group=respiratory: 7.3 out of 100 readmitted vs 9.2 out of 100 for everyone else (9,486 patients in the group) (odds ratio after adjusting for third factors 0.81). | B | under 0.001 | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.71 on the unseen rows and 0.77 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). Watch until it repeats as A on new data. |
| 9 | diabetesMed=No: 7.5 out of 100 readmitted vs 9.4 out of 100 for everyone else (16,680 patients in the group) (odds ratio after adjusting for third factors 0.79). | B | under 0.001 | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.76 on the unseen rows and 0.79 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). Watch until it repeats as A on new data. |
| 10 | num_medications: 10.5 out of 100 readmitted at >= 20 vs 7.3 out of 100 at <= 10 (odds ratio per standard deviation, after adjusting for third factors, 1.06). | B | 0.012 | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 1.28 on the unseen rows and 1.48 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). Watch until it repeats as A on new data. |
| 11 | discharge_disposition_id=code_3 x number_diagnoses: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.73). | B | 0.013 | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.82 on the unseen rows and 0.73 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). Watch until it repeats as A on new data. |
| 12 | insulin=Down: 10.5 out of 100 readmitted vs 8.8 out of 100 for everyone else (7,321 patients in the group) (odds ratio after adjusting for third factors 1.21). | B | 0.018 | Real and repeated, but one check failed: big enough to matter. Watch until it repeats as A on new data. |
| 13 | metformin=No: 9.2 out of 100 readmitted vs 8.3 out of 100 for everyone else (55,070 patients in the group) (odds ratio after adjusting for third factors 1.08). | B | 0.044 | Real and repeated, but one check failed: big enough to matter. Watch until it repeats as A on new data. |
| 14 | time_in_hospital x num_medications: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.97). | B | 0.100 | Real and repeated, but one check failed: big enough to matter. Watch until it repeats as A on new data. |

## Ignore (45)

| # | Finding | Grade | False alarms per catch | Why |
|---|---|---|---|---|
| 1 | payer_code=MC: 9.4 out of 100 readmitted vs 7.2 out of 100 for everyone else (19,782 patients in the group) (odds ratio after adjusting for third factors 1.06). | C | under 0.001 | Failed the checks. Repeated, but failed not explained by a third factor, holds across analysis choices, data quality. |
| 2 | repaglinide=Steady: 12.0 out of 100 readmitted vs 8.9 out of 100 for everyone else (818 patients in the group) (odds ratio after adjusting for third factors 1.32). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.1271 (needs below 0.05). |
| 3 | time_in_hospital x number_inpatient: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.97). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.0501 (needs below 0.05). |
| 4 | change=Ch: 9.4 out of 100 readmitted vs 8.6 out of 100 for everyone else (31,491 patients in the group) (odds ratio after adjusting for third factors 1.07). | C | 0.022 | Failed the checks. Repeated, but failed big enough to matter, not explained by a third factor, holds across analysis choices. |
| 5 | age=[90-100) x discharge_disposition_id=code_3: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.44). | C | 0.283 | Failed the checks. Did not repeat on the rows the explorer never saw. |
| 6 | medical_specialty=ObstetricsandGynecology: 3.7 out of 100 readmitted vs 8.8 out of 100 for everyone else (593 patients in the group) (odds ratio after adjusting for third factors 0.56). | C | 0.096 | Failed the checks. Repeated, but failed not explained by a third factor, data quality. |
| 7 | admission_source_id=code_20: 13.7 out of 100 readmitted vs 9.0 out of 100 for everyone else (153 patients in the group) (odds ratio after adjusting for third factors 1.65). | C | 1.862 | Failed the checks. Did not repeat on the rows the explorer never saw (it went the other way). |
| 8 | age=[50-60) x diag_1_group=respiratory: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.68). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.1067 (needs below 0.05). |
| 9 | acarbose=Steady: 6.8 out of 100 readmitted vs 9.0 out of 100 for everyone else (190 patients in the group) (odds ratio after adjusting for third factors 0.70). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 10 | admission_type_id=code_6: 10.0 out of 100 readmitted vs 8.9 out of 100 for everyone else (4,516 patients in the group) (odds ratio after adjusting for third factors 1.40). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.239 (needs below 0.05). |
| 11 | glipizide=Down: 12.9 out of 100 readmitted vs 8.9 out of 100 for everyone else (371 patients in the group) (odds ratio after adjusting for third factors 1.38). | C | 2.666 | Failed the checks. Did not repeat on the rows the explorer never saw (it went the other way). |
| 12 | race=Other: 6.9 out of 100 readmitted vs 9.1 out of 100 for everyone else (1,150 patients in the group) (odds ratio after adjusting for third factors 0.78). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.0946 (needs below 0.05). |
| 13 | age=[20-30) x number_inpatient: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 1.18). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.3633 (needs below 0.05). |
| 14 | discharge_disposition_id=code_5 x number_inpatient: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.86). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.0644 (needs below 0.05). |
| 15 | glyburide-metformin=Steady: 7.8 out of 100 readmitted vs 9.0 out of 100 for everyone else (485 patients in the group) (odds ratio after adjusting for third factors 0.88). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 16 | age=[50-60) x num_medications: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 1.10). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.8448 (needs below 0.05). |
| 17 | age=[80-90) x number_diagnoses: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.91). | C | 0.872 | Failed the checks. Did not repeat on the unseen rows, and it also failed stable across 5 random splits, so more data alone would not settle it. |
| 18 | a1c_tested=1: 8.4 out of 100 readmitted vs 9.1 out of 100 for everyone else (12,845 patients in the group) (odds ratio after adjusting for third factors 0.91). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.0671 (needs below 0.05). |
| 19 | age=[80-90) x time_in_hospital: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.91). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.506 (needs below 0.05). |
| 20 | A1Cresult=None: 9.1 out of 100 readmitted vs 8.4 out of 100 for everyone else (57,128 patients in the group) (odds ratio after adjusting for third factors 1.10). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.2431 (needs below 0.05). |
| 21 | max_glu_serum=None: 8.9 out of 100 readmitted vs 10.2 out of 100 for everyone else (66,625 patients in the group) (odds ratio after adjusting for third factors 0.92). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.1265 (needs below 0.05). |
| 22 | number_inpatient x diabetesMed=No: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 1.08). | C | 0.044 | Failed the checks. Repeated, but failed big enough to matter, holds across analysis choices. |
| 23 | gender=Male x number_diagnoses: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 1.08). | C | 0.736 | Failed the checks. Did not repeat on the unseen rows, and it also failed stable across 5 random splits, so more data alone would not settle it. |
| 24 | pioglitazone=Steady: 8.6 out of 100 readmitted vs 9.0 out of 100 for everyone else (5,004 patients in the group) (odds ratio after adjusting for third factors 0.95). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 25 | nateglinide=Steady: 8.1 out of 100 readmitted vs 9.0 out of 100 for everyone else (467 patients in the group) (odds ratio after adjusting for third factors 0.95). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 26 | time_in_hospital x number_diagnoses: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.95). | C | 0.479 | Failed the checks. Did not repeat on the rows the explorer never saw. |
| 27 | glimepiride=Steady: 8.5 out of 100 readmitted vs 9.0 out of 100 for everyone else (3,331 patients in the group) (odds ratio after adjusting for third factors 0.96). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.9095 (needs below 0.05). |
| 28 | num_medications x number_diagnoses: the link of one with readmission changes with the other (odds ratio after adjusting for third factors 0.97). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.2228 (needs below 0.05). |
| 29 | gender=Male: 8.9 out of 100 readmitted vs 9.0 out of 100 for everyone else (32,741 patients in the group) (odds ratio after adjusting for third factors 1.03). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.9095 (needs below 0.05). |
| 30 | number_outpatient: 10.2 out of 100 readmitted at >= 1 vs 8.8 out of 100 at <= 0 (odds ratio per standard deviation, after adjusting for third factors, 1.02). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 0.3499 (needs below 0.05). |
| 31 | rosiglitazone=Steady: 8.8 out of 100 readmitted vs 9.0 out of 100 for everyone else (4,455 patients in the group) (odds ratio after adjusting for third factors 0.98). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 32 | num_procedures: 8.9 out of 100 readmitted at >= 2 vs 8.7 out of 100 at <= 0 (odds ratio per standard deviation, after adjusting for third factors, 1.00). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 33 | glyburide=No: 8.9 out of 100 readmitted vs 9.4 out of 100 for everyone else (62,198 patients in the group) (odds ratio after adjusting for third factors 1.00). | C | n/a | Failed the checks. Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| 34 | chlorpropamide. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 35 | acetohexamide. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 36 | tolbutamide. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 37 | miglitol. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 38 | troglitazone. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 39 | tolazamide. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 40 | glipizide-metformin. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 41 | metformin-rosiglitazone. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 42 | metformin-pioglitazone. | ? | n/a | Too little data to say anything yet (not the same as failed). |
| 43 | shuffled_medical_specialty=Surgery-Neuro: 11.6 out of 100 readmitted vs 9.0 out of 100 for everyone else (404 patients in the group) (odds ratio after adjusting for third factors 1.28). | C | n/a | A shuffled column, fake on purpose: a safety check, never acted on. |
| 44 | shuffled_discharge_disposition_id=code_22: 10.1 out of 100 readmitted vs 8.9 out of 100 for everyone else (1,410 patients in the group) (odds ratio after adjusting for third factors 1.13). | C | n/a | A shuffled column, fake on purpose: a safety check, never acted on. |
| 45 | shuffled_number_inpatient: 9.3 out of 100 readmitted at >= 1 vs 8.9 out of 100 at <= 0 (odds ratio per standard deviation, after adjusting for third factors, 1.02). | C | n/a | A shuffled column, fake on purpose: a safety check, never acted on. |

Links in this table, never proven causes. Totals and rates only; no row-level output.
