"""Made-up hospital admissions with planted truths and traps. No real patients.

  python tests/hidden_kit/make_hospital.py --rows 5000 --out tests/hidden_kit/hospital_5000.csv

One row per admission over 24 months. What is planted (the "answer key" is this docstring):
  TRUE  length of stay (los_days) rises with age, comorbidity_score, severity_score, and weekend_admission (+0.8 day)
  TRUE  readmit_30d rises with comorbidity_score and los_days
  TRUE  comorbidity_score rises with age (so age is linked to readmission through comorbidity)
  TRAP  ward: ward C looks worse on los_days only because its patients are sicker (severity_score); no ward effect
  TRAP  num_meds rises with comorbidity_score only, so num_meds ~ los_days is a confounded link
  SEASON los_days is about 0.6 day longer in month 9 of each year (a Ramadan-like month) for every ward
  NULL  lab_sodium, bed_floor and staff_ratio are pure noise
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def make(rows: int, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    month = rng.integers(1, 25, rows)  # 24 months
    ward = rng.choice(list("ABCDEF"), rows)
    age = np.clip(rng.normal(58, 18, rows), 18, 98).round()
    sex = rng.integers(0, 2, rows)
    comorb = np.clip(rng.poisson(2 + age / 40), 0, 12)
    severity = rng.normal(0, 1, rows) + np.where(ward == "C", 0.9, 0.0)  # ward C gets sicker patients
    weekend = (rng.random(rows) < 2 / 7).astype(int)
    season = np.where((month - 1) % 12 + 1 == 9, 0.6, 0.0)
    los = 2.0 + 0.03 * age + 0.35 * comorb + 0.9 * severity + 0.8 * weekend + season + rng.gamma(2.0, 0.9, rows)
    los = np.clip(los, 0.5, None).round(1)
    meds = np.clip(rng.poisson(3 + 1.2 * comorb), 0, None)
    logit = -3.2 + 0.25 * comorb + 0.12 * los
    readmit = (rng.random(rows) < 1 / (1 + np.exp(-logit))).astype(int)
    return pd.DataFrame(
        {
            "admission_id": np.arange(100000, 100000 + rows),
            "period": month,
            "ward": ward,
            "age": age,
            "sex": sex,
            "comorbidity_score": comorb,
            "severity_score": severity.round(2),
            "weekend_admission": weekend,
            "num_meds": meds,
            "lab_sodium": rng.normal(139, 3, rows).round(1),
            "bed_floor": rng.integers(1, 9, rows),
            "staff_ratio": rng.normal(4, 0.8, rows).round(2),
            "los_days": los,
            "readmit_30d": readmit,
        }
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    make(a.rows, a.seed).to_csv(a.out, index=False)
    print(f"wrote {a.out} ({a.rows} rows)")
