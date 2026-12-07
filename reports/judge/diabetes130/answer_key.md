# Answer key re-run on the Judge (step 4)

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../../paper/verified-results.md) for the rerun figures.

Strack et al. 2014 (doi 10.1155/2014/781670) on the UCI Diabetes 130 file, CC BY 4.0. Made by `python answer_keys/check_judge_strack2014.py`.

| Check | Paper | TGX | Verdict |
|---|---|---|---|
| Cohort size | 69,984 | 69,973 | Pass |
| K1 HbA1c measured | 18.4% | 18.4% | Pass |
| K2 medicine changed, measured vs not | 55.0% vs 42.5% | 55.1% vs 42.7% | Pass |
| K3 readmitted, no test vs test (small real link) | 9.4% vs 8.7%, p = 0.007 | 9.1% vs 8.4%; Judge: OR 0.915 (0.854 to 0.98), grade C, exit 'Survives many-tests correction' | Partial |
| K4 HbA1c testing x main diagnosis (pair chosen on purpose) | interaction p = 0.004; diabetes vs circulatory p < 0.001 | all rows, adjusted: p = 0.0072 (8 terms); diabetes vs circulatory p = 0.0159; Judge grade A, exit 'passed every check' | Pass |
| K5 sex not linked to readmission | p = 0.36 | Judge grade C, exit 'Survives many-tests correction' | Pass |
| K6 data quality: weight, payer, specialty missing | 97, 40, 47% | 97%, 40%, 49%; Judge flags payer yes, specialty yes; weight left out in data prep | Pass |
| K7 third factors the paper adjusted for | age, race, admission_source_id, discharge_disposition_id, diag_1_group, medical_specialty, time_in_hospital | Judge adjusts for 7 of 7 (copied from the paper), plus sex | Pass |
| Paper: discharge x days in hospital | p < 0.001 | Judge grade A, exit 'passed every check' | Pass |
| Negative controls (shuffled real columns) | never A (B only by chance) | shuffled_discharge_disposition_id C, shuffled_medical_specialty C, shuffled_number_inpatient C | Pass |
| Step 3 question: sex x number of diagnoses | no known answer | Judge grade C, exit 'Repeats on unseen rows' | Info |

K4 detail, 30-day readmission rate, HbA1c tested vs not tested: diabetes as main diagnosis 7.2% (n 2,061) vs 10.2% (n 3,687); circulatory 10.2% (n 4,078) vs 9.5% (n 17,306). Ratio of odds ratios, diabetes vs circulatory, adjusted: 0.75.

Differences from the paper: it used four HbA1c groups (not measured; normal; high without and with a medicine change); TGX uses tested yes/no. Its p-values come from one model on all rows; the Judge finds on 70% of rows and confirms on the 30% the explorer never saw.
