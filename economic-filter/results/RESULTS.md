# Paired intervention results

All three methods see the same intervention in the same month. Each trial restarts on the unmodified history. See the [experiment design](../README.md) for definitions.

| Method | Trials | Mean peak spike impact (pp) | Mean delay to 80% (months)¹ | Shifts missed |
|---|---:|---:|---:|---:|
| Trailing median | 364 | 0.391 | 1.066 | 0 |
| Ordinary Kalman | 364 | 2.078 | 1.000 | 0 |
| Guarded Kalman | 364 | 0.330 | 1.780 | 0 |

¹ Mean over shifts that reached the target within the six observations. Delay zero means an immediate response. An empty delay in the [trial table](trials.csv) means the target was missed.

## What changing the review threshold costs

| Threshold (pp) | First reading flagged | Alerts on 96 untouched months |
|---|---:|---:|
| 0.6 | 327/364 | 17 |
| 1.0 | 356/364 | 2 |
| 1.5 | 338/364 | 0 |
| 2.5 | 208/364 | 0 |

At the one-point threshold the unmodified series triggered reviews in 2022-03, 2023-10. No error labels exist for these months. The intervention labels only identify the changes introduced by this experiment.

The first reading is identical in a one-off spike and a lasting shift. The review count applies to both. The chart adds three percentage points starting in April 2019 for illustration only.

![Paired spike and persistent step](paired.svg)

Source data © European Union, Eurostat, [prc_hicp_manr](https://doi.org/10.2908/PRC_HICP_MANR). This project modified the series for simulation. Eurostat bears no responsibility for these changes or conclusions.
