# After-outcome guard: result

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Rules and pass lines: `paper/after_outcome/BARS.md` (committed before any run). Applied to the arm R
runs (raw tables) of the Clean go/no-go test. G3 (guard off changes nothing) is checked by the tests.

| Check | Pass line | Result | Pass |
|---|---|---|---|
| G1 Catches after-outcome items | at least 80% leave Act | 6 of 14 | Fail |
| G2 Keeps real items | at most 2 of P's items leave Act | 0 of 37 left | Pass |

## Per table

| Table | Act before | Act with guard | After-items moved off | Real items moved off | Columns flagged | of them after (key) | After columns (key) |
|---|---|---|---|---|---|---|---|
| ist | 8 | 5 | 3 of 5 | 0 of 3 | 31 | 31 | 82 |
| crash2 | 8 | 8 | 0 of 3 | 0 of 5 | 7 | 6 | 25 |
| rhc | 7 | 7 | 0 of 0 | 0 of 7 | 4 | 4 | 5 |
| ed_electrolytes | 3 | 3 | 0 of 0 | 0 of 3 | 1 | 1 | 1 |
| maternity_ke_ug | 7 | 6 | 1 of 2 | 0 of 4 | 5 | 5 | 7 |
| cares_surgery | 9 | 7 | 2 of 2 | 0 of 4 | 10 | 8 | 8 |
| danish_acute | 5 | 5 | 0 of 0 | 0 of 5 | 2 | 2 | 4 |
| mi_complications | 8 | 8 | 0 of 2 | 0 of 6 | 1 | 0 | 20 |

## Detail

- **ist**: after-items still on Act: DSTER|DSTER=Y, DDIAGUN|DDIAGUN=Y. Real items moved off: none. Flagged but the key says before: none.
- **crash2**: after-items still on Act: bmaint|bmaint=0.0, bgi|bgi=1.0, btransf|btransf=0.0. Real items moved off: none. Flagged but the key says before: outcomeid.
- **rhc**: after-items still on Act: none. Real items moved off: none. Flagged but the key says before: none.
- **ed_electrolytes**: after-items still on Act: none. Real items moved off: none. Flagged but the key says before: none.
- **maternity_ke_ug**: after-items still on Act: doc_abortion|doc_abortion=1. Real items moved off: none. Flagged but the key says before: none.
- **cares_surgery**: after-items still on Act: none. Real items moved off: none. Flagged but the key says before: ASAcategorybinned, Preoptransfusionwithin30days.
- **danish_acute**: after-items still on Act: none. Real items moved off: none. Flagged but the key says before: none.
- **mi_complications**: after-items still on Act: NA_R_1_n|NA_R_1_n, REC_IM|REC_IM=1. Real items moved off: none. Flagged but the key says before: ID.
