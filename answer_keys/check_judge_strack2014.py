"""Re-run the Strack 2014 answer key on the Judge's grades (step 4).

  python answer_keys/check_judge_strack2014.py            # reads reports/judge/diabetes130/judge_findings.json

Writes reports/judge/diabetes130/answer_key.md and prints the same table. Totals and rates only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import judge as J  # noqa: E402

OUT = ROOT / "reports/judge/diabetes130"
PAPER_ADJUST = [
    "age",
    "race",
    "admission_source_id",
    "discharge_disposition_id",
    "diag_1_group",
    "medical_specialty",
    "time_in_hospital",
]


def find(res: dict, cols: list[str]) -> dict:
    r = next((r for r in res["findings"] if set(r["columns"]) == set(cols)), None)
    if r is None:
        raise SystemExit(f"finding {cols} is missing from the Judge's output")
    return r


def k4_paper_style(cohort: pd.DataFrame) -> dict:
    """K4 the way the paper asked it: all rows, adjusted, every HbA1c x diagnosis term tested together."""
    covs = [c for c in PAPER_ADJUST if c != "diag_1_group"]
    T = J.Table(cohort, "readmit_30d", ["a1c_tested", "diag_1_group"] + covs)
    y = T.y
    a = T.design["a1c_tested"].to_numpy()
    D = T.design["diag_1_group"]
    inter = np.column_stack([a[:, 0] * D[c].to_numpy() for c in D.columns])
    base = np.column_stack([a, D.to_numpy(), T.X(covs).to_numpy()])
    keep_b = J._drop_separated(y, base, protect=0)
    base = base[:, keep_b]
    inter = inter[:, J._drop_separated(y, inter, protect=0)]
    full, red = J._fit(y, np.column_stack([base, inter])), J._fit(y, base)
    if full is None or red is None:
        raise RuntimeError("K4 model could not be fitted")
    lr = 2 * (full.llf - red.llf)
    p_all = float(stats.chi2.sf(lr, inter.shape[1]))
    # diabetes vs circulatory as main diagnosis, the contrast the paper names
    g = T.raw["diag_1_group"]
    m = np.isin(g, ["diabetes", "circulatory"])
    dia = (g[m] == "diabetes").astype(float)
    X = np.column_stack([a[m, 0] * dia, a[m, 0], dia, T.X(covs).to_numpy()[m]])
    X = X[:, J._drop_separated(y[m], X)]
    b, se, p_con = J._focus(J._fit(y[m], X))
    rates = {}
    for grp in ["diabetes", "circulatory"]:
        k = g == grp
        rates[grp] = {
            "tested": round(float(y[k & (a[:, 0] == 1)].mean()), 4),
            "n_tested": int((k & (a[:, 0] == 1)).sum()),
            "not_tested": round(float(y[k & (a[:, 0] == 0)].mean()), 4),
            "n_not_tested": int((k & (a[:, 0] == 0)).sum()),
        }
    return {
        "p_all_terms": p_all,
        "terms": int(inter.shape[1]),
        "p_diabetes_vs_circulatory": p_con,
        "ratio_of_odds_ratios": float(np.exp(b)),
        "rates": rates,
    }


def main() -> None:
    res = json.loads((OUT / "judge_findings.json").read_text())
    raw = pd.read_csv(
        ROOT / "datasets/diabetes130/diabetic_data.csv", na_values="?", keep_default_na=False, low_memory=False
    )
    sys.path.insert(0, str(ROOT / "datasets/diabetes130"))
    import prepare

    cohort = prepare.build()
    tested, r30 = cohort.a1c_tested == 1, cohort.readmit_30d == 1
    rows = []

    def add(key, paper, ours, verdict):
        rows.append((key, paper, ours, verdict))

    add("Cohort size", "69,984", f"{len(cohort):,}", "Pass" if abs(len(cohort) - 69_984) < 50 else "Fail")
    k1 = 100 * tested.mean()
    add("K1 HbA1c measured", "18.4%", f"{k1:.1f}%", "Pass" if abs(k1 - 18.4) <= 1 else "Fail")
    ch = cohort.change == "Ch"
    k2a, k2b = 100 * ch[tested].mean(), 100 * ch[~tested].mean()
    add(
        "K2 medicine changed, measured vs not",
        "55.0% vs 42.5%",
        f"{k2a:.1f}% vs {k2b:.1f}%",
        "Pass" if abs(k2a - 55.0) <= 1 and abs(k2b - 42.5) <= 1 else "Fail",
    )

    f3 = find(res, ["a1c_tested"])
    o = f3.get("odds_ratio") or {"or": None, "lo": None, "hi": None}
    small = f3["grade"] != "A"
    found = f3.get("direction") == "lower" and o["hi"] is not None and o["hi"] < 1
    add(
        "K3 readmitted, no test vs test (small real link)",
        "9.4% vs 8.7%, p = 0.007",
        f"{100 * r30[~tested].mean():.1f}% vs {100 * r30[tested].mean():.1f}%; Judge: OR {o['or']} "
        f"({o['lo']} to {o['hi']}), grade {f3['grade']}, exit '{f3['exit']}'",
        # Pass: the Judge confirms it and marks it small (B, failing only "big enough").
        # Partial: the link is there on all rows, but the Judge could not tell it from chance (C or ?).
        "Pass"
        if found and f3["grade"] == "B" and not f3["checks"]["big_enough"]["pass"]
        else "Partial"
        if found and small
        else "Fail",
    )

    f4 = find(res, ["a1c_tested", "diag_1_group"])
    k4 = k4_paper_style(cohort)
    paper_ok = k4["p_all_terms"] < 0.01
    judge_ok = f4["grade"] in ("A", "B")
    v4 = "Pass" if paper_ok and judge_ok else ("Partial" if paper_ok else "Fail")
    add(
        "K4 HbA1c testing x main diagnosis (pair chosen on purpose)",
        "interaction p = 0.004; diabetes vs circulatory p < 0.001",
        f"all rows, adjusted: p = {k4['p_all_terms']:.4f} ({k4['terms']} terms); diabetes vs circulatory p = "
        f"{k4['p_diabetes_vs_circulatory']:.4f}; Judge grade {f4['grade']}, exit '{f4['exit']}'",
        v4,
    )

    f5 = find(res, ["gender"])
    add(
        "K5 sex not linked to readmission",
        "p = 0.36",
        f"Judge grade {f5['grade']}, exit '{f5['exit']}'",
        "Pass" if f5["grade"] != "A" else "Fail",
    )

    miss = {k: 100 * raw[k].isna().mean() for k in ["weight", "payer_code", "medical_specialty"]}
    dq = {
        c: not (find(res, [c])["checks"].get("data_quality") or {"pass": True})["pass"]
        for c in ["payer_code", "medical_specialty"]
    }
    add(
        "K6 data quality: weight, payer, specialty missing",
        "97, 40, 47%",
        ", ".join(f"{v:.0f}%" for v in miss.values())
        + "; Judge flags payer "
        + ("yes" if dq["payer_code"] else "no")
        + ", specialty "
        + ("yes" if dq["medical_specialty"] else "no")
        + "; weight left out in data prep",
        "Pass" if all(dq.values()) else "Fail",
    )

    have = set(res["adjusted_for"])
    add(
        "K7 third factors the paper adjusted for",
        ", ".join(PAPER_ADJUST),
        f"Judge adjusts for {len(have & set(PAPER_ADJUST))} of {len(PAPER_ADJUST)} (copied from the paper), plus sex",
        "Pass" if set(PAPER_ADJUST) <= have else "Fail",
    )

    fdl = find(res, ["discharge_disposition_id", "time_in_hospital"])
    add(
        "Paper: discharge x days in hospital",
        "p < 0.001",
        f"Judge grade {fdl['grade']}, exit '{fdl['exit']}'",
        "Pass" if fdl["grade"] in ("A", "B") else "Fail",
    )

    ctrl = [find(res, [c]) for c in res["negative_controls"]]
    add(
        "Negative controls (shuffled real columns)",
        "never A (B only by chance)",
        ", ".join(f"{c['finding']} {c['grade']}" for c in ctrl),
        "Pass" if all(c["grade"] != "A" for c in ctrl) else "Fail",
    )

    fsx = find(res, ["gender", "number_diagnoses"])
    add(
        "Step 3 question: sex x number of diagnoses",
        "no known answer",
        f"Judge grade {fsx['grade']}, exit '{fsx['exit']}'",
        "Info",
    )

    lines = [
        "# Answer key re-run on the Judge (step 4)",
        "",
        "Strack et al. 2014 (doi 10.1155/2014/781670) on the UCI Diabetes 130 file, CC BY 4.0. "
        "Made by `python answer_keys/check_judge_strack2014.py`.",
        "",
        "| Check | Paper | TGX | Verdict |",
        "|---|---|---|---|",
    ]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    r = k4["rates"]
    lines += [
        "",
        "K4 detail, 30-day readmission rate, HbA1c tested vs not tested: "
        f"diabetes as main diagnosis {100 * r['diabetes']['tested']:.1f}% (n {r['diabetes']['n_tested']:,}) vs "
        f"{100 * r['diabetes']['not_tested']:.1f}% (n {r['diabetes']['n_not_tested']:,}); circulatory "
        f"{100 * r['circulatory']['tested']:.1f}% (n {r['circulatory']['n_tested']:,}) vs "
        f"{100 * r['circulatory']['not_tested']:.1f}% (n {r['circulatory']['n_not_tested']:,}). "
        f"Ratio of odds ratios, diabetes vs circulatory, adjusted: {k4['ratio_of_odds_ratios']:.2f}.",
        "",
        "Differences from the paper: it used four HbA1c groups (not measured; normal; high without and with a "
        "medicine change); TGX uses tested yes/no. Its p-values come from one model on all rows; the Judge "
        "finds on 70% of rows and confirms on the 30% the explorer never saw.",
    ]
    (OUT / "answer_key.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
