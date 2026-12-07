"""Reproduce the Strack 2014 descriptive numbers (K1, K2, K3, K6) on the UCI file.

python answer_keys/check_strack2014.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
d = pd.read_csv(ROOT / "datasets/diabetes130/diabetic_data.csv", na_values="?", keep_default_na=False, low_memory=False)
DEATH_OR_HOSPICE = [11, 13, 14, 19, 20, 21]  # from IDS_mapping.csv
c = d.sort_values("encounter_id").drop_duplicates("patient_nbr")
c = c[~c.discharge_disposition_id.isin(DEATH_OR_HOSPICE)]
m, r = c.A1Cresult != "None", c.readmitted == "<30"
print(f"cohort  {len(c):,} encounters (paper 69,984)")
print(f"K1  HbA1c measured {100 * m.mean():.1f}% (paper 18.4%)")
print(
    f"K2  medicine changed {100 * (c.change[m] == 'Ch').mean():.1f}% measured vs {100 * (c.change[~m] == 'Ch').mean():.1f}% not (paper 55.0 vs 42.5)"
)
print(f"K3  readmitted <30 days {100 * r[~m].mean():.1f}% no test vs {100 * r[m].mean():.1f}% test (paper 9.4 vs 8.7)")
print(
    "K6  missing "
    + ", ".join(f"{k} {100 * d[k].isna().mean():.0f}%" for k in ["weight", "payer_code", "medical_specialty"])
    + " (paper 97, 40, 47)"
)
