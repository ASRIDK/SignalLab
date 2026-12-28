"""What state are we in now? A forward-only two-state HMM, standard Python 3.10+."""
import argparse
from bisect import bisect_right
from collections import deque
import csv
from dataclasses import dataclass
import json
from math import exp, log, sqrt
from pathlib import Path
from random import Random
from statistics import mean

METHODS = ("Prior", "Rolling", "HMM")
WARMUP = 25
LIMIT = 8


def simulate(seed, n=1000, scenario="Main"):
    rng = Random(seed)
    enter, leave = (.12, .24) if scenario == "Fast switches" else (.025, .05)
    sigma = (1, 1.65) if scenario == "Closer states" else (1, 3.2)
    if scenario == "Scale shift":
        sigma = (1.7, 5.44)
    current = int(rng.random() < enter/(enter+leave))
    states, returns = [], []
    for t in range(n):
        if t and rng.random() < (leave if current else enter):
            current = 1 - current
        z = rng.gauss(0, 1)
        if scenario == "Heavy tails":
            # Student t with 4 degrees of freedom, scaled to unit variance.
            z /= sqrt(rng.gammavariate(2, 1))
        states.append(current)
        returns.append(z * sigma[current])
    return returns, states


@dataclass(frozen=True)
class Model:
    prior: float
    enter: float
    leave: float
    quiet: float
    active: float


def fit(paths):
    """Estimate parameters from labelled training simulations only."""
    total, ss, out, changes = [0, 0], [0., 0.], [0, 0], [0, 0]
    for returns, labels in paths:
        for i, state in enumerate(labels):
            total[state] += 1
            ss[state] += returns[i]**2
            if i:
                old = labels[i-1]
                out[old] += 1
                changes[old] += state != old
    return Model(total[1] / sum(total), (changes[0]+1)/(out[0]+2),
                 (changes[1]+1)/(out[1]+2), *(sqrt(ss[i]/total[i]) for i in (0,1)))


def forward(returns, model):
    """Probability of the current active state after this return. Never rewrites history."""
    p = model.prior
    for i, value in enumerate(returns):
        if i:
            p = (1-p)*model.enter + p*(1-model.leave)
        # Compare Gaussian densities in log space. No underflow on rare observations.
        odds = log(p/(1-p)) + log(model.quiet/model.active)
        odds += 0.5 * value**2 * (1/model.quiet**2 - 1/model.active**2)
        p = 1/(1+exp(-max(-700., min(700., odds))))
        yield p


def variance_stream(returns, width):
    """Population variance with the window ending at, and including, t."""
    window = deque()
    total = squares = 0.
    for value in returns:
        window.append(value)
        total += value
        squares += value*value
        if len(window) > width:
            old = window.popleft()
            total -= old
            squares -= old*old
        n = len(window)
        yield max(0., squares/n - (total/n)**2)


@dataclass(frozen=True)
class Baseline:
    width: int
    edges: tuple
    rates: tuple

    def predict(self, returns):
        for v in variance_stream(returns, self.width):
            yield self.rates[bisect_right(self.edges, v)]


def calibrate(paths, width, bins=20):
    """Turn trailing variance into comparable probabilities with train-only quantile bins."""
    pairs = sorted((v, labels[t]) for series, labels in paths
                   for t, v in enumerate(variance_stream(series, width)) if t >= WARMUP)
    edges = tuple(pairs[len(pairs)*i//bins][0] for i in range(1, bins))
    counts, hits = [0]*bins, [0]*bins
    for v, label in pairs:
        idx = bisect_right(edges, v)
        counts[idx] += 1
        hits[idx] += label
    rates = tuple((h+1)/(n+2) for n,h in zip(counts,hits))
    return Baseline(width, edges, rates)


def train():
    training = [simulate(seed) for seed in range(16)]
    validation = [simulate(seed) for seed in range(20, 28)]
    def loss(model):
        return mean((p-labels[t])**2 for r, labels in validation
                    for t, p in enumerate(model.predict(r)) if t >= WARMUP)
    candidates = [calibrate(training, w) for w in (3, 5, 8, 12, 16, 24)]
    return fit(training), min(candidates, key=loss)


def probabilities(returns, model, base):
    return {"Prior": [model.prior]*len(returns), "Rolling": list(base.predict(returns)),
            "HMM": list(forward(returns, model))}


def score(path, labels):
    pairs = list(zip(path,labels))[WARMUP:]
    high = [p for p, label in pairs if label]
    low = [p for p, label in pairs if not label]
    recall = mean(p >= 0.5 for p in high)
    false_alarm = mean(p >= 0.5 for p in low)
    delays = []
    for i in range(WARMUP, len(labels)-LIMIT+1):
        # Only evaluate entries into runs which stay active for the whole window.
        if labels[i-1] or not all(labels[i:i+LIMIT]):
            continue
        delays.append(next((k for k in range(LIMIT) if path[i+k] >= 0.5), LIMIT))
    return dict(brier=mean((p-y)**2 for p,y in pairs), balanced=(recall+1-false_alarm)/2,
                false_alarm=false_alarm, recall=recall, runs=len(delays),
                ticks=mean(delays) if delays else None,
                missed=mean(k == LIMIT for k in delays) if delays else None)


def paired(scores):
    diffs = [s["HMM"]["brier"]-s["Rolling"]["brier"] for s in scores]
    rng = Random(991)
    samples = sorted(mean(rng.choices(diffs,k=len(diffs))) for _ in range(1000))
    return [mean(diffs), samples[24], samples[974]]


def experiment():
    model, base = train()
    cases, rows = {}, []
    reliability = [[0, 0., 0] for _ in range(5)]
    for case in ("Main", "Fast switches", "Closer states", "Heavy tails", "Scale shift"):
        scores = []
        for seed in range(100, 140):
            returns, labels = simulate(seed, scenario=case)
            paths = probabilities(returns, model, base)
            scores.append({m:score(p, labels) for m,p in paths.items()})
            for method, result in scores[-1].items():
                rows.append(dict(case=case, seed=seed, method=method, **result))
            if case == "Main":
                for p,label in list(zip(paths["HMM"], labels))[WARMUP:]:
                    b = reliability[min(int(p*5),4)]
                    b[0] += 1
                    b[1] += p
                    b[2] += label
        averages = {}
        for m in METHODS:
            averages[m] = {k:mean(s[m][k] for s in scores if s[m][k] is not None)
                           for k in scores[0][m]}
        cases[case] = dict(scores=averages, diff=paired(scores))
    calib = [dict(n=n, predicted=x/n, observed=y/n) for n,x,y in reliability if n]
    return dict(model=vars(model), width=base.width, cases=cases, reliability=calib), rows


def write_output(folder):
    from report import render
    folder.mkdir(exist_ok=True, parents=True)
    data, rows = experiment()
    (folder/"summary.json").write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    with (folder/"runs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    returns, labels = simulate(100, n=200)
    example = dict(returns=returns, labels=labels, **probabilities(returns, *train()))
    (folder/"index.html").write_text(render(data, example), encoding="utf-8")
    print(f"Rolling window selected on validation: {data['width']}")
    for case, values in data["cases"].items():
        print(case, " | ".join(f"{m} {v['brier']:.4f}" for m, v in values["scores"].items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    write_output(parser.parse_args().out)
