# Which quotes deserve a second look?

A CSV audit tool compares a quote against an independent reference midpoint and recent data for the same instrument. Simple validation catches impossible records. A small decision tree then selects additional rows for a person to inspect. Every flag includes the rule or the complete sequence of model decisions.

**All training and benchmark quotes are fictional.** This is an offline research prototype for testing a review workflow. It never writes to the input, connects to a broker, places orders or sends data to a service.

![Precision and recall under normal and stressed synthetic conditions](results/comparison.svg)

On the 12,000-row test stream the tree caught **37 more injected errors** than fixed rules, at the cost of **45 more false alerts**. Compared with rules also tuned on validation, it caught one fewer error and raised 15 fewer false alarms. Under stress, only **9.7%** of model alerts indicated injected faults. I would keep the deterministic checks and run the learned policy in parallel for evaluation until a real feed has been independently labeled.

[Results and first mistakes](results/RESULTS.md) · [Threshold comparison](results/validation.csv) · [Review record](CHECKS.md)

## Try the reviewer

Run from this directory with Python 3.11 or newer. The example, model and tests use the Python standard library. The [tree](tree.json) contains numerical splits and leaf counts. Loading it does not require the training package.

```sh
python3 -B audit.py examples/quotes.csv > reviewed.csv
python3 -B -m unittest -v test_audit
```

Compare the output with [examples/review.csv](examples/review.csv). For your own CSV, supply the same seven columns in the same order as [examples/quotes.csv](examples/quotes.csv).

| Field | Contract |
|---|---|
| symbol | Case-sensitive instrument identifier, up to 32 ASCII letters, digits, dots, hyphens or underscores, starting with a letter or digit |
| timestamp_ms | Nonnegative integer milliseconds. Each instrument’s time should advance, even when instruments interleave |
| bid, ask | Prices for the same instrument, timestamp, currency and units |
| bid_size, ask_size | Integer displayed quantities. In this example a zero size needs review |
| reference_mid | Positive contemporaneous midpoint from a second source. Do not fill it from a later observation |

The output appends three fields. **Disposition** is `review` or `pass`. **Score** is the fraction of injected faults in the training leaf. A blank score means a rule decided first. **Reason** names that rule or lists the path through the tree. A pass cannot establish correctness. The parser exits with a line number on malformed inputs. Output is streamed, so discard partial output if the command fails.

Try row D01 at 1740000007001 in the example. The synthetic quote has a 32.62 basis point spread. The model routes it to review with leaf frequency 0.83019. The earlier D01 row at 1740000004000 receives a time-order flag without invoking the model.

## Rebuild and evaluate

Training was tested with CPython 3.13.8 and the versions in [requirements-training.txt](requirements-training.txt). Use a virtual environment. Only retraining needs packages.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-training.txt
.venv/bin/python -B train.py
.venv/bin/python -B -m unittest -v test_audit
```

[simulate.py](simulate.py) generates two noisy views of a latent price. Ordinary prices can repeat naturally. A second random stream corrupts some observations with a stale price, unusually wide spread, shifted midpoint, crossed quote, empty size, reordered timestamp or misplaced decimal. Labels come from the injection event, so an injected failure can be observationally indistinguishable from normal behavior.

| Split | Synthetic quotes | Symbol count | Nominal injection probability | Use |
|---|---:|---:|---:|---|
| Train | 24,000 | 20 | 5% | Fit the tree on rows passing the hard checks |
| Validation | 8,000 | 10 | 4% | Choose the score threshold and fit a simple rule baseline |
| Test | 12,000 | 12 | 4% | Report ordinary performance |
| Stress | 12,000 | 12 | 1% | Increase price noise by 2.2× and legitimate repeat probability from 6% to 20% |
| Demo | 30 | 2 | 20% | Try the CSV tool |

Separate random seeds, clocks and instrument IDs keep splits disjoint. A fresh stream state is built for each split. The model sees only the reference gap, relative spread, absolute midpoint change, size imbalance and total-size ratio. The first three use basis points, with 100 basis points equal to 1%. The comparison quote is assumed to be available at the same time. A delayed or faulty reference can mislead every policy.

**Hard checks** catch nonpositive or extremely small prices, crossed books, nonpositive sizes and time reversals. Rejected rows never replace the previous quote. All other rows advance state, including those flagged by the model. That matches a stream with no immediate human feedback. A soft anomaly can therefore affect the next comparison.

**Fixed rules** use a 20 bp reference gap or 25 bp spread. **Tuned rules** search 49 pairs of thresholds. **The tree** uses [scikit-learn’s DecisionTreeClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.tree.DecisionTreeClassifier.html) with at most four splits along a path and at least 30 training samples per leaf. Validation selects between ten score thresholds. Both tuned policies maximize [F1](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html), which balances the share of alerts that are correct with the share of errors detected. The threshold tie-break favors fewer reviews, then the higher threshold.

[train.py](train.py) exports the fitted tree as JSON, verifies the scores against scikit-learn across every split and regenerates the example, report and chart. Scores measure training leaf composition. They are sensitive to shifts in prevalence and context.

**Failure worth investigating.** Neither the fixed rules nor the tree caught any of the 141 injected stale prices in the test stream. A venue can legitimately send a price twice, so repetition alone is weak evidence. The next experiment should introduce an independently measured feed heartbeat and test a threshold for elapsed time since the last confirmed price change. Collect new test data before assessing this idea.
