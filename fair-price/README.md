# A bad quote or a real jump?

**An experiment about estimating a hidden price at the current tick.** When two different explanations give us the same observations, the latest quote alone cannot tell them apart. How much does it help to wait for another one?

Open [the interactive report](index.html) locally. Set the slider to 16, then move to 17. Only the simulator can see the dark dashed line. The four estimators get the same observations.

## Run it

Use Python 3.10 or later in this directory. The standard library is enough. No account, external service or download is required.

~~~sh
python3 -B estimate.py
python3 -B -m unittest -v
~~~

The first command rebuilds [the report](index.html), [800 original path-level results](runs.csv), [the original summary](summary.json) and [the timing study](timing.json). Add the `--out PATH` option to choose a different output directory. The second command runs the tests. All reported simulations use fixed seeds. The separate observation about two public venues remains a historical note when you regenerate the report.

## What happens at a tick

The simulated hidden level starts at 50. It moves by a random step with standard deviation 0.055. Each quote adds independent noise with standard deviation 0.20. Both use a normal distribution with mean zero. A shock arrives after 48–80 ticks, then every 28–63 ticks. Each shock has a random sign, size between 1.05 and 1.65 points, and equal chances of moving the underlying level permanently or affecting only one quote. A tick is one observation. There is no assumed conversion to seconds.

| Method | Update after the new quote arrives |
|---|---|
| Quote | Use the latest observation. |
| EMA | Move 40% of the distance from the old estimate toward the new quote. |
| Scalar Kalman | Give more weight to the quote when the old estimate is less certain. |
| Confirm | Use the Kalman weight for small moves. Hold the estimate if the gap reaches 0.75. If the next gap has the same sign and reaches 65% of that threshold, take the mean of the last two quotes. Otherwise re-evaluate the new gap. |

