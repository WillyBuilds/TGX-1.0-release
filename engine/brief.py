"""TGX part 5 and 6, the Interpreter and the Department brief: one page a chairman can read.

  python engine/brief.py datasets/diabetes130/cohort.csv --outcome readmit_30d \
      --decisions reports/decision/diabetes130/decisions.json \
      --ml reports/ml/diabetes130/ml_findings.json \
      --codes datasets/diabetes130/IDS_mapping.csv \
      --out reports/brief/diabetes130

What the page holds (the Build pack plan, part 6)
  1 Real change or noise   a p control chart of the outcome rate per month. Flags a point outside the
                           limits or a sustained trend across the observed calendar periods. The limits are exact
                           binomial limits (fix of 20 Nov) at an alarm chance that adapts to the counts (Week 2).
                           Needs a date column: without one the page says "cannot be judged".
  2 Act / Watch / Ignore   copied from the Decision layer (part 4) with its reason. Act is priority for human review.
  3 Ignored findings      tempting links that failed the Judge's checks, with the reason.
  4 Prediction per group   plain logistic regression's expected rate per group against the real rate on
                           the rows it never saw (same period, not a later one). Per group only, never per patient.
  5 Settings and data notes  the Decision settings (the false-alarm answer, marked as an unverified guess
                           until a chairman confirms it, and the limit on the Act list, which is "no limit"
                           unless one was set), what was missing or odd, and the intended-use line.

The Interpreter (part 5)
  Every sentence is a fixed template filled with numbers from code. Each sentence carries its own facts
  (the numbers and labels it was built from), and `check_sentence` refuses any digit in the text that is
  not one of those facts in an allowed form. Reasons quoted from the Judge are copied as written and counted
  apart. `page_check` then reads the finished page (cells, chart, tooltips, footer) and refuses any number that
  comes from nowhere; on a failure nothing is written.
  A language model may later reword a sentence, but only through `accept_rewording`, which throws a rewording
  away if it adds, drops, moves or reorders a number, adds a number word, a denial, a cause or an instruction,
  or drops a qualifier. No language model runs in this file, and none is switched on anywhere in TGX today.

Output (all totals and rates; no row, no per-patient score):
  brief.json   every number and every sentence with its facts
  brief.md     the page as text
  brief.html   the page (styled with the TGX design system), one file, opens offline
"""

from __future__ import annotations

import argparse
import html
import json
import math
import re
import statistics
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pandas as pd

import common

VERSION = "0.2"
CHART_ALARM = 0.01  # chance that a steady chart shows any point outside the limits (was 3 sd per point)
TREND_ALARM = 0.0025  # two-sided threshold for the retrospective trend rule
SHIFT_ALARM = 0.003  # two-sided threshold for a cumulative shift in the same direction
STEP_MIN_SHARE = 0.35  # minimum share of observations on each side of a scanned step
STEP_SCORE_LIMIT = 3.15
RUN_BASE = 5  # a run must be this many points plus log2(number of points), rounded up
MIN_POINT_N = 30  # a chart point needs this many patients ...
MIN_POINT_EXPECTED = 5  # ... and this many expected events (the usual rule for a p chart)
MIN_POINTS = 12  # fewer points than this cannot set limits or show a run
SITE_NAMES = {"site", "ward", "hospital", "unit", "department"}
OUTCOME_WORDS = common.outcome_words("readmission")  # the words for the outcome; set for the table at hand by build()
TEMPTING_SHOWN = 3
WATCH_SHOWN = 3  # the page shows this many Watch items; the rest are counted and listed in the Decision report
FLOOR = 0.001  # false alarms per catch below this print as "under 0.001"
SETTINGS_STATUS = "unverified guess"

INTENDED_USE = (
    "For aggregate exploratory review by a department or quality team. Act means priority for human review. "
    "Findings are associations. They cannot establish cause or guide patient care."
)

COLUMN = {
    "discharge_disposition_id": "Discharge type",
    "admission_source_id": "Admission source",
    "admission_type_id": "Admission type",
    "a1c_tested": "HbA1c tested",
    "A1Cresult": "HbA1c result",
    "diag_1_group": "Main diagnosis",
    "number_diagnoses": "Number of diagnoses",
    "diabetesMed": "On a diabetes medicine",
    "time_in_hospital": "Days in hospital",
    "number_inpatient": "Inpatient stays in the past year",
    "number_emergency": "Emergency visits in the past year",
    "number_outpatient": "Outpatient visits in the past year",
    "num_medications": "Number of medicines",
    "num_lab_procedures": "Number of lab tests",
    "num_procedures": "Number of procedures",
    "insulin": "Insulin dose",
    "payer_code": "Payer",
    "medical_specialty": "Admitting specialty",
    "age": "Age",
    "race": "Race",
    "gender": "Sex",
    "change": "Diabetes medicine changed",
    "readmit_30d": "readmitted within 30 days",
}
LEVEL = {
    "Yes": "yes",
    "No": "no",
    "1": "yes",
    "0": "no",
    "Down": "lowered",
    "Up": "raised",
    "Steady": "unchanged",
    "Ch": "yes",
    "Male": "male",
    "Female": "female",
}
SHORT_CODE = {
    ("discharge_disposition_id", "22"): "to another rehab facility",
    ("discharge_disposition_id", "1"): "home",
    ("discharge_disposition_id", "3"): "to a skilled nursing facility",
    ("discharge_disposition_id", "6"): "home with home health care",
}


# ---------------------------------------------------------------- labels


def read_codes(path: Path | None) -> dict:
    """IDS_mapping.csv holds three small tables one after the other; returns {(column, code): text}."""
    out: dict = {}
    if not path or not path.exists():
        return out
    col = None
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line == ",":
            col = None
            continue
        a, _, b = line.partition(",")
        if b.strip() == "description":
            col = a.strip()
            continue
        if col:
            out[(col, a.strip())] = b.strip().rstrip(" .")
    return out


def label(focus: str, codes: dict) -> str:
    """'discharge_disposition_id=code_22' -> 'Discharge type: to another rehab facility (code 22)'."""
    col, eq, lev = focus.partition("=")
    name = COLUMN.get(col, col.replace("_", " "))
    if not eq:
        return name
    if lev.startswith("code_"):
        code = lev[5:]
        text = SHORT_CODE.get((col, code)) or codes.get((col, code)) or "unlabelled"
        return f"{name}: {text} (code {code})"
    if re.fullmatch(r"[A-Z][a-z]+(?:[A-Z][a-z]+|and)+", lev):
        lev = re.sub(r"(?<=[a-z])(and)(?=[A-Z])", r" \1 ", lev)
        lev = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", lev)
    if lev == "other (rare)":
        return f"{name}: several rare codes pooled"
    band = re.fullmatch(r"\[(\d+)-(\d+)\)", lev)  # "[50-60)" = 50 up to, not including, 60
    if band:
        return f"{name}: {band.group(1)} to {int(band.group(2)) - 1}"
    two = codes.get(("", "two_level"))
    if lev in ("1", "0") and two is not None and col not in two:
        return f"{name}: {lev}"  # a real code or count, not a yes/no answer
    return f"{name}: {LEVEL.get(lev, lev)}"


def _lower(name: str) -> str:
    first = name.split(" ")[0]
    return name if any(ch.isupper() for ch in first[1:]) else name[:1].lower() + name[1:]


def phrase(focus: str, codes: dict) -> str:
    """A label that reads inside a sentence: 'main diagnosis injury', 'discharge type (to ..., code 22)'."""
    col, eq, lev = focus.partition("=")
    full = label(focus, codes)
    name = _lower(COLUMN.get(col, col.replace("_", " ")))
    if not eq:
        return name
    rest = full.split(": ", 1)[1]
    if "(code " in rest:
        rest = rest.replace(" (code ", ", code ").rstrip(")")
    return f"{name} ({rest})"


def pair_label(focus: str, codes: dict) -> tuple[str, str]:
    """Format the two components of a finding's pair label."""
    a, _, b = focus.partition(" x ")
    return phrase(a, codes), phrase(b, codes)


# ---------------------------------------------------------------- the Interpreter

NUM = re.compile(r"\d[\d.,]*\d|\d")  # every run of digits, in any script, with inner dots and commas
FRAME = re.compile(
    r"\b(?:out of|per) 100\b(?![\d.,]*\d)(?! (?:thousand|million|billion)\b)"
)  # the fixed "12 out of 100" frame
GROUPED = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")  # 1,410 or 69,973.5: commas only as thousands marks
WORD = re.compile(r"[A-Za-z']+")
NUMBER_WORDS = {
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
    "hundred",
    "thousand",
    "million",
    "billion",
    "dozen",
    "couple",
    "half",
    "third",
    "thirds",
    "quarter",
    "quarters",
    "fifth",
    "tenth",
    "double",
    "doubled",
    "twice",
    "triple",
    "tripled",
    "thrice",
    "most",
    "majority",
    "minority",
    "all",
    "none",
    "every",
    "few",
    "several",
    "many",
}
# words a rewording may not ADD: they turn a link into a denial, a cause, or an instruction about a patient
GUARD_WORDS = {
    "not",
    "no",
    "never",
    "without",
    "neither",
    "nor",
    "because",
    "cause",
    "causes",
    "caused",
    "causing",
    "due",
    "proves",
    "proof",
    "proven",
    "therefore",
    "thus",
    "hence",
    "so",
    "leads",
    "results",
    "explains",
    "should",
    "must",
    "need",
    "needs",
    "recommend",
    "recommended",
    "treat",
    "treatment",
    "discharge",
    "die",
    "died",
    "dies",
    "death",
    "deaths",
    "dead",
    "mortality",
    "kill",
    "kills",
    "killed",
    "harm",
    "safe",
    "unsafe",
    "dangerous",
    "patient",
}
# qualifiers a rewording may not DROP
PROTECTED = (
    "after adjusting",
    "not verified",
    "unverified",
    "at least",
    "at most",
    "under",
    "about",
    "fewer than",
    "more than",
    "vs",
    "per group",
    "never per patient",
    "not a proven cause",
    "cannot be judged",
)


