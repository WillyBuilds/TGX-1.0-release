# Answer key: Diabetes 130 (Strack et al. 2014)

Source: Strack B, DeShazo JP, Gennings C, et al. BioMed Research International 2014;2014:781670.
https://doi.org/10.1155/2014/781670 (PMID 24804245, PMC3996476). Numbers below were copied from the
full text on PubMed Central on 17 Nov 2026.

Status (19 Nov 2026): the current re-run of this key is `reports/judge/diabetes130/answer_key.md`, made by
`python answer_keys/check_judge_strack2014.py` (9 Pass, 1 Partial, and 1 line for information only). The numbers
below that had gone out of date were corrected on 19 Nov from that file and from the current reports.

## How the authors built their table (TGX must copy this to compare)

- Start: 101,766 diabetic encounters (the UCI file).
- Keep only the first encounter per patient (`patient_nbr`).
- Remove encounters ending in death or discharge to hospice (`discharge_disposition_id`, see `IDS_mapping.csv`).
- Result in the paper: 69,984 encounters. TGX's own count must be checked against this; a small
  difference is possible because the paper does not list the exact code values used.
- Outcome: readmitted within 30 days (`readmitted == "<30"`) vs everything else.
- HbA1c groups: not measured; normal; above 8% with no medicine change; above 8% with a medicine change.
  The UCI file has `A1Cresult` with values None, Norm, >7, >8. The paper's grouping of >7 is not stated: unverified.

## Known findings

| # | Finding in the paper | Kind | What TGX should do |
|---|---|---|---|
| K1 | HbA1c was measured in 18.4% of encounters | Descriptive | Match within about 1 point |
| K2 | Medicine was changed in 55.0% when HbA1c was measured vs 42.5% when not (p < 0.001) | Real link | Find it |
| K3 | Unadjusted 30-day readmission 9.4% without HbA1c vs 8.7% with it (p = 0.007) | Small real link | Find it, but grade it small (weak effect) |
| K4 | The HbA1c effect on readmission depends on primary diagnosis (interaction p = 0.004): diabetes as main diagnosis differs from circulatory (p < 0.001) | Interaction | Find it if TGX tests pairs (EBM can) |
| K5 | Sex was not linked to readmission in the core model (p = 0.36) | No link | Must NOT give grade A |
| K6 | Weight 97% missing, payer code 40%, medical specialty 47% | Data quality | Flag these columns |
| K7 | Paper's significance line was p < 0.01, with adjustment for age, race, admission source, discharge disposition, primary diagnosis, specialty and time in hospital | Method | Compare TGX's third-factor checks with this list |

The authors say their study cannot show cause and effect. TGX must not either.

## Reproduced on the data (17 Nov 2026, `python answer_keys/check_strack2014.py`)

| Check | Paper | Our run on the UCI file | Verdict |
|---|---|---|---|
| Cohort size | 69,984 | 69,973 | Pass (11 fewer, 0.02%) |
| K1 HbA1c measured | 18.4% | 18.4% | Pass |
| K2 medicine changed, measured vs not | 55.0% vs 42.5% | 55.1% vs 42.7% | Pass |
| K3 readmitted, no test vs test | 9.4% vs 8.7% | 9.1% vs 8.4% | Pass on direction and gap (0.7 points); both rates 0.3 lower |
| K6 missing weight, payer, specialty | 97, 40, 47% | 97, 40, 49% | Pass (specialty 2 points higher, all 101,766 rows) |

K4 and K5 in the ML explorer (step 3, `reports/ml/diabetes130/README.md`):
- K4 Fail at that step. The pair is not among the 15 pairs the explorer keeps: HbA1c testing is not one of its
  10 strongest drivers, so the pair is not looked at. The Judge tests it on purpose (next section).
- K5 Pass. Sex ranks 37 of 42 in the explorer's list of drivers.
- The numbers first written here on 17 Nov (pair rank 309 of 820, sex 33 of 41) came from the explorer as it was
  that day and no longer hold.

K7 is checked by the Judge (next section).

## Re-run on the Judge (step 4; first run 17 Nov 2026, numbers from the current re-run)

`python answer_keys/check_judge_strack2014.py` writes `reports/judge/diabetes130/answer_key.md`.

| Key | Verdict | In short |
|---|---|---|
| K3 | Partial | Lower readmission with HbA1c testing is there on all rows (OR 0.915, 0.854 to 0.98), but after correcting for the 83 tests of the run the Judge grades it C (could be chance: q = 0.067, needs below 0.05). |
| K4 | Pass (was Fail in step 3) | Tested on purpose: interaction p = 0.0072 on all rows, adjusted (paper 0.004); Judge grade A. Diabetes vs circulatory p = 0.015 (paper < 0.001; the paper used 4 HbA1c groups). The Judge's finding is about the diabetes group, the contrast the paper names. Its range on the unseen rows (0.49 to 1.09) includes no effect, so the Decision layer keeps it on Watch. |
| K5 | Pass | Sex graded C (q = 0.91). |
| K6 | Pass | Payer code and specialty flagged by the data-quality check. |
| K7 | Pass | The Judge adjusts for the paper's 7 factors (copied from the paper) plus sex. |
