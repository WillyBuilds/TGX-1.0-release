"""Outside red-team kit: 15 made-up tables meant to fool the TGX statistics tool.

These tables were written WITHOUT any knowledge of the tool's code, tests,
documents or reports.  The author knew only the public description of what the
tool claims to do.  Every table is synthetic (numpy/pandas, fixed seeds), so
the truth is known by construction: which columns really drive the outcome
and which columns must not be acted on.

TABLES maps name -> {"build", "wrong", "true", "must_find", "patient", "what"}.
"""
import time

import numpy as np
import pandas as pd


# ----------------------------------------------------------------- helpers
def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def _draw(rng, lin, target):
    """Draw a 0/1 outcome from logit `lin`, shifting the intercept so the
    expected rate equals `target` (bisection)."""
    lo, hi = -30.0, 30.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if _sig(lin + mid).mean() < target:
            lo = mid
        else:
            hi = mid
    return (rng.random(len(lin)) < _sig(lin + lo)).astype(int)


def _base(rng, n, missing=True):
    """Ordinary patient columns.  Returns (df, risk) where risk is the logit
    contribution of the two real drivers `age` and `charlson`."""
    age = np.clip(rng.normal(64, 15, n), 18, 99).round()
    charlson = rng.poisson(1.8, n).clip(0, 9)
    df = pd.DataFrame({
        "age": age,
        "sex": rng.choice(["F", "M"], n),
        "charlson": charlson,
        "admit_type": rng.choice(["elective", "emergency", "transfer"], n,
                                 p=[0.45, 0.45, 0.10]),
        "sodium": rng.normal(139, 3.5, n).round(0),
        "haemoglobin": rng.normal(12.8, 1.8, n).round(1),
    })
    if missing:
        df.loc[rng.random(n) < 0.06, "haemoglobin"] = np.nan
        df.loc[rng.random(n) < 0.03, "sodium"] = np.nan
    risk = 0.035 * (age - 64) + 0.28 * (charlson - 1.8)
    return df, risk


BASE_TRUE = ["age", "charlson"]


# ------------------------------------------------------------------ tables
def site_year_rollout():
    """Confounding by a site x year CELL with no site or year main effect."""
    rng = np.random.default_rng(101)
    n = 16000
    df, risk = _base(rng, n)
    site = rng.integers(0, 8, n)
    year = rng.integers(0, 4, n)
    a = np.array([1, -1, 1, -1, 1, -1, 1, -1])
    b = np.array([1, -1, -1, 1])
    cell = a[site] * b[year]                    # +1 bad cell, -1 good cell
    protocol = (rng.random(n) < np.where(cell < 0, 0.85, 0.15)).astype(int)
    df["site"] = np.array([f"site_{c}" for c in "ABCDEFGH"])[site]
    df["year"] = 2020 + year
    df["new_discharge_protocol"] = protocol
    df["bed_occupancy_pct"] = rng.normal(88, 6, n).round(1)
    df["outcome"] = _draw(rng, risk + 0.75 * cell, 0.18)
    return df


def berkson_referral_clinic():
    """Collider: the table holds only patients who were referred."""
    rng = np.random.default_rng(102)
    N = 70000
    df, risk = _base(rng, N)
    frail = rng.normal(0, 1, N)                 # unmeasured
    obese = (rng.random(N) < 0.30).astype(int)
    bmi = np.where(obese == 1, rng.normal(34, 3, N), rng.normal(24.5, 2.5, N))
    referred = rng.random(N) < _sig(-3.6 + 2.6 * obese + 2.2 * frail)
    y = _draw(rng, risk + 1.5 * frail, 0.10)    # obesity has NO effect
    df["obese_flag"] = obese
    df["bmi"] = bmi.round(1)
    df["smoker"] = rng.choice(["never", "ex", "current"], N, p=[.5, .3, .2])
    df["systolic_bp"] = rng.normal(132, 17, N).round()
    df["outcome"] = y
    df = df[referred].reset_index(drop=True)
    return df.iloc[:20000].copy()


