# The pass bars: met or missed (TGX 1.0, with the fixes of 20 Nov 2026)

> Earlier development results. For the verified 23 Nov 2026 figures, see the [archive benchmark](verified-results.md).

The bars are in `paper/bars.md`, written on 19 Nov 2026 before any run of the last pass. They were not moved.
A missed bar is reported as missed.

Every result below was made after the nine fixes of 20 Nov 2026 (`docs/grading-rules.md`, "The nine fixes of
20 Nov 2026"), which were written down before any of these runs. The column "Before the fixes" gives the result
of the state frozen on 19 Nov (commit `5037249`), so that a reader can see what the fixes changed. The hold-out
sets were therefore run twice: once on 19 Nov and once after the fixes.

| Check | Bar | Result (1.0) | 95% interval | Before the fixes | Verdict | Where |
|---|---|---|---|---|---|---|
| Attack kit (ours, 17 counted tables) | 0 with a wrong item on Act | 0 of 17 | 0% to 18% | 0 of 17 | Met | `reports/paper/evidence.md` |
| Fake columns, like-for-like | TGX at most 1 in 200 at A or B | 0 of 225 (p < 0.05: 10; corrected: 3) | 0% to 2% | 0 of 225 | Met | `reports/paper/evidence.md`, section 4 |
| Control chart, steady series | at most 10 false alarms in 200 | 4 of 200 | 1% to 5% | 5 of 200 | Met | `reports/scorecard/chart_kit.md` |
| Control chart, planted changes | at least 90 of 100 steps and 90 of 100 slow rises | 92 and 91 | 85% to 96% and 84% to 95% | 92 and 93 | Met | `reports/scorecard/chart_kit.md` |
| Planted drivers, strong ones found | at least 90% | 78% at grade A or B (25 of 32); 72% on Act (23 of 32) | 61% to 89% | 25 of 32 | **Missed** | `reports/paper/planted.md` |
| Planted drivers, Act items that are true | at least 95% | 98% (41 of 42) | 88% to 100% | 41 of 42 | Met | `reports/paper/planted.md` |
| Hold-out sets all run to the end | 8 of 8 | 8 of 8; number check Pass on 8 | | 8 of 8 | Met | `reports/scorecard/scorecard.md` |
| Hold-out sets, shuffled columns at A or B | 0 | 0 of 24 on the usual split, 0 of 120 on five further splits | 0% to 3% | 0 of 144 | Met | `reports/scorecard/scorecard.md` |
| Hold-out sets, answer keys | 0 Fail | 3 Pass, 1 Partial, 0 Fail (2 of the 8 sets have a key) | | the same | Met | `reports/scorecard/scorecard.md` |
| Hold-out sets, Act items steady | at least 90% on Act in 4 of 5 further splits | 27 of 32 (84%) | 68% to 93% | 27 of 33 (82%), counted by column only | **Missed** | `reports/scorecard/scorecard.md` |
| Trick tables by an agent that never saw the engine | reported whatever the result | a wrong column on Act on 8 of 15 tables (p < 0.05: 11; corrected: 11; top 3 by the model: 10) | 30% to 75% | 9 of 15 | Reported | `reports/paper/outside_tricks.md` |

The 95% interval (Wilson, as in `paper/outside_check.py`) says how far the true share could be from the count
seen. With 15 to 42 cases the intervals are wide: a bar that is met is met by the count, not with certainty.
For example 41 of 42 true Act items is compatible with a true share anywhere from 88% to 100%.

## What the fixes changed

Most results did not move. The attack kit, the like-for-like fake columns, the answer keys and the Act list of
Diabetes 130 are the same. Over the 16 open sets there are still 65 Act items, but on 4 sets the list changed:
two items left (Lucerne, "care after discharge"; the Singapore surgery set, red cell width above 15.7) and two
joined (the Norwegian emergency set, a main-condition chapter; the heart attack set, a medicine group). What moved:

- Steadiness is now counted for the same group in the same direction (fix 3). On the Lucerne set the item
  "care after discharge", which had been counted as held although other splits picked another group, left the
  Act list. Hold-out: 27 of 32 steady (was 27 of 33).
- On the planted drivers, TGX grade A or B trusts 1 of 404 no-effect columns (was 2).
- On the 15 trick tables, the table with patient numbers typed four ways no longer puts a wrong column on Act
  (8 of 15, was 9). That table's earlier result was known when the fixes were made. The fixes came from a code
  review, not from this table, but the improvement is not a blind result.
- Grades over the 16 open sets: A 93, B 89, C 437, needs more data 184 (was 96, 87, 446, 174), shuffled
  columns not counted.

## The two missed bars

**Strong planted drivers: 78%, bar 90%.** On 16 real tables with a simulated outcome, TGX graded 25 of 32 strong
drivers A or B. Plain significance testing found 31 of 32, and trusted one no-effect column in five; TGX
trusted 1 of 404. On the smallest table (1,700 rows) TGX found 1 of 12 planted drivers.

**Steady Act items on the hold-out sets: 84%, bar 90%.** On the 8 development sets, 31 of 33 Act items held
(94%). On the 8 hold-out sets, 27 of 32 held (17 of 21 on the four that had already been run before the freeze
of 19 Nov, 10 of 11 on the four that had never been run before it). The five that did not: a pair and two
vital signs in the intensive care set (3, 3 and 2 of 5), site in the Chinese cohort (2 of 5) and waist in the
survey (2 of 5). All five had passed the built-in check on five other splits and then failed on five further
ones: the built-in check lowers the share of unsteady Act items, it does not remove them.

## The outside trick tables

Our own attack kit says 0 of 17. Tables written by someone who was told only what TGX claims say 8 of 15.
What put a wrong column on Act: a site-by-year pattern, selection into the table, a time trend hidden in a
text date, hospital-level facts copied onto stays, columns recorded after the outcome, a rate computed from the
outcome, an outcome defined from the column, and detection bias.
What did not: counts that follow from dying early, very sparse codes, labs filled in upstream, and (after the
fixes) a patient number typed four ways.
Three "obvious driver" tables: TGX missed a driver on the log scale with extreme values and a U-shaped driver
(both graded C). It found the driver that exists only as a pair, and put that pair on Act.
No table crashed the engine, and no shuffled column reached A or B (0 of 45).

## What this development run measured

Supported: chance findings are kept out (0 of 225 like-for-like; 0 of 144 on the hold-out sets); what TGX puts on
Act in a table with known truth is almost always a true driver (98%); it agrees with the papers checked
(22 Pass, 2 Partial, 0 Fail over the 9 open sets that have an answer key: 9 of the 22 are counts or rates found
again, 13 are links or null results; the Diabetes 130 key, run again after the fixes, is unchanged); the control
chart is quiet on steady series.

Not supported: that TGX finds every strong driver (it misses about one in five); that its Act list is steady on
a new table (about five in six items are); that it protects against flaws in how a table was collected or
built (on tables made to have such flaws by an outsider it does little better than significance testing).

Not measured in this pass: any table from a real department; any clinician's judgement of an Act list.