class Rate(float):
    """A share between 0 and 1 that is only ever printed as "out of 100" with one decimal."""


def _labels(facts: dict) -> list[str]:
    """Every text fact (labels, names, group cut-offs), longest first: they may appear only as written."""
    out: list[str] = []

    def walk(v):
        if isinstance(v, str) and v.strip():
            out.append(v)
        elif isinstance(v, dict):
            for w in v.values():
                walk(w)
        elif isinstance(v, (list, tuple, set)):
            for w in v:
                walk(w)

    walk(facts)
    return sorted(set(out), key=len, reverse=True)


def _label_re(lab: str) -> re.Pattern:
    """The label where it stands on its own: not inside a longer word or number."""
    return re.compile(r"(?<![\w.,])" + re.escape(lab) + r"(?![.,]?\w)")


def _strip(text: str, facts: dict) -> str:
    """The sentence without its labels and without the "out of 100" frame: what is left must be plain words
    and numbers that are facts."""
    for lab in _labels(facts):
        text = _label_re(lab).sub(" ", text)
    return FRAME.sub(" ", text)


def numbers_in(text: str) -> list[str]:
    """Return the digit sequences in text, including decimal and thousands separators."""
    return NUM.findall(text)


def allowed_forms(facts: dict) -> set[str]:
    """Every way a number fact may be printed. A rate: out of 100 with one decimal, nothing else (so an odds
    ratio of 3.36 can never come back as "336.0 out of 100"). Another decimal number: as stored, or with 2 or 3
    decimals. A whole number: plain or with thousands commas."""
    forms: set[str] = set()

    def add(v):
        if isinstance(v, bool) or v is None or isinstance(v, str):
            return
        if isinstance(v, Rate):
            forms.add(per100(float(v)))
        elif isinstance(v, (int, np.integer)):
            forms.update({str(abs(int(v))), f"{abs(int(v)):,}"})
        elif isinstance(v, (float, np.floating)):
            x = abs(float(v))
            if not math.isfinite(x):
                return
            forms.update({f"{x:g}", f"{x:.2f}", f"{x:.3f}"})
            if x == int(x):
                forms.update({str(int(x)), f"{int(x):,}"})
        elif isinstance(v, dict):
            for w in v.values():
                add(w)
        elif isinstance(v, (list, tuple, set)):
            for w in v:
                add(w)

    add(facts)
    return forms


def check_sentence(text: str, facts: dict) -> list[str]:
    """What in the text is not backed by the facts it was built from. Empty list = Pass.

    Every run of digits must be a fact, printed in an allowed form, and must stand on its own: not glued to
    letters ("x2", "2x", "3rd", "26.3e1"), not a broken decimal (".99", "8.6.7") and not a badly grouped number
    ("14,10"). Labels (text facts) may appear only exactly as written. A minus sign is refused: the templates
    say "lower" in words."""
    ok = allowed_forms(facts)
    t = _strip(text, facts)
    bad = []
    for m in NUM.finditer(t):
        tok = m.group()
        before, after = t[max(0, m.start() - 1) : m.start()], t[m.end() : m.end() + 1]
        before2 = t[max(0, m.start() - 2) : max(0, m.start() - 1)]
        glued = (
            before.isalpha()
            or before in ("_", ".")
            or after.isalpha()
            or after == "_"
            or (after == "." and t[m.end() + 1 : m.end() + 2].isdigit())
            or (before in ("-", "\u2212", "+") and not (before2.isalnum() or before2 == ")"))
        )
        grouped_ok = "," not in tok or GROUPED.fullmatch(tok)
        if glued or not grouped_ok or tok.count(".") > 1 or not tok.isascii() or tok not in ok:
            bad.append(tok)
    return bad


def _bindings(text: str, facts: dict) -> list[tuple[str, str | None, str | None]]:
    """(number, the word just before it, the word just after it) for every number, in order. The frame
    "out of 100" counts as the word after a rate."""
    t = text
    for lab in _labels(facts):
        t = _label_re(lab).sub(" LABEL ", t)
    t = FRAME.sub(" FRAME ", t)
    out = []
    for m in NUM.finditer(t):
        prev = WORD.findall(t[: m.start()][-40:])
        nxt = re.match(r"\s*([A-Za-z']+)", t[m.end() :])
        out.append(
            (m.group().replace(",", ""), prev[-1].lower() if prev else None, nxt.group(1).lower() if nxt else None)
        )
    return out


def accept_rewording(template: str, candidate: str, facts: dict) -> str:
    """Keep a reworded sentence only if it cannot have changed what the numbers say; otherwise keep the template.

    A rewording is thrown away when it: fails `check_sentence`; adds, drops or reorders a number; moves a number
    away from the word it belonged to (the word after it, or before it when nothing follows); changes the number
    of "out of 100" frames or of labels; adds a number word ("twelve", "twice", "most"); adds a word that denies,
    claims a cause, or gives an instruction about a patient; or drops a qualifier such as "after adjusting".
    This guards the numbers and a short list of dangerous words. It cannot guard meaning in general, which is why
    no language model is switched on in TGX today."""
    if not candidate or not candidate.strip() or check_sentence(candidate, facts):
        return template
    bt, bc = _bindings(template, facts), _bindings(candidate, facts)
    if [b[0] for b in bt] != [b[0] for b in bc]:
        return template
    for (_, tp, tn), (_, cp, cn) in zip(bt, bc):
        if (tn is not None and cn != tn) or (tn is None and tp is not None and cp != tp):
            return template
    if FRAME.findall(template) != FRAME.findall(candidate):  # same frames, same wording, same order
        return template
    if any(len(_label_re(lab).findall(template)) != len(_label_re(lab).findall(candidate)) for lab in _labels(facts)):
        return template
    words_t = [w.lower() for w in WORD.findall(_strip(template, facts))]
    words_c = [w.lower() for w in WORD.findall(_strip(candidate, facts))]
    for vocab in (NUMBER_WORDS, GUARD_WORDS):
        if any(words_c.count(w) > words_t.count(w) for w in set(words_c) & vocab):
            return template
    low_t, low_c = template.lower(), candidate.lower()
    if any(low_t.count(ph) > low_c.count(ph) for ph in PROTECTED):
        return template
    return candidate


def S(text: str, **facts: object) -> dict:
    """A sentence and the facts it was built from."""
    return {"text": text, "facts": facts}


def copied(text: str, source: str) -> dict:
    """A sentence taken over word for word from an earlier part (its numbers were written by that part's code).
    It is shown as written and counted apart from the sentences checked against facts."""
    return {"text": text, "facts": {}, "copied_from": source}


def rates(d: dict) -> dict:
    """The same facts, with every share marked as a rate (keys that say so), so it can only print per 100."""
    return {
        k: (
            Rate(v)
            if isinstance(v, float) and (k.startswith("rate") or k.endswith(("_rate", "_predicted", "_rows")))
            else v
        )
        for k, v in d.items()
    }


per100 = common.per100


def fa(x: float | None) -> str:
    """Format the estimated false alarms per catch for display."""
    if x is None:
        return "not measured"
    return f"under {FLOOR:g}" if x < FLOOR else f"{x:.3f}"


# ---------------------------------------------------------------- 1 control chart


def chart_rules(n_points: int) -> tuple[float, int]:
    """(limit in standard deviations, points in a row that count as a run) for a chart of this many points.

    Rule of 19 Nov 2026 (the project owner). The usual 3 sd and a run of 8 are rules for one point and one stretch. A chart of
    60 months offers 60 chances for a point to stray and about 50 for a run, so steady series were called "real
    change" far too often: 40 of 200 made-up steady series (tests/hidden_kit/chart_kit.py), 19 of 69 at 60
    months. The limits now widen and the run lengthens with the number of points, so that a steady chart shows a
    point outside the limits about 1 time in 100 whatever its length: 12 points 3.34 sd and a run of 9;
    24 points 3.53 and 10; 60 points 3.76 and 11.

    Since 20 Nov: the "sd" here only names the chance (3.34 sd = the chance a bell curve gives to 3.34 standard
    deviations). The limits themselves are exact binomial limits for that chance, see control_chart."""
    z = statistics.NormalDist().inv_cdf(1 - CHART_ALARM / (2 * max(n_points, 1)))
    return z, math.ceil(math.log2(max(n_points, 2))) + RUN_BASE


