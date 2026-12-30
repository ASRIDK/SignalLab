# Is the market quiet right now?

**A two-state hidden Markov model for estimating current volatility.** Can a model that remembers how long states usually last beat a simple rolling variance? The experiment uses entirely simulated returns. Both states have zero mean, so even a perfect state estimate says nothing about price direction.

Open [the offline report](index.html). Shaded bands reveal the true active state for comparison. Move the slider from tick 78. A new active run can start with a small observation, leaving both estimates low.

## Reproduce

Run from this directory with Python 3.10 or later. No additional libraries, data, accounts or network connections are required.

~~~sh
python3 -B regimes.py
python3 -B -m unittest -v
~~~

The first command rebuilds [the report](index.html), [600 path-level results](runs.csv) and [the summary](summary.json). Add the --out PATH option for a different output directory. The second runs the baseline and scale tests.

## How a hidden regime works

A tick is one observation. The simulated state is either quiet (0) or active (1). From quiet, the chance of entering active is 2.5% each tick. From active, the chance of leaving is 5%. Typical runs therefore average 40 and 20 ticks. The first state is drawn from the long-run mix, one third active.

Each observation is a normal draw around zero. Its standard deviation is 1 in quiet periods and 3.2 in active periods. These are arbitrary units. The state influences the size of the moves without setting their signs.

### Three forecasts of the current state

- **Prior.** Always report the active share in the training simulations, about 34%.
- **Rolling.** Compute the population variance of recent observations including the current one. Split training variances into 20 equal-count bands. Each band gets the fraction of active observations, with one extra example of each type to avoid absolute certainty. Choose the window from 3, 5, 8, 12, 16 or 24 ticks using validation Brier score. Five won.
- **HMM.** Use labelled training sequences to estimate the standard deviation of each state, the initial active share and both transition rates. Count transitions separately inside each sequence, adding one switch and one stay for each starting state. This is supervised estimation because the simulator supplies training labels. The test filter sees only returns.

### Update one probability by hand

Let p be the previous chance of being active. Let a be the rate of entering active and b the rate of leaving. Use the training share as the first tick’s prior. After that, update in two steps.

~~~text
prior   = (1 − p) × a + p × (1 − b)
current = prior × active_density / (prior × active_density + (1 − prior) × quiet_density)
~~~

The two densities measure how well each state explains this return. The code works with log odds so very small densities do not both round to zero. At an even prior, a return of zero and standard deviations 1 and 2, the active density is half the quiet one. That gives a new active probability of one third.

