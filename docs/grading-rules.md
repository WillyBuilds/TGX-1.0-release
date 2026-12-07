# Grading rules of TGX 1.0 (a history: the first rules of 7 Nov 2026 to the fixes of 20 Nov 2026)

These rules decide the grade of every finding. The engine may change how it explores during development, with grading rules fixed for each benchmark run. Numerical examples on this page describe the dated development runs named in each section. See the [verified 23 Nov archive benchmark](../paper/verified-results.md) for the rerun results.

How to read this page: it is a history. The first table is v0.1. Each later section (v0.2, v0.3, the Decision rules, v0.4, v0.5, the changes of 19 Nov, the fixes of 20 Nov) changes or adds to what is above it. The latest rule wins. The labels v0.1 to v0.5 name versions of this page, not of the software. The software has one version, 1.0, until the paper is submitted or published; earlier states of it are named by their date.

## Where the code differs from the first table (checked 19 Nov 2026)

Checked against `engine/judge.py`, `engine/ml_explore.py`, `engine/decision.py` and `engine/brief.py` as frozen on 19 Nov 2026 (commit `5037249`). Nothing below is a new rule: it says what the code did then. Two points were changed by the fixes of 20 Nov (see below).

- **Outcomes and size floor.** Only 0/1 outcomes are supported. So the only size floor in use is the odds ratio: 1.3 or more, or 0.77 or less. The floors for |r|, Cohen d and differences are not implemented.
- **Third factor.** After adjustment the link must keep half its size, or still have a log odds ratio of at least 2 x ln(1.3), about 0.52. That is twice the size floor on the log scale; the 0.20 of the first table is twice the |r| floor, which is not in use. The link must also keep its direction and p < 0.05. There is no check for a reversal inside the groups of a third factor (the "Simpson reversal" of the first table).
- **Analysis choices (called Robustness in the first table).** 12 refits: no adjustment, age and sex, or full adjustment; with and without the outlier rule; logistic and linear-probability models. They are judged on p < 0.05, not on q. No transforms are tried. The "age and sex" set is matched by the exact lower-case column names `age`, `gender`, `sex`. On tables that wrote `AGE` or `SEX` this set was empty, and those four refits repeated the unadjusted ones. Fixed on 20 Nov (fix 6): the names are matched whatever their capitals.
- **Many tests.** The many-tests step corrects the test of the whole column (all its groups together; for a pair, all its pair terms together). It does not correct the test of the one group the finding is later reported about.
- **Not implemented.** The "Literature" position and the "log entries" field of a finding.
- **Enough data.** The 200 rows are counted on the learn rows. Groups with fewer than 100 rows, or with fewer than 10 patients with the outcome or fewer than 10 without, are merged into "other (rare)".
- **DoWhy refuters.** They run only for a single link that passes the many-tests step and reaches one-sided p < 0.10 on the unseen rows. They run on a sample of at most 30,000 of the learn rows.
- **Group prediction.** The brief shows the group prediction of plain logistic regression. The Judge still records which method it would pick (`use_in_brief` in its file), but the brief does not read it.
- **Size check, fallback.** The top half against bottom half fallback (19 Nov) is also used when one of the two quarters has fewer than 100 rows, not only when it has too few patients with or without the outcome.
- **Steady (19 Nov; changed by fix 3 on 20 Nov).** "Steady" was counted by column. An item counts as held on another split when a finding about the same column is on Act there, whichever group that finding is about.
- **Explorer screens.** The explorer has its own leak screen: a column that alone predicts the outcome with AUC above 0.95 is left out before anything is tested. It also leaves out columns that are more than 90% missing, and text columns with more than 80 different values. The Judge's own leak screen (AUC 0.80 or more on the unseen rows, v0.3) flags a column and keeps it.
- **Decision report.** The report prints the answers at which the Act list would change only when the re-runs on other splits are not used (and no `--previous` file is given). The one-command pipeline uses the re-runs by default, so its report skips that part.

## Known faults of the state frozen on 19 Nov (found by a code review on 19 Nov 2026; fixed on 20 Nov, see the next section)

