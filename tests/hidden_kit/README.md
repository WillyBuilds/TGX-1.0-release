# Hidden test kit (made-up data, testing only)

Made-up tables with planted truths and traps. They exist only so tests can check that the engine
finds what was planted and avoids the traps.

Rule (the project owner, 17 Nov 2026; wording updated by the project owner on 19 Nov 2026): nothing in this folder may appear in the app,
a demo or a Department brief, and nothing here may be presented as a real result. A paper may report how TGX
scores on these made-up tables as tests, clearly labelled as made-up. Everything users see runs on open, real
data (see `datasets/`).

- `make_hospital.py`: makes the fake admissions table (seeded, so it is the same every time).
- `hospital_demo/`: the 2,000-row table and the list of what was planted.
- `attack_kit.py`: our own tables bent on purpose to fool TGX (a leaking column, repeated stays, borrowed links
  ...) and one score: how many of them end with a wrong item on the Act list. 18 tables, 17 of them counted. Run
  on GitHub on every pull request.
- `chart_kit.py`: 400 made-up monthly series with a known answer (200 steady, 100 with a step up, 100 with a slow
  rise). It scores the control chart's "real change or noise" verdict. Result: `reports/scorecard/chart_kit.md`.
- `outside/outside_kit.py`: the 15 trick tables written without any knowledge of the engine's code, tests,
  documents or reports (also called the outside kit). Scored by `paper/outside_tricks.py`; result in
  `reports/paper/outside_tricks.md`.
