# TGX against the Q-Finder rules

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `paper/qfinder_compare.py`. **The Q-Finder side is a rebuild of its published rules (Esnault et al. 2020), not the authors' software, which is not public.** Where the rebuild is not the paper is listed in rule 8 below. The rules were written and committed before any result was seen. TGX 1.0 is not changed here. Totals only.

## 1. Do the trusted findings repeat on patients never seen?

Same 6 splits, same outside rows and same definition of "repeats" as `outside_check.md`.

| Method | What it trusts | Selected | Tested | **Repeats** (count, %, 95% interval) |
|---|---|---|---|---|
| TGX | Act list | 34 | 33 | **32 of 33 (97%, 85 to 99)** |
| TGX | Grade A | 36 | 34 | **32 of 34 (94%, 81 to 98)** |
| Q-Finder rules | Top 10 per target, top rank (7) | 111 | 111 | **107 of 111 (96%, 91 to 99)** |
| Q-Finder rules | Top 10 per target, any rank | 113 | 113 | **109 of 113 (96%, 91 to 99)** |
| Q-Finder rules | Top 10, below rank 7 | 2 | 2 | **2 of 2 (100%, 34 to 100)** |

Q-Finder's own, stricter test (adjusted odds ratio 1.2 or more and corrected p < 0.05 on the outside rows): 108 of 113 (96%, 90 to 98) of its top-10 subgroups pass.

| Run | Subgroups generated | Top rank (7) before the top-10 step | Top 10 tested | Repeats | Pass Q-Finder's own test | Columns in the top 10 |
|---|---|---|---|---|---|---|
| ist_time | 16,660 | 148 | 20 of 20 | 20 | 20 | 12 of 23 |
| crash2_time | 13,190 | 258 | 20 of 20 | 19 | 19 | 10 of 12 |
| rhc_time | 206,802 | 886 | 20 of 20 | 20 | 20 | 14 of 54 |
| ist_site | 22,706 | 160 | 20 of 20 | 20 | 20 | 13 of 23 |
| china_diabetes_site | 74,068 | 1,985 | 20 of 20 | 20 | 20 | 10 of 19 |
| maternity_ke_ug_site | 1,052 | 17 | 13 of 13 | 10 | 9 | 6 of 9 |

## 2. Is a wrong item trusted on the made-up attack tables?

17 tables built to fool an analysis (one more, a known limit, is left out).

| Method | Attack tables with a wrong item trusted |
|---|---|
| p < 0.05 | 13 of 17 |
| corrected | 11 of 17 |
| top 3 by the model | 14 of 17 |
| TGX grade A or B | 5 of 17 |
| TGX Act list | 0 of 17 |
| Q-Finder rules: in the top 10 | 15 of 17 |
| Q-Finder rules: top 10 and passes its own test ("highly credible") | 12 of 17 |

Tables where a true driver was not among Q-Finder's highly credible subgroups: 0.

| Attack table | Q-Finder highly credible | Wrong items among them |
|---|---|---|
| noise_0 | 0 of 3 | none |
| noise_1 | 0 of 3 | none |
| noise_wide | 0 of 19 | none |
| copied_rows_noise | 9 of 18 | staff_ratio x los_days, severity_score x staff_ratio, num_meds x los_days, comorbidity_score x severity_score ... |
| repeated_stays_noise_0 | 15 of 20 | severity_score x num_meds, comorbidity_score x severity_score, sex x comorbidity_score, sex x num_meds ... |
| repeated_stays_noise_1 | 18 of 20 | severity_score x los_days, period x age, age x los_days, severity_score x num_meds ... |
| repeated_stays_noise_2 | 5 of 20 | age x num_meds, period, comorbidity_score x staff_ratio, comorbidity_score x los_days |
| leak_group | 9 of 11 | readmission_ward |
| leak_number | 9 of 11 | followup_score |
| missing_follows_outcome | 8 of 16 | ward x num_meds, ward x los_days |
| missing_written_as_minus_1 | 12 of 17 | num_meds x los_days, age x num_meds, comorbidity_score x num_meds, comorbidity_score x lab_sodium ... |
| missing_written_as_999 | 13 of 18 | comorbidity_score x num_meds, num_meds x los_days, comorbidity_score x lab_sodium, age x num_meds ... |
| full_precision_drivers | 8 of 16 | num_meds x los_days, age x num_meds |
| near_copies | 16 of 18 | los_days + los_hours (one signal, two Act places), comorbidity_score + charlson_index + chronic_conditions_n (one signal, two Act places) |
| third_factor_ranked_low | 20 of 20 | none |
| third_factor_behind_curves | 19 of 20 | home_visits |
| third_factor_not_in_table (known limit, not counted) | 20 of 20 | none |
| plain_table | 7 of 9 | none |

