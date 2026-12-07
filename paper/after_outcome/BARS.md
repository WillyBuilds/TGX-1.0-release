# After-outcome guard: the pass lines (written 22 Nov 2026, before any run of the guard)

Background: the Clean go/no-go test (`paper/clean_gonogo/`, verdict No-go) showed that TGX already runs raw
tables, and that the gap between a raw table and a hand-prepared one is columns recorded after the outcome
reaching the Act list. The project owner chose on 22 Nov 2026 to spend 1 to 2 days on a guard for that, then the paper.

The guard: `engine/after_outcome.py`, switched on with `pipeline.py --guard-after`, off by default. Its rules
and thresholds are fixed in that file at the commit that adds this page and are not tuned after a result.

## Test

Applied to the finished arm R runs of the go/no-go test (raw tables, 8 development sets, `--steady 0`): the
guard's flags are computed on each raw table and applied to that run's decisions, exactly as the pipeline does
before writing them. Answer key: `paper/after_outcome/key.py` (which raw columns were recorded after the
outcome), also fixed before any run.

| Check | Pass line |
|---|---|
| G1 Catches after-outcome items | Of the R Act items with a column the key marks "after", at least 80% leave Act |
| G2 Keeps real items | Of the R Act items that match one of P's Act items (by column), at most 2 leave Act |
| G3 Off means identical | With the guard off the pipeline is unchanged: quick test suite passes, and a re-run of Diabetes 130 with `TGX_FULL=1` matches the committed results |

Also reported, without a pass line: how many columns the guard flags, and how many of those the key marks
"after" (flag precision), per table.

## Limits, said before the run

- The guard and the key were written by the same person on the same 8 tables, after seeing which columns
  reached Act in the go/no-go test. The name cues were chosen knowing those columns. So G1 is optimistic. A fair
  check needs tables the guard has never seen.
- 14 or so items is a small count.

## Note added after the result (22 Nov 2026)

The project owner chose to remove the filter from the engine: with G1 at 6 of 14 it was not worth keeping. The code moved
to `paper/after_outcome/filter_v0.py`, used only by `evaluate.py`, so the result above can still be re-run. The
engine keeps one plain option instead, `--known-at-start a,b,c` (`engine/known_at_start.py`): the user names
the columns recorded at the start, and a finding about any other column moves from Act to Watch. Without the
option nothing changes (quick tests and the Diabetes 130 full run match the committed results).
