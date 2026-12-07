<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/tgx-wordmark-dark.svg">
    <img src="assets/tgx-wordmark.svg" alt="TGX" width="240">
  </picture>
</p>

# TGX: Trust-Graded eXplorer

TGX screens a clinical table for exploratory associations and labels them **Act**, **Watch** or **Ignore**.
**Act means priority for human review.** TGX does not recommend care for individual patients or groups.
Every finding receives a grade, A, B, C or "needs more data", using
checks for multiple testing, repeatability on held-back rows, third factors, robustness and data quality.
TGX reports aggregate results in a one-page brief.

- **Open and checkable.** Every grading rule is written down in [`docs/grading-rules.md`](docs/grading-rules.md)
  before results are looked at. Every number on a page is produced by code, and a number check refuses any figure
  that does not come from the run. No language model runs inside the engine.
- **Made for health data.** One table, one 0/1 outcome column. No per-patient score is ever written, and any
  rate for a group of fewer than 10 patients is hidden.
- **Limits of the screen.** TGX can miss strong associations and prioritize misleading ones. Review variable
  timing, data quality and clinical context before using a finding.

## Quick start

Use Python 3.13, the version used for the recorded results.

On macOS, LightGBM also needs the OpenMP runtime. If it reports a missing `libomp.dylib`, install
`libomp` with Homebrew before running the tests.

```
python3.13 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
mkdir -p reports/my_run
python tests/hidden_kit/make_hospital.py --rows 5000 --out reports/my_run/synthetic.csv
python engine/pipeline.py reports/my_run/synthetic.csv --outcome readmit_30d --out reports/my_run --steady 0
```

Open `reports/my_run/brief/brief.html`. The example uses only made-up data. `--steady 0` skips the repeat runs
on other splits. The archive also includes an aggregate report from an
[earlier Diabetes 130 development run](reports/brief/diabetes130/README.md).

On your own table:

```
python engine/pipeline.py path/to/table.csv --outcome the_0_or_1_column --out reports/my_run
```

Add `--patient COLUMN` when one patient can have several rows, `--date COLUMN` for the control chart,
`--adjust a,b,c` to name third factors yourself, and `--known-at-start a,b,c` to list the columns known when the
outcome clock starts (findings about any other column are moved from Act to Watch).

## How it works

| Part | File | What it does |
|---|---|---|
| Explorer | `engine/ml_explore.py` | Three models (explainable boosting machine, LightGBM, logistic regression) rank candidate associations with the outcome. |
| Judge | `engine/judge.py` | Grades every candidate A / B / C / ? with eight checks, including a repeat on held-back rows, a many-tests correction, third-factor adjustment, and shuffled negative-control columns. |
| Decision | `engine/decision.py` | Sorts findings into **Act**, **Watch** or **Ignore**. Act gives a finding priority for human review. |
| Brief | `engine/brief.py` | One page for a department lead: real change or noise (control chart), the lists with reasons, tempting links that failed the checks, expected rates per group. |
| Pipeline | `engine/pipeline.py` | All four in one command. |

Shared reading, cleaning and small-group rules are in `engine/common.py`.

## What was measured

Table 1 of the manuscript submitted on 27 Nov 2026 records **49 of 72 proposed case tables accepted** across
four public source cohorts, with **294 reference and repeat split records**. The case tables paired retrospective
public cohort data with simulated outcomes. Reproduction of the submitted analyses from this archive is unverified.
[Submitted Table 1](paper/verified-results.md#submitted-table-1)

The evaluations used retrospective public or synthetic data. Prospective and clinical evaluation were outside their scope.

### Earlier development benchmark

The 23 Nov 2026 rerun matched **82 of 82** checked figures on the recorded research and engine commits.
The figures below come from that earlier evaluation. The [benchmark targets](paper/bars.md) were set before the runs.
[Verified benchmark figures](paper/verified-results.md#earlier-development-benchmark-23-nov-2026)

- In the replication check across later patients and other sites, 31 of 33 grade A findings repeated (94%),
  along with 18 of 21 grade B findings, 72 of 143 grade C findings (50%), and 31 of 32 Act findings.
  Of the findings selected by corrected p-values, 105 of 132 repeated (80%). In the Q-Finder rebuild's
  top-ranked set, 107 of 111 repeated (96%).
- On the 17 internal trick tables, plain p < 0.05 admitted a wrong finding on 13 tables, corrected p-values on
  11, the Q-Finder rebuild's high-credibility rule on 12, and TGX Act on 0.
- No shuffled column was trusted at grade A or B: 0 of 225 like-for-like.
- On planted tables with known answers, 42 of 43 Act findings involved a true driver (98%).
- TGX found 24 of 32 strong planted drivers at grade A or B (75%), below the 90% target. It found 1 of 12
  drivers at those grades on the smallest planted table.
- On 15 independent trick tables, a wrong finding reached Act on 5, compared with 11 for plain p < 0.05.
  One earlier result in that set was known during a fix.
- On the hold-out tables, 31 of 34 Act findings held on further splits (91%), just above the 90% target.
  Four of the eight hold-out datasets had been inspected before the original evaluation.
- An experimental guard for columns recorded after the outcome caught 10 of 21 (bar 80%) and was removed.
  `--known-at-start` remains.

The [research rerun script](paper/reproduce.sh) documents the optional local checks, the public cohort inputs
they require and which results the script can rebuild.

## Data

The historical benchmarks used public, de-identified or synthetic data. The public Diabetes 130-US Hospitals
input (UCI, CC BY 4.0) is fetched by the optional preparation script, which checks a recorded SHA-256
fingerprint. Scripts fetch other public inputs on demand. The reports store aggregate results. The tables in
`tests/hidden_kit/` are made up. See the [dataset sources and licences](datasets/README.md).

## Tests

The standard suite and the synthetic stress test run from a clean clone without downloading any patient rows.

```
python -m pytest tests -q -ra
TGX_ATTACK=1 python -m pytest tests/test_pinned_results.py -k attack_kit -q -ra
ruff format --check . && ruff check .
```

## Repository map

```
engine/       the explorer, Judge, Decision layer, brief and pipeline
datasets/     open data download and checksums; licences in datasets/README.md
tests/        test suite; tests/hidden_kit/ holds made-up tables (attack kit, trick tables)
docs/         grading-rules.md: how every grade is decided
paper/        benchmark targets, scripts and the verified 23 Nov results
reports/      earlier aggregate development results
answer_keys/  checks against published papers
```

## Safety and privacy

- Reads tables as data only: no `eval`, no pickle, no shell commands built from input.
- The public research input scripts use HTTPS and check downloaded files against recorded SHA-256 fingerprints.
- Text from a table is escaped before it goes into an HTML page.
- TGX runs locally and outputs aggregate results. GitHub Actions checks use synthetic fixtures and saved aggregates.
- Every package and every GitHub action is pinned to one fixed version.

Report a security problem privately: see [`SECURITY.md`](SECURITY.md).

## Cite, contribute, licence

- Cite: [`CITATION.cff`](CITATION.cff). Changes: [`CHANGELOG.md`](CHANGELOG.md).
- Contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md). See [`SUPPORT.md`](SUPPORT.md) for questions and bug reports.
- Community: [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
- Code: Apache License 2.0 ([`LICENSE`](LICENSE)). See the [data licences](datasets/README.md).
