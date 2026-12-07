# Paper evidence: baseline comparison and one-gate-off tests (TGX 1.0)

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `python paper/evidence.py report`. The engine is not changed by these tests.
Tables: 17 made-up attack tables (one more, a known limit, is shown apart) and 9 open real datasets. Links, never proven causes.

## 1. Baseline comparison

"Trusted" is: flagged (baselines), grade A or B (TGX), or on the Act list (TGX Act list). The Act list has no limit (since version 1.0). It is the Act list of a single run: the re-runs on five other splits that the one-command pipeline adds are not applied here.

| Method | Attack tables with a wrong item trusted | Attack tables where a true driver was missed | Shuffled (fake) columns trusted | Null results trusted | Paper links found | Columns trusted per open dataset (median share) |
|---|---|---|---|---|---|---|
| p < 0.05 | 13 of 17 | 0 | 17 of 292 | 0 of 3 | 2 of 2 | 80% |
| corrected | 11 of 17 | 0 | 7 of 292 | 0 of 3 | 2 of 2 | 70% |
| top 3 by the model | 14 of 17 | 0 | not applicable | 0 of 3 | 0 of 2 | 17% |
| TGX grade A or B | 5 of 17 | 0 | 0 of 27 | 0 of 3 | 2 of 2 | 54% |
| TGX Act list | 0 of 17 | 0 | 0 of 27 | 0 of 3 | 1 of 2 | 31% |

