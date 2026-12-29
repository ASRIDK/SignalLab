"""A reproducible, causal price-filter experiment. Python 3.10+, standard library."""
import argparse
import csv
from dataclasses import dataclass
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import mean

METHODS = ("Quote", "EMA", "Kalman", "Confirm")
WARMUP = 30
SIGMA_STEP, SIGMA_QUOTE = 0.055, 0.20
Q, R = SIGMA_STEP**2, SIGMA_QUOTE**2
HORIZON = 8


@dataclass
class Tape:
    truth: list
    quotes: list
    shocks: dict  # tick -> (kind, signed size), evaluation only


def simulate(seed, n=840, scenario="standard"):
    """Generate separated shocks so attribution windows cannot overlap."""
    rng = Random(seed)
    truth, quotes, events = [], [], {}
    level = 50.0
    next_shock = rng.randint(48, 80)
    second = 0
    for t in range(n):
        level += rng.gauss(0, SIGMA_STEP)
        noise = rng.gauss(0, SIGMA_QUOTE * (1.8 if scenario == "noisy" else 1))
        bad, second = second, 0
        if t == next_shock:
            size = rng.choice([-1, 1]) * rng.uniform(1.05, 1.65)
            kind = "jump" if rng.random() < 0.5 else "spike"
            events[t] = kind, size
            if kind == "jump":
                level += size
            else:
                bad = size
                if scenario == "two ticks":
                    second = size
            next_shock += rng.randint(28, 63)
        truth.append(level)
        quotes.append(level + noise + bad)
    return Tape(truth, quotes, events)


def online(quotes, alpha, threshold):
    """Emit the current estimates immediately. No latent prices or labels enter here."""
    ema = kf = guarded = previous = None
    uncertainty = R
    pending = 0
    for price in quotes:
        if ema is None:
            ema = kf = guarded = price
        else:
            ema += alpha * (price - ema)
            uncertainty += Q
            gain = uncertainty / (uncertainty + R)
            kf += gain * (price - kf)
            uncertainty *= 1 - gain
            gap = price - guarded
            if pending and gap * pending > 0 and abs(gap) >= threshold * 0.65:
                # The previous quote and this one both support a move.
                guarded = (price + previous) / 2
                pending = 0
            elif abs(gap) >= threshold:
                pending = gap  # Hold the last estimate until fresh evidence arrives.
            else:
                guarded += gain * gap
                pending = 0
        previous = price
        yield price, ema, kf, guarded


def replay(quotes, alpha, threshold, delay=0):
    """With a lag d, only quotes through t-d are available at time t."""
    if delay < 0:
        raise ValueError("Delay must be nonnegative")
    return [None] * min(delay, len(quotes)) + list(
        online(quotes[:max(0, len(quotes) - delay)], alpha, threshold))


def tune():
    train = [simulate(seed) for seed in range(12)]
    def error(index, a, h):
        return mean(abs(row[index] - tape.truth[t]) for tape in train
                    for t, row in enumerate(online(tape.quotes, a, h)) if t >= WARMUP)
    alpha = min((.10, .20, .30, .40, .50, .60, .75, .90), key=lambda a: error(1, a, .7))
    gate = min((.45, .55, .65, .75, .85, .95, 1.05), key=lambda h: error(3, alpha, h))
    return alpha, gate


def score(tape, fitted, delay=0):
    if type(delay) is not int or not 0 <= delay < HORIZON:
        raise ValueError(f"Delay must be a whole number from 0 to {HORIZON - 1} ticks")
    predictions = replay(tape.quotes, *fitted, delay)
    result = {}
    for i, method in enumerate(METHODS):
        errors = [abs(row[i] - actual) if row is not None else None
                  for actual, row in zip(tape.truth, predictions)]
        active = errors[WARMUP:]
        recovery, spikes, jumps = [], [], []
        for tick, (kind, size) in tape.shocks.items():
            if tick + HORIZON > len(errors):
                continue
            if kind == "spike":
                # Measure the arrival of the false quote, including delayed observations.
                spikes.append(errors[tick + delay])
            else:
                jumps.append(errors[tick])
                recovery.append(next((k for k in range(HORIZON)
                                      if errors[tick+k] <= .25*abs(size)), HORIZON))
        result[method] = dict(mae=mean(active), rmse=sqrt(mean(e*e for e in active)),
                              spike=mean(spikes) if spikes else None,
                              jump=mean(jumps) if jumps else None,
                              ticks=mean(recovery) if recovery else None,
                              missed=mean(d == HORIZON for d in recovery) if recovery else None)
    return result


def paired_interval(diffs):
    """Resample whole paired replays to avoid treating adjacent ticks as independent."""
    if not diffs:
        raise ValueError("Need at least one path difference")
    rng = Random(991)
    samples = sorted(mean(rng.choices(diffs, k=len(diffs))) for _ in range(1000))
    return [mean(diffs), samples[24], samples[974]]


def compare(scores):
    return paired_interval([s["Confirm"]["mae"] - s["EMA"]["mae"] for s in scores])


def experiment():
    fitted = tune()
    summary, runs = {}, []
    for case, scenario, delay in (("Main","standard",0), ("One tick late","standard",1),
                                  ("Three ticks late","standard",3), ("Double spike","two ticks",0),
                                  ("Noisier quotes","noisy",0)):
        scores = []
        for seed in range(100, 140):
            scores.append(score(simulate(seed, scenario=scenario), fitted, delay))
            for method, row in scores[-1].items():
                runs.append(dict(case=case, seed=seed, method=method, **row))
        averages = {}
        for method in METHODS:
            averages[method] = {k: mean(s[method][k] for s in scores if s[method][k] is not None)
                                for k in scores[0][method]}
        summary[case] = dict(scores=averages, diff=compare(scores))
    return dict(alpha=fitted[0], threshold=fitted[1], cases=summary), runs


def twins(fitted):
    """Two possible worlds are observably identical through the arrival at tick 16."""
    rng = Random(77)
    base = [50 + rng.gauss(0, .13) for _ in range(40)]
    worlds = {}
    for label in ("Temporary quote", "Persistent jump"):
        y = [x + 1.4 * (i == 16 or (label == "Persistent jump" and i > 16))
             for i, x in enumerate(base)]
        truth = [50 + 1.4 * (i >= 16 and label == "Persistent jump") for i in range(len(y))]
        worlds[label] = dict(truth=truth, **dict(zip(METHODS, zip(*online(y, *fitted)))))
    return worlds


def write_output(folder):
    from report import render
    import timing
    folder.mkdir(exist_ok=True, parents=True)
    data, rows = experiment()
    clocks, _ = timing.study()
    timing.write_summary(folder, clocks)
    (folder/"summary.json").write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    with (folder/"runs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    example = twins((data["alpha"], data["threshold"]))
    (folder/"index.html").write_text(render(data, example, clocks), encoding="utf-8")
    print(f"EMA alpha {data['alpha']}, confirmation threshold {data['threshold']}")
    for case, values in data["cases"].items():
        print(case, " | ".join(f"{m} {v['mae']:.4f}" for m, v in values["scores"].items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    write_output(parser.parse_args().out)
