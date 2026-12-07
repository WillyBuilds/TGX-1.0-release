"""Evidence for the paper, on TGX 1.0 (first made on the states of 18 and 19 Nov, made again after the fixes of 20 Nov). The engine is not changed and not re-tuned here.

  python paper/evidence.py collect     # runs TGX once on every made-up attack table (about 10 minutes)
  python paper/evidence.py report      # writes reports/paper/evidence.json and evidence.md

Two questions.

1. Baseline comparison. What would the usual analysis have trusted on the same tables?
     - "p < 0.05": every column tested against the outcome on all rows (Welch t-test for a number column,
       chi-square for a group column), trusted when p < 0.05.
     - "corrected": the same tests, trusted when the Benjamini-Hochberg q < 0.05.
     - "top 3 by the model": the three strongest drivers of the glass-box model (the explorer's own ranking).
   against TGX "grade A or B" and TGX "Act list".

2. One gate off. The Judge grades with eight checks in a row. Each of seven is switched off in turn (its result
   is set to "pass" and the finding is graded again by the Judge's own grading step; the Decision layer then
   runs as usual). The first check, "enough data", cannot be switched off: without it no later check is computed.
   "Many tests" off means the uncorrected p < 0.05 is accepted.

Tables used
  - the 18 made-up attack tables of tests/hidden_kit/attack_kit.py (17 counted, 1 known limit shown apart);
  - the 8 open datasets of datasets/open_sets.py that are not locked, from the scorecard runs in datasets/_cache/;
  - Diabetes 130, from the committed reports.
Made-up data stays in the hidden kit and the cache. Totals only: no row is written.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
for p in ("engine", "datasets", "tests/hidden_kit", "datasets/diabetes130"):
    sys.path.insert(0, str(ROOT / p))
import importlib.util  # noqa: E402

import attack_kit  # noqa: E402
import common  # noqa: E402
import decision  # noqa: E402
import judge  # noqa: E402
import open_sets  # noqa: E402

_spec = importlib.util.spec_from_file_location("answer_keys_open_sets", ROOT / "answer_keys/open_sets.py")
keys = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(keys)

CACHE = open_sets.CACHE / "_paper"
OUT = ROOT / "reports/paper"
GATES = [k for k, _ in judge.STEPS if k != "enough_data"]
LABEL = dict(judge.STEPS)
SEED = 7


# ------------------------------------------------------------------------------------------------ the tables


def collect() -> None:
    """TGX once on every attack table; the Judge's file, the explorer's ranking and the table are cached."""
    for name, a in attack_kit.ATTACKS.items():
        d = CACHE / "attacks" / name
        if (d / "judge.json").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        df = a["build"]()
        patient = a["options"].get("patient")
        extra = {"patient": patient} if patient else {}
        import ml_explore

        ml = ml_explore.run(df, attack_kit.OUTCOME, **extra)
        j = judge.judge(df, attack_kit.OUTCOME, ml, **extra)
        df.to_csv(d / "table.csv", index=False)
        (d / "judge.json").write_text(json.dumps(j))
        (d / "ml.json").write_text(json.dumps({"drivers": ml["drivers"]}))
        print(f"{name:<32} grades {j['grade_counts']}", flush=True)


def tables() -> list[dict]:
    """Every table with its Judge file: kind, name, outcome, patient column, table path, judge, driver ranking."""
    out = []
    for name, a in attack_kit.ATTACKS.items():
        d = CACHE / "attacks" / name
        out.append(
            {
                "kind": "attack",
                "name": name,
                "outcome": attack_kit.OUTCOME,
                "patient": a["options"].get("patient"),
                "table": d / "table.csv",
                "judge": json.loads((d / "judge.json").read_text()),
                "drivers": json.loads((d / "ml.json").read_text())["drivers"],
                "attack": a,
            }
        )
    for name, s in open_sets.SETS.items():
        if s["locked"]:  # hold-out sets: scorecard only (china_diabetes is also in outside_check.py)
            continue
        d = open_sets.CACHE / name
        out.append(
            {
                "kind": "open",
                "name": name,
                "outcome": s["outcome"],
                "patient": s.get("patient"),
                "table": d / "table.csv",
                "judge": json.loads((d / "run/judge/judge_findings.json").read_text()),
                "drivers": json.loads((d / "run/ml_findings.json").read_text())["drivers"],
            }
        )
    dd = ROOT / "datasets/diabetes130/cohort.csv"
    if dd.exists():
        out.append(
            {
                "kind": "open",
                "name": "diabetes130",
                "outcome": "readmit_30d",
                "patient": None,
                "table": dd,
                "judge": json.loads((ROOT / "reports/judge/diabetes130/judge_findings.json").read_text()),
                "drivers": json.loads((ROOT / "reports/ml/diabetes130/ml_findings.json").read_text())["drivers"],
            }
        )
    return out


# --------------------------------------------------------------------------------- like-for-like fake columns

FAKES_PER_TABLE = 25
LIKE_SETS = [n for n, s in open_sets.SETS.items() if not s["locked"]] + ["diabetes130"]


def like_for_like() -> None:
    """The same fake columns for every method. To each open table (not the locked ones) 25 shuffled copies of
    its own columns are added as ordinary columns, named like any other column. TGX and the baselines then get
    that one table. Result per table is cached; `report` adds them up."""
    import ml_explore

    for name in LIKE_SETS:
        out = CACHE / "like" / f"{name}.json"
        if out.exists():
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        if name == "diabetes130":
            path, o, patient = ROOT / "datasets/diabetes130/cohort.csv", "readmit_30d", None
        else:
            s = open_sets.SETS[name]
            path, o, patient = open_sets.CACHE / name / "table.csv", s["outcome"], s.get("patient")
        df = common.read_table(path)
        real = [c for c in df.columns if c not in (o, patient) and not common.id_like(c, df[c])]
        rng = np.random.default_rng(SEED)
        picked = rng.choice(real, size=FAKES_PER_TABLE, replace=len(real) < FAKES_PER_TABLE)
        fakes = {}
        for i, c in enumerate(picked):
            fakes[f"extra_{i + 1:02d}"] = df[c].to_numpy()[rng.permutation(len(df))]
        big = pd.concat([df, pd.DataFrame(fakes, index=df.index)], axis=1)
        extra = {"patient": patient} if patient else {}
        ml = ml_explore.run(big, o, **extra)
        j = judge.judge(big, o, ml, **extra)
        grade = {r["finding"]: r["grade"] for r in j["findings"]}
        act = set(tgx_lists(j)[1])
        p = usual_tests(
            big,
            o,
            {o} | ({patient} if patient else set()) | {c for c in df.columns if c != o and common.id_like(c, df[c])},
        )
        q = pd.Series(_bh(p.to_numpy()), index=p.index)
        names = list(fakes)
        top = [d["column"] for d in sorted(ml["drivers"], key=lambda d: d["ebm_rank"])][:3]
        res = {
            "set": name,
            "fakes": len(names),
            "tgx_grade_a_or_b": [f for f in names if grade.get(f) in ("A", "B")],
            "tgx_pairs_with_a_fake_at_a_or_b": [
                f
                for f, g in grade.items()
                if " x " in f and g in ("A", "B") and any(x in names for x in f.split(" x "))
            ],
            "tgx_act": [f for f in act if any(x in names for x in f.split(" x "))],
            "p_under_0_05": [f for f in names if p.get(f, 1) < 0.05],
            "corrected": [f for f in names if q.get(f, 1) < 0.05],
            "top_3_by_the_model": [f for f in top if f in names],
            "tgx_grades_of_fakes": {g: sum(grade.get(f) == g for f in names) for g in "ABC?"},
        }
        out.write_text(json.dumps(res, indent=1))
        print(
            f"{name:<20} fakes {len(names)}  TGX A/B {len(res['tgx_grade_a_or_b'])}  p<0.05 "
            f"{len(res['p_under_0_05'])}  corrected {len(res['corrected'])}",
            flush=True,
        )


# -------------------------------------------------------------------------------------- what counts as wrong


def _touches(finding: str, cols) -> bool:
    return any(c in finding.split(" x ") for c in cols)


def attack_wrong(a: dict, trusted: list[str], acted: list[str]) -> dict:
    """For one attack: the wrong items among `trusted` (grade A or B, or flagged) and among `acted` (Act list, or
    for a baseline the same flagged list), and the true drivers it failed to find."""
    w = a["wrong"]
    if callable(w):
        return {"trusted": w(trusted, {}), "acted": w(acted, {}), "missed": []}
    bad = (lambda f: True) if w == attack_kit.EVERYTHING else (lambda f: _touches(f, w))
    must = a["options"].get("must_find", [])
    return {
        "trusted": [f for f in trusted if bad(f)],
        "acted": [f for f in acted if bad(f)],
        "missed": [c for c in must if not any(_touches(f, [c]) for f in trusted)],
    }


# Results a randomised trial or the paper found to be nothing: trusting them is an error.
NULLS = {"ist": ["RXASP", "RXHEP"], "diabetes130": ["gender"]}
# Links a paper reports (answer keys): finding them is right.
REAL = {"rhc": ["swang1"], "ed_electrolytes": ["sodium"], "china_diabetes": ["bmi"]}


def tgx_lists(j: dict) -> tuple[list[str], list[str]]:
    d = decision.decide(j)
    ctrl = set(j["negative_controls"])
    trusted = [r["finding"] for r in j["findings"] if r["grade"] in "AB" and r["finding"] not in ctrl]
    return trusted, [r["finding"] for r in d["decisions"] if r["decision"] == "Act"]


def fake_trusted(j: dict) -> tuple[int, int]:
    g = {r["finding"]: r["grade"] for r in j["findings"]}
    return sum(g[c] in "AB" for c in j["negative_controls"]), len(j["negative_controls"])


# ------------------------------------------------------------------------------------------------- baselines


def _bh(p: np.ndarray) -> np.ndarray:
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    q[order] = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    return np.minimum(q, 1)


def usual_tests(df: pd.DataFrame, outcome: str, skip: set) -> pd.Series:
    """p of each column against the outcome on all rows: Welch t-test (number) or chi-square (group)."""
    y = df[outcome].to_numpy()
    out = {}
    for c in df.columns:
        if c in skip:
            continue
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 2:
            a, b = s[y == 1].dropna(), s[y == 0].dropna()
            p = stats.ttest_ind(a, b, equal_var=False).pvalue if len(a) > 1 and len(b) > 1 else np.nan
        else:
            t = pd.crosstab(s, y)
            p = stats.chi2_contingency(t)[1] if t.shape[0] > 1 and t.shape[1] > 1 else np.nan
        if np.isfinite(p):
            out[c] = float(p)
    return pd.Series(out, dtype=float)


def baselines(t: dict) -> dict:
    """The three baselines on one table: the real columns each trusts, and the shuffled columns each trusts.
    Every real column gets one shuffled copy (same values, order broken), tested in the same family."""
    df = common.read_table(t["table"])
    o = t["outcome"]
    skip = {o} | ({t["patient"]} if t["patient"] else set())
    skip |= {c for c in df.columns if c not in skip and common.id_like(c, df[c])}
    real = [c for c in df.columns if c not in skip]
    rng = np.random.default_rng(SEED)
    fake = pd.DataFrame({f"shuffled_{c}": df[c].to_numpy()[rng.permutation(len(df))] for c in real})
    p = usual_tests(pd.concat([df[real + [o]], fake], axis=1), o, {o})
    q = pd.Series(_bh(p.to_numpy()), index=p.index)
    is_fake = p.index.str.startswith("shuffled_")
    top = [d["column"] for d in sorted(t["drivers"], key=lambda d: d["ebm_rank"]) if d["column"] in real][:3]
    return {
        "columns": int((~is_fake).sum()),
        "p < 0.05": {
            "trusted": list(p.index[(p < 0.05) & ~is_fake]),
            "fake": int(((p < 0.05) & is_fake).sum()),
            "fake_n": int(is_fake.sum()),
        },
        "corrected": {
            "trusted": list(q.index[(q < 0.05) & ~is_fake]),
            "fake": int(((q < 0.05) & is_fake).sum()),
            "fake_n": int(is_fake.sum()),
        },
        "top 3 by the model": {"trusted": top, "fake": None, "fake_n": 0},
    }


# ------------------------------------------------------------------------------------------------ gate off


def gate_off(j: dict, gate) -> dict:
    """The same Judge file with one check (or several) switched off, graded again by the Judge's own grading step."""
    gates = [gate] if isinstance(gate, str) else list(gate)
    j2 = copy.deepcopy(j)
    for i, r in enumerate(j2["findings"]):
        ch = r["checks"]
        if not any(g in ch for g in gates):
            continue
        for g in gates:
            if g not in ch:
                continue
            if g == "many_tests":
                ch[g]["pass"] = bool(ch[g]["p"] is not None and ch[g]["p"] < 0.05)
            else:
                ch[g]["pass"] = True
                ch[g]["fails_badly"] = False
        j2["findings"][i] = judge._grade(r)
    j2["grade_counts"] = {g: sum(r["grade"] == g for r in j2["findings"]) for g in "ABC?"}
    return j2


