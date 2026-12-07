# The outside check: how often does each grade repeat?

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `paper/outside_check.py` on TGX 1.0 (first run on 18 Nov; run again with the rules untouched). The rules below were written and committed before any result was seen. Totals only.

## What was done

The engine graded each table using only the earlier patients (or only some of the sites). Then every finding, whatever its grade, was measured on the later patients (or the other sites), which the engine never saw. "Repeats" means: same direction, and one-sided p < 0.05 on those outside rows.

## Result, all runs together

Share that repeats on the outside rows (count, %, 95% interval).

| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |
|---|---|---|---|---|---|
| Grade A | 36 | 34 | 34 of 34 (100%, 90 to 100) | **32 of 34 (94%, 81 to 98)** | 31 of 34 (91%, 77 to 97) |
| Grade B | 23 | 22 | 21 of 22 (95%, 78 to 99) | **19 of 22 (86%, 67 to 95)** | 18 of 22 (82%, 61 to 93) |
| Grade C | 166 | 150 | 119 of 150 (79%, 72 to 85) | **73 of 150 (49%, 41 to 57)** | 49 of 150 (33%, 26 to 41) |
| Grade ? | 9 | 2 | 2 of 2 (100%, 34 to 100) | **1 of 2 (50%, 9 to 91)** | 0 of 2 (0%, 0 to 66) |

By decision:

| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |
|---|---|---|---|---|---|
| Act | 34 | 33 | 33 of 33 (100%, 90 to 100) | **32 of 33 (97%, 85 to 99)** | 31 of 33 (94%, 80 to 98) |
| Watch | 27 | 25 | 24 of 25 (96%, 80 to 99) | **20 of 25 (80%, 61 to 91)** | 18 of 25 (72%, 52 to 86) |
| Ignore | 173 | 150 | 119 of 150 (79%, 72 to 85) | **73 of 150 (49%, 41 to 57)** | 49 of 150 (33%, 26 to 41) |

For comparison, what a usual analysis would have trusted on the same inside rows:

| | Findings | Tested | Same direction | **Repeats** | Repeats and is big enough |
|---|---|---|---|---|---|
| p < 0.05 | 165 | 149 | 138 of 149 (93%, 87 to 96) | **115 of 149 (77%, 70 to 83)** | 94 of 149 (63%, 55 to 70) |
| corrected p (q < 0.05) | 147 | 135 | 124 of 135 (92%, 86 to 95) | **108 of 135 (80%, 72 to 86)** | 90 of 135 (67%, 58 to 74) |
| explorer's top 3 | 18 | 15 | 15 of 15 (100%, 80 to 100) | **14 of 15 (93%, 70 to 99)** | 14 of 15 (93%, 70 to 99) |
| every finding | 234 | 208 | 176 of 208 (85%, 79 to 89) | **125 of 208 (60%, 53 to 67)** | 98 of 208 (47%, 40 to 54) |

## How to read this

- The grades were fixed before the outside rows were opened, so this is a measured promise, not a score the engine gave itself.
- The counts are small (see the intervals). Grade A against grade C is a clear gap. Grade A against "corrected p" and against the explorer's top 3 is not: their intervals overlap.
- Repeating is not the whole job of a grade. A grade C finding can repeat and still be explained by a third factor; that is tested by the attack tables in `evidence.md`, not here.
- ist is used twice (time and country), so its findings are counted in two runs.
- Note added on 19 Nov 2026, after the run: the Act list here is that of a single run on the inside rows. The re-runs on five other splits that the one-command pipeline adds are not applied.
- Note added on 19 Nov 2026: china_diabetes is one of the hold-out datasets and is used here as well. The tracheostomy dataset also has a site column. It was added to the catalogue after these rules were written and after the first run, so it is not part of this check.

## Later patients against other sites

| Split | Grade A | Grade B | Grade C | Act | p < 0.05 |
|---|---|---|---|---|---|
| Later patients (3 runs) | 16 of 17 (94%, 73 to 99) | 10 of 11 (91%, 62 to 98) | 45 of 94 (48%, 38 to 58) | 16 of 17 (94%, 73 to 99) | 65 of 81 (80%, 70 to 87) |
| Other sites (3 runs) | 16 of 17 (94%, 73 to 99) | 9 of 11 (82%, 52 to 95) | 28 of 56 (50%, 37 to 63) | 16 of 16 (100%, 81 to 100) | 50 of 68 (74%, 62 to 83) |

## Each run

