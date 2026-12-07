"""Arm R of the Clean go/no-go test (see BARS.md): each development table as shipped, with only the steps a user
would also have to do. Read the file, keep the rows the study is about (the same row filter as the prepare step
in datasets/open_sets.py), make the 0/1 outcome, drop the column(s) the outcome is computed from. Nothing else.

RENAME maps raw column names to the names in the prepared table, for matching findings across arms only.
Written 22 Nov 2026, before any run.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "datasets"))
import open_sets  # noqa: E402

C = open_sets.CACHE


def _yes(s: pd.Series) -> pd.Series:
    return s.isin(["Y", "Yes", "YES", "yes", 1, 1.0]).astype(int)


def raw(name: str) -> pd.DataFrame:
    d = C / name
    if name == "ist":
        t = pd.read_csv(d / "IST_corrected.csv", encoding="latin-1", low_memory=False)
        t["dead_14d"] = t["ID14"].astype(int)
        return t.drop(columns=["ID14"])
    if name == "crash2":
        t = pd.read_stata(d / "crash2.dta")
        t["died"] = t["ddeath"].notna().astype(int)
        return t.drop(columns=["ddeath"])
    if name == "rhc":
        t = pd.read_csv(d / "rhc.csv")
        t["dead_30d"] = _yes(t["dth30"])
        return t.drop(columns=["dth30"])
    if name == "ed_electrolytes":
        t = pd.read_excel(d / "data.xlsx", sheet_name="Data")
        days = pd.to_numeric(t["Readmission nr days"], errors="coerce")
        t["readmit_30d"] = (days <= 30).astype(int)
        return t.drop(columns=["Readmission nr days"])
    if name == "maternity_ke_ug":
        t = pd.read_excel(d / "data.xlsx")
        t = t[t["record_type"] == "Birth"].copy()
        t["stillbirth"] = (t["c_birth_outcome"] == "Still_Birth").astype(int)
        return t.drop(columns=["c_birth_outcome"])
    if name == "cares_surgery":
        t = pd.read_excel(d / "data.xlsx", sheet_name="Sheet1")
        t = t[t["thirtydaymortality"].isin(["Yes", "No"])].copy()
        t["dead_30d"] = _yes(t["thirtydaymortality"])
        return t.drop(columns=["thirtydaymortality"])
    if name == "danish_acute":
        import rdata

        t = next(iter(rdata.read_rda(d / "primary.rda").values()))
        # Match the historical reader's types for the cleaning comparison.
        t["inddage"] = t["inddage"].astype("int32")
        for column in ("respirationsfrekvens", "puls", "systoliskblodtryk", "gcs"):
            values = t[column]
            t[column] = values.astype(object).where(values.notna(), float("nan"))
        t["dead_30d"] = t["mort30"].astype(int)
        return t.drop(columns=["mort30"])
    if name == "mi_complications":
        t = pd.read_csv(d / "data.csv")
        t["died"] = (t["LET_IS"] > 0).astype(int)
        return t.drop(columns=["LET_IS"])
    raise KeyError(name)


SETS = [
    "ist",
    "crash2",
    "rhc",
    "ed_electrolytes",
    "maternity_ke_ug",
    "cares_surgery",
    "danish_acute",
    "mi_complications",
]

PATIENT = {"ed_electrolytes": "ID-number"}

RENAME = {
    "ist": {"RDATE": "randomised_month"},
    "crash2": {"trandomised": "randomised_date"},
    "rhc": {"sadmdte": "admitted_date"},
    "ed_electrolytes": {
        "ID-number": "patient",
        "Age": "age",
        "Gender": "sex",
        "SNA": "sodium",
        "SGLU": "glucose",
        "SK": "potassium",
        "SCA": "calcium",
        "SALB": "albumin",
        "SPO": "phosphate",
        "SMG": "magnesium",
        "Free calcium": "free_calcium",
        "Department": "department",
        "Main condition": "main_condition_chapter",
        "Other conditions": "other_conditions",
    },
    "maternity_ke_ug": {
        "facility_coded": "facility",
        "referral_in": "referred_in",
        "multiple": "multiple_birth",
        "mothers_age_cat": "mother_age",
        "c_cat_ga": "gestational_age",
        "c_cat_bw": "birth_weight",
        "c_mode_of_delivery": "delivery",
    },
    "cares_surgery": {"RCRI score": "RCRI_score", "Anemia category": "Anemia_category", "RDW15.7": "RDW15_7"},
    "danish_acute": {"respirationsfrekvens": "resp_rate", "puls": "pulse", "systoliskblodtryk": "sbp"},
    "mi_complications": {},
}

# Outside check (Q4): the split as in paper/outside_check.py, taken from the prepared table (rows line up: the
# raw arm keeps the same rows in the same order). The raw column that is the split column (and, for ist, its
# number twin CNTRYNUM) is left out of the R and C tables, as findings on the split column are skipped for P.
OUTSIDE = {
    "ist_time": ("ist", "time", ["RDATE"]),
    "crash2_time": ("crash2", "time", ["trandomised"]),
    "rhc_time": ("rhc", "time", ["sadmdte"]),
    "ist_site": ("ist", "site", ["COUNTRY", "CNTRYNUM"]),
    "maternity_ke_ug_site": ("maternity_ke_ug", "site", ["facility_coded"]),
}