The engine was frozen on 19 Nov 2026 (commit `5037249`), and the results of that day were made with it. Fixing the faults below changes what the engine computes, so every result was made again after the fixes. They are listed here so that no reader has to find them.

| Fault | What happens | Measured effect |
|---|---|---|
| **Rare groups are pooled using the outcome of all rows** (`engine/judge.py`, `Table`) | A group with fewer than 10 patients with the outcome, counted on all rows, is merged into "other (rare)". The count includes the 30% of rows that should stay unseen, so the pool is chosen for having few events and then looks protective on those rows. | On three pure-noise tables (60 wards of 110 rows, outcome 10%, re-run on 20 Nov) the pooled group had an odds ratio of 0.54 to 0.58 on the unseen rows, with a range that excluded 1; all three were graded C. The reviewer saw one grade A in six such tables. Committed results: `facility=other (rare)` (maternity registers) and `ritm_ecg_p_08=other (rare)` (heart attack set) are grade A. No Act list is affected: a pooled group can only reach Watch. |
| **A pool that is too small is relabelled as the most common group**, and a small "missing" group is pooled the same way (same place) | Rows end up in a group they do not belong to, and rows with no value are counted as "everyone else". | Heart attack set, Act item `ritm_ecg_p_01=0.0`: prints 10.5 per 100 for everyone else where 11.4 is right (odds ratio 3.37 instead of 3.08). China cohort, Act item `site=code_5`: 308 of its 51,498 rows belong to two other sites. Diabetes 130, age: 153 patients aged 0 to 10 are counted with those aged 70 to 80. Figures from the review, not re-run. |
| **"Steady" is matched by column, not by group and direction** (`engine/decision.py`, `engine/stability.py`, `engine/scorecard.py`) | An item counts as held on another split when any finding about the same column is on Act there, even for another group that points the other way. | Lucerne set, `Care_after_discharge`: the usual run picks one group (lower), three of the five other splits pick another (higher), and the item is still on the committed Act list. The hold-out figure "27 of 33 steady" counts by column too. From the review, not re-run. |
| **Rule order in the Decision layer** (`engine/decision.py`) | "Not steady" is applied before the rules for two measurements of one thing and for pair details. When a single link is moved to Watch as not steady, its twin or its pair can take an Act place. | Shown on made-up input only. On 12 open datasets and Diabetes 130 no committed Act list is affected. |
| **The range of a number column ignores the patient column** (`engine/judge.py`, `quarter_or`) | With several rows per patient the printed range counts rows, so it is too narrow. | Emergency electrolytes set, the only one with a patient column: ranges about 12% to 17% too narrow (age 1.40 to 1.80 instead of 1.42 to 1.77). No decision changes. |
| **"Age and sex" are matched by lower-case names only** (`engine/judge.py`, check 6) | On tables that write AGE or SEX, four of the 12 refits repeat the unadjusted ones. | Five datasets. On the stroke trial a correct match changes 1 of 39 check results and no grade; the others were not recomputed. |
| **Power for "needs more data"** (`engine/judge.py`) | The power is worked out with the uncorrected test and the learn-row size, which overstates it, so "needs more data" is given a little less often than the rule says. | Not measured. |
| **Adjusted odds ratio next to top-against-bottom rates** (`engine/decision.py`, `engine/brief.py`) | For a number column the page prints rates for the top and bottom groups and, beside them, the adjusted odds ratio per standard deviation. The two do not describe the same contrast. | Diabetes 130, emergency visits: 12.0 against 8.7 per 100, printed with "odds ratio 1.08". A label problem, no number is wrong. |
| **Control chart on small counts** (`engine/brief.py`) | "A point outside the limits about 1 time in 100" holds for large monthly counts. With 40 to 100 patients a month the reviewer simulated 1.4% to 3.2%. | The three charts in the scorecard have large monthly counts. From the review, not re-run. |

Not a fault of the engine, but of the evidence scripts (stated in the reports and in the paper): the Act list in `evidence.md`, `outside_check.md` and `qfinder_compare.md` is that of a single run; nine of the 22 answer-key passes are counts or rates; the corrected baseline on our own attack tables is corrected over real columns plus one shuffled copy of each.

