"""Answer key for the after-outcome guard test: which raw columns of the 8 development tables were recorded
after the outcome (or are the outcome in another form). Written 22 Nov 2026, before any run of the guard.

Source: the prepare steps in datasets/open_sets.py and their docstrings, which drop these columns as
"recorded after" or "outcomes". Where the docstring does not name a column and the label is read from the
column's name or the study design, it is listed in INFERRED (not checked against the study's codebook).
"""

import re

_IST_KEPT_BEFORE = {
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
    "HOSPNUM",
    "RDATE",
    "HOURLOCAL",
    "MINLOCAL",
    "DAYLOCAL",
    "CNTRYNUM",
}  # randomisation form, plus ID, date, time of day and country number (all known at randomisation)


def after(name: str, cols: list[str]) -> set[str]:
    if name == "ist":
        return {c for c in cols if c not in _IST_KEPT_BEFORE and c != "dead_14d"}
    if name == "crash2":
        later = {
            "cause",
            "scauseother",
            "status",
            "ddischarge",
            "condition",
            "ndaysicu",
            "ncell",
            "nplasma",
            "nplatelets",
            "ncryo",
            "bvii",
        }
        return {c for c in cols if c in later or (re.fullmatch(r"b[a-z]+", c) and c != "boxid")}
    if name == "rhc":
        return {"dschdte", "dthdte", "lstctdte", "death", "t3d30"} & set(cols)
    if name == "ed_electrolytes":
        return {"Death nr days"} & set(cols)
    if name == "maternity_ke_ug":
        return {
            "apgar_1",
            "apgar_5",
            "baby_discharge_status",
            "c_baby_status",
            "c_mother_status",
            "doc_iufd",
            "doc_abortion",
        } & set(cols)
    if name == "cares_surgery":
        return {
            "DaysbetweenDeathandoperation",
            "@30daymortality",
            "Mortality",
            "Intraop",
            "Postopwithin30days",
            "Transfusionintraandpostop",
            "TransfusionIntraandpostopCategory",
            "ICUAdmgt24h",
        } & set(cols)
    if name == "danish_acute":
        return {"icutime", "icustatus", "inddage", "genindl.1"} & set(cols)
    if name == "mi_complications":
        later = {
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
        }
        return {c for c in cols if c in later or re.fullmatch(r"(R_AB|NA_R|NOT_NA)_[123]_n", c)}
    raise KeyError(name)


INFERRED = {
    "ist": "every D*, F*, DEAD*, EXP*, CMPL*, FU* and 14-day event column: read from the IST form layout "
    "(D = discharge or 14-day form, F = 6-month follow-up), not from a codebook",
    "crash2": "the b* in-hospital event columns and transfusion counts: from the outcome form layout",
    "maternity_ke_ug": "doc_iufd and doc_abortion (documented fetal death or abortion): about the outcome itself",
    "cares_surgery": "Intraop and Postopwithin30days: from their names",
}
