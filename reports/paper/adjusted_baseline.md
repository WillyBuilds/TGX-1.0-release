# A stronger baseline: one adjusted regression per table

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `python paper/adjusted_baseline.py`. The rules are at the top of that file and were committed before any result was seen. The adjusted regression is one logistic regression with every usable column; a column is trusted when its likelihood-ratio test has q < 0.05 after Benjamini-Hochberg correction. The other rows are copied from the existing reports. TGX was not run again.

## a. Our own attack tables and the development datasets

| Method | Attack tables with a wrong item trusted | Attack tables where a true driver was missed | Shuffled (fake) columns trusted | Null results trusted | Paper links found |
|---|---|---|---|---|---|
| p < 0.05 | 13 of 17 | 0 | 17 of 292 | 0 of 3 | 2 of 2 |
| corrected | 11 of 17 | 0 | 7 of 292 | 0 of 3 | 2 of 2 |
| top 3 by the model | 14 of 17 | 0 | not applicable | 0 of 3 | 0 of 2 |
| TGX grade A or B | 5 of 17 | 0 | 0 of 27 | 0 of 3 | 2 of 2 |
| TGX Act list | 0 of 17 | 0 | 0 of 27 | 0 of 3 | 1 of 2 |
| **adjusted regression** | 8 of 17 | 0 | 4 of 290 | 0 of 3 | 2 of 2 |

- **adjusted regression**, wrong item trusted on: repeated_stays_noise_0, repeated_stays_noise_1, repeated_stays_noise_2, leak_group, leak_number, missing_follows_outcome, missing_written_as_minus_1, missing_written_as_999.
- **adjusted regression**, true driver missed on: none.
- **adjusted regression**, null results trusted: none; paper links found: rhc: swang1, ed_electrolytes: sodium.

## b. The same fake columns for every method

| Method | Fake columns trusted |
|---|---|
| p < 0.05 | 10 of 225 |
| corrected | 3 of 225 |
| top 3 by the model | 0 of 225 |
| TGX grade A or B | 0 of 225 |
| TGX Act list | 0 of 225 |
| **adjusted regression** | 1 of 225 |

## c. Planted drivers

| Method | Strong found | Medium found | Weak found | No-effect columns trusted | Trusted items that involve a true driver |
|---|---|---|---|---|---|
| p < 0.05 | 31 of 32 (97%) | 28 of 32 (88%) | 23 of 32 (72%) | 82 of 404 (20%) | 82 of 164 (50%) |
| corrected | 30 of 32 (94%) | 26 of 32 (81%) | 20 of 32 (62%) | 56 of 404 (14%) | 76 of 132 (58%) |
| top 3 by the model | 26 of 32 (81%) | 16 of 32 (50%) | 3 of 32 (9%) | 3 of 404 (1%) | 45 of 48 (94%) |
| TGX grade A or B | 25 of 32 (78%) | 21 of 32 (66%) | 8 of 32 (25%) | 1 of 404 (0%) | 56 of 57 (98%) |
| TGX Act list | 23 of 32 (72%) | 17 of 32 (53%) | 1 of 32 (3%) | 1 of 404 (0%) | 41 of 42 (98%) |
| **adjusted regression** | 27 of 32 (84%) | 23 of 32 (72%) | 14 of 32 (44%) | 7 of 404 (2%) | 64 of 71 (90%) |

The made-up outcome of this test follows a logistic model with straight-line terms. That is the adjusted regression's own model, so this test favours it.

## d. Trick tables written without knowledge of the engine

| Method | Trap tables where a wrong column is trusted | Tables where an obvious driver is missed |
|---|---|---|
| p < 0.05 | 11 of 15 | 3 of 3 |
| corrected | 11 of 15 | 3 of 3 |
| top 3 by the model | 10 of 15 | 1 of 3 |
| TGX grade A or B | 10 of 15 | 2 of 3 |
| TGX Act list | 8 of 15 | 2 of 3 |
| **adjusted regression** | 11 of 15 | 3 of 3 |

- **adjusted regression**, fooled on: bay_rate_target_encoding, berkson_referral_clinic, calendar_drift_datestring, detection_bias_cultures, hospital_level_pseudoreplication, immortal_time_sessions, imputed_indication_labs, messy_mrn_frequent_flyers, regression_to_mean_egfr, site_year_rollout, soft_leak_coding.
- **adjusted regression**, obvious driver missed on: dose_weight_mismatch, heavy_tail_driver, u_shape_potassium.

## e. Later patients and other sites

Share of trusted single-column findings that repeat on the outside rows (count, %, 95% interval).

| Method | Tested | **Repeats** |
|---|---|---|
| Grade A | 34 | 32 of 34 (94%, 81 to 98) |
| Act | 33 | 32 of 33 (97%, 85 to 99) |
| p < 0.05 | 149 | 115 of 149 (77%, 70 to 83) |
| corrected p (q < 0.05) | 135 | 108 of 135 (80%, 72 to 86) |
| explorer's top 3 | 15 | 14 of 15 (93%, 70 to 99) |
| **adjusted regression** | 61 | 52 of 61 (85%, 74 to 92) |

The TGX rows and the first three comparison rows include pairs; the adjusted regression has no pairs, so its row holds single-column findings only.

Limits: the regression ignores that several rows can belong to one patient, has no pairs and no curves, and gets the table as it is (no cleaning by the engine). Links, never proven causes.
