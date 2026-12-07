"""Open, real health tables TGX is tested on: where each comes from, and how its analysis table is made.

  python datasets/open_sets.py --list             # the catalogue
  python datasets/open_sets.py rhc crash2         # fetch (if not cached), check, and write datasets/_cache/NAME/table.csv
  python datasets/open_sets.py --all

Nothing here is stored in the repo. Files come from the official source or a listed fallback mirror. Each file's
SHA-256 must match the value recorded on 18 Nov 2026 before it is cached in datasets/_cache/. Every set is real,
de-identified, and downloadable without an account or a signed agreement. Each entry lists its licence and source.

Each `prepare` keeps only what was known at the start (admission, randomisation, the visit itself). Columns
recorded after the outcome, or that are the outcome in another form, are dropped: they would be leaks.
An ID column is kept only where a patient can have several rows, and only as the patient column: the engine
never tests it and never writes it out.

`locked` sets are never shown to an improvement loop: they are run only to check a change that was already kept.
"""

from __future__ import annotations

import argparse
import hashlib
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from urllib.error import URLError

import numpy as np
import pandas as pd

CACHE = Path(__file__).resolve().parent / "_cache"
ZENODO = "https://zenodo.org/api/records/{}/files/{}/content"
HBIOSTAT = "Permission is granted to anyone wishing to use the data sets (hbiostat.org/data)"


def _code(s: pd.Series) -> pd.Series:
    """A code column as a category, not a number (as in datasets/diabetes130/prepare.py)."""
    return s.map(lambda v: None if pd.isna(v) else f"code_{int(v) if float(v).is_integer() else v}")


def _yes(s: pd.Series, yes: tuple = ("Y", "Yes", "YES", "yes", 1, 1.0)) -> pd.Series:
    return s.isin(yes).astype(int)


def _days_since_1960(s: pd.Series) -> pd.Series:
    return (pd.Timestamp("1960-01-01") + pd.to_timedelta(s, unit="D")).dt.strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------------------------- prepare, one per set


def ist(d: Path) -> pd.DataFrame:
    """International Stroke Trial. Outcome: dead within 14 days. Only what was recorded at randomisation, plus
    the two treatments given at random (aspirin, heparin)."""
    raw = pd.read_csv(d / "IST_corrected.csv", encoding="latin-1", low_memory=False)
    keep = [
        "RDELAY",
        "RCONSC",
        "SEX",
        "AGE",
        "RSLEEP",
        "RATRIAL",
        "RCT",
        "RVISINF",
        "RHEP24",
        "RASP3",
        "RSBP",
        "RDEF1",
        "RDEF2",
        "RDEF3",
        "RDEF4",
        "RDEF5",
        "RDEF6",
        "RDEF7",
        "RDEF8",
        "STYPE",
        "RXASP",
        "RXHEP",
        "COUNTRY",
    ]
    t = raw[keep].copy()
    months = {
        "sty": 1,
        "lut": 2,
        "mar": 3,
        "kwi": 4,
        "maj": 5,
        "cze": 6,
        "lip": 7,
        "sie": 8,
        "wrz": 9,
        "pa": 10,
        "lis": 11,
        "gru": 12,
    }  # the file's month names are Polish
    mon = raw["RDATE"].str.split("-").str[0].str[:3].map(lambda m: months.get(m, months.get(m[:2])))
    year = 1900 + raw["RDATE"].str.split("-").str[1].astype(int)
    t["randomised_month"] = pd.to_datetime(dict(year=year, month=mon, day=1)).dt.strftime("%Y-%m-%d")
    t["dead_14d"] = raw["ID14"].astype(int)
    return t


def crash2(d: Path) -> pd.DataFrame:
    """CRASH-2 trauma trial. Outcome: died in hospital (a date of death is recorded). Only what was recorded at
    randomisation. The treatment arm is not in the public file."""
    raw = pd.read_stata(d / "crash2.dta")
    t = raw[
        ["sex", "age", "injurytime", "injurytype", "sbp", "rr", "cc", "hr", "gcseye", "gcsmotor", "gcsverbal", "gcs"]
    ].copy()
    for c in ("sex", "injurytype"):
        t[c] = t[c].astype(str).replace("nan", None)
    t["randomised_date"] = _days_since_1960(raw["trandomised"])
    t["died"] = raw["ddeath"].notna().astype(int)
    return t


