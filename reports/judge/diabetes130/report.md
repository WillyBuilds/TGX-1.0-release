# Judge report: readmit_30d

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../../paper/verified-results.md) for the rerun figures.

69,973 rows. Learn rows 48,981, unseen rows 20,992 (the same split the ML explorer used, so the unseen rows stay unseen). 83 tests counted in the many-tests correction. 234.6 s.

Grades: A 8, B 9, C 36, ? 9

Pairs EBM screened but did not keep, counted as tests with p = 1: 30.

Flowchart, in order: Enough data > Survives many-tests correction > Repeats on unseen rows > Big enough to matter > Not explained by a third factor > Holds across analysis choices > Stable across 5 random splits > Data quality.

Third factors adjusted for (named): age, race, admission_source_id, discharge_disposition_id, diag_1_group, medical_specialty, time_in_hospital, gender.

Odds ratio (OR): how much the odds of the outcome change. 1 = no change, 1.5 = half again as likely (roughly), 0.67 = a third less. For a number column it is per one standard deviation (the size check uses top quarter against bottom quarter instead); for a group it is that group against everyone else; for a pair it is how much one column changes the other's OR.

| Grade | Finding | Kind | Direction | OR (95% CI), unseen rows | OR all rows | OR adjusted, all rows | E-value | Exit | Why |
|---|---|---|---|---|---|---|---|---|---|
| A | age [age=[50-60)] | link | lower | 0.71 (0.62 to 0.81) | 0.74 (0.69 to 0.80) | 0.83 (0.77 to 0.89) | 1.716 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | discharge_disposition_id [discharge_disposition_id=code_22] | link | higher | 4.23 (3.41 to 5.25) | 3.79 (3.35 to 4.28) | 3.35 (2.96 to 3.81) | 6.166 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | num_lab_procedures | link | higher | 1.11 (1.06 to 1.17) | 1.12 (1.09 to 1.15) | 1.06 (1.03 to 1.09) | 1.309 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | number_emergency | link | higher | 1.07 (1.03 to 1.12) | 1.07 (1.05 to 1.10) | 1.08 (1.06 to 1.11) | 1.386 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | number_inpatient | link | higher | 1.23 (1.19 to 1.27) | 1.25 (1.23 to 1.27) | 1.24 (1.22 to 1.26) | 1.788 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | number_diagnoses | link | higher | 1.15 (1.09 to 1.21) | 1.18 (1.15 to 1.22) | 1.08 (1.05 to 1.12) | 1.389 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | discharge_disposition_id x time_in_hospital [discharge_disposition_id=other (rare) x time_in_hospital] | pair (chosen) | lower | 0.60 (0.36 to 0.99) | 0.65 (0.52 to 0.82) | 0.66 (0.52 to 0.83) | 2.409 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| A | a1c_tested x diag_1_group [a1c_tested=1 x diag_1_group=diabetes] | pair (chosen) | lower | 0.73 (0.49 to 1.09) | 0.64 (0.51 to 0.80) | 0.75 (0.60 to 0.95) | 1.992 | passed every check | Passed every check. Still a link, not a proven cause; a person gives the final verdict. |
| B | time_in_hospital | link | higher | 1.20 (1.15 to 1.26) | 1.20 (1.17 to 1.23) | 1.08 (1.05 to 1.11) | 1.368 | Not explained by a third factor | Real and repeated, but one check failed: not explained by a third factor. |
| B | num_medications | link | higher | 1.06 (1.01 to 1.11) | 1.13 (1.10 to 1.15) | 1.06 (1.03 to 1.09) | 1.315 | Big enough to matter | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 1.28 on the unseen rows and 1.48 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). |
| B | insulin [insulin=Down] | link | higher | 1.19 (1.03 to 1.39) | 1.22 (1.13 to 1.32) | 1.21 (1.11 to 1.31) | 1.704 | Big enough to matter | Real and repeated, but one check failed: big enough to matter. |
| B | diabetesMed [diabetesMed=No] | link | lower | 0.76 (0.68 to 0.86) | 0.79 (0.74 to 0.84) | 0.79 (0.74 to 0.85) | 1.835 | Big enough to matter | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.76 on the unseen rows and 0.79 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). |
| B | diag_1_group [diag_1_group=respiratory] | link | lower | 0.71 (0.60 to 0.82) | 0.77 (0.71 to 0.84) | 0.81 (0.74 to 0.88) | 1.78 | Big enough to matter | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.71 on the unseen rows and 0.77 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). |
| B | metformin [metformin=No] | link | higher | 1.12 (1.00 to 1.26) | 1.11 (1.04 to 1.19) | 1.08 (1.01 to 1.15) | 1.371 | Big enough to matter | Real and repeated, but one check failed: big enough to matter. |
| B | discharge_disposition_id x payer_code [discharge_disposition_id=code_3 x payer_code=MC] | pair | lower | 0.51 (0.38 to 0.67) | 0.53 (0.45 to 0.62) | 0.56 (0.47 to 0.65) | 2.99 | Data quality | Real and repeated, but one check failed: data quality (payer_code is 43% missing). |
| B | discharge_disposition_id x number_diagnoses [discharge_disposition_id=code_3 x number_diagnoses] | pair | lower | 0.82 (0.70 to 0.96) | 0.73 (0.67 to 0.79) | 0.73 (0.67 to 0.80) | 2.077 | Big enough to matter | Real and repeated, but one check failed: big enough to matter (at the size floor: odds ratio 0.82 on the unseen rows and 0.73 on all rows, and it must be 1.3 or more, or 0.77 or less, on both). |
| B | time_in_hospital x num_medications | pair | lower | 0.97 (0.93 to 1.01) | 0.96 (0.94 to 0.98) | 0.97 (0.95 to 1.00) | 1.192 | Big enough to matter | Real and repeated, but one check failed: big enough to matter. |
| C | payer_code [payer_code=MC] | link | higher | 1.30 (1.14 to 1.48) | 1.34 (1.25 to 1.44) | 1.06 (0.97 to 1.16) | 1.315 | Not explained by a third factor | Repeated, but failed not explained by a third factor, holds across analysis choices, data quality. |
| C | medical_specialty [medical_specialty=ObstetricsandGynecology] | link | lower | 0.59 (0.30 to 1.17) | 0.40 (0.26 to 0.61) | 0.56 (0.36 to 0.88) | 2.977 | Not explained by a third factor | Repeated, but failed not explained by a third factor, data quality. |
| C | glipizide [glipizide=Down] | link | higher | 0.79 (0.36 to 1.70) | 1.51 (1.11 to 2.05) | 1.38 (1.01 to 1.88) | 2.098 | Repeats on unseen rows | Did not repeat on the rows the explorer never saw (it went the other way). |
| C | change [change=Ch] | link | higher | 1.11 (1.01 to 1.23) | 1.11 (1.05 to 1.17) | 1.07 (1.01 to 1.13) | 1.347 | Big enough to matter | Repeated, but failed big enough to matter, not explained by a third factor, holds across analysis choices. |
| C | admission_source_id [admission_source_id=code_20] | link | higher | 0.84 (0.30 to 2.35) | 1.62 (1.02 to 2.56) | 1.65 (1.04 to 2.63) | 2.692 | Repeats on unseen rows | Did not repeat on the rows the explorer never saw (it went the other way). |
| C | a1c_tested [a1c_tested=1] | link | lower | 0.93 (0.82 to 1.05) | 0.92 (0.85 to 0.98) | 0.91 (0.85 to 0.98) | 1.422 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.0671 (needs below 0.05). |
| C | race [race=Other] | link | lower | 0.75 (0.48 to 1.16) | 0.74 (0.59 to 0.93) | 0.78 (0.62 to 0.99) | 1.872 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.0946 (needs below 0.05). |
| C | max_glu_serum [max_glu_serum=None] | link | lower | 0.96 (0.77 to 1.20) | 0.86 (0.77 to 0.97) | 0.92 (0.79 to 1.06) | 1.408 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.1265 (needs below 0.05). |
| C | repaglinide [repaglinide=Steady] | link | higher | 1.58 (1.09 to 2.29) | 1.39 (1.12 to 1.72) | 1.32 (1.06 to 1.64) | 1.974 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.1271 (needs below 0.05). |
| C | admission_type_id [admission_type_id=code_6] | link | higher | 1.08 (0.89 to 1.30) | 1.13 (1.02 to 1.25) | 1.40 (1.23 to 1.59) | 2.142 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.239 (needs below 0.05). |
| C | A1Cresult [A1Cresult=None] | link | higher | 1.08 (0.95 to 1.22) | 1.09 (1.02 to 1.17) | 1.10 (1.02 to 1.18) | 1.42 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.2431 (needs below 0.05). |
| C | number_outpatient | link | higher | 1.04 (1.00 to 1.08) | 1.03 (1.00 to 1.05) | 1.02 (1.00 to 1.05) | 1.167 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.3499 (needs below 0.05). |
| C | shuffled_medical_specialty [shuffled_medical_specialty=Surgery-Neuro] | link (control) | higher | 0.99 (0.53 to 1.84) | 1.33 (0.98 to 1.80) | 1.28 (0.94 to 1.75) | 1.888 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.4497 (needs below 0.05). |
| C | shuffled_number_inpatient | link (control) | higher | 1.04 (1.00 to 1.09) | 1.02 (1.00 to 1.05) | 1.02 (1.00 to 1.05) | 1.172 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.8218 (needs below 0.05). |
| C | gender [gender=Male] | link | lower | 1.00 (0.91 to 1.10) | 0.98 (0.94 to 1.04) | 1.03 (0.97 to 1.08) | 1.189 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.9095 (needs below 0.05). |
| C | glimepiride [glimepiride=Steady] | link | lower | 0.99 (0.80 to 1.24) | 0.94 (0.83 to 1.06) | 0.96 (0.84 to 1.09) | 1.262 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.9095 (needs below 0.05). |
| C | num_procedures | link | higher | 0.99 (0.94 to 1.04) | 1.00 (0.97 to 1.03) | 1.00 (0.97 to 1.03) | 1.033 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | nateglinide [nateglinide=Steady] | link | lower | 0.81 (0.42 to 1.55) | 0.90 (0.64 to 1.25) | 0.95 (0.68 to 1.33) | 1.281 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | glyburide [glyburide=No] | link | lower | 0.95 (0.82 to 1.10) | 0.95 (0.87 to 1.03) | 1.00 (0.92 to 1.09) | 1.033 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | pioglitazone [pioglitazone=Steady] | link | lower | 0.86 (0.71 to 1.05) | 0.95 (0.86 to 1.05) | 0.95 (0.85 to 1.05) | 1.299 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | rosiglitazone [rosiglitazone=Steady] | link | higher | 0.92 (0.75 to 1.13) | 0.98 (0.88 to 1.09) | 0.98 (0.88 to 1.09) | 1.16 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | acarbose [acarbose=Steady] | link | lower | 0.52 (0.16 to 1.65) | 0.74 (0.42 to 1.31) | 0.70 (0.40 to 1.24) | 2.198 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | glyburide-metformin [glyburide-metformin=Steady] | link | lower | 0.52 (0.23 to 1.18) | 0.86 (0.62 to 1.20) | 0.88 (0.63 to 1.23) | 1.53 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | shuffled_discharge_disposition_id [shuffled_discharge_disposition_id=code_22] | link (control) | higher | 1.06 (0.77 to 1.48) | 1.14 (0.96 to 1.36) | 1.13 (0.95 to 1.35) | 1.521 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 1.0 (needs below 0.05). |
| C | age x discharge_disposition_id [age=[90-100) x discharge_disposition_id=code_3] | pair | lower | 0.73 (0.37 to 1.44) | 0.43 (0.29 to 0.62) | 0.44 (0.30 to 0.64) | 3.984 | Repeats on unseen rows | Did not repeat on the rows the explorer never saw. |
| C | time_in_hospital x number_diagnoses | pair | lower | 0.98 (0.94 to 1.04) | 0.95 (0.93 to 0.98) | 0.95 (0.93 to 0.98) | 1.277 | Repeats on unseen rows | Did not repeat on the rows the explorer never saw. |
| C | age x number_diagnoses [age=[80-90) x number_diagnoses] | pair | lower | 0.99 (0.84 to 1.16) | 0.90 (0.82 to 0.98) | 0.91 (0.83 to 0.99) | 1.446 | Repeats on unseen rows | Did not repeat on the unseen rows, and it also failed stable across 5 random splits, so more data alone would not settle it. |
| C | number_inpatient x diabetesMed [number_inpatient x diabetesMed=No] | pair | higher | 1.09 (1.00 to 1.19) | 1.09 (1.04 to 1.14) | 1.08 (1.03 to 1.14) | 1.383 | Big enough to matter | Repeated, but failed big enough to matter, holds across analysis choices. |
| C | gender x number_diagnoses [gender=Male x number_diagnoses] | pair (chosen) | higher | 1.02 (0.92 to 1.12) | 1.07 (1.01 to 1.13) | 1.08 (1.02 to 1.14) | 1.377 | Repeats on unseen rows | Did not repeat on the unseen rows, and it also failed stable across 5 random splits, so more data alone would not settle it. |
| C | time_in_hospital x number_inpatient | pair | lower | 0.94 (0.91 to 0.97) | 0.97 (0.95 to 0.98) | 0.97 (0.96 to 0.99) | 1.192 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.0501 (needs below 0.05). |
| C | discharge_disposition_id x number_inpatient [discharge_disposition_id=code_5 x number_inpatient] | pair | lower | n/a | 0.86 (0.76 to 0.98) | 0.86 (0.75 to 0.98) | 1.601 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.0644 (needs below 0.05). |
| C | age x diag_1_group [age=[50-60) x diag_1_group=respiratory] | pair | lower | 0.88 (0.49 to 1.56) | 0.65 (0.48 to 0.88) | 0.68 (0.51 to 0.93) | 2.284 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.1067 (needs below 0.05). |
| C | num_medications x number_diagnoses | pair | lower | 1.01 (0.96 to 1.06) | 0.98 (0.96 to 1.01) | 0.97 (0.95 to 1.00) | 1.192 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.2228 (needs below 0.05). |
| C | age x number_inpatient [age=[20-30) x number_inpatient] | pair | higher | 1.18 (0.92 to 1.52) | 1.18 (1.04 to 1.35) | 1.18 (1.04 to 1.35) | 1.651 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.3633 (needs below 0.05). |
| C | age x time_in_hospital [age=[80-90) x time_in_hospital] | pair | lower | 0.95 (0.83 to 1.08) | 0.91 (0.85 to 0.98) | 0.91 (0.85 to 0.98) | 1.422 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.506 (needs below 0.05). |
| C | age x num_medications [age=[50-60) x num_medications] | pair | higher | 1.04 (0.90 to 1.20) | 1.07 (1.00 to 1.16) | 1.10 (1.02 to 1.19) | 1.446 | Survives many-tests correction | Could be chance: after correcting for the many tests run, q = 0.8448 (needs below 0.05). |
| ? | chlorpropamide | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | acetohexamide | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | tolbutamide | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | miglitol | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | troglitazone | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | tolazamide | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | glipizide-metformin | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | metformin-rosiglitazone | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |
| ? | metformin-pioglitazone | link |  | n/a | n/a | n/a |  | Enough data | Not enough data to judge: no group big enough (needs 100 rows and 10 events on each side). |

## Prediction check (calibration on held-back rows)

| Model | AUC | Average gap, points | Slope | Pass |
|---|---|---|---|---|
| ebm | 0.648 | 0.29 | 0.966 | Pass |
| lightgbm | 0.655 | 0.68 | 0.875 | Pass |
| logistic | 0.647 | 0.43 | 0.911 | Pass |

Group prediction, weighted error in points: ebm 0.61, logistic 0.54, own_rate_on_learn_rows 0.57. Chance alone would give about 0.44. Use in the brief: logistic.

pass = average gap between predicted and real rate at most 1 point, and slope between 0.8 and 1.2

Links in this table, never proven causes. Totals and rates only; no row-level output.
