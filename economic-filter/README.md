# A spike or a shift?
### Testing a one-month pause on French and German inflation data

If April’s inflation reading jumps three percentage points, how long should a monitoring dashboard wait before moving its estimate? At the first affected month a one-time error and a permanent change look identical. Holding an estimate buys protection at the cost of a slower response.

![French HICP with two synthetic interventions](results/paired.svg)

*Illustration with an invented three-point change in April 2019. Both panels use the same underlying monthly series and vertical scale.*

## What happened

Across **364 paired experiments**, the guard reduced mean peak distortion from **2.078 to 0.330 percentage points** versus an ordinary Kalman filter. Its mean time to first reach 80% of a lasting change increased from **1.00 to 1.78 months**. A trailing median reached **0.391 points and 1.07 months**, a strong alternative when speed matters.

[French benchmark](results/RESULTS.md) · [French trials](results/trials.csv) · [Both countries by year](results/transfer.csv) · [Review record](CHECKS.md)

## Does it travel?

I kept the one-point threshold and every other filter setting fixed for Germany. The guard still beat the ordinary Kalman filter on average spike impact. Its advantage over the three-month median shrank from **0.061 points in France to 0.003 in Germany**. On the German series the median responded about **0.77 months earlier** and its worst spike caused less distortion.

| Country | Filter | Mean peak (pp) | Worst peak (pp) | First 80% (months) | Held through end (months) | Fell back |
|---|---|---:|---:|---:|---:|---:|
| France | Ordinary Kalman | 2.078 | 2.771 | 1.000 | 1.000 | 0 |
| France | Guarded Kalman | 0.330 | 3.170 | 1.780 | 1.997 | 35 |
| France | Median | 0.391 | 1.200 | 1.066 | 1.066 | 0 |
| Germany | Ordinary Kalman | 2.078 | 2.771 | 1.000 | 1.000 | 0 |
| Germany | Guarded Kalman | 0.581 | 3.396 | 1.857 | 2.052 | 34 |
| Germany | Median | 0.583 | 2.300 | 1.085 | 1.091 | 1 |

Each row covers the same 91 start months and four shock sizes. Both countries share the same calendar and may experience common shocks. The ordinary filter has identical results because its gain depends only on the variances and timing. For this dashboard I would show the median next to the raw data and keep the guard available as a review signal. The untouched German series prompted **11 reviews in 96 months**, compared with **2 in France**. Neither series has labels that would tell us which reviews were warranted.

**What “held” means.** In the German February 2018 trial with a lasting two-point fall, the guarded response reached 93% in month two, slipped to 59% in month three and recovered to 91% in month four. It first reached 80% in month two but stayed above it only from month four. The second delay counts from month zero to the start of the final uninterrupted run at or above 80%. It is a retrospective score. The live filter never sees future values.

All trials reached the target by month five and ended above it or exactly on it. In five guarded trials per country, the final run began in month five. We cannot tell whether the response held beyond the six-month window. In the CSV, the two delay means exclude missing responses and the columns `never_reached` and `below_at_end` give the corresponding counts. Annual trial results use the start year. Untouched reviews count all twelve calendar months even in 2025.

## Run offline

Python 3.11 or newer. No packages, network connection or API keys are required. Run from this directory.

```sh
python3 -B level.py > monitored.csv
python3 -B -m unittest -v
python3 -B benchmark.py
python3 -B transfer.py
python3 -B transfer_chart.py
python3 -B transfer.py --trials > response_paths.csv
```

To inspect your own file, run `python3 -B level.py my_series.csv --threshold 1.0`. Use the [example schema](data/fr_hicp.csv), one row per consecutive month. Leave the second cell empty for a missing reading. A missing row would silently change elapsed time, so the reader rejects gaps in the calendar.

The CSV keeps the published value next to the estimate. A **review** holds the old estimate for one month. **Confirmed** means consecutive large deviations in the same direction. This is a mathematical condition, and does not establish that the source is right. **Missing** holds the estimate and clears a pending confirmation.

## Reconstruct the filter