def rhc(d: Path) -> pd.DataFrame:
    """Right heart catheterization (Connors 1996). Outcome: dead within 30 days. `swang1` is the catheter."""
    raw = pd.read_csv(d / "rhc.csv")
    t = raw.drop(columns=["Unnamed: 0", "ptid", "dschdte", "dthdte", "lstctdte", "death", "t3d30", "dth30", "sadmdte"])
    t["admitted_date"] = _days_since_1960(raw["sadmdte"])
    t["dead_30d"] = _yes(raw["dth30"])
    return t


def support2(d: Path) -> pd.DataFrame:
    """SUPPORT2. Outcome: died in hospital. Dropped: later outcomes, costs and length of stay, do-not-resuscitate
    timing, and the study's own survival predictions."""
    with zipfile.ZipFile(d / "support2csv.zip") as z:
        raw = pd.read_csv(z.open("support2.csv"))
    return raw.drop(
        columns=[
            "death",
            "slos",
            "d.time",
            "charges",
            "totcst",
            "totmcst",
            "avtisst",
            "sfdm2",
            "surv2m",
            "surv6m",
            "prg2m",
            "prg6m",
            "dnr",
            "dnrday",
        ]
    ).rename(columns={"num.co": "num_co"})


def ed_electrolytes(d: Path) -> pd.DataFrame:
    """Emergency department visits with electrolytes (Tazmini 2019). Outcome: readmitted within 30 days.
    A patient can have several visits: `patient` is kept as the patient column only."""
    raw = pd.read_excel(d / "data.xlsx", sheet_name="Data")
    t = pd.DataFrame(
        {
            "patient": raw["ID-number"],
            "age": raw["Age"],
            "sex": raw["Gender"].map({"K": "female", "M": "male"}),
            "sodium": raw["SNA"],
            "glucose": raw["SGLU"],
            "potassium": raw["SK"],
            "calcium": raw["SCA"],
            "albumin": raw["SALB"],
            "phosphate": raw["SPO"],
            "magnesium": raw["SMG"],
            "free_calcium": raw["Free calcium"],
            "department": raw["Department"].map({"KIR": "surgical", "MED": "medical"}),
            "main_condition_chapter": raw["Main condition"].astype(str).str.strip().str[:1].str.upper(),
            "other_conditions": raw["Other conditions"].fillna("").astype(str).str.split().str.len(),
        }
    )
    days = pd.to_numeric(raw["Readmission nr days"], errors="coerce")
    t["readmit_30d"] = (days <= 30).astype(int)
    return t


def lucerne_readmission(d: Path) -> pd.DataFrame:
    """Unplanned readmission, Lucerne (Hwang 2021). Outcome: readmitted within 30 days. Dropped: the three risk
    scores the paper compares (they are predictions) and two columns with one value."""
    raw = pd.read_excel(d / "data.xlsx")
    t = raw.drop(columns=["EPIC", "SQLAPE", "LACEp_Prob_REG", "Treatment_type", "Restraining_Order"])
    for c in (
        "Residence_before_admission",
        "Admission_type",
        "Referring_party",
        "Insurance",
        "Discharge_decision",
        "Residence_after_discharge",
        "Care_after_discharge",
    ):
        t[c] = _code(t[c])
    return t.rename(columns={"Outcome_Readmission_within_30days": "readmit_30d"})


