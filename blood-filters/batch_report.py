"""Summarize saved timings. Rebuilding the report needs no native runtime."""
import argparse
import json
from math import ceil
from pathlib import Path
from statistics import median

from batch_study import BACKENDS, CALLS, METHODS, ROOT, SIZES, minimum, paired, positive_times

RESULTS = ROOT / "results"
RECORD = RESULTS / "batches.json"
NAMES = {"ema": "EMA", "kalman": "Kalman", "clipped": "Clipped Kalman"}


def summarize(rows):
    if len(rows) != len(METHODS) * len(SIZES) * 2:
        raise ValueError("Unexpected row count")
    result = {}
    for method in METHODS:
        cutoff = minimum(rows, method)
        samples = []
        for size in SIZES:
            pair = sorted((r for r in rows if r["method"] == method and r["batch"] == size),
                          key=lambda r: r["run"])
            if any(r["max_abs_error"] != 0 for r in pair):
                raise ValueError("Check parity before comparing timings")
            ratios, wins = zip(*(paired(r) for r in pair))
            points = []
            for backend in BACKENDS:
                stream = [t for r in pair for t in r[backend + "_ns"]]
                calls = [r["latency_ns"][backend] for r in pair]
                if not all(positive_times(c, CALLS) for c in calls):
                    raise ValueError("Missing or invalid call measurements")
                times = sorted(calls[0] + calls[1])
                p95 = times[ceil(.95 * len(times)) - 1]
                points.append(dict(ms=round(median(stream) / 1e6, 4),
                                   p50=median(times) / 1000, p95=p95 / 1000,
                                   worst=times[-1] / 1000))
            samples.append(dict(batch=size, ratios=[round(r, 5) for r in ratios],
                                wins=list(wins), python=points[0], blood=points[1]))
        result[method] = dict(cutoff=cutoff, samples=samples)
    return result


def table(summary):
    lines = ["# Batch size and latency", "",
             "The ratio is Python time divided by Blood time. Higher than one favors Blood. "
             "Each run includes ten paired times for the full stream. Wins count strict native wins.",
             "", "Call times are in microseconds. The two streams contribute 128 full calls each. "
             "P95 is the 244th smallest of 256 measurements. Max is the largest observed call. "
             "These measurements exclude waiting for new readings.",
             "", "[Protocol](../README.md#choosing-a-batch) · [Raw distributions](batches.json)", ""]
    for method, data in summary.items():
        first = data["cutoff"]
        lines += [f"## {NAMES[method]}", "",
                  f"First qualifying size is **{first}**." if first else "No size qualified.", "",
                  "| Size | Ratio 1 | Ratio 2 | Wins 1 / 2 | Python p50 | p95 | Max | Blood p50 | p95 | Max |",
                  "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for s in data["samples"]:
            r, w = s["ratios"], s["wins"]
            label = f"**{first}**" if s["batch"] == first else str(s["batch"])
            values = [f"{s[b][k]:.3f}" for b in BACKENDS for k in ("p50", "p95", "worst")]
            lines.append(f"| {label} | {r[0]:.5f} | {r[1]:.5f} | {w[0]} / {w[1]} | "
                         + " | ".join(values) + " |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, nargs="?", default=RECORD)
    args = parser.parse_args()
    print(table(summarize(json.loads(args.record.read_text())["rows"])), end="")