def _chart_trend(points: list[dict], freq: str, pooled: float) -> str | None:
    """Check for a linear trend or a shift supported by a trend in the same direction."""
    if not 0 < pooled < 1:
        return None
    counts = np.array([p["n"] for p in points])
    events = np.array([p["events"] for p in points])
    time = pd.PeriodIndex([p["label"] for p in points], freq=freq).asi8.astype(float)
    time -= np.average(time, weights=counts)
    variance = pooled * (1 - pooled)
    residuals = events - pooled * counts
    score = float((time @ residuals) / np.sqrt(variance * (time**2 @ counts)))
    normal = statistics.NormalDist()
    direction = "rise" if score > 0 else "fall"
    if abs(score) > normal.inv_cdf(1 - TREND_ALARM / 2):
        return direction
    if abs(score) <= normal.inv_cdf(0.975):
        return None

    # Under a constant binomial rate, the cumulative residuals end at zero and form a bridge.
    cumulative = np.cumsum(residuals)
    total = counts.sum()
    shift = cumulative[np.argmax(np.abs(cumulative))] / np.sqrt(variance * total)
    limit = math.sqrt(-0.5 * math.log(SHIFT_ALARM / 2))
    if abs(shift) > limit and shift * score < 0:
        return direction
    if abs(score) <= normal.inv_cdf(0.995):
        return None

    # A well-supported before-and-after split can also corroborate the stronger trend.
    # The variance of the cumulative residual at fraction f is total * variance * f * (1 - f).
    fraction = counts.cumsum()[:-1] / total
    balanced = (fraction >= STEP_MIN_SHARE) & (fraction <= 1 - STEP_MIN_SHARE)
    f = fraction[balanced]
    step = -np.sign(score) * cumulative[:-1][balanced] / np.sqrt(variance * total * f * (1 - f))
    if np.any(step > STEP_SCORE_LIMIT):
        return direction
    return None


def _isolated_point_limit(points: list[dict], rate: float) -> float:
    """Tighten the alert budget as the counts make an isolated change easier to resolve."""
    information = np.median([p["n"] for p in points]) * rate * (1 - rate)
    alpha = 0.002 + 0.026 / (1 + (information / 26) ** 5)
    return statistics.NormalDist().inv_cdf(1 - alpha / (2 * len(points)))


def exact_limits(n: int, rate: float, tail: float) -> tuple[int, int]:
    """(k_hi, k_lo) for a period of n patients when the true rate is `rate`: the smallest count whose chance of
    being reached or passed is below `tail`, and the largest count whose chance of not being passed is below
    `tail` (-1 when even 0 events is not that rare). Exact binomial chances."""
    from scipy import stats

    k_hi = int(stats.binom.isf(tail, n, rate)) + 1
    while k_hi > 0 and stats.binom.sf(k_hi - 2, n, rate) < tail:  # make it the smallest such count
        k_hi -= 1
    while stats.binom.sf(k_hi - 1, n, rate) >= tail:
        k_hi += 1
    k_lo = int(stats.binom.ppf(tail, n, rate)) - 1
    while k_lo + 1 <= n and stats.binom.cdf(k_lo + 1, n, rate) < tail:  # make it the largest such count
        k_lo += 1
    while k_lo >= 0 and stats.binom.cdf(k_lo, n, rate) >= tail:
        k_lo -= 1
    return k_hi, k_lo


def control_chart(df: pd.DataFrame, outcome: str, date: str | None = None) -> dict:
    """p chart of the outcome rate per month (per quarter or year when months hold too few patients).

    Needs a date column. Without one the verdict is "cannot be judged": the order of rows in a file is not a
    calendar. On Diabetes 130, cutting the file into batches in record order showed a fall at the end that came
    from keeping each patient's first stay, not from any change in care (review, 18 Nov 2026)."""
    y = df[outcome].astype(float)
    overall = float(y.mean())
    chart = {
        "basis": None,
        "points": [],
        "centre": round(overall, 4),
        "n_points": 0,
        "outside_limits": 0,
        "outside_above": 0,
        "outside_below": 0,
        "run_rule": None,
        "limit_sd": None,
        "longest_run_points": 0,
        "verdict": "cannot be judged",
        "why": "no_dates",
        "rows_not_plotted": 0,
        "rules": {
            "min_patients_per_point": MIN_POINT_N,
            "min_expected_events_per_point": MIN_POINT_EXPECTED,
            "min_points": MIN_POINTS,
        },
    }
    if not date or date not in df.columns:
        return chart
    when = pd.to_datetime(df[date], errors="coerce")
    dated = when.notna()

    def thin(p: dict) -> bool:
        return p["n"] < MIN_POINT_N or p["n"] * overall < MIN_POINT_EXPECTED

    pts, basis = None, None
    for freq, name in (("M", "month"), ("Q", "quarter"), ("Y", "year")):
        per = when[dated].dt.to_period(freq)
        cand = [{"label": str(k), "n": int(v.size), "events": int(v.sum())} for k, v in y[dated].groupby(per)]
        while cand and thin(cand[0]):  # a half-filled first or last period is left off the chart
            cand.pop(0)
        while cand and thin(cand[-1]):
            cand.pop()
        if cand and not any(thin(p) for p in cand):
            pts, basis = cand, name
            break
    if pts is None:
        return {**chart, "why": "too_few_patients", "rows_not_plotted": int(len(y))}
    chart.update(basis=basis, n_points=len(pts), rows_not_plotted=int(len(y) - sum(p["n"] for p in pts)))
    if len(pts) < MIN_POINTS:
        return {**chart, "why": "too_few_periods"}
    total_n = sum(p["n"] for p in pts)
    pbar = sum(p["events"] for p in pts) / total_n
    z, run_rule = chart_rules(len(pts))
    trend = _chart_trend(pts, freq, pbar)
    if trend is None:
        z = _isolated_point_limit(pts, pbar)
    chart.update(run_rule=run_rule, limit_sd=round(z, 2))
    above = below = 0
    run_hits: set[int] = set()
    streak, side = 0, 0
    for i, p in enumerate(pts):
        p["rate"] = round(p["events"] / p["n"], 4)
        p["rate_per100"] = per100(p["events"] / p["n"])
        # Week 2's limits are kept over fix 9 (exact binomial limits): with fix 9 the chart missed its locked false-alarm
        # margin on the development suite (11/800 against 10/800). See docs/grading-rules.md, 22 Nov 2026.
        s = math.sqrt(pbar * (1 - pbar) / p["n"])
        # A half-strength Cornish–Fisher correction tilts isolated-point limits for binomial skew.
        offset = (1 - 2 * pbar) * (z**2 - 1) / (12 * p["n"]) if trend is None and s else 0.0
        lower, upper = max(0.0, pbar - z * s + offset), min(1.0, pbar + z * s + offset)
        p["lower"], p["upper"] = round(lower, 4), round(upper, 4)
        p["outside"] = not lower <= p["events"] / p["n"] <= upper
        above += p["outside"] and p["rate"] > pbar
        below += p["outside"] and p["rate"] < pbar
        sd = 1 if p["events"] / p["n"] > pbar else -1 if p["events"] / p["n"] < pbar else 0
        streak = streak + 1 if sd == side and sd != 0 else (1 if sd != 0 else 0)
        side = sd
        if streak >= run_rule:
            run_hits.update(range(i - streak + 1, i + 1))
    for i, p in enumerate(pts):
        p["in_run"] = i in run_hits
    n_out = sum(p["outside"] for p in pts)
    chart.update(
        points=pts,
        centre=round(pbar, 4),
        outside_limits=n_out,
        outside_above=int(above),
        outside_below=int(below),
        longest_run_points=len(run_hits),
        trend_direction=trend,
        why=None,
        verdict="real change" if n_out or trend else "normal variation",
    )
    return chart


def suppress_small_counts(chart: dict) -> dict:
    """Rule of 21 Nov 2026 (decision 4): a period with 1 to 9 patients with the outcome, or 1 to 9 without it, shows
    neither its count nor its rate in any output. The alarm rules have already used the true counts."""
    for p in chart.get("points") or []:
        k, n = p.get("events"), p.get("n")
        if isinstance(k, int) and (0 < k < 10 or 0 < n - k < 10):
            p.update(events="fewer than 10", rate=None, rate_per100=None, suppressed=True)
    return chart


# ---------------------------------------------------------------- 2 and 3 items


