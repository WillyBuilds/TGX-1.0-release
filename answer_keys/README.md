# Real answer keys

Ways to check TGX against answers that are already known, using real data only.
The made-up tables with planted truths are separate, in `tests/hidden_kit/`.

Status (19 Nov 2026): the current re-run of the Diabetes 130 key is `reports/judge/diabetes130/answer_key.md`
(9 Pass, 1 Partial). The keys of the other open datasets are checked on the scorecard,
`reports/scorecard/scorecard.md`.

| Key | What it checks | Status |
|---|---|---|
| `diabetes130_strack2014.md` | Findings published by the people who built the Diabetes 130 data. `check_strack2014.py` checks the paper's counts and rates on the raw file. `check_judge_strack2014.py` checks the Judge's grades and writes the re-run named above | K1, K2, K4, K5, K6, K7 Pass. K3 Partial: the link is there on all rows, but after correcting for the 83 tests of the run the Judge grades it C (q = 0.067, needs below 0.05) |
| `open_sets.py` | What the papers behind 9 of the 16 open datasets found, written down as checks. `engine/scorecard.py` runs them | 22 Pass, 2 Partial, 0 Fail. 7 datasets have no key yet: that means "not checked", not a pass |
| Shuffled-column controls | Shuffle one column so any link is broken; TGX must never give it grade A | Built into every run of the Judge: 3 per run; all 3 graded C on Diabetes 130 |

DiscoveryBench and BLADE (public benchmarks of data-analysis questions with known answers) were listed here as
an idea. They were never downloaded and never used.
