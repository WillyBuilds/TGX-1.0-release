# Planted drivers: what TGX finds and misses when the truth is known

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made by `python paper/planted.py`. 16 tables: 8 open real datasets (not the locked ones), each planted 2 times. Real columns and real links between them; the outcome is simulated from six columns (two strong, two medium, two weak) and from nothing else.
Strength = odds ratio between the top and bottom quarter of a number column, or a group and the rest: strong 2.0, medium 1.5, weak 1.2.

| Method | Strong found | Medium found | Weak found | No-effect columns trusted | Trusted items that involve a true driver |
|---|---|---|---|---|---|
| p < 0.05 | 31 of 32 (97%) | 28 of 32 (88%) | 23 of 32 (72%) | 82 of 404 (20%) | 82 of 164 (50%) |
| corrected | 30 of 32 (94%) | 26 of 32 (81%) | 20 of 32 (62%) | 56 of 404 (14%) | 76 of 132 (58%) |
| top 3 by the model | 26 of 32 (81%) | 16 of 32 (50%) | 3 of 32 (9%) | 3 of 404 (1%) | 45 of 48 (94%) |
| TGX grade A or B | 25 of 32 (78%) | 21 of 32 (66%) | 8 of 32 (25%) | 1 of 404 (0%) | 56 of 57 (98%) |
| TGX Act list | 23 of 32 (72%) | 17 of 32 (53%) | 1 of 32 (3%) | 1 of 404 (0%) | 41 of 42 (98%) |

"Found" = the column itself is trusted (flagged, grade A or B, or on Act). A no-effect column can still show a real link to the outcome, because it goes together with a true driver in the real data; trusting it is the error a third-factor check is meant to stop.
Shuffled columns at grade A or B in these runs: 0 of 48.

## Each table

| Table | Rows | Strong | Medium | Weak | Act items with no true driver |
|---|---|---|---|---|---|
| cares_surgery #1 | 90,785 | A*, B | A*, A* | B, B | 0 |
| cares_surgery #2 | 90,785 | A*, A* | A*, A* | C, C | 0 |
| crash2 #1 | 20,207 | A*, A* | B, A* | B, C | 0 |
| crash2 #2 | 20,207 | A*, C | C, A* | C, B | 0 |
| danish_acute #1 | 6,249 | C, A* | C, A* | C, C | 0 |
| danish_acute #2 | 6,249 | A*, A* | A*, C | C, C | 0 |
| ed_electrolytes #1 | 62,991 | C, A* | B, A* | C, C | 0 |
| ed_electrolytes #2 | 62,991 | A*, C | A*, C | C, A* | 0 |
| ist #1 | 19,435 | A*, A* | C, A* | C, B | 0 |
| ist #2 | 19,435 | A*, A* | B, A* | C, C | 0 |
| maternity_ke_ug #1 | 48,642 | A*, A* | A*, A* | C, B | 0 |
| maternity_ke_ug #2 | 48,642 | A*, A* | A*, A* | C, C | 0 |
| mi_complications #1 | 1,700 | ?, A* | C, C | C, C | 0 |
| mi_complications #2 | 1,700 | C, C | C, C | C, C | 0 |
| rhc #1 | 5,735 | A*, A* | A*, ? | C, B | 0 |
| rhc #2 | 5,735 | A, A* | A, C | C, C | 1 |

Grades of the two planted drivers of each strength; * = on the Act list.
Limits: the outcome follows a plain logistic model with no pairs; one usual split per table; the Act list is that of a single run, without the re-runs on other splits.
