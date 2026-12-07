# Fake hospital admissions (made up, no real patients)

`hospital-admissions-fake.csv`: 2,000 made-up admissions over 24 months, made by
`tests/hidden_kit/make_hospital.py --rows 2000` (seed 7). Hidden test kit only: never shown in the app, a demo or a brief, and never presented as a real result (a paper may report test scores on made-up tables, clearly labelled as made-up).

What was planted, so you can check the grades:

- TRUE: length of stay (`los_days`) rises with age, comorbidity, severity and weekend admission.
- TRUE: 30-day readmission (`readmit_30d`, yes = 1) rises with comorbidity and length of stay.
- TRUE: comorbidity rises with age.
- TRAP: ward C looks worse on length of stay only because its patients are sicker. There is no ward effect.
- TRAP: number of medicines rises with comorbidity only, so its link to length of stay is borrowed.
- SEASON: month 9 of each year adds about 0.6 day for every ward. No test checks this: the table has a `period`
  column (months 1 to 24) but no month-of-year column.
- NOISE: `lab_sodium`, `bed_floor`, `staff_ratio`.

The current engine only takes a 0/1 outcome, here `readmit_30d`. The test of what was planted
(`tests/test_judge.py`) checks that `comorbidity_score` reaches grade A or B and that the three noise columns do
not. The lines that have length of stay as the outcome (the first TRUE line, the two TRAP lines and SEASON)
describe how the table was made; the current engine does not test them.