The EMA uses the current-observation convention in [NIST’s smoothing notes](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc431.htm). The Kalman equations follow [Welch and Bishop](https://homepages.inf.ed.ac.uk/rbf/CVonline/LOCAL_COPIES/WELCH/kalman.1.html). The confirmation rule is a heuristic proposed for this experiment.

### Three lines of math

Every filter starts at the first quote. The Kalman variance starts at R. The process variance Q is 0.055² and the quote variance R is 0.20². We use these known simulation settings even when a stress test changes the noise.

~~~text
P_before = P + Q
weight   = P_before / (P_before + R)
estimate = old_estimate + weight × (quote − old_estimate)
~~~

After the update, P becomes (1 − weight) × P_before. The confirmation rule borrows this weight schedule. Its extra decisions mean P does not describe the uncertainty of the guarded estimate. With fixed Q and R, the weight settles near a constant. This explains why a plain scalar filter can resemble an EMA.

## How to read the result

- **Calibration.** Seeds 0–11 choose the EMA weight and confirmation threshold on mean absolute error. Candidate weights were 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.75 and 0.90. Thresholds ranged from 0.45 to 1.05 in steps of 0.10. Seed 77 supplies the separate two-world illustration.
- **Test.** Seeds 100–139 give 40 independent paths of 840 ticks. Each filter uses only quotes received by the scored tick. Skip the first 30 ticks in every path. Each method faces exactly the same paths. The term causal means there is no future observation in a current estimate. This design does not establish cause and effect in actual markets.
- **Measures.** The primary comparison averages each path’s mean absolute error (MAE). Root mean square error (RMSE) puts more weight on big errors. Shock metrics use full eight-tick windows. Spike error is measured at quote arrival, jump error at the actual shift. Recovery is the first offset 0–7 at which error is within 25% of jump size. A miss scores eight ticks. Event averages give each eligible path the same weight.
- **Uncertainty.** Resample the 40 paired path-level MAE differences with replacement 1,000 times using seed 991. Use the 25th and 975th ordered means for an approximate 95% interval. This captures variation across simulated paths under fixed settings. It does not cover every possible model or tuning choice.

| Held-out method | MAE | RMSE | Error on first tick of real jump |
|---|---:|---:|---:|
| Quote | 0.1709 | 0.2424 | 0.1681 |
| EMA | 0.1124 | 0.1689 | 0.8182 |
| Kalman | 0.1234 | 0.2022 | 1.0300 |
| Confirm | 0.0949 | 0.1773 | 1.3440 |

Confirmation lowers MAE by 15.6% relative to the EMA. The paired difference is −0.01754 points with an interval of roughly −0.01845 to −0.01662. **It also produces larger occasional misses.** The EMA wins on RMSE. Confirmation is worst when a genuine jump first arrives. A three-tick observation lag lifts its MAE to 0.1672, and two consecutive bad quotes can fool it. Under higher noise the original Kalman filter edges ahead.

## Irregular arrivals

**29 December 2026.** A quote of 50 is followed by 51.40, then silence. If we pass 51.40 to the filter again, it sees two measurements and accepts the move. Yet only one large quote arrived. The original fixed-delay replay has no way to represent that silence.

The [new replay](clock_replay.py) tracks when each quote was made and when it arrived. At each receipt tick it sorts that batch by source time and accepts only sources newer than the last one used. Two different sources with equal prices count as two observations. Late, older quotes cannot move the estimate backwards in time. Nothing rewrites a previously scored tick.

The [timing experiment](timing.py) freezes the original EMA weight of 0.40 and threshold of 0.75. Seeds 200–239 give 40 new paths. All four scenarios use the same underlying prices for each seed. The first observation arrives immediately. After that, a separate random stream seeded with 10000 + path seed draws a 25% chance of omission and a uniform integer delay of 0–3 ticks. Each scenario activates neither, one or both disturbances. This keeps the loss and delay draws matched across scenarios.

**What survives the gaps?** Process every fresh quote, then carry the estimate through silence. Score against the current hidden price on all 810 ticks after warm-up, including empty ticks. The interval resamples whole paired paths. A negative difference favors Confirm.

| Feed | EMA MAE | Confirm MAE | Confirm − EMA, 95% interval | Confirm wins |
|---|---:|---:|---:|---:|
| Regular | 0.11106 | 0.09521 | −0.01687 to −0.01486 | 40/40 |
| Dropouts | 0.12632 | 0.11441 | −0.01356 to −0.01030 | 40/40 |
| Jitter | 0.14692 | 0.13691 | −0.01168 to −0.00856 | 39/40 |
| Combined | 0.16172 | 0.15511 | −0.00844 to −0.00478 | 35/40 |

With both disturbances, Confirm reduced MAE by 4.1%. Its RMSE was worse at 0.3029 versus 0.2749. We scored the 375 eligible jumps when the hidden price changed, even if the quote was still in transit. Mean absolute error at those ticks was 1.3720 versus 1.2553, giving each path equal weight.

**Does ignoring repeats explain the gain?** There are two separate decisions. What happens when nothing arrives? What happens when several new quotes arrive together?

| Policy | On an empty tick | On a burst | Combined Confirm MAE |
|---|---|---|---:|
| Repeat | Feed in the last quote again | Take the newest | 0.16328 |
| Latest | Keep the last estimate | Take the newest | 0.16844 |
| Update | Keep the last estimate | Process all fresh quotes in source order | 0.15511 |

Removing repeats alone **increased** MAE by 0.00516. Preserving the rest of each batch then lowered it by 0.01333. The plain Kalman filter went the other way overall. Its MAE rose from 0.17678 with Repeat to 0.19086 with Update. All methods retain their original per-observation weights. A useful next test would scale process variance by elapsed source ticks and score on new paths.

Including warm-up, the combined feed generated 33,600 source ticks. It dropped 8,416 quotes, delivered 47 beyond the horizon and rejected 4,238 older arrivals. The remaining 20,899 observations include 4,843 additional fresh quotes in batches. There were 17,544 ticks without a fresh quote. The filters saw the same latest raw price under every policy.

To reproduce the 1,920 rows (4 feeds × 40 seeds × 3 policies × 4 methods) and refresh the separate explorer chart, run these commands from this directory.

```sh
python3 -B timing.py --out build/timing
python3 -B timing_chart.py
```

The first command writes `timing_runs.csv` and `timing.json` into the chosen directory. The second refreshes only the irregular-feed data in the repository’s top-level `index.html`. The timing study uses synthetic inputs with delays independent of the price. It cannot establish how real market data behave during a disruption.

## Optional check against a second venue

The [optional adapter](check_pairs.py) reads an existing, local CourtEdge sessions directory. It only prints counts and aggregated differences. Source snapshots are deliberately excluded.

~~~sh
python3 -B check_pairs.py PATH_TO_SESSIONS
~~~

The adapter reads public-mode session folders with meta.json and books.jsonl. It keeps matching, Ready snapshots with an increasing known time, valid bid and ask, and both books received by that time. In that capture schema the first two books cover the same outcome. Prices are midpoints in 0–100 units. A rejected row splits a segment and restarts the estimates. Only the first venue enters the estimator. The second is used solely for comparison.

One local run yielded 83 usable pairs from three sessions in 23 segments. The raw quote’s mean absolute gap was 0.466 against 0.487 for EMA, 0.499 for Kalman and 0.484 for confirmation. The raw quote had the smallest gap. This short cross-venue check cannot validate a hidden fair price. Venues differ, arrival times vary and observations are correlated. No raw quotes, event names or identifiers are included.

## Ten review passes

| Pass | Check and result |
|---:|---|
| 1 | Separated latent truth and observation input. Fixed seeds repeat and different seeds change the path. |
| 2 | Tested constant prices. All four estimates stayed fixed. |
| 3 | Worked out the two-tick EMA and Kalman update by hand and matched the code. |
| 4 | Replaced unseen future quotes at four cut points. Earlier results were unchanged. |
| 5 | Added delayed feeds and tested alignment including an entirely unavailable history. |
| 6 | Matched every observable input through the first shock in two worlds. The estimates agree until new evidence arrives. |
| 7 | Repeated a bad quote to demonstrate a false confirmation. Added the noisy-feed comparison. |
| 8 | Resampled whole paths and checked that equal methods give a zero interval. |
| 9 | Rejected invalid paired snapshots and checked that gaps reset the filter. Reported the cross-venue loss. |
| 10 | Verified 800 output rows, disjoint test seeds and both error rankings. Checked the offline slider and layout at 320, 390, 760 and 1,220 pixels. |

## Limits and a next experiment

The simulator gives the filters a simpler world than most real feeds. The underlying price still moves on a regular clock, even when arrivals are uneven. Shocks remain isolated and baseline variance is fixed. A useful stress test would make long delays more likely during large moves. This is educational research about measurement. It offers no investment advice.
