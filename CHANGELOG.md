# Changelog

TGX has one version, **1.0**, until the paper is submitted or published. Until then every change below is
part of 1.0 and is dated, not numbered. Older commit messages and result files that say "1.1", "1.0-rc1" or
"1.0-rc2" mean the states of 19 Nov, 18 Nov and 19 Nov listed here.

## 1.0 (in development until the paper is submitted)

### Release review

- Aligned the setup and reproducibility instructions with the tested Python version.
- Kept local run output and virtual environments out of Git.
- Validated both Diabetes 130 downloads before writing the files.
- Added type hints and docstrings to engine entry points.

### 20 Nov 2026: nine fixes, and every result made again

Nine faults found by a code review of the state frozen on 19 Nov are fixed. Each fix was written into
`docs/grading-rules.md` (section "The nine fixes of 20 Nov 2026") and pushed before any result of the fixed
engine was seen, and each has a test that fails on the old code.

1. Rare groups are pooled on the learn rows only; the unseen rows have no say.
2. Nothing is relabelled: a small pool stays "other (rare)" and rows with no value stay "missing".
3. An Act item counts as steady only when the same group, in the same direction, is on Act on the other splits.
4. A twin column or a pair cannot take the Act place of an item that waits as not steady.
5. The range of a number column counts patients when one patient has several rows.
6. "age", "sex" and "gender" are matched whatever their capitals.
7. The power behind "needs more data" uses the threshold left after the correction for many tests.
8. A number column's adjusted odds ratio is labelled "per standard deviation".
9. Control chart limits are exact binomial limits for the same chance.

Every result in `reports/` was made again after the fixes. `paper/bars_result.md` shows each pass bar after
the fixes beside the state frozen on 19 Nov.

Also on 20 Nov (no change to any result): security and clean-up pass (downloads checked against recorded
fingerprints, every package and GitHub action pinned, one formatter and linter),
the AGPL package pyreadr replaced by rdata (MIT) with an identical table, and the open-source documents
(`LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `CITATION.cff`).

### 19 Nov 2026: earlier benchmark snapshot at commit `5037249`

- The control chart's limits and run rule grow with the number of points (false alarms on steady made-up
  series 40 of 200 down to 5).
- When a quarter of a number column has too few events, its size is measured top half against bottom half.
- An Act item must also be on Act in at least 4 of 5 other splits of the same table ("steady").
- Pass bars written before the final runs (`paper/bars.md`); hold-out datasets run once on the frozen engine.

### 18 Nov 2026: the first complete pipeline

Explorer (explainable boosting machine, LightGBM, logistic regression), the Judge with eight checks and grades
A, B, C and "needs more data", the Decision layer (Act, Watch, Ignore), and the one-page brief with its number
check.

## Before 18 Nov

A first engine (7 to 16 Nov) was retired on 19 Nov. It is kept in the git history at commit `4d37f44`.