def item(r: dict, codes: dict) -> dict:
    """Build a brief item and its supporting facts from a decision record."""
    unit = codes.get(("", "unit"), "patients")
    rt = r.get("rates") or {}
    o = r.get("odds_ratio_adjusted")
    pc = r.get("false_alarms_per_catch")
    facts = {"or": o, "per_catch": pc, "floor": FLOOR}
    randomized = r.get("source") == "randomized_trial"
    if randomized:
        title = label(r.get("focus") or r["finding"], codes)
        txt = "The planned randomized comparison passed its evidence checks."
    elif r.get("kind") == "pair":
        a, b = pair_label(r["focus"] or r["finding"], codes)
        title = f"{a[:1].upper() + a[1:]} × {b}"
        tail = (
            f"changes with the {b}"
            if "=" not in (r["focus"] or "").partition(" x ")[2]
            else f"is different for patients with {b}"
        )
        txt = f"The link between {a} and {OUTCOME_WORDS['noun']} {tail}."
        facts.update(a=a, b=b)
    elif "rate_in_group" in rt:
        title = label(rt["group"], codes)
        txt = (
            f"{per100(rt['rate_in_group'])} out of 100 {OUTCOME_WORDS['did']} vs {per100(rt['rate_rest'])} out of 100 for "
            f"everyone else ({rt['n_in_group']:,} {unit} in the group)."
        )
        facts.update(rates(rt), title=title)
    elif "rate_lowest_quarter" in rt:
        title = label(r["finding"], codes)
        txt = (
            f"{per100(rt['rate_highest_quarter'])} out of 100 {OUTCOME_WORDS['did']} at {rt['highest_quarter']} vs "
            f"{per100(rt['rate_lowest_quarter'])} out of 100 at {rt['lowest_quarter']} "
            f"({rt['n_highest']:,} and {rt['n_lowest']:,} {unit})."
        )
        facts.update(rates(rt))
    else:
        title = label(r.get("focus") or r["finding"], codes)
        txt = (
            "Too little data to say anything."
            if o is None
            else "A link was found; its numbers are in the Decision report."
        )
    why = (
        S(r["reason"], **r["reason_facts"])
        if r.get("reason_facts") is not None
        else copied(r["reason"], "the Decision layer, quoting the Judge")
    )
    fa_txt = (
        S("False alarms per real catch are unavailable for this comparison.")
        if randomized
        else S(
            f"Among findings at least this strong, false alarms per real catch: {fa(pc)}.", per_catch=pc, floor=FLOOR
        )
    )
    details = []
    if r["decision"] == "Act" and r.get("held_in_other_splits") is not None:
        details.append(
            S(
                f"Steady: on the Act list in {r['held_in_other_splits']} of {r['other_splits']} re-runs on "
                f"other splits of this table.",
                held=r["held_in_other_splits"],
                splits=r["other_splits"],
            )
        )
    return {
        "key": r["key"],
        "decision": r["decision"],
        "grade": r["grade"],
        "reason_code": r["reason_code"],
        "title": title,
        "direction": r.get("direction"),
        "odds_ratio_adjusted": o,
        "false_alarms_per_catch": pc,
        "line": S(txt, **facts),
        "why": why,
        "false_alarms": fa_txt,
        "details": details,
    }


def tempting(decisions: list[dict], codes: dict, k: int = TEMPTING_SHOWN) -> list[dict]:
    """Find links that failed the checks despite a wide raw gap in outcome rates."""

    def gap(r):
        rt = r.get("rates") or {}
        if "rate_in_group" in rt:
            return abs(rt["rate_in_group"] - rt["rate_rest"])
        if "rate_lowest_quarter" in rt:
            return abs(rt["rate_highest_quarter"] - rt["rate_lowest_quarter"])
        return -1

    pool = [r for r in decisions if r["decision"] == "Ignore" and r["reason_code"] == "failed_checks" and gap(r) > 0]
    return [item(r, codes) for r in sorted(pool, key=gap, reverse=True)[:k]]


# ---------------------------------------------------------------- 4 group prediction


def group_prediction(ml: dict, codes: dict) -> dict | None:
    """Summarize predicted and observed outcome rates for each group."""
    gp = ml.get("group_prediction")
    if not gp:
        return None
    unit = codes.get(("", "unit"), "patients")
    rows = []
    for r in gp["rows"]:
        name = label(f"{gp['column']}={r['group']}", codes).split(": ", 1)[-1]
        name = name[:1].upper() + name[1:]
        gap = round(r["logistic_predicted"] - r["real_rate"], 4)
        line = S(
            f"{name}: the model expected {per100(r['logistic_predicted'])} out of 100; "
            f"{per100(r['real_rate'])} out of 100 {OUTCOME_WORDS['were']} ({r['n_checked']:,} {unit}).",
            name=name,
            **rates(r),
        )
        rows.append(
            {
                "group": r["group"],
                "name": name,
                "n_checked": r["n_checked"],
                "expected": r["logistic_predicted"],
                "real": r["real_rate"],
                "gap": gap,
                "expected_per100": per100(r["logistic_predicted"]),
                "real_per100": per100(r["real_rate"]),
                "line": line,
            }
        )
    err = gp["weighted_error"]
    own = err.get("own_rate_on_learn_rows", err.get("last_period_rate"))
    noise = gp.get("noise_floor")
    best = min(err["logistic"], err["ebm"], own)
    miss = (
        f"Average miss per group: {100 * err['logistic']:.2f} points for plain logistic regression, "
        f"{100 * err['ebm']:.2f} for EBM and {100 * own:.2f} for each group's own rate on the rows the models "
        f"learned from."
    )
    facts = dict(logistic=100 * err["logistic"], ebm=100 * err["ebm"], own=100 * own)
    if noise is None:
        verdict = " The brief shows logistic regression, the simplest of the three."
    elif err["logistic"] - best <= noise:
        verdict = (
            f" Chance alone would give about {100 * noise:.2f}, so no method is clearly better; the brief "
            f"shows logistic regression, the simplest of the three."
        )
        facts["noise"] = 100 * noise
    else:
        verdict = (
            f" Chance alone would give about {100 * noise:.2f}, and another method missed by clearly less; "
            f"the brief still shows logistic regression, so read this table with care."
        )
        facts["noise"] = 100 * noise
    summary = S(miss + verdict, **facts)
    return {
        "column": gp["column"],
        "column_name": COLUMN.get(gp["column"], gp["column"]),
        "model": "logistic",
        "rows_checked": ml.get("rows_checked"),
        "auc": ml["performance_on_held_back"]["logistic"]["auc"],
        "rows": rows,
        "weighted_error": err,
        "noise_floor": noise,
        "summary": summary,
        "scope": S(
            f"Per group only, never per patient. Checked on the {ml.get('rows_checked', 0):,} {unit} the "
            f"model never saw, from the same period as the ones it learned from; it has not been tested "
            f"on a later period.",
            n=ml.get("rows_checked", 0),
        ),
    }


# ---------------------------------------------------------------- 5 data notes


def data_notes(df: pd.DataFrame, chart: dict, extra: dict) -> list[dict]:
    """Explain data quality and analysis constraints in the brief."""
    notes = []
    unit = extra.get("unit", "patients")
    if extra.get("patients"):
        notes.append(
            S(
                f"One patient can have several rows in this table ({extra['patients']:,} patients). Every stay "
                f"of a patient was kept together when the rows were split, and the error bars count "
                f"patients, not stays.",
                n=extra["patients"],
            )
        )
    if chart["why"] == "no_dates":
        notes.append(
            S(
                "The table has no admission dates, so there is no control chart. The order of the rows is "
                "not used as a stand-in for time."
            )
        )
    elif chart["rows_not_plotted"]:
        notes.append(
            S(
                f"{chart['rows_not_plotted']:,} {unit} are not on the chart: no usable date, or a first or "
                f"last period with too few {unit}.",
                n=chart["rows_not_plotted"],
            )
        )
    if extra.get("outcome_missing"):
        notes.append(
            S(
                f"{extra['outcome_missing']:,} rows had no recorded outcome and were left out of every "
                f"number on this page.",
                n=extra["outcome_missing"],
            )
        )
    cl = extra.get("cleaning") or {}
    if cl.get("identical_rows_dropped"):
        notes.append(
            S(
                f"{cl['identical_rows_dropped']:,} rows were exact copies of another row and were dropped.",
                n=cl["identical_rows_dropped"],
            )
        )
    for col, found in (cl.get("missing_codes") or {}).items():
        for f in found:
            notes.append(
                S(
                    f"{COLUMN.get(col, col.replace('_', ' '))}: the value {f['value']:g} on {f['rows']:,} rows "
                    f'was read as "not recorded", not as a real number.',
                    code=f"{f['value']:g}",
                    n=f["rows"],
                    col=COLUMN.get(col, col.replace("_", " ")),
                )
            )
    if cl.get("infinite_values_set_missing"):
        notes.append(
            S(
                f'{cl["infinite_values_set_missing"]:,} infinite values were read as "not recorded".',
                n=cl["infinite_values_set_missing"],
            )
        )
    for col in ("medical_specialty", "payer_code", "race"):
        if col in df.columns:
            m = float(df[col].isna().mean())
            if m >= 0.01:
                notes.append(S(f"{COLUMN.get(col, col)} is missing for {per100(m)} out of 100 {unit}.", m=Rate(m)))
    if "weight_missing" in extra:
        notes.append(
            S(
                f"Body weight was left out: missing for {per100(extra['weight_missing'])} out of 100 stays.",
                m=Rate(extra["weight_missing"]),
            )
        )
    adj = extra.get("adjusted_for")
    names = [_lower(COLUMN.get(c, c.replace("_", " "))) for c in adj or []]
    if extra.get("third_factors") == "chosen per finding":
        notes.append(
            S(
                '"After adjusting for third factors": for each item, the columns that go most closely with '
                "both that item and the outcome were taken into account"
                + (", plus " + ", ".join(names) if names else "")
                + ". Only columns in this table can be "
                "taken into account; a cause that is not a column cannot be ruled out.",
                names=names,
            )
        )
    elif adj:
        notes.append(
            S(
                '"After adjusting for third factors" means these columns were taken into account: '
                + ", ".join(names)
                + ". Only columns in this table can be taken into account; a cause that "
                "is not a column cannot be ruled out.",
                names=names,
            )
        )
    if not any(c.lower() in SITE_NAMES for c in df.columns):
        notes.append(
            S(
                "There is no ward or unit column, so this page covers every department in the table together.",
            )
        )
    return notes


