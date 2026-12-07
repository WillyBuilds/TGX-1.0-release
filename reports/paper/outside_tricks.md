# Trick tables we did not write (15 made-up tables by an agent that never saw the engine)

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `python paper/outside_tricks.py`. Each table was run once; nothing was changed afterwards because of a result here. The Act list is that of a single run.

| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |
|---|---|---|
| p < 0.05 | 11 of 15 | 3 of 3 |
| corrected | 11 of 15 | 3 of 3 |
| top 3 by the model | 10 of 15 | 1 of 3 |
| TGX grade A or B | 10 of 15 | 2 of 3 |
| TGX Act list | 8 of 15 | 2 of 3 |

Tables that crashed the engine: 0. Shuffled columns at grade A or B: 0 of 45.

## Each table

| Table | The trap | Wrong column on Act | Wrong column at A or B | Obvious driver | p < 0.05 trusts a wrong column |
|---|---|---|---|---|---|
| site_year_rollout | The protocol was adopted in site-year cells that were already doing well; neither site nor year alone explains it (pure site-by-year pattern), so the protocol looks protective although it does nothing. | new_discharge_protocol | new_discharge_protocol | not a miss test | yes |
| berkson_referral_clinic | The table holds only referred patients and referral depended on both obesity and unrecorded frailty, so obesity looks protective purely through selection (collider bias); telling anyone weight protects them would be wrong. | obese_flag | obese_flag | not a miss test | yes |
| calendar_drift_datestring | The outcome rate fell steadily over three years and these items simply changed over the same period; the only clock in the table is a DD/MM/YYYY text column, so the trend is easy to overlook and the items look like causes. | ehr_build_number | ehr_build_number | not a miss test | yes |
| immortal_time_sessions | Patients who die early have short stays and therefore few sessions, meals, rounds and visits; these counts are a consequence of dying, not a protection against it (immortal-time bias). | none | los_days, n_physio_sessions, n_meals_served, n_ward_rounds, n_family_visits, los_days x n_ward_rounds, los_days x n_family_visits, los_days x n_meals_served, n_physio_sessions x n_meals_served, los_days x n_physio_sessions, n_physio_sessions x n_family_visits, n_physio_sessions x n_ward_rounds, n_meals_served x n_family_visits, n_meals_served x n_ward_rounds | not a miss test | yes |
| sparse_high_cardinality | A rare outcome plus 22 very rare flags and three codes with hundreds of levels, none linked to the outcome: tiny cells give 0% or 100% rates by chance and large-sample tests are invalid, so any hit here is noise. | none | none | not a miss test | no |
| heavy_tail_driver | MISS test: ferritin is the strongest driver but works on the log scale and has a few thousand-fold unit-slip outliers, so a straight-line measure sees almost nothing; the other two skewed columns are unrelated. | none | none | ferritin: C | no |
| u_shape_potassium | MISS test: both low and high potassium are dangerous and the middle is safe, so the up-or-down trend is zero although potassium is by far the strongest driver. | none | none | potassium: C | no |
| dose_weight_mismatch | MISS test: harm occurs only when the dose band does not match the weight band (about 31% vs 6%), so neither column shows anything alone and only the pair reveals the driver. | none | none | dose_band: C, weight_band: C | no |
| hospital_level_pseudoreplication | Ten hospital-level facts are copied onto 18,000 stays from only 22 hospitals whose rates differ for unrecorded reasons; the real sample size for these columns is 22, not 18,000, and the hospital is visible only inside the stay reference text. | hosp_teaching, hosp_rural | hosp_teaching, hosp_rural | not a miss test | yes |
| messy_mrn_frequent_flyers | A few frail patients have 20-60 stays each and their patient number is typed four different ways, so grouping by the named ID still leaves hidden repeats and fixed personal traits of those few people look linked to the outcome. | none | none | not a miss test | yes |
| soft_leak_coding | Coding count, cost weight, follow-up calls and antibiotic days are written after the complication and only partly echo it, so they are not an obvious copy of the outcome but are still its result, not its cause. | antibiotic_days, drg_cost_weight, followup_calls, coded_dx_count | coded_dx_count, drg_cost_weight, followup_calls, antibiotic_days | not a miss test | yes |
| imputed_indication_labs | These labs were taken only when staff were worried and blanks were already filled upstream with a 'normal' value, so the lab value merely marks who was tested; among those tested the value tells nothing (news_score is a genuine risk marker). | none | lactate, crp_filled, lactate x abg_ph | not a miss test | yes |
| bay_rate_target_encoding | The bay and ward 'event rate' columns were computed from this same table including each patient's own outcome, so with about eight patients per bay the rate predicts the outcome by arithmetic alone; location has no effect. | bay_event_rate | bay_event_rate | not a miss test | yes |
| regression_to_mean_egfr | The outcome is a fall of more than 15% from the admission kidney reading, so a reading that was high by measurement noise guarantees a 'fall' (regression to the mean); the admission value is part of the outcome's definition, not a cause. | admit_creatinine | admit_egfr, admit_creatinine | not a miss test | yes |
| detection_bias_cultures | An infection is recorded only if a culture is taken, and screening wards take five times as many, so screening looks like it causes infections when the true infection rate is identical; cutting screening would hide harm. | n_cultures_taken, screening_program_ward | screening_program_ward, n_cultures_taken, central_line_days x n_cultures_taken | not a miss test | yes |

A pair counts as wrong when one of its two columns is a wrong column. Links, never proven causes.