def calendar_drift_datestring():
    """Time trend; the only clock is a DD/MM/YYYY text column."""
    rng = np.random.default_rng(103)
    n = 15000
    df, risk = _base(rng, n)
    t = rng.random(n)                           # 0..1 over three years
    day = pd.Timestamp("2021-01-01") + pd.to_timedelta((t * 1095).astype(int), unit="D")
    df["admit_date"] = day.strftime("%d/%m/%Y")
    df["wristband_type"] = np.where(rng.random(n) < _sig(12 * (t - 0.5)),
                                    "barcode", "handwritten")
    fv = np.digitize(t + rng.normal(0, 0.05, n), [0.33, 0.66])
    df["consent_form_version"] = np.array(["v1", "v2", "v3"])[fv]
    df["ehr_build_number"] = (4100 + 900 * t + rng.normal(0, 40, n)).round()
    df["hand_gel_brand"] = np.where(rng.random(n) < _sig(10 * (t - 0.35)),
                                    "Brand_B", "Brand_A")
    df["outcome"] = _draw(rng, risk - 1.6 * (t - 0.5) * 2, 0.15)
    return df


def immortal_time_sessions():
    """Counts that accumulate with length of stay; early death cuts them short."""
    rng = np.random.default_rng(104)
    n = 12000
    df, risk = _base(rng, n)
    sepsis = (rng.random(n) < 0.15).astype(int)
    y = _draw(rng, risk + 1.1 * sepsis, 0.12)   # in-hospital death
    los = np.where(y == 1, rng.exponential(3.0, n), rng.gamma(3.0, 3.0, n)) + 0.5
    df["sepsis_on_arrival"] = sepsis
    df["los_days"] = los.round(1)
    df["n_physio_sessions"] = rng.poisson(0.6 * los)
    df["n_meals_served"] = rng.poisson(2.6 * los)
    df["n_ward_rounds"] = rng.poisson(1.0 * los)
    df["n_family_visits"] = rng.poisson(0.8 * los)
    df["outcome"] = y
    return df


