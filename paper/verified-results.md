# Submitted study design and earlier archive benchmark

## Submitted Table 1

Table 1 of the manuscript submitted on 27 Nov 2026 records the source cohorts, case tables accepted for analysis,
and reference and repeat split records. The case tables paired retrospective public cohort data with simulated
outcomes. Reproduction of the submitted analyses from this archive is unverified.

| Source cohort | Records per case | Accepted cases / proposed cases | Reference and repeat split records |
|---|---|---|---|
| Diabetes 130 | 99,343 hospital encounters | 18/18 | 108 |
| CRASH-2 | 20,207 trauma trial records | 12/18 | 72 |
| International Stroke Trial | 19,435 stroke trial records | 13/18 | 78 |
| Right heart catheterization | 5,735 intensive-care records | 6/18 | 36 |
| Total | Four source cohorts | 49/72 | 294 |

## Earlier development benchmark (23 Nov 2026)

This earlier archive benchmark matched 82 of 82 checked figures in a clean rerun on research commit
`ca6a164c01a245cdfc00432326d737ec31dd711e` and Engine source `ae7399468f4bc12b4129f0e3d187fab4ecc0cffc`.
The [development reports](../reports/README.md) preserve snapshots from before the rerun. Their figures differ in places.

All figures are aggregate counts and rates. Intervals are 95% Wilson. The rerun was done once, on the research source. Four of the eight hold-out datasets had been inspected before the original evaluation.

Misses against the pre-set bars, stated plainly:

- Strong planted drivers found at grade A or B: 24 of 32 (75%), bar 90%. Missed.
- Independent trick tables: a wrong finding still reached Act on 5 of 15. One earlier result in that set was known during an earlier fix, so it is not fully blind.
- Experimental guard for columns recorded after the outcome: caught 10 of 21 (bar 80%). Tested, failed and removed. The user-set `--known-at-start` option remains.
- Hold-out Act stability: 31 of 34 (91%, 95% CI 77% to 97%). The bar was 90%; one fewer held finding would be below it.
- Smallest planted table (1,700 rows): 1 of 12 drivers found.
- All data are retrospective, public or synthetic. No prospective or clinical evaluation.

## Verified benchmark figures

