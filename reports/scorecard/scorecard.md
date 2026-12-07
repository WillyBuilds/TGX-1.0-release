# Scorecard: TGX on open datasets

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `python engine/scorecard.py`. Sources and licences: `python datasets/open_sets.py --list`.

- Sets that ran to the end: 16 of 16.
- Shuffled (fake) columns graded A or B: 0 of 48.
- Number check on the brief: 16 of 16 pass.
- Answer keys (what the paper found, read in its abstract): 22 Pass, 2 Partial, 0 Fail; 7 sets have no key yet (not checked).

| Set | Rows | Columns | Outcome rate | AUC (EBM / LightGBM / logistic) | A | B | C | ? | Act | Fake columns | Number check | Answer key | Act items that are steady | Seconds | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ist | 19,435 | 24 | 9.2% | 0.818 / 0.802 / 0.813 | 7 | 6 | 29 | 0 | 2 | C C C | Pass | 4 of 4 | 2 of 2 | 381 | ran |
| crash2 | 20,207 | 12 | 15.3% | 0.846 / 0.84 / 0.83 | 5 | 3 | 22 | 0 | 4 | C C C | Pass | 4 of 4 | 4 of 4 | 357 | ran |
| rhc | 5,735 | 54 | 33.4% | 0.815 / 0.807 / 0.787 | 7 | 7 | 56 | 2 | 7 | C C C | Pass | 1 of 1 | 5 of 7 | 356 | ran |
| support2 (locked) | 9,105 | 32 | 25.9% | 0.877 / 0.874 / 0.868 | 7 | 3 | 40 | 0 | 5 | C C C | Pass | no key yet | 5 of 5 | 447 | ran |
| ed_electrolytes | 62,991 | 13 | 20.5% | 0.639 / 0.643 / 0.613 | 6 | 9 | 16 | 0 | 4 | C C C | Pass | 2 of 3 | 4 of 4 | 838 | ran |
| lucerne_readmission (locked) | 23,116 | 37 | 5.1% | 0.748 / 0.719 / 0.73 | 6 | 7 | 39 | 3 | 4 | C C C | Pass | 1 of 1 | 4 of 4 | 732 | ran |
| maternity_ke_ug | 48,642 | 10 | 4.3% | 0.776 / 0.774 / 0.768 | 5 | 3 | 16 | 4 | 4 | C C C | Pass | 4 of 4 | 4 of 4 | 647 | ran |
| cares_surgery | 90,785 | 18 | 0.6% | 0.941 / 0.933 / 0.939 | 7 | 8 | 20 | 1 | 4 | C C C | Pass | 2 of 2 | 4 of 4 | 1061 | ran |
| china_diabetes (locked) | 211,833 | 20 | 2.0% | 0.917 / 0.917 / 0.905 | 6 | 5 | 27 | 0 | 5 | C C C | Pass | 2 of 3 | 4 of 5 | 2024 | ran |
| danish_acute | 6,249 | 16 | 5.2% | 0.889 / 0.863 / 0.88 | 4 | 8 | 22 | 0 | 2 | C C C | Pass | 2 of 2 | 2 of 2 | 230 | ran |
| mi_complications | 1,700 | 100 | 15.9% | 0.903 / 0.923 / 0.824 | 9 | 5 | 43 | 61 | 6 | C C C | Pass | no key yet | 6 of 6 | 281 | ran |
| icu2012 (locked) | 8,000 | 39 | 14.0% | 0.854 / 0.857 / 0.833 | 9 | 12 | 35 | 1 | 7 | C C C | Pass | no key yet | 4 of 7 | 400 | ran |
| aarau_frailty (locked) | 4,898 | 97 | 10.7% | 0.812 / 0.806 / 0.781 | 6 | 3 | 31 | 75 | 4 | C C C | Pass | no key yet | 4 of 4 | 283 | ran |
| nhanes_glyco (locked) | 6,795 | 17 | 13.5% | 0.89 / 0.882 / 0.888 | 4 | 5 | 26 | 0 | 4 | C C C | Pass | no key yet | 3 of 4 | 141 | ran |
| istanbul_ed (locked) | 27,199 | 7 | 15.7% | 0.721 / 0.709 / 0.71 | 2 | 4 | 19 | 0 | 1 | C C C | Pass | no key yet | 1 of 1 | 164 | ran |
| tracheostomy (locked) | 1,614 | 67 | 26.1% | 0.745 / 0.731 / 0.717 | 3 | 1 | 44 | 37 | 2 | C C C | Pass | no key yet | 2 of 2 | 96 | ran |

## Act lists (links, never proven causes)