# -------------------------------------------------------------------------------------------------- scoring


def score(ts: list[dict], lists) -> dict:
    """One method over every table. `lists(t)` gives (trusted, acted, fake trusted, fake checked, columns)."""
    s = {
        "attacks": 0,
        "attacks_wrong_trusted": [],
        "attacks_wrong_acted": [],
        "attacks_driver_missed": [],
        "known_limit_wrong_acted": False,
        "fake_trusted": 0,
        "fake_checked": 0,
        "nulls_trusted": [],
        "nulls_checked": 0,
        "real_found": [],
        "real_checked": 0,
        "share_trusted": [],
        "per_set": {},
    }
    for t in ts:
        trusted, acted, fake, fake_n, columns = lists(t)
        if t["kind"] == "attack":
            w = attack_wrong(t["attack"], trusted, acted)
            if t["attack"]["known_limit"]:
                s["known_limit_wrong_acted"] = bool(w["acted"])
                continue
            s["attacks"] += 1
            for key, hit in (
                ("attacks_wrong_trusted", w["trusted"]),
                ("attacks_wrong_acted", w["acted"]),
                ("attacks_driver_missed", w["missed"]),
            ):
                if hit:
                    s[key].append(t["name"])
            continue
        if fake is not None:
            s["fake_trusted"] += fake
            s["fake_checked"] += fake_n
        for c in NULLS.get(t["name"], []):
            s["nulls_checked"] += 1
            if any(_touches(f, [c]) and " x " not in f for f in trusted):
                s["nulls_trusted"].append(f"{t['name']}: {c}")
        for c in REAL.get(t["name"], []):
            s["real_checked"] += 1
            if any(f == c for f in trusted):
                s["real_found"].append(f"{t['name']}: {c}")
        singles = {f for f in trusted if " x " not in f}
        s["share_trusted"].append(round(len(singles) / columns, 3) if columns else None)
        s["per_set"][t["name"]] = {"trusted_columns": len(singles), "columns": columns, "act": acted[:3]}
    return s


