# Prespecified targets for the archive benchmark

Written on 19 Nov 2026, before any run of this pass. A bar that is missed is reported as missed. It is not moved.

## Original evaluation plan

The plan was to develop and judge fixes on the 8 unlocked open datasets, Diabetes 130, and the attack kit.
The 4 locked datasets and 4 new open datasets were reserved for the evaluation. Four of those eight had
already been inspected before the original evaluation. See the [verified rerun](verified-results.md).

## Bars

| Check | Bar |
|---|---|
| Attack kit (ours, 17 counted tables) | 0 with a wrong item on Act |
| Fake columns, like-for-like (the same shuffled columns given to every method) | TGX: at most 1 in 200 at grade A or B |
| Act items steady on the hold-out sets | at least 90% hold in 4 of 5 other splits |
| Control chart, made-up series (`tests/hidden_kit/chart_kit.py`) | at most 10 false alarms in 200 steady series; at least 90 of 100 steps and 90 of 100 slow rises found |
| Planted drivers on real tables | strong drivers found at least 90% of the time; of the items on Act, at least 95% are true drivers |
| Hold-out sets | all 8 run to the end; 0 shuffled columns at A or B; answer keys 0 Fail |
| Trick tables written by an agent that has not seen the engine | report the result for every table that puts a wrong item on Act |

## What counts as a strong, medium and weak planted driver

Fixed here, before the planting code is written: the odds ratio between the top and the bottom quarter of a
number column, or between a group and the rest. Strong 2.0, medium 1.5, weak 1.2. "None" is a column with no
effect on the simulated outcome.