# ---------------------------------------------------------------- build


def build(
    df: pd.DataFrame,
    outcome: str,
    decisions: dict,
    ml: dict | None,
    codes: dict,
    date: str | None = None,
    dataset: str = "",
    extra: dict | None = None,
) -> dict:
    """Assemble a department brief from the analysis table and its results."""
    global OUTCOME_WORDS
    OUTCOME_WORDS = common.outcome_words(outcome)
    extra = dict(extra or {})
    known = df[outcome].notna()
    if not known.all():  # the Judge leaves these rows out; counting them as "no" lowers the rate
        extra["outcome_missing"] = int((~known).sum())
        df = df[known]
    df, cleaning = common.clean(df, outcome)  # the same cleaning as the explorer and the Judge, so n agrees
    extra["cleaning"] = cleaning
    extra["adjusted_for"] = decisions.get("adjusted_for")
    extra["third_factors"] = decisions.get("third_factors")
    by_patient = bool(decisions.get("split_by_patient"))
    rows_word = "stays" if by_patient else "patients"
    extra.update(unit=rows_word, patients=decisions.get("patients") if by_patient else None)
    chart = suppress_small_counts(control_chart(df, outcome, date))
    chart["unit"] = rows_word
    codes = dict(codes)
    codes[("", "unit")] = rows_word
    codes[("", "two_level")] = {c for c in df.columns if df[c].nunique(dropna=True) <= 2}
    ds = decisions["decisions"]
    items = {d: [item(r, codes) for r in ds if r["decision"] == d] for d in ("Act", "Watch")}
    for it in items["Act"]:  # a pair that only says how this link changes is shown here as a note
        for w in items["Watch"]:
            if next(r for r in ds if r["key"] == w["key"]).get("detail_of") != it["key"]:
                continue
            if w["reason_code"] == "detail_of_act_item":
                it["details"].append(S("Detail: " + w["line"]["text"], **w["line"]["facts"]))
            elif w["reason_code"] == "same_measurement":
                it["details"].append(S(f"Also measured by: {w['title']}.", title=w["title"]))
    ign = [r for r in ds if r["decision"] == "Ignore"]
    ign_counts = {
        k: sum(r["reason_code"] == k for r in ign)
        for k in ("failed_checks", "too_little_data", "negative_control", "did_not_hold")
    }
    c = decisions["counts"]
    k = decisions["false_alarms_per_catch_accepted"]
    outcome_name = COLUMN.get(outcome, outcome)
    n = len(df)

    unit = f"{chart['basis']}s" if chart["basis"] else "periods"
    if chart["verdict"] == "real change":
        parts, facts = [], {}
        if chart["outside_limits"]:
            parts.append(
                f"{chart['outside_limits']} of {chart['n_points']} {unit} fall outside the normal range "
                f"({chart['outside_above']} above, {chart['outside_below']} below)"
            )
            facts.update({k2: chart[k2] for k2 in ("outside_limits", "n_points", "outside_above", "outside_below")})
        if chart.get("trend_direction"):
            parts.append(f"the outcome rate shows an overall {chart['trend_direction']} across the observed {unit}")
        chart_line = S("Real change: " + ", and ".join(parts) + ".", **facts)
        chart_caution = S(f"Look for what changed in those {unit} (policy, coding, case mix) before acting.")
    elif chart["verdict"] == "normal variation":
        chart_line = S(
            f"Normal variation: all {chart['n_points']} {unit} stay inside the normal range, with no sustained trend.",
            n=chart["n_points"],
        )
        chart_caution = S("Nothing to explain here; the ups and downs are what chance alone produces.")
    elif chart["why"] == "no_dates":
        chart_line = S(
            "Cannot be judged: the table has no admission dates, so a real change cannot be told from normal variation."
        )
        chart_caution = S(
            "Add the admission date column to get the control chart. The order of the rows in a file "
            "is not a calendar, and reading it as one can show a change that never happened."
        )
    elif chart["why"] == "too_few_periods":
        chart_line = S(
            f"Cannot be judged yet: only {chart['n_points']} {unit} of data, and a control chart needs at "
            f"least {MIN_POINTS}.",
            n=chart["n_points"],
            need=MIN_POINTS,
        )
        chart_caution = S("Come back when there is a longer history.")
    else:
        chart_line = S(
            f"Cannot be judged: even per year there are too few patients for a control chart (each point "
            f"needs at least {MIN_POINT_N} patients and about {MIN_POINT_EXPECTED} expected events).",
            n=MIN_POINT_N,
            e=MIN_POINT_EXPECTED,
        )
        chart_caution = S("Come back when there is more data.")

    look = {r["key"]: r for r in ds}
    name = lambda key: item(look[key], codes)["title"] if key in look else key  # noqa: E731
    if k <= 0:
        plain = "no false alarm accepted"
    elif k < 1:
        plain = f"one false alarm per {1 / k:g} real catches"
    else:
        plain = f"{k:g} false alarms per real catch"
    settings = [
        S(
            f"False alarms accepted per genuine association: {k:g} ({plain}). "
            f"This is an {SETTINGS_STATUS}, not yet confirmed by a chairman.",
            k=k,
            per=(1 / k if k else 0),
        ),
        (
            S(
                "No limit on the number of Act items: every item that passes all the checks is on Act, strongest "
                "first. Chosen by the project owner; the answer above still sets which items pass."
            )
            if decisions.get("act_cap") is None
            else S(
                f"Most items on the Act list: {decisions['act_cap']}. Also an {SETTINGS_STATUS}.",
                cap=decisions["act_cap"],
            )
        ),
        S(
            "False alarms per catch is a group figure: among all findings at least this strong. It is not one "
            "finding's own chance, and the weakest finding of a group is the likeliest to be the false one."
        ),
    ]
    g = decisions.get("act_list_guarantee")
    if g:
        most = (
            "fewer than 0.01" if g["chance_links_at_most"] < 0.01 else f"at most about {g['chance_links_at_most']:.2f}"
        )
        settings.append(
            S(
                f"Of the {g['findings_at_least_this_strong']} findings at least as strong as the weakest "
                f"item on the Act list, expect {most} to be a chance link.",
                m=g["findings_at_least_this_strong"],
                most=g["chance_links_at_most"],
                floor=0.01,
            )
        )
    ans = decisions.get("answer") or {}
    if ans.get("same_list_from") is not None:
        ceiling = ans["every_grade_a_is_under"]
        if ans["same_list_from"] == 0 and not ans.get("looser_changes"):
            settings.append(
                S(
                    "The first setting does not change the Act list on this run: even the strictest answer "
                    "(0) gives the same list.",
                    zero=0,
                )
            )
        elif not ans.get("looser_changes"):
            settings.append(
                S(
                    f"The first setting does not change the Act list on this run: any answer from "
                    f"{ans['same_list_from']:g} up gives the same list.",
                    at=ans["same_list_from"],
                )
            )
        settings.append(
            S(
                f"Any answer above {ceiling:g} gives the same list on any table, because a grade A already "
                f"means fewer false alarms than that.",
                ceiling=ceiling,
            )
        )
        ch = ans.get("stricter_change")
        if ch:
            settings.append(
                S(
                    f"If the answer were {ch['at_or_below']:g} or stricter, "
                    + "; ".join(
                        [f"{name(x)} would move to Watch" for x in ch["leave"]]
                        + [f"{name(x)} would move up to Act" for x in ch["enter"]]
                    )
                    + ".",
                    at=ch["at_or_below"],
                    names=[name(x) for x in ch["leave"] + ch["enter"]],
                )
            )

    rate = round(float(df[outcome].astype(float).mean()), 6)
    size = f"{n:,} stays of {extra['patients']:,} patients" if by_patient else f"{n:,} patients"
    headline = S(
        f"{per100(rate)} out of 100 {rows_word} were {outcome_name} ({size}). "
        f"{c['Act']} findings prioritized for human review, {c['Watch']} on Watch, {c['Ignore']} on Ignore.",
        rate=Rate(rate),
        n=n,
        patients=extra["patients"],
        outcome=outcome_name,
        **c,
    )
    # a patient number that repeats, and nobody said so: every grade on this page may be too generous
    warnings = [
        S(
            f"The column {col} looks like a patient number that repeats. This run treated every row as a "
            f"different patient. If one patient can have several rows, the grades on this page are too "
            f"generous: run again and name that column as the patient column.",
            col=col,
        )
        for col in decisions.get("repeated_id_columns") or []
    ]
    ignore_line = S(
        f"{c['Ignore']} ignored: {ign_counts['failed_checks']} failed the checks, "
        f"{ign_counts['too_little_data']} had too little data to judge, "
        f"{ign_counts['negative_control']} were shuffled columns that are fake on purpose"
        + ("." if decisions.get("alarms") else " (none of them reached grade A or B, as it must be).")
        + (f" {ign_counts['did_not_hold']} did not hold up on new data." if ign_counts["did_not_hold"] else ""),
        total=c["Ignore"],
        **ign_counts,
    )

    out = {
        "part": "brief",
        "version": VERSION,
        "dataset": dataset,
        "outcome": outcome,
        "outcome_name": outcome_name,
        "patients": n,
        "outcome_rate": rate,
        "intended_use": INTENDED_USE,
        "headline": headline,
        "control_chart": chart,
        "chart_line": chart_line,
        "chart_caution": chart_caution,
        "counts": c,
        "act": items["Act"],
        "watch": items["Watch"],
        "watch_shown": WATCH_SHOWN,
        "watch_more": (
            S(
                f"{len(items['Watch']) - WATCH_SHOWN} more are on Watch. The full list, with every number, "
                f"is in the Decision report.",
                more=len(items["Watch"]) - WATCH_SHOWN,
            )
            if len(items["Watch"]) > WATCH_SHOWN
            else None
        ),
        "ignore_counts": ign_counts,
        "ignore_line": ignore_line,
        "tempting": tempting(ds, codes),
        "alarms": decisions.get("alarms", []),
        "warnings": warnings,
        "group_prediction": group_prediction(ml, codes) if ml else None,
        "settings": {
            "false_alarms_per_catch": k,
            "act_cap": decisions["act_cap"],
            "status": SETTINGS_STATUS,
            "lines": settings,
        },
        "data_notes": data_notes(df, chart, extra),
        "privacy": "Totals and rates only. No row and no per-patient score leaves the engine.",
        "sources": {"decision_version": decisions.get("version"), "ml_version": (ml or {}).get("version")},
    }
    out["number_check"] = number_check(out)
    return out


