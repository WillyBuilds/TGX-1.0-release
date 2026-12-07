#!/bin/bash
# Rebuilds the paper's report files from scratch, on the engine as checked out (TGX 1.0).
#
#   bash paper/reproduce.sh            # everything that runs on one machine (several hours)
#   bash paper/reproduce.sh reports    # only rebuild the report files from what is already cached
#                                      # (needs an earlier full run on this machine: the cache is not in git)
#
# Open data is downloaded from each official page into datasets/_cache/ and checked by SHA-256
# (datasets/open_sets.py). Made-up tables are built from fixed seeds. Nothing is uploaded anywhere.
#
# What this script does NOT rebuild, and where it comes from instead:
#   - The scorecard with five further splits on all 16 open datasets (reports/scorecard/scorecard.json, the
#     source of the Act steadiness counts and the hold-out results). The archived research run used multiple
#     machines in parallel. This script re-runs the 8
#     development datasets on the usual split into the cache and prints whether their grades and Act lists
#     are the same as in the committed scorecard.
#   - reports/judge/diabetes130/stability.md (20 splits): archived output of engine/stability.py.
#   - The "original rule" numbers of the control chart (40 false alarms of 200): that rule is no longer in the
#     code; the numbers are in the git history of reports/scorecard/chart_kit.md.
#   - paper/bars_result.md: written by hand from the report files.
set -euo pipefail
cd "$(dirname "$0")/.."
only="${1:-all}"

D130_PAIRS="a1c_tested:diag_1_group,discharge_disposition_id:time_in_hospital,gender:number_diagnoses"
D130_ADJUST="age,race,admission_source_id,discharge_disposition_id,diag_1_group,medical_specialty,time_in_hospital,gender"

if [ "$only" = all ]; then
  python datasets/diabetes130/prepare.py
  python datasets/open_sets.py --all                       # fetch, check, prepare the 16 open tables
  python -m pytest -q                                      # the tests
  # Diabetes 130, the worked example: the same table on 5 other splits (about 25 minutes), then the whole
  # pipeline compared with the committed reports (explorer, Judge, Decision with that file, brief).
  python engine/stability.py datasets/diabetes130/cohort.csv --outcome readmit_30d --group diag_1_group \
    --splits 5 --pairs "$D130_PAIRS" --adjust "$D130_ADJUST" \
    --steadiness-out reports/decision/diabetes130/steadiness.json --out datasets/_cache/_paper/d130_steadiness
  TGX_FULL=1 python -m pytest -q tests/test_pinned_results.py -k full_run
  TGX_ATTACK=1 python -m pytest -q tests/test_pinned_results.py -k attack_kit   # our 17 attack tables
  python tests/hidden_kit/chart_kit.py --out reports/scorecard                  # control chart, 400 series
  python engine/scorecard.py --no-locked --out datasets/_cache/_paper/scorecard_check   # 8 development sets
  python - <<'PY'
import json
new = {r["set"]: r for r in json.load(open("datasets/_cache/_paper/scorecard_check/scorecard.json"))}
old = {r["set"]: r for r in json.load(open("reports/scorecard/scorecard.json"))}
for k, r in new.items():
    same = r.get("grades") == old[k].get("grades") and r.get("act") == old[k].get("act")
    print(f"scorecard check {k:<20} {'same grades and Act list as committed' if same else 'DIFFERENT from committed'}")
PY
  python paper/evidence.py collect                         # TGX on the attack tables
  python paper/evidence.py like                            # the same fake columns for every method
  python paper/planted.py run                              # planted drivers
  python paper/outside_tricks.py run                       # the 15 tables written without knowledge of the engine
  python paper/outside_check.py collect                    # later patients and other sites
  python paper/qfinder_compare.py collect                  # the Q-Finder rules, rebuilt from the paper
  python paper/adjusted_baseline.py run                    # one adjusted regression per table (about 1 hour)
fi

python paper/evidence.py report          > /dev/null
python paper/planted.py report           > /dev/null
python paper/outside_tricks.py report    > /dev/null
python paper/outside_check.py report     > /dev/null
python paper/qfinder_compare.py report   > /dev/null
python paper/adjusted_baseline.py report > /dev/null
echo "Reports rebuilt in reports/paper/. Bars: paper/bars.md. Met or missed: paper/bars_result.md."