| Run | Inside | Outside | Rows inside / outside | Outcome inside / outside | Grade A | Grade B | Grade C | Act |
|---|---|---|---|---|---|---|---|---|
| ist (time) | 1991-01-01 to 1995-07-01 | 1995-08-01 to 1996-05-01 | 13,735 / 5,700 | 9.3% / 8.8% | 6 of 6 (100%, 61 to 100) | 5 of 5 (100%, 57 to 100) | 10 of 22 (45%, 27 to 65) | 6 of 6 (100%, 61 to 100) |
| crash2 (time) | 2005-05-19 to 2009-01-01 | 2009-01-02 to 2010-01-23 | 14,159 / 6,048 | 15.6% / 14.6% | 4 of 5 (80%, 38 to 96) | 2 of 2 (100%, 34 to 100) | 9 of 19 (47%, 27 to 68) | 4 of 5 (80%, 38 to 96) |
| rhc (time) | 1989-06-11 to 1992-12-06 | 1992-12-07 to 1994-01-23 | 4,016 / 1,719 | 34.5% / 31.1% | 6 of 6 (100%, 61 to 100) | 3 of 4 (75%, 30 to 95) | 26 of 53 (49%, 36 to 62) | 6 of 6 (100%, 61 to 100) |
| ist (site) | 19 of 36 sites | 17 sites | 13,628 / 5,807 | 9.9% / 7.4% | 7 of 7 (100%, 65 to 100) | 4 of 6 (67%, 30 to 90) | 7 of 23 (30%, 16 to 51) | 7 of 7 (100%, 65 to 100) |
| china_diabetes (site) | 10 of 15 sites | 5 sites | 153,962 / 57,871 | 2.1% / 1.7% | 5 of 5 (100%, 57 to 100) | 4 of 4 (100%, 51 to 100) | 18 of 20 (90%, 70 to 97) | 5 of 5 (100%, 57 to 100) |
| maternity_ke_ug (site) | 19 of 23 sites | 4 sites | 34,636 / 14,006 | 4.2% / 4.6% | 4 of 5 (80%, 38 to 96) | 1 of 1 (100%, 21 to 100) | 3 of 13 (23%, 8 to 50) | 4 of 4 (100%, 51 to 100) |

## Grade A and Act findings that did not repeat

- crash2_time: `rr` (grade A, Act): odds ratio 1.258 inside, 1.035 outside, one-sided p 0.165, same direction.
- maternity_ke_ug_site: `mother_age` (grade A, Watch): odds ratio 1.56 inside, 1.162 outside, one-sided p 0.156, same direction.

## What could not be tested

- 13: about the split column itself
- 6: the engine named no direction (not enough data)
- 3: too few outside rows in the group
- 2: a group pooled from rare values
- 2: too few outside rows in the pair cell

Shuffled (fake) columns, left out of every count above, by the grade the Judge gave them on the inside rows: C: 18.

## The rules (written before any result)

```
THE RULES, WRITTEN BEFORE ANY RESULT WAS SEEN (19 Nov 2026). They are not to be changed after a run.

1. The tables. Every open set of datasets/open_sets.py that has a real date, or a real site, is used:
     time: ist (month of randomisation), crash2 (date of randomisation), rhc (date of admission)
     site: ist (country), china_diabetes (site), maternity_ke_ug (facility)
   icu2012 is left out: its sets a and b are a random cut of the same hospitals, not another place.
   The other sets have no date and no site.

2. The split.
     time: the rows are put in date order. The inside rows are the earliest 70%; every row with the same date as
           the last of them goes inside too, so no date sits on both sides. The outside rows are all later rows.
     site: the sites are put in name order, shuffled once with seed 7, and added to the inside one by one until
           the inside holds at least 70% of the rows. The outside rows are every other site.

3. The grades are fixed first. The whole engine (explorer, Judge, Decision) runs on the inside rows only, with
   the same call the scorecard uses. Its grades and its Act / Watch / Ignore list are saved before the outside
   rows are opened. Each side is cleaned on its own by the engine's cleaning (engine/common.py).

4. The outside test, the same for every finding whatever its grade. The link is measured on the outside rows
   with the Judge's own plain measurement (no adjustment): for a group, that group against everyone else with a
   value; for a number column, the column itself; for a pair, the pair term the Judge named. The group, the pair
   term and the direction are the ones fixed on the inside rows.
     "same direction"  the link points the same way on the outside rows.
     "REPEATS"         same direction, and one-sided p < 0.05 on the outside rows. THIS IS THE MAIN RESULT.
     "repeats and is big enough"  repeats, and the odds ratio on the outside rows is 1.3 or more (or 0.77 or
                       less), measured the way the Judge measures size: top quarter against bottom quarter for a
                       number column (cut-offs from the inside rows), the group or the pair term otherwise.

5. What cannot be tested is counted apart, never as a failure and never as a success:
     - a finding the engine graded without naming a direction (grade ?, "not enough data");
     - a finding about the split column itself (the date, or the site), and for a site split any group that
       does not exist outside;
     - a group the engine pooled from rare values ("other (rare)"): it is not one nameable group;
     - a group or pair cell with fewer than 10 patients with the outcome, or fewer than 10 without, on the
       outside rows;
     - a model that cannot be fitted on the outside rows.
   The shuffled (fake) columns the Judge adds are not real findings: they are left out and counted apart.

6. The result is the share that repeats, per grade (A, B, C) and per decision (Act, Watch, Ignore), over all runs
   together and per run, with a 95% Wilson interval. For comparison, the same share for what a usual analysis
   would have trusted on the inside rows: p < 0.05, corrected p (q < 0.05), and the explorer's top 3.

7. Whatever the rates are, they are reported.

Known limits, also written first. ist is used twice (time and country), so its findings are not independent
across those two runs. A repeat on later patients of the same trial or other sites of the same study is weaker
than a repeat in another hospital system. A link that repeats is still a link, not a proven cause. A grade C
finding can repeat (many are real but small, or explained by a third factor): the grades are about trust for a
decision, not only about repeating. Totals only: no row is written.
```