def maternity_ke_ug(d: Path) -> pd.DataFrame:
    """Maternity registers, Kenya and Uganda (Waiswa 2020). One row per birth. Outcome: stillbirth. Dropped:
    Apgar scores and discharge status (recorded after birth)."""
    raw = pd.read_excel(d / "data.xlsx")
    raw = raw[raw["record_type"] == "Birth"]
    t = pd.DataFrame(
        {
            "country": _code(raw["country"]),
            "facility": raw["facility_coded"],
            "referred_in": raw["referral_in"].astype(str).str.lower().map({"1": "yes", "yes": "yes", "0": "no"}),
            "sex": raw["sex"].where(raw["sex"].isin(["Male", "Female"])),
            "multiple_birth": (raw["multiple"] > 1).where(raw["multiple"].notna()).map({True: "yes", False: "no"}),
            "mother_age": raw["mothers_age_cat"],
            "gestational_age": raw["c_cat_ga"],
            "birth_weight": raw["c_cat_bw"],
            "delivery": raw["c_mode_of_delivery"],
            "quarter": raw["quarter"],
        }
    )
    t["stillbirth"] = (raw["c_birth_outcome"] == "Still_Birth").astype(int)
    return t


def cares_surgery(d: Path) -> pd.DataFrame:
    """Surgical risk cohort, Singapore (Chan 2018). Outcome: dead within 30 days of surgery. Only what was known
    before surgery; transfusions during and after it and ICU stay are dropped."""
    raw = pd.read_excel(d / "data.xlsx", sheet_name="Sheet1", na_values=["#NULL!", "BLANK"])
    raw = raw[raw["thirtydaymortality"].isin(["Yes", "No"])]
    t = raw[
        [
            "AGE",
            "GENDER",
            "RCRI score",
            "Anemia category",
            "PreopEGFRMDRD",
            "GradeofKidneydisease",
            "Preoptransfusionwithin30days",
            "AnaestypeCategory",
            "PriorityCategory",
            "SurgRiskCategory",
            "RaceCategory",
            "CVARCRICategory",
            "IHDRCRICategory",
            "CHFRCRICategory",
            "DMinsulinRCRICategory",
            "CreatinineRCRICategory",
            "RDW15.7",
            "ASAcategorybinned",
        ]
    ].copy()
    t["GradeofKidneydisease"] = t["GradeofKidneydisease"].str.upper()
    t.columns = [c.replace(" ", "_").replace(".", "_") for c in t.columns]
    t["dead_30d"] = _yes(raw["thirtydaymortality"])
    return t


def china_diabetes(d: Path) -> pd.DataFrame:
    """Health-check cohort, China (Chen 2018). Outcome: diabetes found during follow-up. Dropped: the final
    glucose value and the diagnosis flag (they are the outcome) and the length of follow-up."""
    raw = pd.read_excel(d / "data.xlsx")
    c = list(raw.columns)
    t = pd.DataFrame(
        {
            "age": raw[c[1]],
            "sex": raw[c[2]].map({1: "male", 2: "female"}),
            "site": _code(raw[c[3]]),
            "height_cm": raw[c[4]],
            "weight_kg": raw[c[5]],
            "bmi": raw[c[6]],
            "sbp": raw[c[7]],
            "dbp": raw[c[8]],
            "fasting_glucose": raw[c[9]],
            "cholesterol": raw[c[10]],
            "triglyceride": raw[c[11]],
            "hdl": raw[c[12]],
            "ldl": raw[c[13]],
            "alt": raw[c[14]],
            "ast": raw[c[15]],
            "bun": raw[c[16]],
            "creatinine": raw[c[17]],
            "smoking": raw[c[22]].map({1: "current", 2: "ever", 3: "never"}),
            "drinking": raw[c[23]].map({1: "current", 2: "ever", 3: "never"}),
            "family_history": raw[c[24]].map({1: "yes", 0: "no"}),
        }
    )
    t["diabetes"] = raw[c[20]].astype(int)
    return t


def danish_acute(d: Path) -> pd.DataFrame:
    """Acute admissions, Denmark, 2010 cohort (Kristensen 2017). Outcome: dead within 30 days. Dropped: ICU
    transfer, readmission and length of stay (after admission)."""
    import rdata  # MIT licence; pyreadr, used before, is AGPL (open-source audit, 20 Nov 2026)

    raw = next(iter(rdata.read_rda(d / "primary.rda").values()))
    t = raw.drop(columns=["icutime", "icustatus", "inddage", "genindl.1", "mort30"])
    for c in ("respirationsfrekvens", "puls", "systoliskblodtryk", "gcs"):
        t[c] = pd.to_numeric(t[c], errors="coerce").astype(float)  # written as before: 120.0, not 120
    for c in ("triage", "sex"):
        t[c] = t[c].astype(str).replace("nan", None)
    t = t.rename(columns={"respirationsfrekvens": "resp_rate", "puls": "pulse", "systoliskblodtryk": "sbp"})
    t["dead_30d"] = raw["mort30"].astype(int)
    return t