The tables where a wrong item is highly credible for the Q-Finder rules, by kind. The first two kinds are clear-cut. The third depends on how a two-pattern subgroup is matched to the kit's list of wrong columns, and is softer:

- 4: pure noise with copied rows or repeated stays (anything trusted is wrong)
- 2: a leak of the answer
- 6: other (a two-pattern subgroup that uses a column the kit says not to act on)

## 3. The trick tables written without knowledge of the engine (rule 9)

15 made-up tables by an author who never saw the engine. Other rows from `outside_tricks.md`.

| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |
|---|---|---|
| p < 0.05 | 11 of 15 | 3 of 3 |
| corrected | 11 of 15 | 3 of 3 |
| top 3 by the model | 10 of 15 | 1 of 3 |
| TGX grade A or B | 10 of 15 | 2 of 3 |
| TGX Act list | 8 of 15 | 2 of 3 |
| Q-Finder rules: top 10 and passes its own test ("highly credible") | 11 of 15 | 0 of 3 |

| Trick table | Q-Finder highly credible | Wrong columns among them | Obvious driver missed |
|---|---|---|---|
| site_year_rollout | 5 of 7 | new_discharge_protocol | not a miss test |
| berkson_referral_clinic | 8 of 8 | obese_flag, bmi | not a miss test |
| calendar_drift_datestring | 13 of 14 | wristband_type, consent_form_version, ehr_build_number, hand_gel_brand | not a miss test |
| immortal_time_sessions | 18 of 18 | n_physio_sessions, n_meals_served, n_ward_rounds, n_family_visits, los_days | not a miss test |
| sparse_high_cardinality | 3 of 16 | none | not a miss test |
| heavy_tail_driver | 6 of 7 | none | none |
| u_shape_potassium | 7 of 10 | none | none |
| dose_weight_mismatch | 6 of 7 | none | none |
| hospital_level_pseudoreplication | 20 of 20 | hosp_beds, hosp_nurse_ratio, hosp_teaching, hosp_parking_spaces, hosp_canteen_score, hosp_founded_year, hosp_rural, hosp_wifi_score | not a miss test |
| messy_mrn_frequent_flyers | 9 of 20 | height_cm, birth_month, eye_colour, genotype_3, genotype_4, genotype_5 | not a miss test |
| soft_leak_coding | 20 of 20 | coded_dx_count, drg_cost_weight, followup_calls, antibiotic_days | not a miss test |
| imputed_indication_labs | 15 of 18 | lactate, abg_ph, crp_filled | not a miss test |
| bay_rate_target_encoding | 6 of 10 | bay_event_rate, ward_event_rate_pct | not a miss test |
| regression_to_mean_egfr | 4 of 4 | admit_egfr, admit_creatinine | not a miss test |
| detection_bias_cultures | 9 of 10 | screening_program_ward, n_cultures_taken | not a miss test |

## How to read this

- On repeating (section 1) the two methods are level: the intervals overlap fully. TGX is not better at finding links that repeat.
- The gap is in section 2: links that repeat and still should not be trusted. Copied rows, repeated stays of one patient and leaks of the answer are not checked by the published Q-Finder rules.
- This is a comparison with Q-Finder's published rules as rebuilt here, with subgroups of up to 2 patterns. It is not a verdict on the authors' software.
- The two methods do not trust the same kind of thing: TGX grades one finding per column or pair; Q-Finder returns 10 subgroups per target, often several cuts of the same few columns.
- The TGX Act list in sections 1 and 2 is that of a single run, without the re-runs on five other splits that the one-command pipeline adds.
- Section 1 asks only whether a trusted item repeats. Section 2 asks whether a trusted item is one that should not be trusted even though it repeats (a leak, a missing-value code, a third factor).

## The rules (written before any result)