def report() -> dict:
    ts = tables()
    base = {t["name"]: baselines(t) for t in ts}
    ncol = {t["name"]: base[t["name"]]["columns"] for t in ts}

    def tgx(j_of, act_only=False):
        def f(t):
            j = j_of(t)
            trusted, acted = tgx_lists(j)
            fake, fake_n = fake_trusted(j)
            return (acted if act_only else trusted), acted, fake, fake_n, ncol[t["name"]]

        return f

    def bl(name):
        def f(t):
            b = base[t["name"]][name]
            return b["trusted"], b["trusted"], b["fake"], b["fake_n"], ncol[t["name"]]

        return f

    res = {
        "part": "paper_evidence",
        "tgx_version": "1.0 (with the fixes of 20 Nov 2026)",
        "tables": {
            "attack_tables_counted": sum(t["kind"] == "attack" and not t["attack"]["known_limit"] for t in ts),
            "open_datasets": [t["name"] for t in ts if t["kind"] == "open"],
        },
        "baseline_comparison": {
            "p < 0.05": score(ts, bl("p < 0.05")),
            "corrected": score(ts, bl("corrected")),
            "top 3 by the model": score(ts, bl("top 3 by the model")),
            "TGX grade A or B": score(ts, tgx(lambda t: t["judge"])),
            "TGX Act list": score(ts, tgx(lambda t: t["judge"], act_only=True)),
        },
        "one_gate_off": {"all gates on": score(ts, tgx(lambda t: t["judge"]))},
    }
    full_act = {t["name"]: tgx_lists(t["judge"])[1] for t in ts if t["kind"] == "open"}
    full_a = sum(t["judge"]["grade_counts"]["A"] for t in ts if t["kind"] == "open")
    res["regrade_check"] = {
        "findings": sum(len(t["judge"]["findings"]) for t in ts),
        "grade_differs_when_graded_again_unchanged": sum(
            judge._grade(copy.deepcopy(r))["grade"] != r["grade"] for t in ts for r in t["judge"]["findings"]
        ),
    }
    res["one_gate_off"]["all gates on"] |= {
        "grade_a_open_sets": full_a,
        "act_lists_changed": 0,
        "grades_changed": {},
        "answer_key": _keys(ts, lambda t: t["judge"]),
    }
    for g in GATES:
        s = score(ts, tgx(lambda t, g=g: gate_off(t["judge"], g)))
        s["grade_a_open_sets"] = sum(gate_off(t["judge"], g)["grade_counts"]["A"] for t in ts if t["kind"] == "open")
        s["act_lists_changed"] = sum(
            tgx_lists(gate_off(t["judge"], g))[1] != full_act[t["name"]] for t in ts if t["kind"] == "open"
        )
        s["answer_key"] = _keys(ts, lambda t, g=g: gate_off(t["judge"], g))
        moved: dict = {}
        for t in ts:
            if t["kind"] == "open":
                for a, b2 in zip(t["judge"]["findings"], gate_off(t["judge"], g)["findings"]):
                    if a["grade"] != b2["grade"]:
                        moved[f"{a['grade']} to {b2['grade']}"] = moved.get(f"{a['grade']} to {b2['grade']}", 0) + 1
        s["grades_changed"] = dict(sorted(moved.items(), key=lambda kv: -kv[1]))
        res["one_gate_off"][LABEL[g]] = s

    # checks off two at a time, and each check alone with the other six off
    def combo(gates) -> dict:
        s = score(ts, tgx(lambda t, gates=gates: gate_off(t["judge"], gates)))
        return {
            "attacks_wrong_acted": s["attacks_wrong_acted"],
            "attacks_wrong_trusted": s["attacks_wrong_trusted"],
            "fake_trusted": s["fake_trusted"],
            "fake_checked": s["fake_checked"],
            "nulls_trusted": s["nulls_trusted"],
            "attacks": s["attacks"],
        }

    res["two_gates_off"] = {
        f"{LABEL[a]} + {LABEL[b]}": combo([a, b]) for i, a in enumerate(GATES) for b in GATES[i + 1 :]
    }
    res["only_one_gate_on"] = {LABEL[g]: combo([x for x in GATES if x != g]) for g in GATES}
    res["all_seven_off"] = combo(GATES)
    like = [json.loads(f.read_text()) for f in sorted((CACHE / "like").glob("*.json"))]
    if like:
        n = sum(x["fakes"] for x in like)
        res["like_for_like_fake_columns"] = {
            "tables": [x["set"] for x in like],
            "fake_columns": n,
            "TGX grade A or B": sum(len(x["tgx_grade_a_or_b"]) for x in like),
            "TGX Act list": sum(len(x["tgx_act"]) for x in like),
            "TGX pairs that include a fake column at A or B": sum(
                len(x["tgx_pairs_with_a_fake_at_a_or_b"]) for x in like
            ),
            "p < 0.05": sum(len(x["p_under_0_05"]) for x in like),
            "corrected": sum(len(x["corrected"]) for x in like),
            "top 3 by the model": sum(len(x["top_3_by_the_model"]) for x in like),
            "per_table": like,
        }
    return res


