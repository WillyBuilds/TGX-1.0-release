"""Does every number in the paper come from a result file? Prints each one that cannot be found.

  python paper/check_numbers.py PAPER.md

PAPER.md is the paper exported as Markdown. The script takes the claims that carry evidence ("25 of 32",
"94%", "95% CI 80 to 98", "0.648", "3.36") and looks for each one in the result files under reports/ and
paper/. A count "k of n" is found when k and n appear together in one result file (as "k of n", "k/n", or as
two numbers in one row of a table). A share is found when its count is found, or the share itself is in a
result file. Section numbers, table numbers, years, reference numbers and thresholds named in the Methods
are left out.

It cannot prove that a number is used correctly, only that it exists in a result file. A number it cannot
find is listed for a person to check.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [*ROOT.glob("reports/**/*.md"), *ROOT.glob("reports/**/*.json"), ROOT / "paper/bars_result.md"]


def _texts() -> list[str]:
    out = []
    for f in SOURCES:
        t = f.read_text(errors="ignore")
        if f.suffix == ".json":
            t = json.dumps(json.loads(t))  # one line, numbers as written
        out.append(t)
    return out


def _num(x: str) -> str:
    return x.replace(",", "")


def found_count(k: str, n: str, texts: list[str]) -> bool:
    k, n = _num(k), _num(n)
    pat = re.compile(rf"(?<![\d.]){k}(?:\s+of\s+|\s*/\s*){n}(?![\d.])")
    if any(pat.search(t) for t in texts):
        return True
    row = re.compile(rf"(?<![\d.]){k}(?![\d.]).*(?<![\d.]){n}(?![\d.])|(?<![\d.]){n}(?![\d.]).*(?<![\d.]){k}(?![\d.])")
    return any(row.search(line) for t in texts for line in t.splitlines() if "|" in line or t.startswith("{"))


def found_value(v: str, texts: list[str]) -> bool:
    v = _num(v)
    pat = re.compile(rf"(?<![\d.]){re.escape(v)}(?![\d])")
    return any(pat.search(t) for t in texts)


def main() -> None:
    paper = Path(sys.argv[1]).read_text()
    paper = paper[: paper.find("## References")] if "## References" in paper else paper
    texts = _texts()
    missing = []
    for m in re.finditer(r"(\d[\d,]*) of (\d[\d,]*)", paper):
        if not found_count(m.group(1), m.group(2), texts):
            missing.append(("count", m.group(0), paper[max(0, m.start() - 60) : m.end() + 20].replace("\n", " ")))
    for m in re.finditer(r"(?<![\w.])(\d+\.\d+)(?![\d])", paper):
        if not found_value(m.group(1), texts):
            missing.append(("value", m.group(1), paper[max(0, m.start() - 60) : m.end() + 20].replace("\n", " ")))
    for m in re.finditer(r"95% CI (\d+) to (\d+)|; (\d+) to (\d+)\)", paper):
        lo, hi = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        if not (found_count(lo, hi, texts) or any(re.search(rf"{lo} to {hi}", t) for t in texts)):
            missing.append(
                ("interval", f"{lo} to {hi}", paper[max(0, m.start() - 60) : m.end() + 10].replace("\n", " "))
            )
    seen = set()
    for kind, what, ctx in missing:
        if (kind, what) in seen:
            continue
        seen.add((kind, what))
        print(f"NOT FOUND {kind:<8} {what:<14} ...{ctx}...")
    print(f"\n{len(seen)} numbers not found in a result file.")


if __name__ == "__main__":
    main()