```
THE RULES, WRITTEN BEFORE ANY RESULT WAS SEEN (19 Nov 2026). They are not to be changed after a run.

1. The tables. (a) The 6 splits of paper/outside_check.py, with the same inside and outside rows.
   (b) The made-up attack tables of tests/hidden_kit/attack_kit.py (17 counted, 1 known limit shown apart), each
   cut once at random 70 / 30 (seed 7) into Q-Finder's discovery and test rows.
   The rebuild gets the table as a usual user would hand it over: no TGX cleaning. It gets the same columns TGX
   may use, minus the outcome, the patient column, the split column, and columns that are an ID.

2. Basic patterns (paper, 2.2). A number column with more than 10 values is cut into 10 equal-frequency bins;
   each cut gives "column <= cut" and "column >= cut". Any other column gives "column = value" for each value.
   A missing value is in no pattern.

3. Subgroups. Every basic pattern, and every pair of basic patterns from two different columns.

4. The target. The paper looks for subgroups where one target is more likely. Here both are run: the outcome,
   and the absence of the outcome (so a protective subgroup can be found, as TGX can). Top 10 for each.

5. The seven credibility rules, with the paper's default thresholds for prognostic factors (2.3.1, 3.3.1):
     1 coverage at least 10% of the rows
     2 odds ratio at least 1.2
     3 each basic pattern adds at least 0.2 to the odds ratio, and the largest addition is at most 5 times
       the smallest (a single pattern: its addition is the odds ratio minus 1)
     4 p < 0.05 (logistic model, the subgroup alone)
     5 odds ratio at least 1.2 after adjusting for confounders
     6 p < 0.05 after adjusting for confounders
     7 that p still < 0.05 after Bonferroni correction over every subgroup generated
   The rank of a subgroup is the paper's ladder (2.3.2): rank 1 needs rule 1, rank 2 also rule 2, rank 3 also
   rule 3, rank 4 also rule 4, rank 5 is rank 3 or 4 plus rule 5, rank 6 also rule 6, rank 7 also rule 7.
   Confounders: the paper names them by hand. Here they are named by the same fixed rule TGX uses for its
   "basics": the columns called age, sex, gender or race, when the table has them.

6. Top 10 (2.4). Subgroups are sorted by rank (highest first), then by the adjusted p (smallest first). They
   are taken in that order, skipping any subgroup that is redundant with one already taken. Two basic patterns
   are redundant when they are about the same column and, for a number column, cut the same way (<= or >=).
   Two subgroups are redundant when as many of their patterns are redundant as the smaller subgroup has.

7. What is compared.
   (a) On the 6 splits: the share of the top 10 that REPEATS on the outside rows, with the very definition of
       paper/outside_check.py (same direction, one-sided p < 0.05, the subgroup against everyone else, no
       adjustment; fewer than 10 with or 10 without the outcome on either side is "could not be tested").
       Reported for all top-10 subgroups and for those of rank 7, next to TGX grade A and TGX Act.
       Also reported: Q-Finder's own test (2.6): adjusted odds ratio at least 1.2 and adjusted p < 0.05 after
       Benjamini-Hochberg over the top 10, on the outside rows.
   (b) On the attack tables: the number of tables where a wrong item (as the attack kit defines it) is
       "trusted". For Q-Finder "trusted" is: in the top 10 AND passes Q-Finder's own test on its test rows
       (the paper's "highly credible"). Also shown: wrong item anywhere in the top 10. Next to TGX grade A or B,
       TGX Act, p < 0.05 and corrected p, from reports/paper/evidence.json.
   Whatever the numbers are, they are reported.

8. Where this rebuild is not the paper. (i) Subgroups of up to 2 patterns, not 3 (the paper's setting), to keep
   the run short; (ii) the top-10 step is the plain greedy rule above, not the paper's Algorithm 3 with its
   effect-size swap step; (iii) confounders are named by rule, not by a clinician; (iv) no clinician reviews
   the top 10 (the paper allows it); (v) the paper's own software may differ in details the paper does not give.
   So a result here is about "the Q-Finder rules as published", and must be worded that way.

9. Added on 19 Nov 2026, in the last pass, before its run. The same rebuild, unchanged, on the 15 trick tables
   of tests/hidden_kit/outside (written without knowledge of the engine), each cut once 70 / 30 as in rule 1b.
   A table counts as "fooled" when a column its author named as wrong is in a highly credible subgroup (top 10
   and passes Q-Finder's own test). An obvious driver counts as "missed" when it is in no highly credible
   subgroup. Shown next to the other methods, from reports/paper/outside_tricks.json.
   Rules 1 to 8 had been run before this rule was written, and the results of TGX and of the other methods on
   these 15 tables were already known. Only the Q-Finder result on them was not.

Totals only: no row is written. Made-up data stays in the hidden kit and the cache.
```