def _keys(ts: list[dict], j_of) -> dict:
    """Answer-key verdicts of the open sets that have a key, with this Judge file."""
    v = []
    for t in ts:
        if t["kind"] == "open" and t["name"] in keys.PAPERS:
            d = open_sets.CACHE / t["name"]
            ml = json.loads((d / "run/ml_findings.json").read_text())
            v += [x["verdict"] for x in keys.check(t["name"], j_of(t), ml, pd.read_csv(t["table"], low_memory=False))]
    return {k: v.count(k) for k in ("Pass", "Partial", "Fail")}


def to_markdown(r: dict) -> str:
    b, g = r["baseline_comparison"], r["one_gate_off"]
    n_att = r["tables"]["attack_tables_counted"]
    L = [
        "# Paper evidence: baseline comparison and one-gate-off tests (TGX 1.0)",
        "",
        "Made by `python paper/evidence.py report`. The engine is not changed by these tests.",
        f"Tables: {n_att} made-up attack tables (one more, a known limit, is shown apart) and "
        f"{len(r['tables']['open_datasets'])} open real datasets. Links, never proven causes.",
        "",
        "## 1. Baseline comparison",
        "",
        '"Trusted" is: flagged (baselines), grade A or B (TGX), or on the Act list (TGX Act list). The Act list '
        "has no limit (since version 1.0). It is the Act list of a single run: the re-runs on five other splits "
        "that the one-command pipeline adds are not applied here.",
        "",
        "| Method | Attack tables with a wrong item trusted | Attack tables where a true driver was missed "
        "| Shuffled (fake) columns trusted | Null results trusted | Paper links found "
        "| Columns trusted per open dataset (median share) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, s in b.items():
        fake = f"{s['fake_trusted']} of {s['fake_checked']}" if s["fake_checked"] else "not applicable"
        share = np.median([x for x in s["share_trusted"] if x is not None])
        L.append(
            f"| {name} | {len(s['attacks_wrong_trusted'])} of {s['attacks']} | "
            f"{len(s['attacks_driver_missed'])} | {fake} | {len(s['nulls_trusted'])} of {s['nulls_checked']} | "
            f"{len(s['real_found'])} of {s['real_checked']} | {100 * share:.0f}% |"
        )
    L += [
        "",
        "Null results: aspirin and heparin against death within 14 days (stroke trial, randomised), and sex "
        "against readmission (Diabetes 130, the paper's finding). Paper links: the catheter (Connors 1996) and low "
        "sodium (Tazmini 2019). Body mass index (Chen 2018) is in a hold-out dataset and is not scored here.",
        "The shuffled columns differ by method: each baseline is given one shuffled copy of every real column; "
        "TGX is given the three shuffled columns it makes itself in each run.",
        "",
    ]
    for name, s in b.items():
        if s["attacks_wrong_trusted"]:
            L.append(f"- **{name}**, wrong item trusted on: {', '.join(s['attacks_wrong_trusted'])}.")
    L += [
        "",
        "## 2. One gate off",
        "",
        'Each row switches off one check of the Judge and grades again. "On Act" uses the Decision layer as it is.',
        "",
        "| Check switched off | Attack tables with a wrong item on Act | Attack tables with a wrong item at A or B "
        "| Shuffled columns at A or B | Null results at A or B | Grade A findings (open datasets) "
        "| Findings whose grade changes (open datasets) | Open datasets whose Act list changes "
        "| Answer keys (Pass / Partial / Fail) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, s in g.items():
        k = s["answer_key"]
        L.append(
            f"| {name} | {len(s['attacks_wrong_acted'])} of {s['attacks']} | "
            f"{len(s['attacks_wrong_trusted'])} | {s['fake_trusted']} of {s['fake_checked']} | "
            f"{len(s['nulls_trusted'])} of {s['nulls_checked']} | {s['grade_a_open_sets']} | "
            f"{sum(s['grades_changed'].values())}"
            + (
                " (" + ", ".join(f"{k}: {v}" for k, v in s["grades_changed"].items()) + ")"
                if s["grades_changed"]
                else ""
            )
            + " | "
            f"{s['act_lists_changed']} of {len(r['tables']['open_datasets'])} | "
            f"{k['Pass']} / {k['Partial']} / {k['Fail']} |"
        )
    L.append("")
    for name, s in g.items():
        if s["attacks_wrong_acted"]:
            L.append(f"- **{name}** off, wrong item on Act on: {', '.join(s['attacks_wrong_acted'])}.")
    c = r["regrade_check"]
    L += [
        "",
        f"Check of the method: grading every finding again with nothing switched off gives the same grade for "
        f"{c['findings'] - c['grade_differs_when_graded_again_unchanged']} of {c['findings']} findings.",
    ]
    two = r["two_gates_off"]
    single = {k: len(v["attacks_wrong_acted"]) for k, v in g.items() if k != "all gates on"}
    more = {k: v for k, v in two.items() if len(v["attacks_wrong_acted"]) > max(single[x] for x in k.split(" + "))}
    L += [
        "",
        "## 3. Checks off two at a time, and each check alone",
        "",
        f'All {len(two)} pairs of checks were switched off. A pair matters "together" when it lets a wrong item '
        f"onto Act on more attack tables than either check does alone.",
        "",
        "| Two checks off | Attack tables with a wrong item on Act | Shuffled columns at A or B | Null results at A or B |",
        "|---|---|---|---|",
    ]
    for k, v in sorted(two.items(), key=lambda kv: -len(kv[1]["attacks_wrong_acted"])):
        L.append(
            f"| {k}{' (more than either alone)' if k in more else ''} | {len(v['attacks_wrong_acted'])} of "
            f"{v['attacks']} | {v['fake_trusted']} of {v['fake_checked']} | {len(v['nulls_trusted'])} |"
        )
    L += [
        "",
        f"Pairs that do more together than either alone: {len(more)} of {len(two)}.",
        "",
        "Each check alone, with the other six switched off:",
        "",
        "| Only this check on | Attack tables with a wrong item on Act | Shuffled columns at A or B | Null results at A or B |",
        "|---|---|---|---|",
    ]
    for k, v in r["only_one_gate_on"].items():
        L.append(
            f"| {k} | {len(v['attacks_wrong_acted'])} of {v['attacks']} | {v['fake_trusted']} of "
            f"{v['fake_checked']} | {len(v['nulls_trusted'])} |"
        )
    v = r["all_seven_off"]
    L.append(
        f"| none (all seven off) | {len(v['attacks_wrong_acted'])} of {v['attacks']} | {v['fake_trusted']} of "
        f"{v['fake_checked']} | {len(v['nulls_trusted'])} |"
    )
    lk = r.get("like_for_like_fake_columns")
    if lk:
        n = lk["fake_columns"]
        L += [
            "",
            "## 4. The same fake columns for every method",
            "",
            f"{n} shuffled columns, 25 added to each of {len(lk['tables'])} open tables as ordinary columns "
            f"(the locked datasets are not used). Each method gets the same table.",
            "",
            "| Method | Fake columns trusted |",
            "|---|---|",
        ]
        for k in ("p < 0.05", "corrected", "top 3 by the model", "TGX grade A or B", "TGX Act list"):
            L.append(f"| {k} | {lk[k]} of {n} |")
        L += [
            "",
            f"TGX pairs that include a fake column and reach A or B: "
            f"{lk['TGX pairs that include a fake column at A or B']}.",
        ]
    L += [
        "",
        '"Enough data" cannot be switched off: without it no later check is computed. '
        '"Many tests" off means the uncorrected p < 0.05 is accepted. One usual split per table; '
        "the checks interact, so a check that changes nothing alone may still matter together with another.",
        "",
    ]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["collect", "like", "report"])
    a = ap.parse_args()
    if a.step == "collect":
        collect()
    elif a.step == "like":
        like_for_like()
    else:
        r = report()
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "evidence.json").write_text(json.dumps(r, indent=1))
        (OUT / "evidence.md").write_text(to_markdown(r))
        print(to_markdown(r))
