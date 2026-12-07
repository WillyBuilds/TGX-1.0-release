"""Answer keys for the open datasets: what each paper found, and whether TGX finds the same.

Used by engine/scorecard.py (it adds the verdicts to the scorecard). Every "paper says" line below was read
in the paper's own abstract on PubMed on 18 Nov 2026; nothing is taken from memory. A dataset with no entry
here has no answer key yet: that is "not checked", not a pass.

Verdicts: Pass (TGX agrees), Partial (same direction, but TGX does not trust it, or only part agrees),
Fail (TGX says the opposite, or trusts something the paper found to be nothing), Info (no right answer).
TGX finds links, never causes: "agrees" means the same link in the same direction.
"""

from __future__ import annotations

import pandas as pd

PAPERS = {
    "ist": "International Stroke Trial Collaborative Group, Lancet 1997;349:1569-81 (PMID 9174558)",
    "rhc": "Connors et al., JAMA 1996;276:889-97, doi:10.1001/jama.276.11.889",
    "ed_electrolytes": "Tazmini et al., PLoS ONE 2019, doi:10.1371/journal.pone.0215673",
    "china_diabetes": "Chen et al., BMJ Open 2018, doi:10.1136/bmjopen-2018-021768",
    "danish_acute": "Kristensen et al., Scand J Trauma Resusc Emerg Med 2017, doi:10.1186/s13049-017-0458-x",
    "crash2": "Perel et al., BMJ 2012;345:e5166, doi:10.1136/bmj.e5166",
    "maternity_ke_ug": "Waiswa et al., PLoS ONE 2020, doi:10.1371/journal.pone.0233845",
    "cares_surgery": "Chan et al., BMJ Open 2018, doi:10.1136/bmjopen-2017-019427",
    "lucerne_readmission": "Hwang et al., PLoS ONE 2021, doi:10.1371/journal.pone.0258338",
}


def _f(j: dict, name: str) -> dict | None:
    return next((r for r in j["findings"] if r["finding"] == name), None)


def _or(o: dict | None) -> str:
    return "not measured" if not o or o.get("or") is None else f"{o['or']:.2f} ({o['lo']:.2f} to {o['hi']:.2f})"


def _row(key: str, paper: str, tgx: str, verdict: str) -> dict:
    return {"key": key, "paper": paper, "tgx": tgx, "verdict": verdict}


def _link(j: dict, name: str, up: bool, key: str, paper: str) -> dict:
    """A link the paper reports: Pass when TGX grades it A or B in the same direction, Partial when the direction
    is the same but the grade is C or ?, Fail when the direction is the other way."""
    r = _f(j, name)
    if r is None:
        return _row(key, paper, f"{name} was not tested", "Fail")
    o = r.get("odds_ratio") or {}
    same = o.get("or") is not None and (o["or"] > 1) == up
    adj = r["checks"].get("third_factor", {}).get("odds_ratio_adjusted")
    said = f"{r.get('focus') or name}: grade {r['grade']}, odds ratio {_or(o)}, adjusted {_or(adj)}"
    return _row(key, paper, said, "Fail" if not same else "Pass" if r["grade"] in "AB" else "Partial")


def _group_link(j: dict, name: str, high: tuple, low: tuple, key: str, paper: str) -> dict:
    """A link the paper reports for a group column. TGX picks one group of the column; it agrees when that
    group is one the paper calls high-risk and has higher odds, or one the paper calls low-risk and has lower."""
    r = _f(j, name)
    if r is None:
        return _row(key, paper, f"{name} was not tested", "Fail")
    o = r.get("odds_ratio") or {}
    focus = str(r.get("focus") or "")
    said = f"{focus}: grade {r['grade']}, odds ratio {_or(o)}"
    if o.get("or") is None or not any(k in focus for k in high + low):
        return _row(key, paper, said + " (a group the paper does not single out)", "Partial")
    same = (o["or"] > 1) == any(k in focus for k in high)
    return _row(key, paper, said, "Fail" if not same else "Pass" if r["grade"] in "AB" else "Partial")