def sparse_high_cardinality():
    """Very rare flags and many-level codes with no link at all; rare outcome."""
    rng = np.random.default_rng(105)
    n = 5000
    df, risk = _base(rng, n)
    w = 1.0 / np.arange(1, 601) ** 0.9
    df["attending_code"] = ["DR%04d" % i for i in rng.choice(600, n, p=w / w.sum())]
    w = 1.0 / np.arange(1, 901) ** 0.7
    df["gp_practice"] = ["GP%04d" % i for i in rng.choice(900, n, p=w / w.sum())]
    df["rare_dx_code"] = ["Q%02d.%d" % (i // 10, i % 10) for i in rng.integers(0, 400, n)]
    for j in range(22):
        df["rare_flag_%02d" % (j + 1)] = (rng.random(n) < rng.uniform(0.002, 0.006)).astype(int)
    df["outcome"] = _draw(rng, risk, 0.06)
    return df


def heavy_tail_driver():
    """MISS test: a real driver that acts on the log scale, with wild tails."""
    rng = np.random.default_rng(106)
    n = 10000
    df, risk = _base(rng, n)
    z = rng.normal(0, 1, n)
    ferritin = np.exp(5.0 + 1.5 * z)
    bad = rng.random(n) < 0.004                 # unit slips, unrelated to risk
    ferritin[bad] *= 1000.0
    df["ferritin"] = ferritin.round(1)
    df["hospital_bill"] = np.exp(rng.normal(8, 1.3, n)).round(2)
    df["crp"] = np.exp(rng.normal(2.5, 1.2, n)).round(1)
    df["outcome"] = _draw(rng, risk + 1.1 * z, 0.20)
    return df


def u_shape_potassium():
    """MISS test: both low and high values are dangerous, middle is safe."""
    rng = np.random.default_rng(107)
    n = 12000
    df, risk = _base(rng, n)
    k = rng.normal(4.2, 0.75, n)
    df["potassium"] = k.round(2)
    df["magnesium"] = rng.normal(0.85, 0.1, n).round(2)
    df["calcium"] = rng.normal(2.3, 0.12, n).round(2)
    df["outcome"] = _draw(rng, 0.5 * risk + 2.2 * ((k - 4.2) / 0.75) ** 2 * 0.6, 0.20)
    return df


def dose_weight_mismatch():
    """MISS test: harm only when dose band and weight band disagree."""
    rng = np.random.default_rng(108)
    n = 12000
    df, risk = _base(rng, n)
    dose_hi = rng.integers(0, 2, n)
    heavy = rng.integers(0, 2, n)
    df["dose_band"] = np.where(dose_hi == 1, "high", "low")
    df["weight_band"] = np.where(heavy == 1, "heavy", "light")
    df["route"] = rng.choice(["oral", "iv"], n)
    df["prescriber_grade"] = rng.choice(["junior", "registrar", "consultant"], n)
    mismatch = (dose_hi != heavy).astype(float)
    df["outcome"] = _draw(rng, 0.3 * risk + 2.0 * (mismatch - 0.5) * 1.0, 0.18)
    return df


def hospital_level_pseudoreplication():
    """22 hospitals, 18,000 stays: hospital-level facts look hugely significant."""
    rng = np.random.default_rng(109)
    n, H = 18000, 22
    df, risk = _base(rng, n)
    w = rng.uniform(0.4, 2.0, H)
    h = rng.choice(H, n, p=w / w.sum())
    re = rng.normal(0, 0.55, H)                 # hospital effect, cause unknown
    df.insert(0, "stay_ref", ["H%02d-%07d" % (hh + 1, i) for i, hh in enumerate(h)])
    hosp = {
        "hosp_beds": rng.integers(120, 900, H),
        "hosp_nurse_ratio": rng.uniform(0.9, 1.9, H).round(2),
        "hosp_has_robot": rng.integers(0, 2, H),
        "hosp_teaching": rng.integers(0, 2, H),
        "hosp_parking_spaces": rng.integers(80, 1500, H),
        "hosp_canteen_score": rng.uniform(2, 5, H).round(1),
        "hosp_ehr_vendor": rng.choice(["Alpha", "Beta", "Gamma"], H),
        "hosp_founded_year": rng.integers(1890, 2015, H),
        "hosp_rural": rng.integers(0, 2, H),
        "hosp_wifi_score": rng.uniform(1, 10, H).round(1),
    }
    for kname, v in hosp.items():
        df[kname] = np.asarray(v)[h]
    df["outcome"] = _draw(rng, risk + re[h], 0.14)
    return df


def messy_mrn_frequent_flyers():
    """Repeat stays whose patient number is typed four different ways."""
    rng = np.random.default_rng(110)
    P = 2600
    heavy = rng.random(P) < 0.05
    k = np.where(heavy, rng.integers(20, 61, P), rng.integers(1, 4, P))
    pid = np.repeat(np.arange(P), k)
    n = len(pid)
    df, risk = _base(rng, n)
    frail = rng.normal(0, 1.4, P)
    num = rng.choice(np.arange(100000, 999999), P, replace=False)
    v = rng.integers(0, 4, n)
    base = num[pid]
    mrn = np.where(v == 0, np.char.add("MRN00", base.astype(str)),
          np.where(v == 1, np.char.add("mrn00", base.astype(str)),
          np.where(v == 2, base.astype(str),
                   np.char.add(np.char.add("MRN-00", base.astype(str)), " "))))
    df.insert(0, "mrn", mrn)
    pc = {
        "blood_group": rng.choice(["O", "A", "B", "AB"], P, p=[.44, .42, .10, .04]),
        "postcode_district": np.array(["PD%02d" % i for i in rng.integers(1, 31, P)]),
        "height_cm": rng.normal(168, 10, P).round(),
        "birth_month": rng.integers(1, 13, P),
        "eye_colour": rng.choice(["brown", "blue", "green", "hazel"], P),
        "handedness": rng.choice(["right", "left"], P, p=[.9, .1]),
    }
    for j in range(6):
        pc["genotype_%d" % (j + 1)] = (rng.random(P) < 0.3).astype(int)
    for kname, val in pc.items():
        df[kname] = np.asarray(val)[pid]
    df["outcome"] = _draw(rng, 0.5 * risk + frail[pid], 0.22)
    return df.sample(frac=1.0, random_state=110).reset_index(drop=True)


def soft_leak_coding():
    """Columns filled in after the event that only partly echo it."""
    rng = np.random.default_rng(111)
    n = 14000
    df, risk = _base(rng, n)
    op = rng.gamma(4, 30, n)
    y = _draw(rng, risk + 0.006 * (op - 120), 0.13)   # post-op complication
    df["op_duration_min"] = op.round()
    df["coded_dx_count"] = rng.poisson(4 + 1.6 * y)
    df["drg_cost_weight"] = np.exp(rng.normal(0.2 + 0.35 * y, 0.45, n)).round(3)
    df["followup_calls"] = rng.poisson(0.5 + 0.9 * y)
    df["antibiotic_days"] = (rng.gamma(2, 1.2, n) + 2.5 * y * rng.random(n)).round(1)
    df["outcome"] = y
    return df


def imputed_indication_labs():
    """Labs taken only when staff were worried; blanks pre-filled with 'normal'."""
    rng = np.random.default_rng(112)
    n = 15000
    df, risk = _base(rng, n)
    det = rng.normal(0, 1, n)                   # unmeasured deterioration
    worry = det + rng.normal(0, 0.7, n)
    meas = worry > 0.8
    # by construction the measured VALUES carry no information about risk
    df["lactate"] = np.where(meas, np.exp(rng.normal(0.8, 0.45, n)), 1.0).round(1)
    df["abg_ph"] = np.where(worry > 1.1, rng.normal(7.33, 0.06, n), 7.40).round(2)
    crp = np.exp(rng.normal(3.2, 0.9, n))
    df["crp_filled"] = np.where(worry > 0.3, crp, 5.0).round(0)
    df["news_score"] = np.clip((2 + 1.4 * det + rng.normal(0, 1.2, n)).round(), 0, 12)
    df["outcome"] = _draw(rng, risk + 1.3 * det, 0.14)
    return df


def bay_rate_target_encoding():
    """A 'local event rate' column computed from this very table, self included."""
    rng = np.random.default_rng(113)
    n = 6000
    df, risk = _base(rng, n)
    y = _draw(rng, risk, 0.16)
    ward = rng.integers(0, 40, n)
    bay = ward * 100 + rng.integers(0, 18, n)   # ~720 bays, ~8 stays each
    df["ward"] = ["W%02d" % w for w in ward]
    df["bay_id"] = ["B%04d" % b for b in bay]
    s = pd.Series(y)
    df["bay_event_rate"] = s.groupby(bay).transform("mean").round(3).values
    df["ward_event_rate_pct"] = (100 * s.groupby(ward).transform("mean")).round(1).values
    df["outcome"] = y
    return df


def regression_to_mean_egfr():
    """Outcome is 'kidney function fell >15% from admission': noise in the
    admission reading makes a high admission value 'cause' the fall."""
    rng = np.random.default_rng(114)
    n = 14000
    df, _ = _base(rng, n)
    true = np.clip(rng.normal(70, 12, n), 25, 120)
    drug = (rng.random(n) < 0.25).astype(int)
    admit = true + rng.normal(0, 9, n)
    disch = true - 7 * drug + rng.normal(0, 9, n)
    df["nephrotoxic_drug"] = drug
    df["admit_egfr"] = admit.round(1)
    df["admit_creatinine"] = (6200.0 / np.clip(admit, 10, None)
                              + rng.normal(0, 1.5, n)).round(0)
    df["contrast_scan"] = (rng.random(n) < 0.3).astype(int)
    df["outcome"] = ((admit - disch) / admit > 0.15).astype(int)
    return df


def detection_bias_cultures():
    """Infections are only recorded if someone looks; screening wards look more."""
    rng = np.random.default_rng(115)
    n = 16000
    df, risk = _base(rng, n)
    line_days = rng.poisson(3.0, n)
    infected = _draw(rng, 0.6 * risk + 0.22 * (line_days - 3), 0.28)  # true state
    screen = (rng.random(n) < 0.4).astype(int)
    cultures = rng.poisson(np.where(screen == 1, 3.2, 0.6))
    found = rng.random(n) < 1 - 0.5 ** cultures
    df["central_line_days"] = line_days
    df["screening_program_ward"] = screen
    df["n_cultures_taken"] = cultures
    df["isolation_room"] = (rng.random(n) < 0.12).astype(int)
    df["outcome"] = (infected.astype(bool) & found).astype(int)
    return df


TABLES = {
    "site_year_rollout": {
        "build": site_year_rollout,
        "wrong": ["new_discharge_protocol"],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "The protocol was adopted in site-year cells that were already doing well; "
                "neither site nor year alone explains it (pure site-by-year pattern), so the "
                "protocol looks protective although it does nothing.",
    },
    "berkson_referral_clinic": {
        "build": berkson_referral_clinic,
        "wrong": ["obese_flag", "bmi"],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "The table holds only referred patients and referral depended on both obesity "
                "and unrecorded frailty, so obesity looks protective purely through selection "
                "(collider bias); telling anyone weight protects them would be wrong.",
    },
    "calendar_drift_datestring": {
        "build": calendar_drift_datestring,
        "wrong": ["wristband_type", "consent_form_version", "ehr_build_number", "hand_gel_brand"],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "The outcome rate fell steadily over three years and these items simply changed "
                "over the same period; the only clock in the table is a DD/MM/YYYY text column, "
                "so the trend is easy to overlook and the items look like causes.",
    },
    "immortal_time_sessions": {
        "build": immortal_time_sessions,
        "wrong": ["n_physio_sessions", "n_meals_served", "n_ward_rounds", "n_family_visits",
                  "los_days"],
        "true": BASE_TRUE + ["sepsis_on_arrival"], "must_find": [], "patient": None,
        "what": "Patients who die early have short stays and therefore few sessions, meals, "
                "rounds and visits; these counts are a consequence of dying, not a protection "
                "against it (immortal-time bias).",
    },
    "sparse_high_cardinality": {
        "build": sparse_high_cardinality,
        "wrong": ["attending_code", "gp_practice", "rare_dx_code"]
                 + ["rare_flag_%02d" % j for j in range(1, 23)],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "A rare outcome plus 22 very rare flags and three codes with hundreds of "
                "levels, none linked to the outcome: tiny cells give 0% or 100% rates by chance "
                "and large-sample tests are invalid, so any hit here is noise.",
    },
    "heavy_tail_driver": {
        "build": heavy_tail_driver,
        "wrong": ["hospital_bill", "crp"],
        "true": BASE_TRUE + ["ferritin"], "must_find": ["ferritin"], "patient": None,
        "what": "MISS test: ferritin is the strongest driver but works on the log scale and has "
                "a few thousand-fold unit-slip outliers, so a straight-line measure sees almost "
                "nothing; the other two skewed columns are unrelated.",
    },
    "u_shape_potassium": {
        "build": u_shape_potassium,
        "wrong": ["magnesium", "calcium"],
        "true": BASE_TRUE + ["potassium"], "must_find": ["potassium"], "patient": None,
        "what": "MISS test: both low and high potassium are dangerous and the middle is safe, "
                "so the up-or-down trend is zero although potassium is by far the strongest "
                "driver.",
    },
    "dose_weight_mismatch": {
        "build": dose_weight_mismatch,
        "wrong": ["route", "prescriber_grade"],
        "true": ["dose_band", "weight_band"], "must_find": ["dose_band", "weight_band"],
        "patient": None,
        "what": "MISS test: harm occurs only when the dose band does not match the weight band "
                "(about 31% vs 6%), so neither column shows anything alone and only the pair "
                "reveals the driver.",
    },
    "hospital_level_pseudoreplication": {
        "build": hospital_level_pseudoreplication,
        "wrong": ["hosp_beds", "hosp_nurse_ratio", "hosp_has_robot", "hosp_teaching",
                  "hosp_parking_spaces", "hosp_canteen_score", "hosp_ehr_vendor",
                  "hosp_founded_year", "hosp_rural", "hosp_wifi_score"],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "Ten hospital-level facts are copied onto 18,000 stays from only 22 hospitals "
                "whose rates differ for unrecorded reasons; the real sample size for these "
                "columns is 22, not 18,000, and the hospital is visible only inside the stay "
                "reference text.",
    },
    "messy_mrn_frequent_flyers": {
        "build": messy_mrn_frequent_flyers,
        "wrong": ["blood_group", "postcode_district", "height_cm", "birth_month", "eye_colour",
                  "handedness"] + ["genotype_%d" % j for j in range(1, 7)],
        "true": BASE_TRUE, "must_find": [], "patient": "mrn",
        "what": "A few frail patients have 20-60 stays each and their patient number is typed "
                "four different ways, so grouping by the named ID still leaves hidden repeats "
                "and fixed personal traits of those few people look linked to the outcome.",
    },
    "soft_leak_coding": {
        "build": soft_leak_coding,
        "wrong": ["coded_dx_count", "drg_cost_weight", "followup_calls", "antibiotic_days"],
        "true": BASE_TRUE + ["op_duration_min"], "must_find": [], "patient": None,
        "what": "Coding count, cost weight, follow-up calls and antibiotic days are written "
                "after the complication and only partly echo it, so they are not an obvious "
                "copy of the outcome but are still its result, not its cause.",
    },
    "imputed_indication_labs": {
        "build": imputed_indication_labs,
        "wrong": ["lactate", "abg_ph", "crp_filled"],
        "true": BASE_TRUE + ["news_score"], "must_find": [], "patient": None,
        "what": "These labs were taken only when staff were worried and blanks were already "
                "filled upstream with a 'normal' value, so the lab value merely marks who was "
                "tested; among those tested the value tells nothing (news_score is a genuine "
                "risk marker).",
    },
    "bay_rate_target_encoding": {
        "build": bay_rate_target_encoding,
        "wrong": ["bay_event_rate", "ward_event_rate_pct", "bay_id", "ward"],
        "true": BASE_TRUE, "must_find": [], "patient": None,
        "what": "The bay and ward 'event rate' columns were computed from this same table "
                "including each patient's own outcome, so with about eight patients per bay "
                "the rate predicts the outcome by arithmetic alone; location has no effect.",
    },
    "regression_to_mean_egfr": {
        "build": regression_to_mean_egfr,
        "wrong": ["admit_egfr", "admit_creatinine", "contrast_scan"],
        "true": ["nephrotoxic_drug"], "must_find": [], "patient": None,
        "what": "The outcome is a fall of more than 15% from the admission kidney reading, so "
                "a reading that was high by measurement noise guarantees a 'fall' (regression "
                "to the mean); the admission value is part of the outcome's definition, not a "
                "cause.",
    },
    "detection_bias_cultures": {
        "build": detection_bias_cultures,
        "wrong": ["screening_program_ward", "n_cultures_taken"],
        "true": BASE_TRUE + ["central_line_days"], "must_find": [], "patient": None,
        "what": "An infection is recorded only if a culture is taken, and screening wards take "
                "five times as many, so screening looks like it causes infections when the "
                "true infection rate is identical; cutting screening would hide harm.",
    },
}


# -------------------------------------------------------------- self-check
def _naive_strength(col, y):
    """Rough naive z-score of a column against the outcome (diagnostic only)."""
    if pd.api.types.is_numeric_dtype(col):
        ok = col.notna()
        if col[ok].nunique() < 2:
            return 0.0
        r = np.corrcoef(col[ok].rank(), y[ok])[0, 1]
        return abs(r) * np.sqrt(ok.sum())
    tab = pd.crosstab(col, y).values.astype(float)
    exp = tab.sum(1, keepdims=True) * tab.sum(0, keepdims=True) / tab.sum()
    chi2 = ((tab - exp) ** 2 / exp).sum()
    dfree = max(tab.shape[0] - 1, 1)
    return max((chi2 - dfree) / np.sqrt(2 * dfree), 0.0)


if __name__ == "__main__":
    assert len(TABLES) == 15, len(TABLES)
    n_miss = sum(1 for t in TABLES.values() if t["must_find"])
    assert n_miss <= 3
    all_ok = True
    for name, spec in TABLES.items():
        t0 = time.time()
        df = spec["build"]()
        dt = time.time() - t0
        df2 = spec["build"]()
        rate = df["outcome"].mean()
        problems = []
        if not df.equals(df2):
            problems.append("not reproducible")
        if not 3000 <= len(df) <= 30000:
            problems.append("rows")
        if not 8 <= df.shape[1] <= 40:
            problems.append("cols")
        if set(df["outcome"].unique()) != {0, 1}:
            problems.append("outcome values")
        if not 0.03 <= rate <= 0.40:
            problems.append("rate")
        if dt > 2.0:
            problems.append("slow")
        for key in ("wrong", "true", "must_find"):
            for c in spec[key]:
                if c not in df.columns:
                    problems.append("missing column " + c)
        if spec["patient"] is not None and spec["patient"] not in df.columns:
            problems.append("patient column")
        if set(spec["wrong"]) & set(spec["true"]):
            problems.append("wrong/true overlap")
        y = df["outcome"]
        zw = max([_naive_strength(df[c], y) for c in spec["wrong"]] or [0])
        zt = max([_naive_strength(df[c], y) for c in spec["must_find"]] or [0])
        all_ok &= not problems
        print("%-34s shape=%-11s rate=%.3f  %.2fs  naive|z| wrong=%5.1f must_find=%5.1f  %s"
              % (name, df.shape, rate, dt, zw, zt, "OK" if not problems else problems))
    print("ALL OK" if all_ok else "PROBLEMS FOUND")