The update follows [Carnegie Mellon’s filtering notes](https://www.cs.cmu.edu/~15281/coursenotes/hmm_pf/index.html) and [Rabiner’s forward procedure](https://www.ee.columbia.edu/~dpwe/e6820/papers/Rabiner89-hmm.pdf#page=6). It uses information available through the current tick. Later returns never revise an earlier estimate. This is the meaning of causal in the code tests. It does not imply a causal relationship in observed markets.

## Evaluation

**Split.** Training uses seeds 0–15, validation 20–27 and testing 100–139. Every path has 1,000 ticks. All methods receive the same held-out observations. Skip the first 25 ticks, leaving 39,000 scored observations. Replays across conditions deliberately reuse seed numbers. Each condition is a separate comparison.

**Metrics.** The binary [Brier score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html) averages (estimated probability − actual label)². Lower is better. A forecast of 0.8 has loss 0.04 when the state is active and 0.64 when it is quiet. At a 0.5 cutoff, balanced accuracy averages the correct rates in the two states. A false alarm is a quiet tick labelled active.

**Delay.** Count ticks until the first active call in a newly active run lasting at least eight ticks. A call at entry counts as zero, a miss throughout counts as eight. The scoring code uses later labels only to decide which runs qualify. This measure omits short runs and can reward an existing false alarm. Report false alarms alongside delay.

**Uncertainty.** For each held-out path, subtract rolling Brier score from HMM Brier score. Resample those 40 differences with replacement 1,000 times using seed 991. Use the 25th and 975th ordered means for an approximate 95% interval. This keeps serially related observations together. It does not account for training-set uncertainty or test several hypotheses jointly.

| Held-out method | Brier | Balanced accuracy | False alarms | Mean delay |
|---|---:|---:|---:|---:|
| Prior | 0.2260 | 50.0% | 0.0% | 8.00 |
| Rolling | 0.0872 | 87.8% | 9.4% | 1.62 |
| HMM | 0.0611 | 90.6% | 5.3% | 1.60 |

The HMM reduces Brier score by about 0.0261 with a paired interval of −0.0279 to −0.0242. The difference in delay is small. The larger gain is in false alarms. For a calibration check, HMM probabilities in the 60–80% band averaged 70.2%. The simulated state was active on 71.3% of those 1,982 ticks.

## Try to break it

No model is retuned between conditions. The [full results](summary.json) include both positive and negative outcomes.

| Change to the test process | HMM Brier | Rolling Brier |
|---|---:|---:|
| Faster switching with entry 12% and exit 24% | 0.1496 | 0.1885 |
| Closer standard deviations of 1 and 1.65 | 0.2042 | 0.2043 |
| Heavy tails from a Student t distribution with four degrees of freedom, scaled to unit variance | 0.0936 | 0.1179 |
| Both standard deviations multiplied by 1.7 | 0.2257 | 0.1996 |

The closer-state interval spans zero. Under the scale shift, rolling variance wins. Higher quiet volatility looks like more active observations to a model trained at a smaller scale. The standard simulation favors the HMM because the generator shares its assumptions.

## Ten review passes

| Pass | Check and result |
|---:|---|
| 1 | Fixed the random seeds and confirmed repeated runs match. |
| 2 | Matched a two-step hand calculation of Bayes’ rule. |
| 3 | Set both variances equal. Observations carried no information in the symmetric example. |
| 4 | Used log odds and tested large positive and negative observations for finite output. |
| 5 | Checked a rolling window by hand, including removal of its oldest sample. |
| 6 | Verified that transitions never cross training-path boundaries. |
| 7 | Replaced the future after four cut points. Every earlier estimate was unchanged. |
| 8 | Checked all 20 probability bands, validation selection and held-out path IDs. |
| 9 | Resampled paired paths, verified a zero interval for identical methods and recorded the reversal under scale shift. |
| 10 | Verified 600 output rows and 39,000 calibration observations. Enlarged the phone plot and checked the slider at 320, 390, 760 and 1,220 pixels. |

## Adjusting the scale

What happens if a quiet move today is as large as an active move used to be? In the original 70% scale increase, the HMM flagged 45.6% of quiet ticks as active. Its Brier score rose to 0.2257, worse than rolling variance at 0.1996.

The [new filter](scale_filter.py) measures typical move size with the median absolute return. Training seeds 0–15 gave a reference of 0.9211. Before each tick, take up to 200 prior absolute returns and add 50 copies of the reference. Divide the resulting median by the reference and limit the ratio to 0.5–2. Divide the incoming observation by that factor. For example, a factor of 1.5 turns a return of 3 into 2. Only then add the new observation to the history.

The 50 copies keep the first 50 scale estimates at one and continue pulling later estimates toward one. This can delay adaptation. A long active regime can also raise the median without any real change in the common scale.

### Results on fresh paths

The original fits and calibration stay fixed. All four columns use identical observations within each scenario on seeds 300–339. Each path supplies 975 scored ticks after 25 warm-up observations. The main comparison is the scaled HMM against the fixed HMM under a sustained 70% increase. The other scenarios test for regressions. Lower Brier scores are better.

| Scale or distribution | HMM | Scaled HMM | Rolling | Scaled rolling |
|---|---:|---:|---:|---:|
| Stable | 0.0587 | 0.0596 | 0.0831 | 0.0841 |
| 70% higher throughout | 0.2296 | 0.1570 | 0.2013 | 0.1554 |
| Up at tick 500 | 0.1446 | 0.1146 | 0.1420 | 0.1234 |
| Back to normal at tick 500 | 0.1431 | 0.1141 | 0.1424 | 0.1246 |
| Heavy tails | 0.0907 | 0.0925 | 0.1136 | 0.1164 |

Under sustained higher volatility, the scaled HMM improved on all 40 paths. Its average difference from the fixed HMM was −0.0727, with a paired 95% bootstrap interval of −0.0795 to −0.0663. Averaged across paths, false alarms fell from 45.2% to 28.6%, while detection of active ticks fell from 97.1% to 94.7%. Scaled rolling was slightly better on average. The scaled HMM minus scaled rolling interval of −0.0031 to +0.0062 includes zero.

When scale jumped, the adjusted HMM scored 0.2074 for the next 200 ticks and 0.1417 for the last 300. When scale returned to normal, its first 200 ticks scored 0.0625 against 0.0601 for the fixed HMM. Heavy tails also hurt, with a paired difference of +0.0018 and interval +0.0007 to +0.0029. Keep the fixed baseline available. The path bootstrap uses the same sampling scheme as above and gives separate descriptive intervals.

From this directory, run `python3 -B scale_study.py` to regenerate the [path scores and diagnostics](scale.json), then `python3 -B scale_chart.py` to refresh **Market regimes → Adjust scale** in the [explorer](../index.html). Run `python3 -B -m unittest` to check both.

## Limits and a next experiment

There is no observed financial dataset in this study. Actual regimes lack ground-truth labels and may change gradually. A stronger extension would estimate volatility without training labels, then compare it against a continuous volatility model on new simulated paths. No trading or investment recommendation follows from these results.
