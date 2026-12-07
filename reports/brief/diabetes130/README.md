# Department brief on Diabetes 130 (first run 18 Nov 2026; result files last made 19 Nov 2026)

`brief.html`, `brief.md` and `brief.json` were last committed on 19 Nov 2026 (commit `5037249`, the commit at
which the engine was frozen for version 1.1).

Command (after `python datasets/diabetes130/prepare.py`):

```
python engine/brief.py datasets/diabetes130/cohort.csv --outcome readmit_30d \
    --decisions reports/decision/diabetes130/decisions.json \
    --ml reports/ml/diabetes130/ml_findings.json \
    --codes datasets/diabetes130/IDS_mapping.csv --raw datasets/diabetes130/diabetic_data.csv \
    --dataset "Diabetes 130-US hospitals, 1999 to 2008 (UCI, CC BY 4.0), first stay per patient" \
    --out reports/brief/diabetes130
```

Takes about a second. Number check: Pass (78 sentences checked against the facts they were built from, 12
reasons copied as written from the Judge; the finished page is read back and holds no number that comes from
nowhere). Open `brief.html` in a browser for the page; `brief.md` is the same as text; `brief.json` holds every
number and sentence.

What it says
- 9.0 out of 100 of 69,973 patients readmitted within 30 days. Act 3, Watch 14, Ignore 45 (copied from step 5).
- The page shows the 3 Act items and the first 3 Watch items, then one line: 11 more are on Watch, full list in
  the Decision report. Item lines give the two rates and the group size; odds ratios stay in the reports.
- The 3 Act items are discharge to another rehab facility (code 22), inpatient stays in the past year and
  emergency visits in the past year. Each one carries the line "Steady: on the Act list in 5 of 5 re-runs on
  other splits of this table."
- The 3 Watch items shown are grade A findings that are not steady: age 50 to 59 (on Act in 3 of 5 other splits),
  number of diagnoses (0 of 5) and number of lab tests (2 of 5).
- The whole pipeline is one command: `python engine/pipeline.py` (see the top-level README).
- Real change or noise: cannot be judged. The table has no admission dates. The first version cut the file
  into 20 batches in record order and said "not steady"; the review showed that fall came from keeping each
  patient's first stay (over all stays the rate is flat), so row order is no longer read as time. With a date
  column (`--date`) the brief draws a control chart per month.
- Group prediction by main diagnosis, plain logistic regression, per group only (average miss 0.54 points;
  chance alone gives about 0.44, so no method is clearly better). Same-period check, not a later period.
- Settings: 0.2 false alarms accepted per real catch is shown as an unverified guess. The page says there is no
  limit on the number of Act items. The line "the first setting does not change the Act list on this run" is no
  longer on the page: the code leaves it out when the re-runs on other splits are used.

Totals and rates only. No row and no per-patient score is written, and no number for a group under 10 patients.