## The nine fixes of 20 Nov 2026 (decided by the project owner; part of version 1.0)

The project owner chose on 20 Nov 2026 to fix the known faults before the paper. The result is still version 1.0: the version number changes only once the paper is submitted or published (the project owner, 20 Nov).
**This section was written and committed before any result of the fixed engine was seen.** Each fix is the
smallest change that removes the fault. No threshold is changed and no check is added or removed.

Names: there is one version, **1.0**, until the paper is submitted or published. Earlier states are named by
their date: "the state of 18 Nov" and "the state frozen on 19 Nov" (commit `5037249`, "before the fixes").
Older text, commit messages and result files that say "1.1" mean the state frozen on 19 Nov, and those that
say "1.0-rc1" or "1.0-rc2" mean the states of 18 and 19 Nov.

| No. | Fault (see the section above) | The fix in 1.0 |
|---|---|---|
| 1 | Rare groups are pooled using the outcome of all rows | The Judge decides which groups are rare on the **learn rows only**: a group with fewer than 100 learn rows, or with fewer than 10 learn rows with the outcome or fewer than 10 without, goes into "other (rare)". The unseen rows have no say. A group that only appears on unseen rows is pooled too. The same holds for `paper/outside_check.py`, where the learn rows are the learn rows of the inside run. |
| 2 | A pool that is too small is relabelled as the most common group; a small "missing" group is pooled | Nothing is relabelled. A pool that is too small keeps the name "other (rare)", and rows with no value always keep the name "missing". A group that is too small to carry a term of its own in a model (same sizes as in fix 1, on the learn rows) gets no term: in a model it counts with the reference group, as before. But it is no longer counted as a member of the most common group, and "missing" rows are no longer counted as "everyone else". Neither can be the group a finding is about. |
| 3 | "Steady" is matched by column | An Act item counts as held on another split only when a finding about the **same column, the same group (or pair term) and the same direction** is on the Act list there. This holds for the pipeline's 5 other splits (the rule that keeps an item on Act) and for the scorecard's 5 further splits (the measurement). |
| 4 | Rule order in the Decision layer | The rules for "two measurements of one thing" and "a pair that is a detail of a single link" are applied to every item that would be on Act apart from steadiness. So when a single link waits on Watch as not steady, its twin and its pairs wait with it and cannot take its place. |
| 5 | The range of a number column ignores the patient column | When a patient column is given, the standard error of "top group against bottom group" counts patients, not rows (the same patient-level errors the other estimates already use). The odds ratio itself is unchanged. |
| 6 | "Age and sex" matched by lower-case names only | The names `age`, `sex` and `gender` are matched whatever their capitals. |
| 7 | Power for "needs more data" | The power is worked out at the threshold the finding really had to meet after the correction for many tests: a one-sided p of 0.10 x (k + 1) / m, where m findings reached the unseen-rows check in this run and k of them passed it (never above 0.10). The size is still the one seen on the learn rows, as the rule says. The uncorrected figure is still written to the file, for information. |
| 8 | Adjusted odds ratio next to top-against-bottom rates | For a number column the Decision report says "odds ratio per standard deviation, after adjusting for third factors". No number changes. |
| 9 | Control chart on small counts | A point is outside the limits when its exact chance under the binomial distribution is below the chance the limit stands for (the same chance as before: 1 in 100 for the whole chart, shared between its points and its two sides). For large monthly counts this is the old rule; for small ones it no longer gives too many alarms. The limits drawn on the chart are the exact ones. The run rule is unchanged. |

What is re-run on 1.0: everything. The Diabetes 130 reports, our own attack tables, the chart test, the planted
drivers, the 15 trick tables, the outside check, the Q-Finder comparison, the comparison with the baselines, and
the scorecard on all 16 open datasets with its further splits.

What this means for the hold-out datasets. They were run once on the state frozen on 19 Nov, and their results were seen. They are run
a second time on 1.0. The fixes above were fixed in this section before that second run, and none was chosen
by looking at a hold-out result: the faults came from reading the code. The [development results](../paper/bars_result.md)
compare both runs for each target. The targets in [`paper/bars.md`](../paper/bars.md) stayed fixed.

## What a finding is