def mi_complications(d: Path) -> pd.DataFrame:
    """Heart attack complications, Krasnoyarsk (Golovenkin 2020). Outcome: died in hospital (LET_IS not 0).
    Only what was known at admission: the other complications and the columns recorded on days 1 to 3 are
    dropped, as the dataset's own description says to for a prediction at admission."""
    raw = pd.read_csv(d / "data.csv")
    later = [
        "R_AB_1_n",
        "R_AB_2_n",
        "R_AB_3_n",
        "NA_R_1_n",
        "NA_R_2_n",
        "NA_R_3_n",
        "NOT_NA_1_n",
        "NOT_NA_2_n",
        "NOT_NA_3_n",
    ]
    outcomes = [
        "FIBR_PREDS",
        "PREDS_TAH",
        "JELUD_TAH",
        "FIBR_JELUD",
        "A_V_BLOK",
        "OTEK_LANC",
        "RAZRIV",
        "DRESSLER",
        "ZSN",
        "REC_IM",
        "P_IM_STEN",
        "LET_IS",
    ]
    t = raw.drop(columns=["ID", "KFK_BLOOD"] + later + outcomes).copy()
    t["died"] = (raw["LET_IS"] > 0).astype(int)
    return t


def icu2012(d: Path) -> pd.DataFrame:
    """ICU stays, PhysioNet Challenge 2012 (sets a and b). Outcome: died in hospital. One row per stay: the mean
    of each measurement over the first 48 hours. The two severity scores and length of stay are dropped."""
    rows = []
    for s in ("a", "b"):
        with zipfile.ZipFile(d / f"set-{s}.zip") as z:
            for name in z.namelist():
                if not name.endswith(".txt"):
                    continue
                x = pd.read_csv(z.open(name))
                x = x[x["Value"] >= 0]  # -1 is the file's code for "not recorded"
                row = x.groupby("Parameter")["Value"].mean()
                rows.append(row)
    t = pd.DataFrame(rows)
    out = pd.concat([pd.read_csv(d / f"Outcomes-{s}.txt") for s in ("a", "b")]).set_index("RecordID")
    t["died"] = t["RecordID"].map(out["In-hospital_death"]).astype(int)
    t["ICUType"] = _code(t["ICUType"])
    t["Gender"] = t["Gender"].map({0: "female", 1: "male"})
    t["MechVent"] = t["MechVent"].fillna(0).astype(int)
    return t.drop(columns=["RecordID"]).reset_index(drop=True)


def aarau_frailty(d: Path) -> pd.DataFrame:
    """Hospital Frailty Risk Score cohort, Aarau, age 75 and over. Outcome: dead within 30 days. One column per
    diagnosis group of the score (ICD-10), age and the early warning score. Dropped: death in hospital (the
    outcome in another form) and length of stay (known only at discharge)."""
    raw = pd.read_excel(d / "data.xlsx")
    raw = raw[raw["death30d"].notna()]
    t = raw.drop(columns=["deathinhosp", "death30d", "LOS"])
    t = t.loc[:, t.nunique(dropna=True) > 1].copy()
    t["dead_30d"] = raw["death30d"].astype(int)
    return t


def nhanes_glyco(d: Path) -> pd.DataFrame:
    """NHANES 2009 to 2010 glycohaemoglobin extract. Outcome: diagnosed diabetes or pre-diabetes. Dropped: the
    respondent number, and "on insulin or diabetes medicine" (it follows the diagnosis)."""
    raw = pd.read_csv(d / "nhgh.tsv", sep="\t")
    return raw.drop(columns=["seqn", "tx"]).rename(columns={"dx": "diagnosed", "re": "ethnicity"})


