"""A matched simulation of missing quotes, delayed arrivals and shared receipt ticks."""
import argparse
import csv
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import mean

from clock_replay import Delivery, replay_clock
from estimate import HORIZON, METHODS, WARMUP, paired_interval, simulate

SEEDS = range(200, 240)
PARAMS = (.40, .75)  # frozen on the original calibration paths
CASES = ("Regular", "Dropouts", "Jitter", "Combined")
POLICIES = ("repeat", "latest", "update")


def deliveries(quotes, seed, case):
    """Reuse the same price-independent loss and delay draws in every scenario."""
    if case not in CASES:
        raise ValueError(f"Unknown timing scenario {case}")
    if not quotes:
        raise ValueError("A timing path needs an initial quote")
    rng = Random(10_000 + seed)
    yield Delivery(0, 0, quotes[0])
    for source, value in enumerate(quotes[1:], 1):
        loss, lag = rng.random(), rng.randrange(4)
        if case in ("Dropouts", "Combined") and loss < .25:
            continue
        arrival = source + lag if case in ("Jitter", "Combined") else source
        yield Delivery(source, arrival, value)


def evaluate(tape, feed):
    """Freeze the predictions before revealing the latent price or shock labels."""
    n = len(tape.quotes)
    feed = list(feed)
    if len({d.source for d in feed}) != len(feed) or any(not 0 <= d.source < n for d in feed):
        raise ValueError("A simulated feed permits at most one delivery per source tick")
    ticks = replay_clock(feed, n, *PARAMS)
    if n <= WARMUP or ticks[WARMUP].source is None:
        raise ValueError("Need a received quote by the first scored tick")
    jumps = [t for t, (kind, _) in tape.shocks.items()
             if kind == "jump" and WARMUP <= t <= n - HORIZON]
    counts = dict(sources=n, dropped=n-len(feed), beyond=sum(d.arrival >= n for d in feed),
                  stale=sum(row.stale for row in ticks), accepted=sum(row.fresh for row in ticks),
                  silent=sum(row.fresh == 0 for row in ticks),
                  burst_extra=sum(max(0, row.fresh-1) for row in ticks),
                  scored=n-WARMUP, jumps=len(jumps))
    result = {}
    for policy in POLICIES:
        estimates = [getattr(row, policy) for row in ticks[WARMUP:]]
        scores = {}
        for i, method in enumerate(METHODS):
            errors = [abs(row[i] - actual)
                      for row, actual in zip(estimates, tape.truth[WARMUP:], strict=True)]
            scores[method] = dict(mae=mean(errors), rmse=sqrt(mean(e*e for e in errors)),
                                  jump=mean(errors[t-WARMUP] for t in jumps) if jumps else None)
        result[policy] = scores
    return counts, result


def paired(differences):
    """Resample the path-level differences with the same rule as the main study."""
    center, lower, upper = paired_interval(differences)
    return dict(mean=center, lower=lower, upper=upper, wins=sum(d < 0 for d in differences))


def summarize(counts, runs):
    totals = {key: sum(c[key] for c in counts) for key in counts[0]}
    scores = {}
    for policy in POLICIES:
        scores[policy] = {}
        for method in METHODS:
            metrics = [s[policy][method] for s in runs]
            scores[policy][method] = {}
            for key in ("mae", "rmse", "jump"):
                values = [m[key] for m in metrics if m[key] is not None]
                scores[policy][method][key] = mean(values) if values else None
    comparisons = {
        "Confirm - EMA": paired([s["update"]["Confirm"]["mae"] - s["update"]["EMA"]["mae"]
                                 for s in runs]),
    }
    for left, right in (("latest", "repeat"), ("update", "latest"), ("update", "repeat")):
        comparisons[f"{left} - {right}"] = paired([
            s[left]["Confirm"]["mae"] - s[right]["Confirm"]["mae"] for s in runs
        ])
    return dict(counts=totals, scores=scores, paired_mae=comparisons)


def study():
    cases, records = {}, []
    for case in CASES:
        counts, runs = [], []
        for seed in SEEDS:
            tape = simulate(seed)
            flow, scores = evaluate(tape, deliveries(tape.quotes, seed, case))
            counts.append(flow)
            runs.append(scores)
            for policy in POLICIES:
                for method, metrics in scores[policy].items():
                    records.append(dict(case=case, seed=seed, policy=policy, method=method, **metrics))
        cases[case] = summarize(counts, runs)
    summary = dict(seeds=[SEEDS.start, SEEDS.stop-1], alpha=PARAMS[0], threshold=PARAMS[1],
                   warmup=WARMUP, cases=cases)
    return summary, records


def write_summary(folder, summary):
    (folder / "timing.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n",
                                        encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "build" / "timing")
    out = parser.parse_args().out
    out.mkdir(exist_ok=True, parents=True)
    data, rows = study()
    write_summary(out, data)
    with (out / "timing_runs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name, result in data["cases"].items():
        diff = result["paired_mae"]["Confirm - EMA"]
        print(f"{name:10} Confirm minus EMA {diff['mean']:+.6f} "
              f"[{diff['lower']:+.6f}, {diff['upper']:+.6f}]")
    print(f"{len(rows)} paired-study rows in {out}")
