# Clean go/no-go test: result

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Rules and pass lines: `paper/clean_gonogo/BARS.md` (committed before any run). Runs: one-command pipeline,
`--steady 0`. Development tables only; hold-out tables not used. Clean v0 is a throwaway, outside the engine.

**Verdict: No-go.**

| Question | Pass line | Result | Pass |
|---|---|---|---|
| Q1 Does it run? | C at least 6 of 8, and 2 more than R | C 8 of 8, R 8 of 8 (P 8 of 8) | Fail |
| Q2 Same answer as the hand prep? | at least 80% of P's Act items; at most 1 new Act item per table | C holds 33 of 44 (75%; 95% 61% to 85%); most new per table 6. For comparison R holds 37 of 44, most new 5 | Fail |
| Q3 Does it fix dirt? | D1 at least 90%, 10 points above D0, 0 planted at A/B | D1 19 of 23 (83%), D0 18 of 23 (78%); planted at A/B: 0 | Fail |
| Q4 Repeat rate | C within 5 points of P, not below 80% | grade A repeats: P 6 of 6 (100%), C 0 of 0 (n/a), R 0 of 0 (stopped after the verdict was fixed: see BARS.md notes) | Not done |
| Guards | 0 shuffled columns at A or B | 0 | Pass |

## Per table

| Table | Arm | Status | Seconds | Rows | Columns | Grades | Act |
|---|---|---|---|---|---|---|---|
| ist | P | ran | 1313 | 19435 | 25 | A 7 B 6 C 29 ? 0 | 6 |
| ist | R | ran | 1122 | 19435 | 112 | A 8 B 15 C 62 ? 26 | 8 |
| ist | C | ran | 1145 | 19435 | 96 | A 10 B 18 C 64 ? 11 | 9 |
| ist | D0 | ran | 1388 | 19949 | 25 | A 6 B 6 C 28 ? 0 | 6 |
| ist | D1 | ran | 720 | 19949 | 25 | A 6 B 11 C 25 ? 0 | 6 |
| crash2 | P | ran | 437 | 20207 | 14 | A 5 B 3 C 22 ? 0 | 5 |
| crash2 | R | ran | 376 | 20207 | 44 | A 10 B 6 C 36 ? 3 | 8 |
| crash2 | C | ran | 611 | 20207 | 38 | A 9 B 10 C 33 ? 3 | 7 |
| crash2 | D0 | ran | 484 | 20816 | 14 | A 5 B 4 C 21 ? 0 | 5 |
| crash2 | D1 | ran | 523 | 20816 | 14 | A 4 B 5 C 22 ? 0 | 4 |
| rhc | P | ran | 720 | 5735 | 56 | A 7 B 7 C 56 ? 2 | 7 |
| rhc | R | ran | 1160 | 5735 | 63 | A 7 B 8 C 56 ? 6 | 7 |
| rhc | C | ran | 945 | 5735 | 60 | A 8 B 7 C 56 ? 6 | 8 |
| rhc | D0 | ran | 656 | 5885 | 56 | A 7 B 4 C 61 ? 0 | 6 |
| rhc | D1 | ran | 681 | 5885 | 56 | A 8 B 6 C 57 ? 2 | 8 |
| ed_electrolytes | P | ran | 1323 | 62991 | 15 | A 7 B 8 C 16 ? 0 | 5 |
| ed_electrolytes | R | ran | 654 | 62991 | 18 | A 3 B 6 C 23 ? 0 | 3 |
| ed_electrolytes | C | ran | 850 | 62991 | 17 | A 3 B 6 C 23 ? 0 | 3 |
| ed_electrolytes | D0 | ran | 2005 | 64826 | 15 | A 5 B 10 C 16 ? 0 | 3 |
| ed_electrolytes | D1 | ran | 1391 | 64826 | 15 | A 6 B 7 C 17 ? 1 | 3 |
| maternity_ke_ug | P | ran | 905 | 48642 | 11 | A 6 B 3 C 17 ? 2 | 4 |
| maternity_ke_ug | R | ran | 1076 | 48642 | 22 | A 10 B 4 C 19 ? 0 | 7 |
| maternity_ke_ug | C | ran | 1032 | 48642 | 16 | A 9 B 5 C 19 ? 0 | 6 |
| cares_surgery | P | ran | 1038 | 90785 | 19 | A 7 B 8 C 20 ? 1 | 6 |
| cares_surgery | R | ran | 1054 | 90785 | 32 | A 13 B 9 C 22 ? 1 | 9 |
| cares_surgery | C | ran | 1273 | 90785 | 28 | A 13 B 11 C 21 ? 0 | 9 |
| danish_acute | P | ran | 1003 | 6249 | 17 | A 5 B 7 C 22 ? 0 | 5 |
| danish_acute | R | ran | 1354 | 6249 | 21 | A 5 B 8 C 24 ? 1 | 5 |
| danish_acute | C | ran | 1303 | 6249 | 21 | A 6 B 9 C 22 ? 1 | 6 |
| mi_complications | P | ran | 402 | 1700 | 102 | A 10 B 5 C 50 ? 53 | 6 |
| mi_complications | R | ran | 280 | 1700 | 124 | A 12 B 4 C 61 ? 61 | 8 |
| mi_complications | C | ran | 127 | 1700 | 123 | A 12 B 4 C 61 ? 61 | 8 |