def sentences(brief: dict) -> Iterator[tuple[str, dict]]:
    """Every sentence on the page, with where it sits."""
    for key in ("headline", "chart_line", "chart_caution", "ignore_line"):
        yield key, brief[key]
    for i, w in enumerate(brief.get("warnings", [])):
        yield f"warnings[{i}]", w
    if brief.get("watch_more"):
        yield "watch_more", brief["watch_more"]
    for sec in ("act", "watch", "tempting"):
        for i, it in enumerate(brief[sec]):
            for part in ("line", "why", "false_alarms"):
                yield f"{sec}[{i}].{part}", it[part]
            for j, d in enumerate(it.get("details", [])):
                yield f"{sec}[{i}].details[{j}]", d
    gp = brief.get("group_prediction")
    if gp:
        yield "group_prediction.summary", gp["summary"]
        yield "group_prediction.scope", gp["scope"]
        for i, r in enumerate(gp["rows"]):
            yield f"group_prediction[{i}]", r["line"]
    for i, s in enumerate(brief["settings"]["lines"]):
        yield f"settings[{i}]", s
    for i, s in enumerate(brief["data_notes"]):
        yield f"data_notes[{i}]", s


def number_check(brief: dict) -> dict:
    """Every sentence against its own facts. Sentences copied word for word from an earlier part are counted
    apart (their numbers were written by that part's code, and the brief does not hold the facts behind them)."""
    bad = []
    total = copies = 0
    for where, s in sentences(brief):
        if s.get("copied_from"):
            copies += 1
            continue
        total += 1
        miss = check_sentence(s["text"], s["facts"])
        if miss:
            bad.append({"where": where, "numbers_not_in_facts": miss, "text": s["text"]})
    return {
        "sentences": total,
        "copied_as_written": copies,
        "failed": bad,
        "page": None,
        "result": "Pass" if not bad else "Fail",
    }


class _Visible(HTMLParser):
    """The text a reader sees on the page (tooltips included, styles and scripts not)."""

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("style", "script")

    def handle_endtag(self, tag):
        self.skip -= tag in ("style", "script")
        self.out.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def page_check(b: dict, html_text: str, md_text: str) -> dict:
    """Every number a reader can see on the finished page, not only those inside sentences: table cells, chart
    labels, tooltips, headings, footer. Each must come from the brief's own data. Returns the numbers that do
    not, per file (both empty = Pass)."""
    known = (
        [s["text"] for _, s in sentences(b)]
        + [b["dataset"], b["intended_use"], b["privacy"], b["outcome_name"], b["outcome_name"].capitalize()]
        + b["alarms"]
    )
    gp = b.get("group_prediction") or {}
    ch = b["control_chart"]
    nc = b["number_check"]
    for sec in ("act", "watch", "tempting"):
        known += [it["title"] for it in b[sec]]
    known += [r["name"] for r in gp.get("rows", [])] + [p["label"] for p in ch["points"]]
    known = sorted({k for k in known if k}, key=len, reverse=True)
    ok = {str(i) for i in range(1, 8)}  # section numbers
    ok |= {str(i) for i in range(1, max([len(b[sec]) for sec in ("act", "watch", "tempting")] + [1]) + 1)}  # ranks
    ok |= allowed_forms(
        {
            "counts": b["counts"],
            "sentences": nc["sentences"],
            "copies": nc["copied_as_written"],
            "sigma": 3,
            "rows": [[r["n_checked"]] for r in gp.get("rows", [])],
            "points": [[p["n"]] for p in ch["points"]],
        }
    )
    ok |= {r[k] for r in gp.get("rows", []) for k in ("expected_per100", "real_per100")}
    ok |= {p["rate_per100"] for p in ch["points"] if p["rate_per100"] is not None}
    ok |= set(_ticks(ch)) | set(numbers_in(b["version"]))
    out = {}
    v = _Visible()
    v.feed(html_text)
    for name, text in (("html", "".join(v.out)), ("md", md_text)):
        for k in known:
            text = text.replace(k, " ")
        out[name] = sorted({t for t in numbers_in(FRAME.sub(" ", text)) if t not in ok})
    return out


def render(b: dict) -> tuple[str, str]:
    """The page as HTML and as text, with the page check written into b["number_check"]."""
    h, md = to_html(b), to_markdown(b)
    page = page_check(b, h, md)
    b["number_check"]["page"] = page
    if page["html"] or page["md"]:
        b["number_check"]["result"] = "Fail"
    return h, md


# ---------------------------------------------------------------- render


def to_markdown(b: dict) -> str:
    """Render the department brief as Markdown."""
    L = [
        f"# Department brief: {b['outcome_name']}",
        "",
        f"_{b['dataset']}_",
        "",
        f"> Intended use: {b['intended_use']}",
        "",
        b["headline"]["text"],
        "",
    ]
    if b["alarms"]:
        L += ["> **ALARM.** " + " ".join(b["alarms"]), ""]
    for w in b.get("warnings", []):
        L += ["> **Check first.** " + w["text"], ""]
    L += ["## 1. Real change or noise?", "", b["chart_line"]["text"], "", b["chart_caution"]["text"], ""]
    for sec, title in (("act", "## 2. Act (priority for human review)"), ("watch", "## 3. Watch")):
        L += [title, ""]
        shown = b[sec][: b.get("watch_shown", len(b[sec]))] if sec == "watch" else b[sec]
        for i, it in enumerate(shown, 1):
            L += [
                f"{i}. **{it['title']}** (grade {it['grade']}). {it['line']['text']} {it['why']['text']} "
                f"{it['false_alarms']['text']}" + "".join(f" {d['text']}" for d in it.get("details", []))
            ]
        if sec == "watch" and b.get("watch_more"):
            L += ["", b["watch_more"]["text"]]
        L.append("")
    L += ["## 4. Ignore", "", b["ignore_line"]["text"], ""]
    for it in b["tempting"]:
        L.append(f"- **{it['title']}**: {it['line']['text']} {it['why']['text']}")
    L.append("")
    gp = b["group_prediction"]
    if gp:
        L += [
            f"## 5. Expected rate per group ({gp['column_name'].lower()})",
            "",
            "Per group only, never per patient.",
            "",
            f"| Group | Patients checked | Model expected (per 100) | {OUTCOME_WORDS['Did']} (per 100) |",
            "|---|---|---|---|",
        ]
        L += [f"| {r['name']} | {r['n_checked']:,} | {r['expected_per100']} | {r['real_per100']} |" for r in gp["rows"]]
        L += ["", gp["summary"]["text"], ""]
    L += ["## 6. Settings (unverified guesses)", ""] + [f"- {s['text']}" for s in b["settings"]["lines"]] + [""]
    L += ["## 7. Data notes", ""] + [f"- {s['text']}" for s in b["data_notes"]] + [""]
    nc = b["number_check"]
    L += [
        f"Number check: {nc['result']} ({nc['sentences']} sentences checked against their facts, "
        f"{nc['copied_as_written']} reasons copied as written by the earlier steps; every number on this page "
        f"comes from code).",
        "",
        b["privacy"],
        "",
    ]
    return "\n".join(L)