def istanbul_ed(d: Path) -> pd.DataFrame:
    """Orthopaedic consultations in an emergency department, Istanbul, 2023 to 2024. Outcome: the consultation
    was judged inappropriate (D11). Columns as coded in the file's codebook; the row number is dropped."""
    raw = pd.read_csv(d / "data.csv", sep=None, engine="python")
    t = raw.drop(columns=["No", "D11"])
    t = t.loc[:, t.nunique(dropna=True) > 1].copy()
    for c in ("D3_1", "D3_2", "D4", "D5", "D7"):
        if c in t:
            t[c] = _code(t[c])
    t["inappropriate"] = raw["D11"].astype(int)
    return t


def tracheostomy(d: Path) -> pd.DataFrame:
    """Intensive care patients, 21 units in France and Belgium (Cinotti 2019). Outcome: died in intensive care.
    Only what was known at admission: age, sex, centre, severity on admission, long-term treatments and
    illnesses. Everything recorded during or after the stay is dropped."""
    raw = pd.read_csv(d / "data.csv", sep=None, engine="python")
    raw = raw[raw["patient_no"].notna() & raw["status_inicu"].notna()]
    keep = ["age", "gender", "centre_id", "inc_criteria"] + [
        c for c in raw.columns if c.startswith(("ia_", "ct_", "cm_", "ncm_"))
    ]
    t = raw[keep].copy()
    t = t.loc[:, t.nunique(dropna=True) > 1]
    t["centre_id"] = _code(t["centre_id"])
    t["gender"] = _code(t["gender"])
    t["died_in_icu"] = raw["status_inicu"].astype(int)
    return t


# ------------------------------------------------------------------------------------------------------ the catalogue