## New Act items in C (not on P's Act or Watch list)

- ist: DEAD1, DALIVE, DEAD5, DSTER, DDIAGUN, FU1_COMP
- crash2: bmaint, bgi, btransf
- rhc: gastr
- ed_electrolytes: none
- maternity_ke_ug: doc_abortion, c_birth_weight_g2 x delivery, apgar_1
- cares_surgery: ICUAdmgt24h, GradeofKidneyCategory, TransfusionIntraandpostopCategory, AGEcategory, AGEcategoryOriginal x GradeofKidneydisease
- danish_acute: none
- mi_complications: NA_R_1_n, REC_IM

## New Act items in R (not on P's Act or Watch list), for comparison

- ist: DEAD1, DALIVE, DEAD5, DSTER, DDIAGUN
- crash2: bmaint, bgi, btransf
- rhc: none
- ed_electrolytes: none
- maternity_ke_ug: doc_abortion, c_birth_weight_g2 x delivery, apgar_1
- cares_surgery: ICUAdmgt24h, GradeofKidneyCategory, TransfusionIntraandpostopCategory, AGEcategory
- danish_acute: none
- mi_complications: NA_R_1_n, REC_IM

## P's Act items missed by C

- ist: RDEF4, RDEF3, AGE
- crash2: rr
- rhc: bili1
- ed_electrolytes: main_condition_chapter, main_condition_chapter x other_conditions
- maternity_ke_ug: country
- cares_surgery: Preoptransfusionwithin30days, GradeofKidneydisease
- danish_acute: crea
- mi_complications: none

## What Clean v0 changed (counts)

- ist: text_cells_tidied_to_missing 0, to_number 0, to_days 0, variants_merged 6, impossible_set_missing 891. Columns dropped: DMAJNCHX (looks like an ID); DSIDEX (looks like an ID); DNOSTRKX (looks like an ID); DDEAD (alone separates the outcome (AUC 0.96): likely a leak); DDEADX (looks like an ID); FDEAD (alone separates the outcome (AUC 0.93): likely a leak); FDEADD (alone separates the outcome (AUC 1.00): likely a leak); FRECOVER (alone separates the outcome (AUC 0.92): likely a leak); FDENNIS (alone separates the outcome (AUC 0.92): likely a leak); FPLACE (alone separates the outcome (AUC 0.92): likely a leak); FAP (alone separates the outcome (AUC 0.92): likely a leak); FOAC (alone separates the outcome (AUC 0.92): likely a leak); FU2_DONE (alone separates the outcome (AUC 0.96): likely a leak); DIED (alone separates the outcome (AUC 0.93): likely a leak); TD (alone separates the outcome (AUC 1.00): likely a leak); OCCODE (alone separates the outcome (AUC 0.92): likely a leak)
- crash2: text_cells_tidied_to_missing 19924, to_number 0, to_days 0, variants_merged 34, impossible_set_missing 334. Columns dropped: entryid (looks like an ID); outcomeid (looks like an ID); cause (alone separates the outcome (AUC 1.00): likely a leak); scauseother (looks like an ID); status (alone separates the outcome (AUC 1.00): likely a leak); condition (alone separates the outcome (AUC 1.00): likely a leak)
- rhc: text_cells_tidied_to_missing 0, to_number 0, to_days 0, variants_merged 0, impossible_set_missing 385. Columns dropped: Unnamed: 0 (looks like an ID); t3d30 (alone separates the outcome (AUC 0.99): likely a leak); ptid (looks like an ID)
- ed_electrolytes: text_cells_tidied_to_missing 25726, to_number 0, to_days 0, variants_merged 0, impossible_set_missing 233. Columns dropped: Other conditions (looks like an ID)
- maternity_ke_ug: text_cells_tidied_to_missing 1600, to_number 1, to_days 0, variants_merged 1325, impossible_set_missing 6. Columns dropped: id (looks like an ID); baby_discharge_status (alone separates the outcome (AUC 0.99): likely a leak); bba (one value); doc_iufd (one value); record_type (one value); c_baby_status (alone separates the outcome (AUC 1.00): likely a leak)
- cares_surgery: text_cells_tidied_to_missing 162535, to_number 1, to_days 0, variants_merged 0, impossible_set_missing 8. Columns dropped: Indexno (looks like an ID); DaysbetweenDeathandoperation (alone separates the outcome (AUC 1.00): likely a leak); @30daymortality (alone separates the outcome (AUC 1.00): likely a leak); Mortality (alone separates the outcome (AUC 0.97): likely a leak)
- danish_acute: text_cells_tidied_to_missing 0, to_number 4, to_days 0, variants_merged 0, impossible_set_missing 250. Columns dropped: none
- mi_complications: text_cells_tidied_to_missing 0, to_number 0, to_days 0, variants_merged 0, impossible_set_missing 2. Columns dropped: ID (looks like an ID)