Null results: aspirin and heparin against death within 14 days (stroke trial, randomised), and sex against readmission (Diabetes 130, the paper's finding). Paper links: the catheter (Connors 1996) and low sodium (Tazmini 2019). Body mass index (Chen 2018) is in a hold-out dataset and is not scored here.
The shuffled columns differ by method: each baseline is given one shuffled copy of every real column; TGX is given the three shuffled columns it makes itself in each run.

- **p < 0.05**, wrong item trusted on: noise_wide, copied_rows_noise, repeated_stays_noise_0, repeated_stays_noise_1, repeated_stays_noise_2, leak_group, leak_number, missing_written_as_minus_1, missing_written_as_999, full_precision_drivers, near_copies, third_factor_ranked_low, third_factor_behind_curves.
- **corrected**, wrong item trusted on: copied_rows_noise, repeated_stays_noise_0, repeated_stays_noise_1, leak_group, leak_number, missing_written_as_minus_1, missing_written_as_999, full_precision_drivers, near_copies, third_factor_ranked_low, third_factor_behind_curves.
- **top 3 by the model**, wrong item trusted on: noise_0, noise_1, noise_wide, copied_rows_noise, repeated_stays_noise_0, repeated_stays_noise_1, repeated_stays_noise_2, leak_group, leak_number, missing_follows_outcome, missing_written_as_minus_1, missing_written_as_999, full_precision_drivers, near_copies.
- **TGX grade A or B**, wrong item trusted on: leak_group, leak_number, missing_written_as_minus_1, missing_written_as_999, near_copies.

## 2. One gate off

Each row switches off one check of the Judge and grades again. "On Act" uses the Decision layer as it is.

| Check switched off | Attack tables with a wrong item on Act | Attack tables with a wrong item at A or B | Shuffled columns at A or B | Null results at A or B | Grade A findings (open datasets) | Findings whose grade changes (open datasets) | Open datasets whose Act list changes | Answer keys (Pass / Partial / Fail) |
|---|---|---|---|---|---|---|---|---|
| all gates on | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 62 | 0 | 0 of 9 | 19 / 1 / 0 |
| Survives many-tests correction | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 62 | 1 (C to ?: 1) | 0 of 9 | 19 / 1 / 0 |
| Repeats on unseen rows | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 66 | 6 (C to A: 3, C to B: 1, ? to A: 1, ? to C: 1) | 0 of 9 | 19 / 1 / 0 |
| Big enough to matter | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 85 | 31 (B to A: 23, C to B: 8) | 3 of 9 | 19 / 1 / 0 |
| Not explained by a third factor | 2 of 17 | 8 | 0 of 27 | 0 of 3 | 81 | 56 (C to B: 37, B to A: 18, C to A: 1) | 7 of 9 | 19 / 1 / 0 |
| Holds across analysis choices | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 69 | 24 (C to B: 17, B to A: 7) | 1 of 9 | 19 / 1 / 0 |
| Stable across 5 random splits | 0 of 17 | 5 | 0 of 27 | 0 of 3 | 62 | 4 (C to ?: 4) | 0 of 9 | 19 / 1 / 0 |
| Data quality | 2 of 17 | 5 | 0 of 27 | 0 of 3 | 70 | 12 (B to A: 8, C to B: 4) | 4 of 9 | 19 / 1 / 0 |

- **Not explained by a third factor** off, wrong item on Act on: missing_written_as_minus_1, missing_written_as_999.
- **Data quality** off, wrong item on Act on: leak_group, leak_number.

Check of the method: grading every finding again with nothing switched off gives the same grade for 1052 of 1052 findings.

## 3. Checks off two at a time, and each check alone

All 21 pairs of checks were switched off. A pair matters "together" when it lets a wrong item onto Act on more attack tables than either check does alone.

| Two checks off | Attack tables with a wrong item on Act | Shuffled columns at A or B | Null results at A or B |
|---|---|---|---|
| Not explained by a third factor + Holds across analysis choices (more than either alone) | 6 of 17 | 0 of 27 | 0 |
| Not explained by a third factor + Data quality (more than either alone) | 4 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Not explained by a third factor | 2 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Data quality | 2 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows + Not explained by a third factor | 2 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows + Data quality | 2 of 17 | 0 of 27 | 0 |
| Big enough to matter + Not explained by a third factor | 2 of 17 | 0 of 27 | 0 |
| Big enough to matter + Data quality | 2 of 17 | 0 of 27 | 0 |
| Not explained by a third factor + Stable across 5 random splits | 2 of 17 | 0 of 27 | 0 |
| Holds across analysis choices + Data quality | 2 of 17 | 0 of 27 | 0 |
| Stable across 5 random splits + Data quality | 2 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Repeats on unseen rows | 0 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Big enough to matter | 0 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Holds across analysis choices | 0 of 17 | 0 of 27 | 0 |
| Survives many-tests correction + Stable across 5 random splits | 0 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows + Big enough to matter | 0 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows + Holds across analysis choices | 0 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows + Stable across 5 random splits | 0 of 17 | 0 of 27 | 0 |
| Big enough to matter + Holds across analysis choices | 0 of 17 | 0 of 27 | 0 |
| Big enough to matter + Stable across 5 random splits | 0 of 17 | 0 of 27 | 0 |
| Holds across analysis choices + Stable across 5 random splits | 0 of 17 | 0 of 27 | 0 |

Pairs that do more together than either alone: 2 of 21.

Each check alone, with the other six switched off:

| Only this check on | Attack tables with a wrong item on Act | Shuffled columns at A or B | Null results at A or B |
|---|---|---|---|
| Survives many-tests correction | 8 of 17 | 0 of 27 | 0 |
| Repeats on unseen rows | 8 of 17 | 0 of 27 | 0 |
| Big enough to matter | 8 of 17 | 3 of 27 | 0 |
| Not explained by a third factor | 2 of 17 | 3 of 27 | 0 |
| Holds across analysis choices | 4 of 17 | 3 of 27 | 0 |
| Stable across 5 random splits | 8 of 17 | 2 of 27 | 0 |
| Data quality | 6 of 17 | 3 of 27 | 0 |
| none (all seven off) | 8 of 17 | 3 of 27 | 0 |

## 4. The same fake columns for every method

225 shuffled columns, 25 added to each of 9 open tables as ordinary columns (the locked datasets are not used). Each method gets the same table.

| Method | Fake columns trusted |
|---|---|
| p < 0.05 | 10 of 225 |
| corrected | 3 of 225 |
| top 3 by the model | 0 of 225 |
| TGX grade A or B | 0 of 225 |
| TGX Act list | 0 of 225 |

TGX pairs that include a fake column and reach A or B: 0.

"Enough data" cannot be switched off: without it no later check is computed. "Many tests" off means the uncorrected p < 0.05 is accepted. One usual split per table; the checks interact, so a check that changes nothing alone may still matter together with another.