- **ist** (dead_14d): RCONSC=U; AGE
- **crash2** (died): gcs; gcsmotor; sbp; age
- **rhc** (dead_30d): surv2md1; dnr1=Yes; aps1; cat1=Coma; bili1; liverhx=1; swang1=RHC
- **support2** (hospdead): aps; sps; dzgroup=CHF; scoma; adlsc
- **ed_electrolytes** (readmit_30d): main_condition_chapter=C; albumin; age; potassium
- **lucerne_readmission** (readmit_30d): Dx_Electrolyte_Disorder=1; Charlson_Comorbidity_Index; Dx_Renal_Failure=1; Admission_type=code_2
- **maternity_ke_ug** (stillbirth): birth_weight=500-999g; gestational_age=24-27wks; country=code_1; delivery=Vaginal_Delivery
- **cares_surgery** (dead_30d): Preoptransfusionwithin30days; GradeofKidneydisease=G4; PriorityCategory=Emergency; AGE
- **china_diabetes** (diabetes): bmi; age; triglyceride; alt; site=code_5
- **danish_acute** (dead_30d): age; triage=red
- **mi_complications** (died): ANT_CA_S_n=0.0; NITR_S=1.0; ritm_ecg_p_01=0.0; ASP_S_n=0.0; AGE; L_BLOOD
- **icu2012** (died): GCS; BUN; ICUType=code_2; Age x Urine; NISysABP; HR; Temp
- **aarau_frailty** (dead_30d): R40=1; J96=1; A41=1; NEWS
- **nhanes_glyco** (diagnosed): waist; age; bmi; leg
- **istanbul_ed** (inappropriate): D3_1=code_4
- **tracheostomy** (died_in_icu): ia_igs_2; age

## How steady is each Act list? (5 other splits per set)

Steady = on the Act list, as the same link (same group, same direction), in at least 4 of 5 other splits. Shuffled columns graded A or B on those splits: 0 of 240.

- **ist**: RCONSC=U 5/5; AGE 5/5. On Act on other splits only: STYPE=LACS 5/5; RDELAY 4/5; RDEF3=N 3/5; RDEF4=C 3/5; RATRIAL=N 2/5.
- **crash2**: gcs 5/5; gcsmotor 4/5; sbp 5/5; age 5/5. On Act on other splits only: rr 3/5; cc 1/5.
- **rhc**: surv2md1 5/5; dnr1=Yes 5/5; aps1 5/5; cat1=Coma 5/5; bili1 5/5; liverhx=1 1/5; swang1=RHC 3/5. On Act on other splits only: hema=Yes 2/5; das2d3pc 2/5; paco21 1/5.
- **support2**: aps 4/5; sps 4/5; dzgroup=CHF 4/5; scoma 5/5; adlsc 5/5. On Act on other splits only: age 4/5; dzclass=Coma 1/5; meanbp 1/5; hrt 1/5; crea 1/5; age x ca=yes 1/5.
- **ed_electrolytes**: main_condition_chapter=C 4/5; albumin 5/5; age 5/5; potassium 5/5. On Act on other splits only: main_condition_chapter=H 1/5; main_condition_chapter=F x other_conditions 1/5.
- **lucerne_readmission**: Dx_Electrolyte_Disorder=1 5/5; Charlson_Comorbidity_Index 5/5; Dx_Renal_Failure=1 5/5; Admission_type=code_2 5/5. On Act on other splits only: Care_after_discharge=code_1 3/5; Dx_Deficiency_Anemia=1 3/5; Number_Past_Hospital_Admissions 2/5.
- **maternity_ke_ug**: birth_weight=500-999g 5/5; gestational_age=24-27wks 5/5; country=code_1 5/5; delivery=Vaginal_Delivery 5/5. On Act on other splits only: mother_age=≥35 2/5; facility=HF0001 x delivery=Caesarean_Section 1/5.
- **cares_surgery**: Preoptransfusionwithin30days 5/5; GradeofKidneydisease=G4 5/5; PriorityCategory=Emergency 5/5; AGE 4/5. On Act on other splits only: RDW15_7=>15.7 5/5; GENDER=MALE 5/5; SurgRiskCategory=High 3/5; Anemia_category=severe 2/5.
- **china_diabetes**: bmi 5/5; age 5/5; triglyceride 5/5; alt 5/5; site=code_5 2/5. On Act on other splits only: family_history=yes 5/5.
- **danish_acute**: age 5/5; triage=red 5/5. On Act on other splits only: ldh 5/5; crp 4/5; hb 4/5; crea 4/5; saturation 4/5; sbp 2/5; alb 1/5.
- **mi_complications**: ANT_CA_S_n=0.0 5/5; NITR_S=1.0 5/5; ritm_ecg_p_01=0.0 5/5; ASP_S_n=0.0 5/5; AGE 5/5; L_BLOOD 5/5. On Act on other splits only: TIME_B_S 5/5; S_AD_ORIT 4/5; FK_STENOK 3/5; ant_im 3/5; S_AD_ORIT x D_AD_ORIT 1/5.
- **icu2012**: GCS 5/5; BUN 5/5; ICUType=code_2 5/5; Age x Urine 3/5; NISysABP 3/5; HR 5/5; Temp 2/5. On Act on other splits only: HCO3 4/5; Weight 3/5; Age x ICUType=code_4 3/5; Mg 2/5; Urine 1/5.
- **aarau_frailty**: R40=1 5/5; J96=1 5/5; A41=1 5/5; NEWS 5/5. On Act on other splits only: N17=1 4/5; G81=1 2/5; age 1/5; J18=1 1/5.
- **nhanes_glyco**: waist 2/5; age 5/5; bmi 5/5; leg 5/5. On Act on other splits only: sub 1/5.
- **istanbul_ed**: D3_1=code_4 5/5. On Act on other splits only: D5=code_5 2/5.
- **tracheostomy**: ia_igs_2 5/5; age 5/5. On Act on other splits only: ncm_active_recent_malignant_tumors=1.0 1/5.