A finding is a claim of the form "X relates to Y (in subgroup S, when C)". It carries: the test used, rows used, effect size with a 95 percent interval, raw p-value, the number of tests in its family, and the log entries that produced it.

## Checks (each returns pass / fail / not applicable)

| Check | Pass means |
| --- | --- |
| FDR | After Benjamini-Hochberg across all tests of the run, q-value below 0.05 |
| Replication | Same sign and q below 0.10 on the locked split, which the explorer never saw. The test is one-sided in the direction found during exploration (confirmed by the project owner, 14 Nov 2026) |
| Effect | Effect size above a floor set by type (for example |r| 0.10, Cohen d 0.20, OR 1.3 or below 0.77, difference above 10 percent of the outcome's spread) |
| Confounding | Adjusting for the top candidate confounders (age, sex, site, period, and the three variables most correlated with both X and Y) keeps the effect above 50 percent of its unadjusted size, or at least 0.20 (twice the effect floor), with the same sign and still significant (changed 16 Nov 2026: a strong link that shrinks but stays large is no longer failed; the other candidates may be measures of the same thing, which is over-adjustment); no Simpson reversal in any confounder stratum |
| Robustness | In the mini multiverse (at least 8 reasonable specifications: covariate sets, outlier rules, transforms, model families), the sign holds in 90 percent and q below 0.05 in 70 percent |
| Data quality | X and Y are not flagged as broken columns; the finding does not vanish when any single site or time block is removed |
| Literature | Position recorded as known, contradicts known, or new (does not change the grade; "new" and "contradicts" are flagged for the human) |

## Grades

- **A (trust, pending human verdict):** FDR, Replication, Effect, Confounding, Robustness, Data quality all pass.
- **B (suggestive):** FDR and Replication pass; at most one of Effect, Confounding, Robustness, Data quality fails; none fails badly (sign flip or disappearance).
- **C (do not trust yet):** anything else that the explorer reported. Default grade.

A finding that fails Replication can never be A or B, whatever else passes.

## Report rules

Every finding shows its audit before its sentence. Numbers come only from code. The language layer may rephrase, never compute, never round differently from the code, and never add a number that is not in the audit.

How the brief enforces this (v0.2 of the brief, review of 18 Nov 2026):

- Every sentence is checked against the facts it was built from. Any run of digits must be one of those facts in an allowed form, standing on its own. A rate prints only as "out of 100" with one decimal; an odds ratio can never be printed as a rate.
- Reasons quoted from the Judge are copied as written and counted apart from the checked sentences.
- The finished page is read back (table cells, chart labels, tooltips, footer). A number that comes from no fact stops the brief and nothing is written.
- Rates are rounded for print in one place (`common.per100`), from six stored decimals.
- A language model's rewording is kept only if it cannot have changed what the numbers say: no number added, dropped, moved or reordered, no number word, denial, cause or instruction added, no qualifier dropped. This guards numbers and a short list of words, not meaning in general, so no language model is switched on in the brief.

## v0.2 additions for the Judge (step 4, 17 Nov 2026; the project owner to review)

The Judge (`engine/judge.py`) grades the ML explorer's candidates with the rules above plus these. Nothing above
was loosened.

| Change | Rule |
| --- | --- |
| Grade **?** | "Not enough data to judge": fewer than 200 rows, a group or pair cell under 100 rows or 10 events, a model that cannot be fitted, or a finding that went the same way on the unseen rows but did not reach significance only because those rows could see an effect that size less than 80% of the time. Shown as "needs more data", never mixed with C. A finding that went the other way is C. |
| Replication | One-sided p on the unseen rows, Benjamini-Hochberg corrected across every finding that reached this step: q below 0.10, as v0.1 says. |
| Many-tests family | Counts every test run, including the column pairs EBM screened and did not keep (counted as p = 1, which only makes it stricter). |
| Fit failures | A model that cannot be fitted (a cell with no events) is "could not be checked", never read as a direction flip. Groups with fewer than 10 events or non-events are merged into "other (rare)". |
| Which rows | The rows the ML explorer learned from are the exploration split; the 30% it never saw (same seed) are the replication split. |
| Effect for a 0/1 outcome | Measured on the unseen rows (the learn rows chose the group or pair term, which flatters it). Odds ratio at least 1.3 or at most 0.77: per standard deviation for a number column, the most different group against everyone else for a group column, and the ratio of odds ratios for a pair. |
| Third factor | As above, with a named adjustment list (for Diabetes 130 the paper's list, K7, plus sex). For single links, DoWhy refuters must also pass: a fake cause (the column shuffled) gives under 20% of the effect, a random extra factor moves it under 10%, and 80% row subsets keep it within 20% with the same sign. If refuters cannot run, the check cannot pass. The E-value (how strong a hidden third factor would have to be) is reported, not graded. "Fails badly" means the direction flipped or the link disappeared (adjusted p 0.05 or more and under a quarter of its size left). |
| Random splits (new check) | 5 random half/half splits of all rows: same direction in all 10 halves and p < 0.05 in at least 70%. Counts with Effect, Confounding, Robustness and Data quality for the "at most one fails" rule of grade B. |
| Robustness | 12 specifications: no / age and sex / full adjustment, with and without the outlier rule, logistic and linear-probability models. |
| Data quality | A column more than 20% missing fails. If the table has a site or time column (named site, ward, hospital, unit, period, month, quarter or year), the link must keep its direction and p < 0.05 when any one block is left out. Diabetes 130 has none, so it is marked not applicable. |
| Pairs chosen on purpose | Pairs named in advance (for example from a paper) are tested even if ML ranks them low, and count in the many-tests family. |
| Negative controls | Three shuffled copies of real columns join every run; they must not reach A (a B can happen by chance). |
| Prediction check | Calibration of each model on held-back rows: average gap between predicted and real rate at most 1 point, slope 0.8 to 1.2. The brief uses whichever group prediction has the lowest error, ML or plain. |

## v0.3 additions for the Judge (review of 18 Nov 2026; the project owner to review)

Nothing above was loosened.

| Change | Rule |
| --- | --- |
| Cleaning first | Before any test, the explorer and the Judge clean the table the same way (`engine/common.py`): infinite values and codes for "missing" in a number column (-1, 999 ...) count as missing. Exact copies of a row are dropped when they are 1% of the table or more and the rows are detailed enough that two people would not look identical by coincidence; otherwise they are kept and counted. |
| Possible leak | A column that alone separates the outcome with AUC 0.80 or more on the unseen rows fails Data quality (so it can reach B at most, never Act) and is kept out of the default third factors. The reason is printed: check that the column is known before the outcome. |
| "Missing" is not a group | "No value recorded" is never the group a finding is about. If it is the only group that differs, the grade is ?. |
| Negative controls | A shuffled copy never takes the name of a real column. |
| One reader | Every part reads the table the same way. The text "None" is an answer (test not done), not a missing value; only blanks and "?" are missing. |
| Same rows | The Judge refuses an explorer file that is about another table, another outcome or another split: it compares a fingerprint of its unseen rows with the rows the explorer held back. |
| Grade ? (tightened) | "Needs more data" is given only when more data is all that is missing: the finding went the same way on the unseen rows, those rows were too few (power under 80%), and it passes the checks that do not use the unseen rows (third factor, analysis choices, random splits, data quality). If it fails any of those it is C. |
| Which group a finding is about | For a group column: the group whose difference from everyone else we can be most sure is large (the end of its 95% range nearest "no difference", on the learn rows). Every group can be picked, the most common one too. For a pair: the pair term picked the same way. Before, the largest odds ratio outright was picked, which favoured tiny, noisy groups. |
| DoWhy refuters | 20 repeats per refuter (was 5). The pass rules are unchanged. With 5 repeats the fake-cause average was noisy enough to fail a real link with z about 3 one time in six by chance. |
| Big enough (tightened) | The odds ratio must clear the floor (1.3 or more, or 0.77 or less) on the unseen rows and on all rows. The unseen rows are one draw of 30%, and a link that sits at the floor clears it on one draw and misses it on the next. All rows can only flatter a link, so asking for both cannot let a small link through. A link that clears one and not the other is marked "at the size floor". |
| Refits that cannot be solved | A refit whose focus term is an exact combination of other columns (for example the outlier rule removed every row of the reference group) is "could not be fitted", never a number. Spare copies among the other columns are dropped and the refit goes ahead. |
| Several rows per patient | Name the patient column (`--patient`). Every stay of a patient then stays on one side of every split (learn / unseen, the 5 random halves, and the explorer's own validation rows), and the Judge's error bars count patients, not rows. The column is never tested and never written out. A patient number that repeats when no patient column was named is called out on every output. |
| Third factors, when none are named | Chosen per finding: the 3 columns that go most closely with both the finding's column and the outcome (how closely with the column, times how closely with the outcome, on the learn rows), plus age, sex, race, site and period when they are columns. This is the v0.1 rule; the Judge had been using the explorer's three strongest drivers for every finding, which missed a third factor ranked fourth. Third factors named with `--adjust` always win. A column that goes with the finding's column almost perfectly (0.98 or more) is the same measurement, not a third factor: it is listed and not adjusted for. |
| "Everyone else" | A group finding compares the group with everyone else who has a recorded value. Rows with no value are on neither side (they are not known to be "someone else"). Left in, they made a real group look different whenever missing values followed the outcome. |
| ID columns | One rule for every part: a column is left out when every value is different (whole numbers or text), when it is text with at least half its values different, or when its name points at a person or record (ID, MRN, patient number, name, date of birth ...) and it has many different values. A number column with decimals is a measurement, never an ID. Code columns named "..._id" with few values are kept. |
| Small groups | No number is written for a group of fewer than 10 patients: no rate, no count, no model score. (Counts of events under 10 inside a larger group are still written; whether that needs suppressing too is a question for a privacy review.) |

## Decision rules (step 5; v0.2 after the review of 18 Nov 2026; the project owner to review)

The Decision layer (`engine/decision.py`) keeps the grade and sorts findings into Act, Watch or Ignore.
Act means priority for human review of an exploratory association.

| Rule | What it says |
| --- | --- |
| The one question | "How many false alarms would you accept per genuine association prioritized for review?" The answer K (default 0.2, an unverified guess) sets the Act line: q / (1 - q) on the unseen rows must be at most K. |
| What q means | A group figure: among all findings at least this strong, at most about q are false alarms. Not one finding's own chance. A missing or impossible q can never reach Act. |
| What K can change | Every grade A has q under 0.10, so it is already under 0.111 false alarms per catch. Any K above that changes nothing on any table. The report prints the exact answers at which the list would change. |
| Range | Act needs a 95% odds-ratio range on the unseen rows that excludes 1 (no effect). Otherwise Watch. |
| Pooled group | A grade A whose group is the pool of rare codes goes to Watch because the result covers several groups. |
| Detail | A grade A pair that only says how a single link on the Act list changes with a second column is a note under that item, not an item of its own. |
| One measurement | Two grade A findings whose columns are the same measurement (the Judge found they go together almost perfectly, for example hours and days of one stay) take one Act place: the stronger keeps it, the other is shown with it. |
| Cap | Removed on 19 Nov 2026 (see below). Was: at most 3 Act items. Order, still used: items already on Act last run first, then the size we can be sure of (the end of the unseen-row range nearest 1, furthest from 1 first). If a cap is set with `--cap N`, the rest wait on Watch. |
| Watch | Grade B; grade A stopped by one of the rules above; grade ? that went the right way on too few rows. |
| Ignore | Grade C; grade ? with too little data (shown apart from "failed"); every shuffled column. |
| Alarm | A shuffled column at grade A or B raises an alarm on every output. At grade A the command exits with an error. |
| Watch until it repeats | With last run's decisions (a run on newer data; the same run twice is refused): a Watch item moves up only when it comes back as A; anything that comes back C or flips direction drops to Ignore. |
| Guarantee line | "Of the m findings at least as strong as the weakest Act item, expect at most about m x q to be a chance link." The sum of the q-values of hand-picked items is not printed: it is not a valid count. |

## v0.4 rule changes (approved by the project owner, 18 Nov 2026)

| Change | Rule |
| --- | --- |
| Size of a number column | "Big enough" compares the top quarter with the bottom quarter (cut-offs from the learn rows; when most rows share one value, that value against everything above it). The odds ratio must be 1.3 or more, or 0.77 or less, on the unseen rows and on all rows. It replaces "per standard deviation" for this one check, which a count that is 0 for most patients could never pass. The other checks still use the per-standard-deviation model. The Decision layer ranks and range-checks number columns on the same top-against-bottom measure. |
| Which pairs are looked at | The explorer looks for pairs only among its 10 strongest drivers (45 pairs), plus pairs named on purpose. Every pair looked at still counts as a test, kept or not. Before, all pairs of all columns were looked at (861 for 42 columns), and the 846 dropped ones counted as tests with p = 1, which made real small links fail the many-tests step. |

## v0.5 rule change (approved by the project owner, 19 Nov 2026)

| Change | Rule |
| --- | --- |
| No limit on the Act list | Every finding that passes all the Act rules (grade A, one clear group, a 95% range on the unseen rows that excludes 1, under the Act line, not a detail or a second measurement of another item) goes on Act, strongest first (the size we can be sure of). Before, only the first 3 did and the rest waited on Watch "over the cap"; on Diabetes 130 that held back three grade A items. `--cap N` still sets a limit when one is wanted; the default is no limit. |

## Rule changes of 19 Nov 2026 (last pass before the paper, plan approved by the project owner on 19 Nov 2026)

| Change | Rule |
| --- | --- |
| Control chart | The limits and the run length now grow with the number of points on the chart, so that a steady chart shows a point outside the limits about 1 time in 100 whatever its length (it was 3 standard deviations and a run of 8 for every chart). 12 points: 3.34 sd, run of 9. 24 points: 3.53, run of 10. 60 points: 3.76, run of 11. Measured on 400 made-up monthly series (`tests/hidden_kit/chart_kit.py`): steady series called "real change" 40 to 5 of 200; steps found 98 to 92 of 100; slow rises 99 to 93 of 100. |
| Size on small or rare-outcome tables | For a number column, "big enough" compares the top quarter with the bottom quarter. When one of those quarters holds fewer than 10 patients with the outcome (or fewer than 10 without), on the unseen rows or on all rows, the top half is compared with the bottom half instead. Halves are the milder contrast, so the size floor is not loosened. Only if halves fail too is the size "could not be measured". Accepted by the project owner on 19 Nov after seeing what moved: 5 findings B to A on three small or rare-outcome open sets (age three times, albumin, time since symptoms); nothing else moved; attack kit 0 of 17. |
| Steady across splits | The one-command pipeline runs the same table on 5 other splits (other unseen rows, other model seeds). An item stays on Act only if it is on Act in at least 4 of those 5; otherwise it waits on Watch with the reason "not steady". Each Act item on the brief says in how many of the 5 it held. `--steady 0` switches it off; `engine/decision.py --steadiness FILE` applies a saved result. Accepted by the project owner on 19 Nov after seeing what moved on the 8 open datasets: items on Act 44 to 32; of those 32, 30 are on Act in at least 4 of 5 further splits that the check itself did not use; shuffled columns at A or B on those splits 0 of 120. Cost: about six times the run time. |

## Optional planned randomized comparisons

Supply the published allocation protocol with `--trial-design` in the Judge or the full pipeline. The JSON describes the source, pretreatment columns, and active and control codes for each randomized factor. [International Stroke Trial example](../datasets/ist-trial-design.json)

The Judge fits each declared active arm against its concurrent control, with adjustment for the declared baseline columns and the other allocated factors. Every planned contrast enters one Holm correction at 0.05, including contrasts with insufficient data. A supported comparison also requires the same direction in both partitions and a fitted model with adequate events in each arm. The reported odds ratio and p-value use the full sample for that comparison.

Grade B marks supported planned comparisons. The Decision layer puts them on Watch pending independent replication. Other columns use exploratory grading. The randomized comparison report gives the control code, adjusted odds ratio, and Holm-adjusted p-value for every planned arm.

## Rule changes of 21 Nov 2026 (decided by the project owner on 21 Nov; written before any result)

**This section was written and committed before any result of these changes was seen.** The weights and the
shapes below are fixed here and are not to be tuned on any development result.

### A number column can have one of three shapes (decision 1)

Before, a number column was judged only as a straight line on its scaled values. A U-shaped driver (low and
high both dangerous) has no straight-line slope, and a heavy-tailed driver with unit slips can lose its slope to
a few huge values. Both were missed by every check.

- **Shapes.** For each number column the Judge considers three focus terms, all built from the learn rows only:
  - *line*: the scaled value, as before;
  - *rank*: the value's rank among the learn rows, from 0 to 1, minus one half (robust to unit slips and heavy tails);
  - *bent*: 1 for values outside the middle half of the learn rows (at or below the lower quarter, or at or above the
    upper quarter), 0 inside it. Only offered when the middle half and the outer quarters each hold at least 100
    learn rows and 10 learn rows with and without the outcome, and the quarters differ.
- **Which shape.** On the learn rows, each available shape gets its usual likelihood-ratio p. The shape with the
  smallest weighted p is chosen, and every later check (unseen rows, size, third factor, analysis choices, random
  splits, DoWhy) tests that shape's term.
- **Many tests.** Picking the best of several shapes on the same rows is itself a search, so the column's p for
  the many-tests correction is the weighted Bonferroni p: the smallest of p_line / 0.8, p_rank / 0.1 and
  p_bent / 0.1, over the shapes offered (capped at 1). The weights are fixed here. A column that offers only the
  line keeps its plain p.
- **Size.** *line* and *rank*: top quarter against bottom quarter, as before (with the halves fallback). *bent*:
  outside the middle half against inside it, measured on the unseen rows. The 1.3 (or 0.77) floor is unchanged.
- **Reports.** The finding records its shape. For *bent* the rates are "values outside L to H" against "values
  from L to H". The adjusted odds ratio is labelled per standard deviation (*line*), from the lowest to the
  highest value by rank (*rank*), or outside against inside the middle half (*bent*).

### Small event counts in the control chart (decision 4)

A monthly point with 1 to 9 patients with the outcome, or 1 to 9 without it, no longer shows its count or its
rate in any output: the count is written as "fewer than 10", the rate is left out, and the point is marked
`suppressed`. The alarm rules still use the true counts. The point is drawn as a gap on the chart.

### Change of 22 Nov 2026 (decided by the project owner on 22 Nov): the rank shape is removed

**This change was chosen after a development result was seen**, and is recorded as such. With the three shapes of
21 Nov, two in-house attacks reopened (`missing_written_as_minus_1`, `missing_written_as_999`): the borrowed column
`num_meds`, judged by rank, cleared the third-factor check and reached Act at grade A. Adjusting with flexible
covariate terms did not close them. With line and bent only, all 17 counted attacks stayed closed, and the two
fault-table drivers the change was made for (U-shaped potassium, heavy-tailed ferritin) both reached Act as bent.

- **Shapes.** A number column is judged as a *line* or *bent* only. *Rank* is removed.
- **Many tests.** The weighted Bonferroni p is the smallest of p_line / 0.8 and p_bent / 0.1 over the shapes offered
  (capped at 1). The weights are those written on 21 Nov, unchanged. Their sum is below 1, which keeps the correction valid.
- Everything else of the 21 Nov section (bent definition, size measure, reports) is unchanged.

### Change of 22 Nov 2026: fix 9 (exact binomial chart limits) is superseded by Week 2's chart rule

Decided in advance in the checkpoint (21 Nov, "Merging the nine 1.0 fixes"): if the chart margins slipped with fix 9,
Week 2's rule would stay. On the development suite of 800 series, fix 9 at Week 2's alarm chance flagged 11 steady
series against 10 before. That missed the locked false-alarm margin over EWMA (21/800) by 0.07 points. The two other
eight-seed suites still passed. Week 2's limits (adaptive isolated-point limit with a half-strength skew correction)
are kept, and `exact_limits` stays available. **Known limit:** small monthly counts can still raise a false alarm. A
steady chart of 60 patients a month with one month at 16 of 60 is flagged. The test
`test_small_monthly_counts_do_not_over_alarm` records this as a strict expected failure.
