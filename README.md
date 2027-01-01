# SignalLab

**How much noise can a filter remove before it hides a real change?** These five small experiments let you inspect that trade-off in prices, volatility, consumer prices and noisy sensor streams. Start with [the offline explorer](index.html). Download the repository and open the HTML file locally to use its controls.

## The experiments

| Study | Question | Result to investigate |
|---|---|---|
| [Fair price](fair-price/README.md) | Was the last quote a mistake or a jump? | On simulated paths a confirmation step reduced mean absolute error from 0.1124 to 0.0949 versus an exponential average, but did worse on squared errors. The raw quote was closest in a small cross-venue check. |
| [Market regimes](market-regimes/README.md) | Is volatility high right now? | A forward hidden Markov filter improved the Brier score from 0.0872 to 0.0611. With volatility scaled up, the simpler method won. |
| [Economic filtering](economic-filter/README.md) | When should an economic dashboard wait? | A fixed one-point guard reduced mean spike distortion versus ordinary Kalman in France and Germany. In Germany, a three-month median came within 0.003 percentage points and reached 80% of a lasting shift 0.77 months sooner. |
| [Blood numerical filters](blood-filters/README.md) | When is a native implementation worthwhile? | Blood v0.0.25 processed 65,536-value batches 1.31–2.20× faster than Python on an Apple M5. At one sample per call, Python was faster. |
| [Quote quality](data-quality/README.md) | Which rows deserve human review? | A small decision tree missed every stale quote in its fictional test set. Under stress, only 9.7% of the alerts were correct. |

These studies estimate the present from information available up to the current observation. Synthetic experiments expose ground truth for scoring. Real cross-venue agreement alone cannot establish the true market price. No project places trades.

## Run locally

Python 3.11 or newer is sufficient for the reference paths. Each directory is independent. From the repository root, run

```sh
python3 -B verify.py
```

This runs the offline suites in separate processes and verifies the recorded Blood timings. The native parity test skips until a library has been built. Follow the [compiler instructions](blood-filters/README.md#run-the-native-implementation) to reproduce it. The quote tree ships as text. Only model retraining requires the separate training dependencies.

To try the first exercise, open [the fair-price replay](fair-price/index.html) locally. Stop at tick 16. The observations are identical in both scenarios. Move forward one tick and explain why the same action had different consequences.

Then select **Irregular feed** in the [explorer](index.html). With missing and delayed quotes, the confirmation rule still reduced average absolute error on 35 of 40 new simulated paths. The reduction shrank from 14.3% on regular delivery to 4.1% on those same paths. [Compare three ways to handle a silent tick or a batch](fair-price/README.md#irregular-arrivals). The EMA still made smaller mistakes when the true price jumped.

Under **Market regimes → Adjust scale**, compare each path with and without a [past-only scale estimate](market-regimes/README.md#adjusting-the-scale). Under a sustained 70% volatility increase, the HMM’s Brier score fell from 0.2296 to 0.1570 on 40 fresh simulations. With heavy tails the score rose from 0.0907 to 0.0925. Lower is better.

Under **Inflation**, select **Germany** and **Median**. Compare **First 80%** with **Held 80%**. In [34 of 364 German trials](economic-filter/README.md#does-it-travel), the guarded estimate reached the target and then slipped back below it.

For [Blood filters](blood-filters/README.md#choosing-a-batch), the smallest tested batches meeting a 1.10× throughput margin across two runs were 28 readings for clipped Kalman, 40 for Kalman and 128 for EMA. At 1,000 readings per second, the first observation waits 27 milliseconds for a batch of 28. That can matter much more than the time spent computing.

## Does the native math hold up on other inputs?

[Cross-check](crosscheck.py) runs the shared filters on the two studies’ own inputs. The Python and Blood v0.0.25 implementations reproduced the ordinary Kalman baseline for 312 French and 312 German inflation observations and the exponential and Kalman baselines for 40 simulated price paths. The maximum absolute difference from the independent studies was below 8 × 10⁻¹⁵ over 67,824 estimates per backend. The tolerance was 10⁻¹⁰. Each path starts from a fresh filter.

Run `python3 -B crosscheck.py` after building the native library. It prints which backends were checked. This checks correctness on these inputs. The separate [timing experiment](blood-filters/README.md) measures speed. Neither result covers the studies’ confirmation logic.

## Optional AI experiment

The [Jev exercise](jev/README.md) asks whether an operator note could reveal a frozen feed. Six fictional cases and offline protocol checks are included. No live Jev score is reported. The default commands send nothing over the network.

## Reading the evidence

Each folder includes a short method explanation, reproducible examples, limitations and a record of checks. Timing claims apply to the machine and workload recorded in the corresponding experiment. The results are research examples and leave decisions with a human reviewer.