Let `x` be the estimated annual inflation rate, `P` its uncertainty and `y` the new reading. Assume a drifting level with monthly process variance `Q = 0.25²` and observation variance `R = 0.20²`, in squared percentage points. These round numbers are illustrative design choices. No model was fitted to the archived series.

1. Initialize the level with the first observed reading and uncertainty with R.
2. Each month set `P = P + Q`. A missing value leaves the estimate unchanged.
3. Compute the surprise `y − x`. If its magnitude is at least one percentage point, wait for a second consecutive large surprise of the same sign. The ordinary Kalman baseline skips this pause.
4. For an accepted observation compute `K = P / (P + R)`, then `x = x + K × (y − x)` and `P = (1 − K) × P`.

A larger K gives the observation more weight. The guard adds a heuristic to the standard update. Its uncertainty should not be interpreted as a calibrated confidence interval. See [Särkkä and Svensson, Bayesian Filtering and Smoothing](https://users.aalto.fi/~ssarkka/pub/bfs_book_2023_online.pdf) for background.

## Experiment design

- Use the published snapshot, in chronological order. The first 18 years provide history. For each of 91 starting months from January 2018 to July 2025, add −4, −2, +2 or +4 percentage points. Run one copy with only the first reading changed and a second with all six readings changed. Each replay starts from the same unaltered history.
- **Spike impact** is the largest absolute difference over six months between a method’s output on the one-off error and its own output on clean data. This measures sensitivity to the injected error. A low value alone cannot prove accuracy.
- **Shift delay** counts months to the first response reaching 80% of the injected change in the correct direction, relative to the method’s clean replay. Month zero is the first affected observation. Shifts never reaching the target in six months are counted separately.
- Dates overlap and share history. The 364 cases per country do not represent 364 independent sample paths. The original French benchmark shows four settings to reveal the workload trade-off. The comparison only uses the original one-point setting.

**Failure worth inspecting.** The unmodified March 2022 release already triggered a positive review. Adding a one-off four points in April looked like confirmation. The guarded estimate jumped to 8.2645% instead of its clean 5.0947%. This is why a review dashboard should keep raw values visible. A follow-up study could ask whether two consecutive readings must also agree in magnitude, using a fresh series before adopting that change.

## Data provenance

Source © European Union, Eurostat, [HICP monthly data, annual rate of change](https://doi.org/10.2908/PRC_HICP_MANR), dataset `prc_hicp_manr`. Monthly / annual rate of change / all items / France (`M, RCH_A, CP00, FR`). January 2000 to December 2025, 312 observations. The source JSON-stat snapshot is dated 6 February 2026. A subset was converted to [CSV](data/fr_hicp.csv) without numerical changes. Values were then modified in memory for the experiments. Eurostat is not responsible for the transformations or conclusions. [Reuse terms](https://ec.europa.eu/eurostat/help/copyright-notice).

To reproduce the exact extraction, use `python3 -B extract.py original.json > check.csv` with the archived all-country JSON-stat response. Its SHA-256 is `e076454bd2f6e70fcc5c3597c9c2980a6fb64f1370dad7e99c1062c3d1d035da`. The shipped CSV is sufficient to replay every result. The test suite verifies its content hash.

The [German series](data/de_hicp.csv) uses the same dates, units and category with geography `DE`. Source © European Union, Eurostat, [prc_hicp_manr](https://doi.org/10.2908/PRC_HICP_MANR), accessed 31 December 2026. This [all-country query](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?freq=M&unit=RCH_A&coicop=CP00) returned data dated 6 February 2026. Its JSON response had SHA-256 `d0138635227316d4c9ca44029ff55d840930015edaf2f551a409427fadb6efb7`. All 312 French observations matched the original CSV. To reproduce the German subset from that response, run `python3 -B extract.py source.json --geo DE > check.csv`. Neither series had flagged observations. The same attribution and simulation disclaimer apply to both countries.

**Scope.** The filter never uses later observations to revise earlier estimates. The snapshot can still contain historical revisions. This exercise cannot show what an analyst knew on the original release dates or establish the true underlying inflation rate.
