"""Paired, held-out volatility calibration experiment. All observations are synthetic."""
from argparse import ArgumentParser
import json
from pathlib import Path
from random import Random
from statistics import fmean

from regimes import WARMUP, forward, score, simulate, train
from scale_filter import ANCHORS, HIGH, HISTORY, LOW, normalize, training_reference

ROOT = Path(__file__).parent
SEEDS = range(300, 340)
CASES = ("Stable", "Higher", "Step up", "Step down", "Heavy tails")
METHODS = ("Rolling", "HMM", "Scaled rolling", "Scaled HMM")
STEP = 500


def inputs(seed, case):
    if case not in CASES:
        raise ValueError(case)
    x, y = simulate(seed, scenario="Heavy tails" if case == "Heavy tails" else "Main")
    for t in range(len(x)):
        if (case == "Higher" or (case == "Step up" and t >= STEP)
                or (case == "Step down" and t < STEP)):
            x[t] *= 1.7
    return x, y


def infer(x, model, base, reference):
    scaled = [z for z, _ in normalize(x, reference)]
    return dict(zip(METHODS, (list(base.predict(x)), list(forward(x, model)),
                              list(base.predict(scaled)), list(forward(scaled, model))), strict=True))


def contrast(rows, a, b):
    delta = [r[a] - r[b] for r in rows]
    rng = Random(991)
    draws = sorted(fmean(rng.choices(delta, k=len(delta))) for _ in range(1000))
    return dict(difference=fmean(delta), interval=[draws[24], draws[974]],
                lower=sum(v < 0 for v in delta))


def study():
    model, base = train()
    reference = training_reference(simulate(i) for i in range(16))
    results = {}
    for case in CASES:
        rows, metrics, steps = [], [], []
        for seed in SEEDS:
            x, y = inputs(seed, case)
            paths = infer(x, model, base, reference)
            scores = {m: score(paths[m], y) for m in METHODS}
            rows.append(dict(seed=seed, **{m: scores[m]["brier"] for m in METHODS}))
            metrics.append(scores)
            if case.startswith("Step"):
                # Score slices of the uninterrupted paths, without resetting either filter.
                steps.append({m: [fmean((p - label)**2 for p, label in
                                         zip(paths[m][a:b], y[a:b], strict=True))
                                  for a, b in [(STEP, STEP+HISTORY), (STEP+HISTORY, len(y))]]
                              for m in METHODS})
        averages = {m: {k: fmean(r[m][k] for r in metrics)
                        for k in ("brier", "recall", "false_alarm")} for m in METHODS}
        results[case] = dict(scores=averages, paths=rows,
                             vs_fixed=contrast(rows, "Scaled HMM", "HMM"),
                             vs_rolling=contrast(rows, "Scaled HMM", "Scaled rolling"))
        if steps:
            results[case]["post_change"] = {
                m: [fmean(r[m][i] for r in steps) for i in (0, 1)] for m in METHODS}
    return dict(reference=reference, history=HISTORY, anchors=ANCHORS, bounds=[LOW, HIGH],
                warmup=WARMUP, step=STEP, scored_per_path=1000-WARMUP, cases=results)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "scale.json")
    args = parser.parse_args()
    data = study()
    args.out.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    for case, values in data["cases"].items():
        print(case, *(f"{m} {v['brier']:.4f}" for m, v in values["scores"].items()))
        print("Scaled HMM minus fixed", values["vs_fixed"])
        print("Scaled HMM minus scaled rolling", values["vs_rolling"])
