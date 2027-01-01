"""Measure where a batch is large enough to repay a native call on this host."""
import argparse
import gc
import json
import math
from pathlib import Path
import platform
import random
from statistics import median
from time import perf_counter_ns

from benchmark import COUNT, METHODS, ROOT, SEED, LIBRARY, Filter, cpu, digest, measure

# Fixed before measuring. The largest batch must fit at least 128 full calls.
SIZES = (8, 12, 16, 20, 24, 28, 32, 40, 48, 56, 64, 72, 80, 96, 112, 128, 160, 192, 256, 512)
SEEDS = (SEED, SEED + 1)
ROUNDS = 10
CALLS = 128
BACKENDS = ("python", "blood")


def positive_times(values, count):
    return (isinstance(values, list) and len(values) == count
            and all(type(v) is int and v > 0 for v in values))


def paired(row):
    """The median of paired ratios and the number of strict native wins."""
    py, native = row["python_ns"], row["blood_ns"]
    if not all(positive_times(values, ROUNDS) for values in (py, native)):
        raise ValueError("Expected ten positive integer times per backend")
    ratios = [a / b for a, b in zip(py, native)]
    return median(ratios), sum(a > b for a, b in zip(py, native))


def minimum(rows, method):
    """Require the margin at this and every larger measured size, in both runs."""
    if method not in METHODS:
        raise ValueError("Unknown method")
    qualified = {}
    for row in rows:
        if row["method"] != method:
            continue
        key = row["run"], row["batch"]
        if key in qualified:
            raise ValueError("Duplicate run and batch")
        ratio, wins = paired(row)
        qualified[key] = ratio >= 1.10 and wins >= 9
    if set(qualified) != {(run, size) for run in (1, 2) for size in SIZES}:
        raise ValueError("Incomplete or unexpected batch grid")
    first = None
    for size in reversed(SIZES):
        if not (qualified[1, size] and qualified[2, size]):
            break
        first = size
    return first


def latency(method, backend, size, data, reference):
    """Sample full calls across one continuous stream, separate from throughput."""
    model = Filter(method, backend=backend)
    full = len(data) // size
    if full < CALLS:
        raise ValueError("Stream too short for the latency sample")
    selected = {i * (full - 1) // (CALLS - 1) for i in range(CALLS)}
    timings = []
    for i in range(full):
        start, end = i * size, (i + 1) * size
        batch = data[start:end]
        if i in selected:
            t = perf_counter_ns()
            output = model.apply(batch)
            timings.append(perf_counter_ns() - t)
        else:
            output = model.apply(batch)
        if output != reference[start:end]:
            raise ValueError(f"{backend} latency run differs at batch {i}")
        del output
    if not positive_times(timings, CALLS):
        raise ValueError("Incomplete latency sample")
    return sorted(timings)


def provenance():
    if not LIBRARY.is_file():
        raise ValueError("Build the pinned native library first")
    meta = json.loads(LIBRARY.with_name("build.json").read_text())
    native = {p.name: digest(p) for p in (ROOT / "native").glob("*.blood")}
    if meta["source_sha256"] != native or meta["binary_sha256"] != digest(LIBRARY):
        raise ValueError("Native sources or library changed since build")
    if meta["compiler"].split()[:2] != ["blood", "0.0.25"] or meta["mode"] != "release cdylib":
        raise ValueError("Expected Blood 0.0.25 in release mode")
    sources = ["batch_study.py", "benchmark.py", "_blood.py", "filters.py", "build.py"]
    return dict(cpu=cpu(), system=platform.platform(), python=platform.python_version(),
                compiler=meta["compiler"], mode=meta["mode"], samples=COUNT, seeds=SEEDS,
                rounds=ROUNDS, calls=CALLS, sizes=SIZES,
                source_sha256={**native, **{name: digest(ROOT / name) for name in sources}})


def sweep():
    jobs = [(m, size) for m in METHODS for size in SIZES]
    random.Random(SEED).shuffle(jobs)
    rows = []
    for run, seed in enumerate(SEEDS, 1):
        rng = random.Random(seed)
        data = [10 * math.sin(i * .004) + rng.gauss(0, 1) + (9 if i % 211 == 3 else 0)
                for i in range(COUNT)]
        references = {m: Filter(m).apply(data) for m in METHODS}
        for method, size in (jobs if run == 1 else reversed(jobs)):
            result = measure(method, size, data, ROUNDS)
            if result["max_abs_error"] != 0:
                raise ValueError(f"Expected exact parity at {method} {size}")
            order = BACKENDS if run == 1 else BACKENDS[::-1]
            calls = {b: latency(method, b, size, data, references[method]) for b in order}
            rows.append(dict(run=run, method=method, batch=size,
                             python_ns=result["times_ns"]["python"],
                             blood_ns=result["times_ns"]["blood"],
                             max_abs_error=result["max_abs_error"], latency_ns=calls))
        print(f"Finished stream {run}", flush=True)
    return sorted(rows, key=lambda x: (x["method"], x["batch"], x["run"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New results file")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new path to preserve previous results")
    info = provenance()
    enabled = gc.isenabled()
    gc.disable()
    try:
        rows = sweep()
    finally:
        if enabled:
            gc.enable()
    for method in METHODS:
        print(method, minimum(rows, method))
    with args.out.open("x", encoding="utf-8") as file:
        # Keep each row on its own line for comparison between replays.
        file.write('{\n"metadata": ' + json.dumps(info) + ',\n"rows": [\n')
        file.write(",\n".join(json.dumps(row, separators=(",", ":"), allow_nan=False)
                              for row in rows))
        file.write("\n]}\n")


if __name__ == "__main__":
    main()