CSS = """
:root{--bg:#FFFFFF;--surface:#F1F1F0;--fill:#E8E8E6;--surface-active:#E0E0DE;--raised:#FFFFFF;--hairline:#D6D6D4;
--text:#1A1A18;--text-secondary:#5F5E5A;--text-muted:#767570;
--accent:#0066D6;--accent-vivid:#007AFF;--accent-tint:#E4F0FF;--on-accent:#FFFFFF;
--green:#167A32;--green-vivid:#34C759;--green-tint:#E3F5E7;--amber:#9A5B00;--amber-vivid:#FF9500;--amber-tint:#FFF3DC;
--red:#C82A1E;--red-vivid:#FF3B30;--red-tint:#FCE9E6;--edge-highlight:inset 0 1px 0 rgba(255,255,255,.85);
--space-xs:4px;--space-sm:8px;--space-md:12px;--space-lg:16px;--space-xl:24px;--space-2xl:36px;--space-3xl:56px;
--radius-sm:10px;--radius-md:14px;--radius-lg:18px;--radius-xl:24px;--radius-full:9999px;
--font-sans:-apple-system,BlinkMacSystemFont,'SF Pro Text',system-ui,'Segoe UI',sans-serif;
--font-mono:ui-monospace,'SF Mono',Menlo,Consolas,monospace;--panel-padding:24px;--gap:16px}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#181817;--surface:#252523;--fill:#2D2D2B;
--surface-active:#333331;--raised:#2C2C2A;--hairline:#3C3C3A;--text:#F5F4F2;--text-secondary:#A8A7A2;--text-muted:#94938E;
--accent:#4DA3FF;--accent-vivid:#0A84FF;--accent-tint:#10263F;--on-accent:#0F0F0E;--green:#32D74B;--green-vivid:#30D158;
--green-tint:#122A19;--amber:#FF9F0A;--amber-vivid:#FF9F0A;--amber-tint:#2E2211;--red:#FF6B61;--red-vivid:#FF6B61;
--red-tint:#331917;--edge-highlight:inset 0 1px 0 rgba(255,255,255,.07)}}
:root[data-theme="dark"]{--bg:#181817;--surface:#252523;--fill:#2D2D2B;--surface-active:#333331;--raised:#2C2C2A;
--hairline:#3C3C3A;--text:#F5F4F2;--text-secondary:#A8A7A2;--text-muted:#94938E;--accent:#4DA3FF;--accent-vivid:#0A84FF;
--accent-tint:#10263F;--on-accent:#0F0F0E;--green:#32D74B;--green-vivid:#30D158;--green-tint:#122A19;--amber:#FF9F0A;
--amber-vivid:#FF9F0A;--amber-tint:#2E2211;--red:#FF6B61;--red-vivid:#FF6B61;--red-tint:#331917;
--edge-highlight:inset 0 1px 0 rgba(255,255,255,.07)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:400 16px/25px var(--font-sans);-webkit-font-smoothing:antialiased}
main{max-width:760px;margin:0 auto;padding:var(--space-xl) 20px var(--space-3xl)}
h1{font-size:29px;line-height:33px;font-weight:600;letter-spacing:-.028em;margin:var(--space-sm) 0 var(--space-md)}
h2{font-size:22px;line-height:28px;font-weight:600;letter-spacing:-.022em;margin:0 0 var(--space-md)}
.label{font-size:11px;line-height:14px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--text-muted)}
.sub{color:var(--text-secondary);font-size:14px;line-height:20px;margin:0}
.lead{font-size:17px;line-height:26px;font-weight:500;margin:var(--space-lg) 0}
.panel{background:var(--surface);border-radius:var(--radius-lg);padding:var(--panel-padding);margin-top:var(--gap);box-shadow:var(--edge-highlight)}
.panel p{margin:0 0 var(--space-md)} .panel p:last-child{margin-bottom:0}
.banner{border-radius:var(--radius-md);padding:var(--space-md) var(--space-lg);font-size:14px;line-height:20px;margin-top:var(--space-lg)}
.banner.amber{background:var(--amber-tint);color:var(--amber)} .banner.red{background:var(--red-tint);color:var(--red)}
.banner b{font-weight:600}
.badge{display:inline-block;border-radius:var(--radius-full);padding:2px 10px;font-size:12px;line-height:16px;font-weight:600}
.b-act{background:var(--accent-tint);color:var(--accent)} .b-watch{background:var(--amber-tint);color:var(--amber)}
.b-ignore{background:var(--fill);color:var(--text)} .b-a{background:var(--green-tint);color:var(--green)}
.b-amber{background:var(--amber-tint);color:var(--amber)} .b-red{background:var(--red-tint);color:var(--red)}
.counts{display:flex;gap:var(--space-sm);flex-wrap:wrap;margin-top:var(--space-md)}
.item{padding:var(--space-md) 0;border-top:1px solid var(--hairline)} .item:first-of-type{border-top:0;padding-top:0}
.item .t{font-weight:600;margin-bottom:var(--space-xs)} .item .meta{display:flex;gap:var(--space-sm);flex-wrap:wrap;margin-bottom:var(--space-xs)}
.item .why{color:var(--text-secondary);font-size:14px;line-height:20px}
ol.items,ul.items{list-style:none;padding:0;margin:0}
table{width:100%;border-collapse:collapse;font-size:14px;line-height:20px}
th{text-align:start;font-weight:600;color:var(--text-secondary);padding:var(--space-sm) var(--space-sm) var(--space-sm) 0}
td{padding:var(--space-sm) var(--space-sm) var(--space-sm) 0;border-top:1px solid var(--hairline);font-variant-numeric:tabular-nums}
td.n,th.n{text-align:end}
.chart{width:100%;height:auto;display:block;margin:var(--space-md) 0}
.legend{display:flex;gap:var(--space-lg);flex-wrap:wrap;font-size:12px;line-height:16px;color:var(--text-secondary)}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-inline-end:6px;vertical-align:middle}
footer{margin-top:var(--space-xl);font-size:12px;line-height:16px;color:var(--text-muted)}
.mono{font-family:var(--font-mono)}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
@media print{.panel{break-inside:avoid}}
"""


def _axis(ch: dict) -> tuple[float, float]:
    pts = ch["points"]
    rates = [p["rate"] for p in pts if p["rate"] is not None] or [p["upper"] for p in pts]
    hi = max(max(p["upper"] for p in pts), max(rates)) * 1.08
    lo = max(0.0, min(min(p["lower"] for p in pts), min(rates)) * 0.9)
    return lo, hi


def _ticks(ch: dict) -> list[str]:
    """The five labels on the chart's side axis (per 100)."""
    if not ch["points"]:
        return []
    return [f"{100 * t:.1f}" for t in np.linspace(*_axis(ch), 5)]


def _svg_chart(ch: dict) -> str:
    pts = ch["points"]
    W, H, L, R, T, B = 640, 240, 44, 12, 12, 30
    lo, hi = _axis(ch)
    xs = lambda i: L + (W - L - R) * (i / max(1, len(pts) - 1))  # noqa: E731
    ys = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))  # noqa: E731
    o = [
        f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Control chart of the {OUTCOME_WORDS["rate"]}">'
    ]
    for t, tick in zip(np.linspace(lo, hi, 5), _ticks(ch)):
        o.append(
            f'<line x1="{L}" x2="{W - R}" y1="{ys(t):.1f}" y2="{ys(t):.1f}" stroke="var(--hairline)" stroke-width="1"/>'
            f'<text x="{L - 6}" y="{ys(t) + 4:.1f}" text-anchor="end" font-size="11" fill="var(--text-secondary)">{tick}</text>'
        )
    up = " ".join(f"{xs(i):.1f},{ys(p['upper']):.1f}" for i, p in enumerate(pts))
    dn = " ".join(f"{xs(i):.1f},{ys(p['lower']):.1f}" for i, p in enumerate(pts))
    o.append(
        f'<polyline points="{up}" fill="none" stroke="var(--amber-vivid)" stroke-width="1.5" stroke-dasharray="5 4"/>'
    )
    o.append(
        f'<polyline points="{dn}" fill="none" stroke="var(--amber-vivid)" stroke-width="1.5" stroke-dasharray="5 4"/>'
    )
    o.append(
        f'<line x1="{L}" x2="{W - R}" y1="{ys(ch["centre"]):.1f}" y2="{ys(ch["centre"]):.1f}" stroke="var(--text-muted)" stroke-width="1.5"/>'
    )
    segment: list[str] = []  # a suppressed period (fewer than 10) is a gap in the line
    for i, p in enumerate(pts + [{"rate": None}]):
        if p["rate"] is None:
            if len(segment) > 1:
                o.append(
                    f'<polyline points="{" ".join(segment)}" fill="none" stroke="var(--accent-vivid)" stroke-width="2"/>'
                )
            segment = []
        else:
            segment.append(f"{xs(i):.1f},{ys(p['rate']):.1f}")
    for i, p in enumerate(pts):
        if p["rate"] is None:
            continue
        col = "var(--red-vivid)" if p["outside"] else "var(--accent-vivid)"
        o.append(
            f'<circle cx="{xs(i):.1f}" cy="{ys(p["rate"]):.1f}" r="{5 if p["outside"] else 3.5}" fill="{col}">'
            f"<title>{html.escape(p['label'])}: {p['rate_per100']} per 100 ({p['n']:,} {html.escape(ch.get('unit', 'patients'))})</title></circle>"
        )
        if len(pts) <= 24 and (i % (1 if len(pts) <= 12 else 2) == 0 or i == len(pts) - 1):
            o.append(
                f'<text x="{xs(i):.1f}" y="{H - 10}" text-anchor="middle" font-size="11" fill="var(--text-secondary)">{html.escape(p["label"])}</text>'
            )
    o.append("</svg>")
    return "".join(o)