## Real change or noise (control chart, only where the table has dates)

- **ist**: normal variation (44 months, 0 outside the limits, 0 points in a run)
- **crash2**: normal variation (55 months, 0 outside the limits, 0 points in a run)
- **rhc**: real change (50 months, 0 outside the limits, 11 points in a run)

## Per-part numbers (for docs/feature-map.md)

- Group sizes under 10 written anywhere in the output: 0 (in 16 runs).
- Runs where the patient column was tested as a finding: 0.
- Act items whose range on the unseen rows includes "no effect": 0.
- Findings at grade B for data quality only: 15.
- Columns held back as a possible leak: cares_surgery: AGE x ASAcategorybinned, ASAcategorybinned, PreopEGFRMDRD x ASAcategorybinned, RCRI_score x ASAcategorybinned; china_diabetes: age x fasting_glucose, bmi x fasting_glucose, fasting_glucose, fasting_glucose x triglyceride, sbp x fasting_glucose, site x fasting_glucose, weight_kg x fasting_glucose; nhanes_glyco: bmi x gh, gh, gh x albumin, income x gh, sub x gh, waist x gh, wt x gh.
- Findings whose size could not be measured: lucerne_readmission: Age x Charlson_Comorbidity_Index; cares_surgery: RCRI_score x ASAcategorybinned; danish_acute: gcs; mi_complications: D_AD_KBRIG, S_AD_KBRIG, ZSN_A, post_im; tracheostomy: ia_mac_cab, ncm_chronic_disease.
- Models passing the calibration check: ist 1 of 3; crash2 0 of 3; rhc 0 of 3; support2 0 of 3; ed_electrolytes 1 of 3; lucerne_readmission 2 of 3; maternity_ke_ug 3 of 3; cares_surgery 3 of 3; china_diabetes 3 of 3; danish_acute 1 of 3; mi_complications 0 of 3; icu2012 0 of 3; aarau_frailty 0 of 3; nhanes_glyco 0 of 3; istanbul_ed 0 of 3; tracheostomy 0 of 3.

## Answer keys