def _no_link(j: dict, name: str, key: str, paper: str) -> dict:
    """Something the paper found to be nothing: Pass when TGX does not grade it A or B."""
    r = _f(j, name)
    if r is None:
        return _row(key, paper, f"{name} was not tested", "Fail")
    return _row(
        key,
        paper,
        f"{r.get('focus') or name}: grade {r['grade']}, odds ratio {_or(r.get('odds_ratio'))}",
        "Pass" if r["grade"] not in "AB" else "Fail",
    )


def _rate(t: pd.DataFrame, y: str, paper_pct: float, key: str, paper: str, slack: float = 0.25) -> dict:
    got = 100 * t[y].mean()
    return _row(key, paper, f"{got:.2f}% of {len(t):,} rows", "Pass" if abs(got - paper_pct) <= slack else "Fail")


def check(name: str, j: dict, ml: dict, t: pd.DataFrame) -> list[dict]:
    """The answer-key rows for one set. `j` Judge output, `ml` explorer output, `t` the analysis table."""
    if name == "ist":
        hep = 100 * t.groupby(t["RXHEP"] != "N")["dead_14d"].mean()
        asp = 100 * t.groupby(t["RXASP"] == "Y")["dead_14d"].mean()
        return [
            _row(
                "Deaths within 14 days by heparin",
                "9.0% with heparin, 9.3% without",
                f"{hep[True]:.1f}% with, {hep[False]:.1f}% without",
                "Pass" if abs(hep[True] - 9.0) <= 0.25 and abs(hep[False] - 9.3) <= 0.25 else "Fail",
            ),
            _row(
                "Deaths within 14 days by aspirin",
                "9.0% with aspirin, 9.4% without",
                f"{asp[True]:.1f}% with, {asp[False]:.1f}% without",
                "Pass" if abs(asp[True] - 9.0) <= 0.25 and abs(asp[False] - 9.4) <= 0.25 else "Fail",
            ),
            _no_link(j, "RXHEP", "Heparin and death within 14 days", "not significant (a randomised trial)"),
            _no_link(j, "RXASP", "Aspirin and death within 14 days", "not significant (a randomised trial)"),
        ]
    if name == "rhc":
        r = _link(
            j,
            "swang1",
            True,
            "Catheter and death within 30 days",
            "more deaths with the catheter: adjusted odds ratio 1.24 (1.03 to 1.49)",
        )
        f = _f(j, "swang1")
        adj = (f or {}).get("checks", {}).get("third_factor", {}).get("odds_ratio_adjusted") or {}
        if r["verdict"] == "Pass" and not (adj.get("lo") and adj["lo"] <= 1.49 and adj["hi"] >= 1.03):
            r["verdict"] = "Partial"  # same direction, but a different size
        return [r]
    if name == "ed_electrolytes":
        return [
            _rate(t, "readmit_30d", 20.5, "Readmitted within 30 days", "20.5% (12,928 readmissions)"),
            _link(
                j,
                "sodium",
                False,
                "Low sodium and readmission",
                "low sodium goes with more readmissions: adjusted odds ratio 1.25 (1.18 to 1.32)",
            ),
            _link(
                j,
                "magnesium",
                False,
                "Low magnesium and readmission",
                "low magnesium goes with more readmissions: adjusted odds ratio 1.25 (1.07 to 1.45)",
            ),
        ]
    if name == "china_diabetes":
        n = int(t["diabetes"].sum())
        pair = _f(j, "age x bmi")
        o = (pair or {}).get("odds_ratio") or {}
        return [
            _row(
                "People who developed diabetes",
                "4,174 of 211,833",
                f"{n:,} of {len(t):,}",
                "Pass" if (n, len(t)) == (4174, 211833) else "Fail",
            ),
            _link(
                j,
                "bmi",
                True,
                "Body mass index and later diabetes",
                "risk rises with body mass index: 23% more per unit (1.22 to 1.24)",
            ),
            _row(
                "Body mass index matters more in the young",
                "age x body mass index interaction, p < 0.0001",
                "pair not looked at"
                if pair is None
                else f"pair term: grade {pair['grade']}, odds ratio {_or(o)} (under 1 means weaker with age)",
                "Fail"
                if pair is None or o.get("or") is None or o["or"] >= 1
                else "Pass"
                if pair["grade"] in "AB"
                else "Partial",
            ),
        ]
    if name == "danish_acute":
        rank = {d["column"]: d["ebm_rank"] for d in ml["drivers"]}
        bloods = ["alb", "crea", "crp", "hb", "ldh", "leu", "k", "na"]
        best = min(bloods, key=lambda c: rank[c])
        auc = j["prediction_check"]["logistic"]["auc"]
        return [
            _rate(t, "dead_30d", 5.3, "Dead within 30 days", "5.3%"),
            _row(
                "Blood tests say more than the triage colour",
                "AUC 88.1 for blood tests, 63.4 for triage",
                f"strongest driver: {min(rank, key=rank.get)}; best blood test {best} is rank {rank[best]}, "
                f"triage is rank {rank['triage']}",
                "Pass" if rank[best] < rank["triage"] else "Fail",
            ),
            _row(
                "How well death is predicted",
                "AUC 88.1 (85.7 to 90.5), blood tests only",
                f"AUC {100 * auc:.1f}, plain logistic regression on all columns",
                "Info",
            ),
        ]
    if name == "crash2":
        return [
            _rate(t, "died", 15.0, "Died in hospital", "3,076 of 20,127 (15%)", slack=0.5),
            _link(
                j,
                "gcs",
                False,
                "Coma score and death",
                "one of the three strongest predictors (lower score, more deaths)",
            ),
            _link(j, "age", True, "Age and death", "one of the three strongest predictors"),
            _link(j, "sbp", False, "Systolic blood pressure and death", "one of the three strongest predictors"),
        ]
    if name == "maternity_ke_ug":
        return [
            _group_link(
                j,
                "birth_weight",
                ("500-999g", "1000-1499g", "1500-1999g", "2000-2499g"),
                ("3000", "3500"),
                "Low birth weight and stillbirth",
                "low birthweight infants are a disproportionate share of stillbirths",
            ),
            _group_link(
                j,
                "gestational_age",
                ("<24wks", "24-27wks", "28-30wks", "31-33wks", "34-36wks"),
                ("37wks+",),
                "Preterm birth and stillbirth",
                "preterm infants are a disproportionate share of stillbirths",
            ),
            _group_link(
                j,
                "referred_in",
                ("yes",),
                ("no",),
                "Referral and stillbirth",
                "more stillbirths after maternal referral",
            ),
            _group_link(
                j,
                "delivery",
                ("Caesarean",),
                ("Vaginal",),
                "Caesarean section and stillbirth",
                "more stillbirths with caesarean section",
            ),
        ]
    if name == "cares_surgery":
        auc = j["prediction_check"]["logistic"]["auc"]
        return [
            _row("Patients", "90,785", f"{len(t):,}", "Pass" if len(t) == 90785 else "Fail"),
            _rate(t, "dead_30d", 0.6, "Dead within 30 days of surgery", "0.6%", slack=0.05),
            _row(
                "How well death is predicted",
                "AUC 0.934 (0.917 to 0.950), a nine-variable calculator",
                f"AUC {auc:.3f}, plain logistic regression on all columns",
                "Info",
            ),
        ]
    if name == "lucerne_readmission":
        auc = j["prediction_check"]["logistic"]["auc"]
        return [
            _row("Records", "at least 23,116", f"{len(t):,}", "Pass" if len(t) == 23116 else "Fail"),
            _row(
                "How well readmission is predicted",
                "AUC 0.692, 0.703 and 0.705 for three published scores",
                f"AUC {auc:.3f}, plain logistic regression on all columns (the three scores are left out of the table)",
                "Info",
            ),
        ]
    return []