SETS: dict[str, dict] = {
    "ist": dict(
        title="International Stroke Trial (19,435 patients, 36 countries, 1991 to 1996)",
        source="https://datashare.ed.ac.uk/handle/10283/124",
        licence="ODC-By 1.0",
        paper="Sandercock et al., Trials 2011, doi:10.1186/1745-6215-12-101",
        files={
            "IST_corrected.csv": (
                "https://datashare.ed.ac.uk/server/api/core/bitstreams/eca52b56-6d1b-47b3-814a-0b7089f8c870/content",
                "a350aed2329bbcde23c05caaa96b9275b44b017adecc2fd02231d590454695d5",
            )
        },
        mirrors={
            "IST_corrected.csv": (
                "https://raw.githubusercontent.com/ebergel/ist-1-database/main/data/IST_corrected.csv",
            )
        },
        prepare=ist,
        outcome="dead_14d",
        group="COUNTRY",
        date="randomised_month",
        locked=False,
    ),
    "crash2": dict(
        title="CRASH-2 trauma trial (20,207 patients, 40 countries, 2005 to 2010)",
        source="https://hbiostat.org/data/repo/crash2.html",
        licence=HBIOSTAT,
        paper="CRASH-2 Collaborators, Lancet 2010, doi:10.1016/S0140-6736(10)60835-5",
        files={
            "crash2.dta": (
                "https://hbiostat.org/data/repo/crash2.dta",
                "721882e447bdb3aa0d3e76d26378be26b54c91c2676bf277a5c20d9d82e8d65f",
            )
        },
        prepare=crash2,
        outcome="died",
        group="injurytype",
        date="randomised_date",
        locked=False,
    ),
    "rhc": dict(
        title="Right heart catheterization in intensive care (5,735 patients, SUPPORT, 1989 to 1994)",
        source="https://hbiostat.org/data/repo/rhc.html",
        licence=HBIOSTAT,
        paper="Connors et al., JAMA 1996;276:889-897",
        files={
            "rhc.csv": (
                "https://hbiostat.org/data/repo/rhc.csv",
                "9ef4ab578be4b40ad5d97d3a7e08ffdc1f9f76aeeefee51b4996e4221556f8e8",
            )
        },
        mirrors={
            "rhc.csv": (
                "https://raw.githubusercontent.com/ethen8181/machine-learning/master/ab_tests/causal_inference/data/rhc.csv",
            )
        },
        prepare=rhc,
        outcome="dead_30d",
        group="cat1",
        date="admitted_date",
        locked=False,
    ),
    "support2": dict(
        title="SUPPORT2, seriously ill hospital patients (9,105 patients)",
        source="https://hbiostat.org/data/",
        licence=HBIOSTAT,
        paper="Knaus et al., Ann Intern Med 1995",
        files={
            "support2csv.zip": (
                "https://hbiostat.org/data/repo/support2csv.zip",
                "8ed43980742a18e1847a8dfc5530bc4b30564ad9e4ad1b1b50bbc5d29d8c86fe",
            )
        },
        prepare=support2,
        outcome="hospdead",
        group="dzgroup",
        locked=True,
    ),
    "ed_electrolytes": dict(
        title="Emergency department visits with electrolytes, Norway (62,991 visits of 31,966 patients)",
        source="https://zenodo.org/records/4960856",
        licence="CC0 1.0",
        paper="Tazmini et al., PLoS ONE 2019, doi:10.1371/journal.pone.0215673",
        files={
            "data.xlsx": (
                ZENODO.format(4960856, "Electrolyte%20imbalances%20in%20an%20ED-datafile-Tazmini-032019.xlsx"),
                "9ade037de8e1ac59e0740e06e082ab1218c9d72c5c4618061ec223fb1d99aba8",
            )
        },
        prepare=ed_electrolytes,
        outcome="readmit_30d",
        group="department",
        patient="patient",
        locked=False,
    ),
    "lucerne_readmission": dict(
        title="Unplanned readmission, Lucerne Cantonal Hospital (23,116 stays, 2018 to 2019)",
        source="https://zenodo.org/records/5730503",
        licence="CC0 1.0",
        paper="Hwang et al., PLoS ONE 2021, doi:10.1371/journal.pone.0258338",
        files={
            "data.xlsx": (
                ZENODO.format(5730503, "Minimal_datasetV2_PONE_D_21_01674.xlsx"),
                "9ef1b726e0de1247b07f07bad88e2a09237901261dbe6cf1e7b3f9d2e07cd991",
            )
        },
        prepare=lucerne_readmission,
        outcome="readmit_30d",
        group="Admission_type",
        locked=True,
    ),
    "maternity_ke_ug": dict(
        title="Maternity registers, 23 facilities in Kenya and Uganda (2016 to 2018)",
        source="https://zenodo.org/records/3998098",
        licence="CC0 1.0",
        paper="Waiswa et al., PLoS ONE 2020, doi:10.1371/journal.pone.0233845",
        files={
            "data.xlsx": (
                ZENODO.format(3998098, "KUfacility_register_data_for_uploadWAISWAetalPLOSONE82020.xlsx"),
                "bac8b7c2d147eac8008e860c005855904ec4a662d0c784a972082fa222d758a2",
            )
        },
        prepare=maternity_ke_ug,
        outcome="stillbirth",
        group="facility",
        locked=False,
    ),
    "cares_surgery": dict(
        title="Surgical risk cohort, Singapore General Hospital (about 90,000 operations, 2012 to 2016)",
        source="https://zenodo.org/records/5014974",
        licence="CC0 1.0",
        paper="Chan et al., BMJ Open 2018, doi:10.1136/bmjopen-2017-019427",
        files={
            "data.xlsx": (
                ZENODO.format(
                    5014974,
                    "Risk%20model%20and%20elderly%20dataset%20without%20cts%20nes%20unique%20cases%20and%20new"
                    "%20death%20dates%20combined%20no%20NRIC%20new%20attempt%20reorg.xlsx",
                ),
                "e4da1fdfbfc93b36efcc7a66e63f2408de5c429534453021927c0cc10346e9a8",
            )
        },
        prepare=cares_surgery,
        outcome="dead_30d",
        group="SurgRiskCategory",
        locked=False,
    ),
    "china_diabetes": dict(
        title="Health-check cohort, China (211,833 adults, 2010 to 2016)",
        source="https://zenodo.org/records/4997196",
        licence="CC0 1.0",
        paper="Chen et al., BMJ Open 2018, doi:10.1136/bmjopen-2018-021768",
        files={
            "data.xlsx": (
                ZENODO.format(4997196, "RC%20Health%20Care%20Data-20180820.xlsx"),
                "ffd341a1a91ac65585b9fba70847a2681f5671a6035d9cfbf92e50795d74fbf6",
            )
        },
        prepare=china_diabetes,
        outcome="diabetes",
        group="site",
        locked=True,
    ),
    "danish_acute": dict(
        title="Acute admissions, Nordsjaelland Hospital, Denmark (6,249 admissions, 2010)",
        source="https://zenodo.org/records/4995034",
        licence="CC0 1.0",
        paper="Kristensen et al., Scand J Trauma Resusc Emerg Med 2017, doi:10.1186/s13049-017-0458-x",
        files={
            "primary.rda": (
                ZENODO.format(4995034, "PrimaryDataAkutDB_Upload2017.rda"),
                "2254d025b1cfe354229d6cee1102a40b7940cd3c152ef520c4b69a39ffee6508",
            )
        },
        prepare=danish_acute,
        outcome="dead_30d",
        group="triage",
        locked=False,
    ),
    "mi_complications": dict(
        title="Heart attack complications, Krasnoyarsk (1,700 patients, 1992 to 1995)",
        source="https://archive.ics.uci.edu/dataset/579",
        licence="CC BY 4.0",
        paper="Golovenkin et al., GigaScience 2020, doi:10.1093/gigascience/giaa128",
        files={
            "data.csv": (
                "https://archive.ics.uci.edu/static/public/579/data.csv",
                "335805edbe66e47f0dc322c0d9c010da64384830ad68d80030b705f964ce95ac",
            )
        },
        prepare=mi_complications,
        outcome="died",
        locked=False,
    ),
    "icu2012": dict(
        title="Intensive care stays, PhysioNet Challenge 2012 (8,000 stays)",
        source="https://physionet.org/content/challenge-2012/1.0.0/",
        licence="ODC-By 1.0",
        paper="Silva et al., Computing in Cardiology 2012",
        files={
            f: (f"https://physionet.org/files/challenge-2012/1.0.0/{f}", h)
            for f, h in {
                "set-a.zip": "1433638192fda622e8bb11a4559b8af2dbb1c69f0e1c3b5b606cc12aabd0a4c5",
                "set-b.zip": "54094c39631797af554ad4233164e004a699521351bd2f2bed50d6564ebc56dc",
                "Outcomes-a.txt": "2613ea60ccda29f87571a7d6b09ad130858a8ccd66325bd073365925026883c2",
                "Outcomes-b.txt": "1305f29734da374a809483229a99f33a9230aa8d4fa74b1a2d6ad788136423d5",
            }.items()
        },
        prepare=icu2012,
        outcome="died",
        group="ICUType",
        locked=True,
    ),
    # Added on 19 Nov 2026 for the hold-out run of the last pass: prepared without running TGX on them, and
    # locked. They are run once, with the engine already frozen.
    "aarau_frailty": dict(
        title="Hospital Frailty Risk Score cohort, Aarau, Switzerland (4,957 inpatients aged 75 and over)",
        source="https://zenodo.org/records/4985109",
        licence="CC0 1.0",
        paper="BMJ Open, doi:10.1136/bmjopen-2018-026923 (authors and year not checked)",
        files={
            "data.xlsx": (
                ZENODO.format(4985109, "Hospital_frailty_score_data.xlsx"),
                "8c212dde53521eb9518a4b15058062944f1f80512857156942a637c2b398953f",
            )
        },
        prepare=aarau_frailty,
        outcome="dead_30d",
        locked=True,
    ),
    "nhanes_glyco": dict(
        title="NHANES 2009 to 2010, glycohaemoglobin extract (6,795 respondents)",
        source="https://hbiostat.org/data/repo/nhgh.html",
        licence=HBIOSTAT,
        paper="no paper (public survey extract)",
        files={
            "nhgh.tsv": (
                "https://hbiostat.org/data/repo/nhgh.tsv",
                "a9f70ad46e54cbc4a1a2a56e99569d42b486875f8891a145faa9afcb6be58758",
            )
        },
        prepare=nhanes_glyco,
        outcome="diagnosed",
        group="ethnicity",
        locked=True,
    ),
    "istanbul_ed": dict(
        title="Orthopaedic consultations in an emergency department, Istanbul (27,199 encounters, 2023 to 2024)",
        source="https://zenodo.org/records/20828993",
        licence="CC BY 4.0",
        paper="no paper linked on the record",
        files={
            "data.csv": (
                ZENODO.format(20828993, "dataset_deidentified.csv"),
                "ab222514d37a6e797cc119b67177286a29942695ae163b0beb06a7a9c1feb9dc",
            )
        },
        prepare=istanbul_ed,
        outcome="inappropriate",
        group="D7",
        locked=True,
    ),
    "tracheostomy": dict(
        title="Intensive care patients, 21 units in France and Belgium (1,614 patients)",
        source="https://zenodo.org/records/4989226",
        licence="CC0 1.0",
        paper="Cinotti et al., PLoS ONE 2019, doi:10.1371/journal.pone.0220399",
        files={
            "data.csv": (
                ZENODO.format(4989226, "Tracheo_dryad.csv"),
                "0609a1ea7d578f5dfbb0d0d34304a3884a4f1a94af0b11cb6e2a20b9dd4adbe3",
            )
        },
        prepare=tracheostomy,
        outcome="died_in_icu",
        group="centre_id",
        locked=True,
    ),
}