| Set | What the paper found | Paper says | TGX says | Verdict |
|---|---|---|---|---|
| ist | Deaths within 14 days by heparin | 9.0% with heparin, 9.3% without | 9.0% with, 9.3% without | Pass |
| ist | Deaths within 14 days by aspirin | 9.0% with aspirin, 9.4% without | 9.0% with, 9.4% without | Pass |
| ist | Heparin and death within 14 days | not significant (a randomised trial) | RXHEP=L: grade C, odds ratio 0.93 (0.83 to 1.04) | Pass |
| ist | Aspirin and death within 14 days | not significant (a randomised trial) | RXASP=Y: grade C, odds ratio 0.95 (0.87 to 1.05) | Pass |
| crash2 | Died in hospital | 3,076 of 20,127 (15%) | 15.27% of 20,207 rows | Pass |
| crash2 | Coma score and death | one of the three strongest predictors (lower score, more deaths) | gcs: grade A, odds ratio 0.37 (0.35 to 0.38), adjusted 0.37 (0.35 to 0.39) | Pass |
| crash2 | Age and death | one of the three strongest predictors | age: grade A, odds ratio 1.30 (1.25 to 1.34), adjusted 1.33 (1.28 to 1.39) | Pass |
| crash2 | Systolic blood pressure and death | one of the three strongest predictors | sbp: grade A, odds ratio 0.67 (0.64 to 0.70), adjusted 0.73 (0.70 to 0.77) | Pass |
| rhc | Catheter and death within 30 days | more deaths with the catheter: adjusted odds ratio 1.24 (1.03 to 1.49) | swang1=RHC: grade A, odds ratio 1.39 (1.24 to 1.55), adjusted 1.23 (1.08 to 1.40) | Pass |
| ed_electrolytes | Readmitted within 30 days | 20.5% (12,928 readmissions) | 20.52% of 62,991 rows | Pass |
| ed_electrolytes | Low sodium and readmission | low sodium goes with more readmissions: adjusted odds ratio 1.25 (1.18 to 1.32) | sodium: grade B, odds ratio 0.90 (0.88 to 0.92), adjusted 0.93 (0.91 to 0.95) | Pass |
| ed_electrolytes | Low magnesium and readmission | low magnesium goes with more readmissions: adjusted odds ratio 1.25 (1.07 to 1.45) | magnesium: grade C, odds ratio 0.98 (0.96 to 1.00), adjusted 0.98 (0.96 to 1.00) | Partial |
| lucerne_readmission | Records | at least 23,116 | 23,116 | Pass |
| lucerne_readmission | How well readmission is predicted | AUC 0.692, 0.703 and 0.705 for three published scores | AUC 0.730, plain logistic regression on all columns (the three scores are left out of the table) | Info |
| maternity_ke_ug | Low birth weight and stillbirth | low birthweight infants are a disproportionate share of stillbirths | birth_weight=500-999g: grade A, odds ratio 38.50 (29.07 to 50.98) | Pass |
| maternity_ke_ug | Preterm birth and stillbirth | preterm infants are a disproportionate share of stillbirths | gestational_age=24-27wks: grade A, odds ratio 28.99 (23.44 to 35.84) | Pass |
| maternity_ke_ug | Referral and stillbirth | more stillbirths after maternal referral | referred_in=yes: grade B, odds ratio 2.37 (2.09 to 2.68) | Pass |
| maternity_ke_ug | Caesarean section and stillbirth | more stillbirths with caesarean section | delivery=Vaginal_Delivery: grade A, odds ratio 0.55 (0.50 to 0.61) | Pass |
| cares_surgery | Patients | 90,785 | 90,785 | Pass |
| cares_surgery | Dead within 30 days of surgery | 0.6% | 0.59% of 90,785 rows | Pass |
| cares_surgery | How well death is predicted | AUC 0.934 (0.917 to 0.950), a nine-variable calculator | AUC 0.939, plain logistic regression on all columns | Info |
| china_diabetes | People who developed diabetes | 4,174 of 211,833 | 4,174 of 211,833 | Pass |
| china_diabetes | Body mass index and later diabetes | risk rises with body mass index: 23% more per unit (1.22 to 1.24) | bmi: grade A, odds ratio 2.10 (2.04 to 2.15), adjusted 1.64 (1.54 to 1.75) | Pass |
| china_diabetes | Body mass index matters more in the young | age x body mass index interaction, p < 0.0001 | pair term: grade C, odds ratio 0.88 (0.86 to 0.90) (under 1 means weaker with age) | Partial |
| danish_acute | Dead within 30 days | 5.3% | 5.25% of 6,249 rows | Pass |
| danish_acute | Blood tests say more than the triage colour | AUC 88.1 for blood tests, 63.4 for triage | strongest driver: alb; best blood test alb is rank 1, triage is rank 9 | Pass |
| danish_acute | How well death is predicted | AUC 88.1 (85.7 to 90.5), blood tests only | AUC 88.0, plain logistic regression on all columns | Info |

Papers: ist: International Stroke Trial Collaborative Group, Lancet 1997;349:1569-81 (PMID 9174558); rhc: Connors et al., JAMA 1996;276:889-97, doi:10.1001/jama.276.11.889; ed_electrolytes: Tazmini et al., PLoS ONE 2019, doi:10.1371/journal.pone.0215673; china_diabetes: Chen et al., BMJ Open 2018, doi:10.1136/bmjopen-2018-021768; danish_acute: Kristensen et al., Scand J Trauma Resusc Emerg Med 2017, doi:10.1186/s13049-017-0458-x; crash2: Perel et al., BMJ 2012;345:e5166, doi:10.1136/bmj.e5166; maternity_ke_ug: Waiswa et al., PLoS ONE 2020, doi:10.1371/journal.pone.0233845; cares_surgery: Chan et al., BMJ Open 2018, doi:10.1136/bmjopen-2017-019427; lucerne_readmission: Hwang et al., PLoS ONE 2021, doi:10.1371/journal.pone.0258338.
Pass: the paper's link at grade A or B in the same direction, or a count, a rate (within 0.25 points), a ranking or a null result of the paper found again. Partial: same direction, but TGX grades it C or ?. Info rows are not counted. Links, never proven causes.

Locked sets are never shown to an improvement loop. Totals and rates only; no row-level output.