| Section | Measure | Fresh rerun | Comparison |
|---|---|---|---|
| Outside replication | Splits across open datasets | 6 splits, 5 datasets | Match |
| Outside replication | Grade A | 31 of 33 (94%, 95% CI 80% to 98%) | Match |
| Outside replication | Grade B | 18 of 21 (86%, 95% CI 65% to 95%) | Match |
| Outside replication | Grade C | 72 of 143 (50%, 95% CI 42% to 58%) | Match |
| Outside replication | Act | 31 of 32 (97%, 95% CI 84% to 99%) | Match |
| Outside replication | Watch | 19 of 24 (79%, 95% CI 60% to 91%) | Match |
| Outside replication | p < 0.05 | 112 of 146 (77%, 95% CI 69% to 83%) | Match |
| Outside replication | Corrected p | 105 of 132 (80%, 95% CI 72% to 86%) | Match |
| Outside replication | Explorer top three | 14 of 15 (93%, 95% CI 70% to 99%) | Match |
| Outside replication | Every finding | 122 of 199 (61%, 95% CI 54% to 68%) | Match |
| Outside replication | Later patients runs | 3 | Match |
| Outside replication | Later patients, grade A | 15 of 16 | Match |
| Outside replication | Later patients, grade B | 10 of 11 | Match |
| Outside replication | Later patients, grade C | 45 of 89 | Match |
| Outside replication | Other sites runs | 3 | Match |
| Outside replication | Other sites, grade A | 16 of 17 | Match |
| Outside replication | Other sites, grade B | 8 of 10 | Match |
| Outside replication | Other sites, grade C | 27 of 54 | Match |
| Q-Finder rules and attack tables | Q-Finder top rank | 107 of 111 (96%, 95% CI 91% to 99%) | Match |
| Q-Finder rules and attack tables | Q-Finder any rank | 109 of 113 (96%, 95% CI 91% to 99%) | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by p < 0.05 | 13 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by corrected | 11 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by top 3 by the model | 14 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by TGX grade A or B | 5 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by TGX Act list | 0 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding in Q-Finder top ten | 15 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding rated highly credible by Q-Finder | 12 of 17 | Match |
| Q-Finder rules and attack tables | Own attack tables with a wrong finding trusted by adjusted regression | 8 of 17 | Match |
| Independent trick tables | Wrong finding trusted by p < 0.05 | 11 of 15 | Match |
| Independent trick tables | Wrong finding trusted by corrected | 11 of 15 | Match |
| Independent trick tables | Wrong finding trusted by top 3 by the model | 10 of 15 | Match |
| Independent trick tables | Wrong finding trusted by TGX grade A or B | 10 of 15 | Match |
| Independent trick tables | Wrong finding trusted by TGX Act list | 5 of 15 | Match |
| Independent trick tables | Wrong finding trusted by adjusted regression | 11 of 15 | Match |
| Independent trick tables | Obvious driver missed by TGX Act | 0 of 3 | Match |
| Independent trick tables | Shuffled columns at A or B | 0 of 45 | Match |
| Planted drivers | Tables with planted drivers | 16 | Match |
| Planted drivers | p < 0.05, strong drivers found | 31 of 32 | Match |
| Planted drivers | p < 0.05, medium drivers found | 28 of 32 | Match |
| Planted drivers | p < 0.05, weak drivers found | 23 of 32 | Match |
| Planted drivers | p < 0.05, no-effect columns trusted | 82 of 404 | Match |
| Planted drivers | corrected, strong drivers found | 30 of 32 | Match |
| Planted drivers | corrected, medium drivers found | 26 of 32 | Match |
| Planted drivers | corrected, weak drivers found | 20 of 32 | Match |
| Planted drivers | corrected, no-effect columns trusted | 56 of 404 | Match |
| Planted drivers | top 3 by the model, strong drivers found | 26 of 32 | Match |
| Planted drivers | top 3 by the model, medium drivers found | 16 of 32 | Match |
| Planted drivers | top 3 by the model, weak drivers found | 3 of 32 | Match |
| Planted drivers | top 3 by the model, no-effect columns trusted | 3 of 404 | Match |
| Planted drivers | TGX grade A or B, strong drivers found | 24 of 32 | Match |
| Planted drivers | TGX grade A or B, medium drivers found | 22 of 32 | Match |
| Planted drivers | TGX grade A or B, weak drivers found | 9 of 32 | Match |
| Planted drivers | TGX grade A or B, no-effect columns trusted | 4 of 404 | Match |
| Planted drivers | TGX Act list, strong drivers found | 23 of 32 | Match |
| Planted drivers | TGX Act list, medium drivers found | 18 of 32 | Match |
| Planted drivers | TGX Act list, weak drivers found | 1 of 32 | Match |
| Planted drivers | TGX Act list, no-effect columns trusted | 1 of 404 | Match |
| Planted drivers | Act findings involving a true driver | 42 of 43 (98%) | Match |
| Planted drivers | Drivers found at A or B on the smallest table (1,700 rows) | 1 of 12 | Match |
| Prespecified pass lines | Shuffled columns graded A or B in the like-for-like comparison | 0 of 225 | Match |
| Prespecified pass lines | Chart false alarms | 2 of 200 | Match |
| Prespecified pass lines | Chart steps detected | 100 of 100 | Match |
| Prespecified pass lines | Chart slow rises detected | 100 of 100 | Match |
| Prespecified pass lines | Hold-out tables with a passing brief | 8 of 8 | Match |
| Prespecified pass lines | Hold-out shuffled columns graded A or B on the usual split | 0 of 24 | Match |
| Prespecified pass lines | Hold-out shuffled columns graded A or B on further splits | 0 of 120 | Match |
| Prespecified pass lines | Hold-out answer key checks | 3 Pass, 1 Partial, 0 Fail | Match |
| Prespecified pass lines | Hold-out Act items steady on at least 4 of 5 further splits | 31 of 34 (91%, 95% CI 77% to 97%) | Match |
| Judge checks | Checks that individually let a wrong finding onto Act when switched off | 2 | Match |
| Judge checks | Third-factor check off, wrong on Act | 2 of 17 | Match |
| Judge checks | Data-quality check off, wrong on Act | 2 of 17 | Match |
| Judge checks | Many-tests correction off, open-dataset Act lists changed | 0 | Match |
| Judge checks | Random-split stability check off, open-dataset Act lists changed | 0 | Match |
| Judge checks | Pairs that do more together than either alone | 2 of 21 | Match |
| Dataset scorecard | Open datasets that ran | 16 of 16 | Match |
| Dataset scorecard | Shuffled columns at A or B | 0 of 48 | Match |
| Dataset scorecard | Passing brief number check | 16 of 16 | Match |
| Dataset scorecard | Answer-key checks | 22 Pass, 2 Partial, 0 Fail | Match |
| Dataset scorecard | Datasets without an answer key | 7 | Match |
| Dataset scorecard | Grades across all 16 tables | A 99, B 99, C 421, ? 181 | Match |
| After-outcome guard | After-outcome Act items caught, pass line 80% | 10 of 21 | Match |
| After-outcome guard | Prepared-table Act items moved off by the guard | 0 of 39 | Match |
