# Chart kit: is "real change or noise" right?

> Earlier development results. See the [verified 23 Nov 2026 archive benchmark](../../paper/verified-results.md) for the rerun figures.

Made-up monthly series with a known answer (`python tests/hidden_kit/chart_kit.py`).

| Series | Count | Called "real change" | Right answer |
|---|---|---|---|
| Steady (nothing changes) | 200 | 4 | 0 |
| Step up by half at the midpoint | 100 | 92 | 100 |
| Slow rise to double | 100 | 91 | 100 |

False alarms that rest on a single point outside the limits: 2. On a run of points only: 2.
False alarms by length: 24 months 0 of 52; 36 months 3 of 79; 60 months 1 of 69.