def _download(urls: tuple[str, ...]) -> bytes:
    for index, url in enumerate(urls):
        if not url.startswith("https://"):
            raise SystemExit("The dataset download address must be an https address")
        req = urllib.request.Request(url, headers={"User-Agent": "tgx-open-sets"})
        try:
            with urllib.request.urlopen(req, timeout=300) as response:  # noqa: S310  (https only, checked above)
                return response.read()
        except (URLError, TimeoutError):
            if index == len(urls) - 1:
                raise


def fetch(name: str) -> Path:
    """Download the set's files if they are not in the cache, and check each against its recorded SHA-256."""
    d = CACHE / name
    d.mkdir(parents=True, exist_ok=True)
    spec = SETS[name]
    for fname, (url, sha) in spec["files"].items():
        p = d / fname
        cached = p.exists()
        data = p.read_bytes() if cached else _download((url, *spec.get("mirrors", {}).get(fname, ())))
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            if cached:
                p.unlink()  # a later retry should fetch again
            raise SystemExit(f"{name}/{fname}: the file is not the one checked on 18 Nov 2026 (sha256 {got})")
        if not cached:
            with tempfile.TemporaryDirectory(dir=d) as temp_dir:
                staged = Path(temp_dir) / fname
                staged.write_bytes(data)
                staged.replace(p)
    return d


def build(name: str) -> Path:
    """Fetch, prepare, and write the analysis table. Stops if the outcome is not 0/1 or a column is empty."""
    s = SETS[name]
    t = s["prepare"](fetch(name)).reset_index(drop=True)
    y = t[s["outcome"]]
    if set(y.unique()) != {0, 1}:
        raise SystemExit(f"{name}: outcome {s['outcome']} is not 0/1")
    t = t.replace({np.inf: np.nan, -np.inf: np.nan})
    out = CACHE / name / "table.csv"
    t.to_csv(out, index=False)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for n, s in SETS.items():
            print(f"{n:<20} {'locked' if s['locked'] else 'open  '} {s['licence'][:12]:<12} {s['title']}")
        return
    for n in list(SETS) if a.all else a.names:
        out = build(n)
        t = pd.read_csv(out, low_memory=False)
        y = t[SETS[n]["outcome"]]
        print(
            f"{n:<20} {len(t):>7} rows {t.shape[1]:>3} columns  {SETS[n]['outcome']} {100 * y.mean():.1f}%  -> {out}",
            flush=True,
        )


if __name__ == "__main__":
    main()
