"""Make the analysis table from the raw UCI file, following Strack et al. 2014.

  python datasets/diabetes130/prepare.py               # writes cohort.csv next to this file (first stay per patient)
  python datasets/diabetes130/prepare.py --all-stays   # writes cohort_all_stays.csv: every stay, with patient_nbr kept
                                                       # ONLY so the engine can keep a patient's stays together

Steps
  - first encounter per patient only (patient_nbr), as in the paper
  - drop stays ending in death or hospice (discharge codes 11, 13, 14, 19, 20, 21 in IDS_mapping.csv)
  - outcome readmit_30d = 1 if readmitted "<30", else 0
  - a1c_tested = 1 if any HbA1c result (A1Cresult not "None")
  - diag_1 (ICD-9) grouped into broad chapters: the raw code has 700+ values
  - ID columns (encounter_id, patient_nbr) and weight (97% missing) removed
  - code columns (admission type, source, discharge) kept as categories, not numbers

The ICD-9 grouping uses standard ICD-9 chapter ranges. The paper used a similar grouping (its
Table 2); the exact ranges were not checked against that table.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent


def ensure_downloaded() -> None:
    """The raw file is not stored in this repository: download it from UCI (checked against its SHA-256)."""
    if (HERE / "diabetic_data.csv").exists():
        return
    import fetch  # same folder

    if fetch.main() != 0:
        raise SystemExit("download of Diabetes 130 failed or did not match its fingerprint")


DEATH_OR_HOSPICE = [11, 13, 14, 19, 20, 21]


def icd9_group(code: object) -> str:
    if not isinstance(code, str) or not code:
        return "missing"
    if code.startswith(("V", "E")):
        return "other"
    try:
        x = float(code)
    except ValueError:
        return "other"
    if 250 <= x < 251:
        return "diabetes"
    if 390 <= x < 460 or int(x) == 785:
        return "circulatory"
    if 460 <= x < 520 or int(x) == 786:
        return "respiratory"
    if 520 <= x < 580 or int(x) == 787:
        return "digestive"
    if 800 <= x < 1000:
        return "injury"
    if 710 <= x < 740:
        return "musculoskeletal"
    if 580 <= x < 630 or int(x) == 788:
        return "genitourinary"
    if 140 <= x < 240:
        return "neoplasms"
    return "other"


def build(all_stays: bool = False) -> pd.DataFrame:
    """The analysis table. Default: first stay per patient, as in the paper. `all_stays`: one row per stay (the
    shape of a real department export), with patient_nbr kept as the patient column. It is still an ID: the
    engine never tests it and never writes it out; it is passed with --patient so one patient's stays are kept
    together in every split."""
    ensure_downloaded()
    d = pd.read_csv(HERE / "diabetic_data.csv", na_values="?", keep_default_na=False, low_memory=False)
    d = d.sort_values("encounter_id")
    if not all_stays:
        d = d.drop_duplicates("patient_nbr")
    d = d[~d.discharge_disposition_id.isin(DEATH_OR_HOSPICE)].copy()
    d["readmit_30d"] = (d.readmitted == "<30").astype(int)
    d["a1c_tested"] = (d.A1Cresult != "None").astype(int)
    d["diag_1_group"] = d.diag_1.map(icd9_group)
    for c in ["admission_type_id", "discharge_disposition_id", "admission_source_id"]:
        d[c] = "code_" + d[c].astype(str)
    drop = ["encounter_id", "weight", "readmitted", "diag_1", "diag_2", "diag_3"] + (
        [] if all_stays else ["patient_nbr"]
    )
    return d.drop(columns=drop).reset_index(drop=True)


if __name__ == "__main__":
    import sys

    every = "--all-stays" in sys.argv[1:]
    out = build(all_stays=every)
    name = "cohort_all_stays.csv" if every else "cohort.csv"
    out.to_csv(HERE / name, index=False)
    print(
        f"{name}: {len(out):,} rows x {out.shape[1]} columns, readmit_30d {out.readmit_30d.mean():.1%}"
        + (f", {out.patient_nbr.nunique():,} patients" if every else "")
    )
