# Clean go/no-go test: the pass lines (written 22 Nov 2026, before any run)

The project owner asked on 22 Nov 2026 to test whether a cleaning step adds anything to TGX before building one. This file
fixes the test and its pass lines before the first run. Nothing below may change after a result is seen. A
change would be written as a new dated section, and the result reported against the lines here.

The engine is not changed. "Clean v0" is a throwaway, one-day cleaning step kept in this folder
(`paper/clean_gonogo/clean_v0.py`). Its rules are fixed in that file at the commit that adds this page, and
are not tuned after any result.

## Tables

The 8 development tables of `datasets/open_sets.py` (`locked=False`): ist, crash2, rhc, ed_electrolytes,
maternity_ke_ug, cares_surgery, danish_acute, mi_complications. The 8 hold-out tables are not used.

## The arms

- **P, prepared.** Today's table from `open_sets.build` (the hand-written prepare step).
- **R, raw.** The official download as shipped, with only these steps, which a user would also have to do:
  read the file, keep the rows the study is about (the same row filter as the prepare step), make the 0/1
  outcome, and drop the column(s) the outcome is computed from. The patient column is named where a patient can
  have several rows (ed_electrolytes). Nothing else: no column choice, no renaming, no recoding.
- **C, raw plus Clean v0.** The R table with Clean v0 in front.
- **D, planted dirt.** The P tables of the first 4 development sets in catalogue order (ist, crash2, rhc,
  ed_electrolytes), with dirt added by `plant_dirt` (seed 7, fixed below), run without (D0) and with (D1)
  Clean v0.

Every run is the one-command pipeline with `--steady 0` (no re-runs on other splits, for speed) and the same
`--group` as the catalogue for P (the group column is given only where it exists under the same name). The
existing small cleaning step inside the engine (`common.clean`) runs in every arm, as it always does.

The dirt of arm D, per table: in every text column, 10% of rows get a spelling variant of their own value
(upper case, lower case, or a trailing space, chosen at random); in the first two number columns with more
than 10 values, 3% of rows get 999; in a column named age (any case), 1% of rows get a value between 150 and
300; and 3% of rows are copied once.

## Matching findings across arms

Raw and prepared tables name columns differently. A fixed map in `raw_sets.py` (raw name to prepared name),
written before any run, translates names. Two Act items match when they are about the same column, or the
same pair of columns, after the map. Groups inside a column are not compared (raw and prepared code them
differently).

## The questions and their pass lines

| Question | Pass line |
|---|---|
| Q1 Does it run? | C runs to a brief (pipeline ends, number check Pass) on at least 6 of 8 tables, and on at least 2 more tables than R |
| Q2 Same answer as the hand prep? | Over the tables where both P and C ran: C has at least 80% of P's Act items (by column, as above), and no table has more than 1 C Act item whose column is not on P's Act or Watch list |
| Q3 Does it fix dirt? | Over the 4 D tables: D1 keeps at least 90% of P's Act items, at least 10 points more than D0, and D1 has 0 findings at grade A or B about a planted spelling variant or a planted value |
| Q4 Does it hurt the repeat rate? | Outside check (rules of `paper/outside_check.py`) on ist time, crash2 time, rhc time, ist site, maternity_ke_ug site: grade A repeat rate of C within 5 points of P and not below 80%. Counts are small: this tests "no harm", not "better" |
| Guards | 0 shuffled columns at grade A or B in any run |

## Verdict

- **Go**: Q1, Q2, Q3, Q4 and the guards all pass.
- **Partial**: Q1 and Q2 pass, Q3 fails, Q4 and the guards pass.
- **No-go**: anything else. In particular when C is no better than R on Q1 (fewer than 2 more tables), when C
  does harm (Q4 or a guard fails), or when C does not reproduce the hand-prepared answer (Q2).

A no-go means this one-day Clean v0 did not add value on these tables. It does not show that cleaning can never
help.

## Notes added after the run (22 Nov 2026)

- No pass line was changed.
- Scoring bug fixed before the verdict was read out: the check for planted values at grade A or B split a pair
  finding on " & " instead of " x ", so it read pair findings wrongly and counted 3 false hits. After the fix:
  0. Q3 fails either way.
- Q4 (outside check) was stopped after 1 of 15 runs (P, ist time: grade A 6 of 6 repeat). The verdict was
  already No-go on Q1, Q2 and Q3, and Q4 could not change it. Each run took about 22 minutes. Q4 is reported as
  "not done", not as Fail.