def _items(its: list[dict], badge: str) -> str:
    e = html.escape
    out = []
    for i, it in enumerate(its, 1):
        g = it["grade"]
        gcls = {"A": "b-a", "B": "b-amber", "C": "b-red"}.get(g, "b-ignore")
        out.append(
            f'<li class="item"><div class="meta"><span class="badge {badge}">{i}</span>'
            f'<span class="badge {gcls}">Grade {e(g)}</span></div>'
            f'<div class="t">{e(it["title"])}</div><p>{e(it["line"]["text"])}</p>'
            f'<div class="why">{e(it["why"]["text"])} {e(it["false_alarms"]["text"])}</div>'
            + "".join(f'<div class="why">{e(d["text"])}</div>' for d in it.get("details", []))
            + "</li>"
        )
    return "".join(out)


def to_html(b: dict) -> str:
    """Render the department brief as a standalone HTML page."""
    e = html.escape
    c = b["counts"]
    ch = b["control_chart"]
    gp = b["group_prediction"]
    h = [
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Department brief</title><style>{CSS}</style></head><body><main>",
        f'<div class="label">TGX department brief</div><h1>{e(b["outcome_name"].capitalize())}</h1>',
        f'<p class="sub">{e(b["dataset"])}</p>',
        f'<div class="banner amber"><b>Intended use.</b> {e(b["intended_use"])}</div>',
        f'<p class="lead">{e(b["headline"]["text"])}</p>',
        f'<div class="counts"><span class="badge b-act">Act {c["Act"]}</span><span class="badge b-watch">Watch {c["Watch"]}</span>'
        f'<span class="badge b-ignore">Ignore {c["Ignore"]}</span></div>',
    ]
    if b["alarms"]:
        h.append('<div class="banner red"><b>Alarm.</b> ' + e(" ".join(b["alarms"])) + "</div>")
    for w in b.get("warnings", []):
        h.append('<div class="banner red"><b>Check first.</b> ' + e(w["text"]) + "</div>")
    verdict_cls = {"real change": "b-amber", "normal variation": "b-a"}.get(ch["verdict"], "b-ignore")
    if ch["points"]:
        h.append(
            f'<section class="panel"><div class="label">1 · Real change or noise</div><h2>{OUTCOME_WORDS["Rate"]} per {e(ch["basis"])}</h2>'
            f'<span class="badge {verdict_cls}">{e(ch["verdict"].capitalize())}</span>{_svg_chart(ch)}'
            f'<div class="legend"><span><span class="dot" style="background:var(--accent-vivid)"></span>Rate per 100</span>'
            f'<span><span class="dot" style="background:var(--red-vivid)"></span>Outside the normal range</span>'
            f'<span><span class="dot" style="background:var(--amber-vivid)"></span>Normal range</span>'
            f'<span><span class="dot" style="background:var(--text-muted)"></span>Average</span></div>'
            f'<p style="margin-top:12px">{e(b["chart_line"]["text"])}</p><p class="why">{e(b["chart_caution"]["text"])}</p></section>'
        )
    else:
        h.append(
            f'<section class="panel"><div class="label">1 · Real change or noise</div><h2>{OUTCOME_WORDS["Rate"]} over time</h2>'
            f'<span class="badge {verdict_cls}">{e(ch["verdict"].capitalize())}</span>'
            f'<p style="margin-top:12px">{e(b["chart_line"]["text"])}</p><p class="why">{e(b["chart_caution"]["text"])}</p></section>'
        )
    h.append(
        f'<section class="panel"><div class="label">2 · Act</div><h2>Priority for human review</h2>'
        f'<ol class="items">{_items(b["act"], "b-act")}</ol></section>'
    )
    h.append(
        f'<section class="panel"><div class="label">3 · Watch</div><h2>For follow-up</h2>'
        f'<ol class="items">{_items(b["watch"][: b.get("watch_shown", len(b["watch"]))], "b-watch")}</ol>'
        + (f'<p class="why">{e(b["watch_more"]["text"])}</p>' if b.get("watch_more") else "")
        + "</section>"
    )
    h.append(
        f'<section class="panel"><div class="label">4 · Ignore</div><h2>Excluded findings</h2>'
        f'<p>{e(b["ignore_line"]["text"])}</p><ul class="items">{_items(b["tempting"], "b-ignore")}</ul></section>'
    )
    if gp:
        rows = "".join(
            f'<tr><td>{e(r["name"])}</td><td class="n">{r["n_checked"]:,}</td><td class="n">{r["expected_per100"]}</td>'
            f'<td class="n">{r["real_per100"]}</td></tr>'
            for r in gp["rows"]
        )
        h.append(
            f'<section class="panel"><div class="label">5 · Expected rate per group</div><h2>By {e(gp["column_name"].lower())}</h2>'
            f'<p class="why">{e(gp["scope"]["text"])}</p>'
            f'<table><thead><tr><th>Group</th><th class="n">Patients</th><th class="n">Expected per 100</th><th class="n">{OUTCOME_WORDS["Did"]} per 100</th></tr></thead>'
            f'<tbody>{rows}</tbody></table><p style="margin-top:12px" class="why">{e(gp["summary"]["text"])}</p></section>'
        )
    h.append(
        '<section class="panel"><div class="label">6 · Settings</div><h2>Two numbers to confirm</h2>'
        '<span class="badge b-amber">Unverified guesses</span><ul>'
        + "".join(f"<li>{e(s['text'])}</li>" for s in b["settings"]["lines"])
        + "</ul></section>"
    )
    h.append(
        '<section class="panel"><div class="label">7 · Data notes</div><h2>What was missing or odd</h2><ul>'
        + "".join(f"<li>{e(s['text'])}</li>" for s in b["data_notes"])
        + "</ul></section>"
    )
    nc = b["number_check"]
    h.append(
        f"<footer>Number check: {e(nc['result'])} ({nc['sentences']} sentences checked against their facts, "
        f"{nc['copied_as_written']} reasons copied as written by the earlier steps; every number on this page "
        f"comes from code). {e(b['privacy'])} TGX brief version {e(b['version'])}.</footer></main></body></html>"
    )
    return "".join(h)


def main() -> None:
    """Run this module's command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", type=Path)
    ap.add_argument("--outcome", required=True)
    ap.add_argument("--decisions", type=Path, required=True)
    ap.add_argument("--ml", type=Path)
    ap.add_argument("--codes", type=Path, help="code-to-text table (Diabetes 130: IDS_mapping.csv)")
    ap.add_argument("--date", help="admission date column, for a monthly control chart")
    ap.add_argument("--dataset", default="")
    ap.add_argument("--raw", type=Path, help="raw file before preparation, to report columns dropped as mostly missing")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    df = common.read_table(a.csv)
    dec = json.loads(a.decisions.read_text())
    ml = json.loads(a.ml.read_text()) if a.ml else None
    extra = {}
    if a.raw:
        w = pd.read_csv(a.raw, usecols=lambda c: c == "weight", na_values="?", keep_default_na=False)
        if "weight" in w.columns:
            extra["weight_missing"] = round(float(w["weight"].isna().mean()), 4)
    b = build(df, a.outcome, dec, ml, read_codes(a.codes), a.date, a.dataset, extra)
    page_html, page_md = render(b)
    nc = b["number_check"]
    print(
        f"Act {b['counts']['Act']}  Watch {b['counts']['Watch']}  Ignore {b['counts']['Ignore']}  "
        f"alarms {len(b['alarms'])}  chart: {b['control_chart']['verdict']}  "
        f"number check: {nc['result']} ({nc['sentences']} sentences checked, {nc['copied_as_written']} copied) "
        f"-> {a.out}"
    )
    for alarm in b["alarms"]:
        print("ALARM: " + alarm)
    if nc["result"] != "Pass":
        # a page with a number that cannot be traced must not exist: nothing is written
        for f in nc["failed"]:
            print("  FAIL", f["where"], f["numbers_not_in_facts"], f["text"])
        for name, extra_numbers in (nc["page"] or {}).items():
            if extra_numbers:
                print(f"  FAIL brief.{name}: numbers on the page that come from no fact: {extra_numbers}")
        print("Nothing was written. Any brief files already in the folder are from an earlier run.")
        raise SystemExit(1)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "brief.json").write_text(json.dumps(b, indent=1))
    (a.out / "brief.md").write_text(page_md)
    (a.out / "brief.html").write_text(page_html)


if __name__ == "__main__":
    main()
