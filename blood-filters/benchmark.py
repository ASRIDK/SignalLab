"""Paired warm-cache benchmark of the public interface, including data conversion."""
import argparse
from datetime import datetime, timezone
import gc
import json
import math
from pathlib import Path
import platform
import random
from statistics import median
import subprocess
import time

from _blood import LIBRARY
from build import digest
from filters import Filter


ROOT = Path(__file__).resolve().parent
SEED = 64719
METHODS = ("ema", "kalman", "clipped")
# Each round uses an equal sample count. A single stream crosses all batches.
COUNT = 65_536
SIZES = (1, 64, 1024, COUNT)


def cpu():
    if platform.system() == "Darwin":
        p = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                           capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout.strip()
    return platform.processor() or platform.machine()


def run_filter(filt, size, data):
    if size == 1:
        return [filt.update(v) for v in data]
    if size == COUNT:
        return filt.apply(data)
    output = []
    for i in range(0, len(data), size):
        output.extend(filt.apply(data[i:i+size]))
    return output


def measure(method, size, data, rounds):
    engines = {b: Filter(method, backend=b) for b in ("python", "blood")}
    oracle = Filter(method).apply(data)
    timings = {b: [] for b in engines}
    max_error = 0.
    # The first two untimed rounds warm caches and the native runtime.
    for i in range(rounds + 2):
        order = ["python", "blood"] if i % 2 == 0 else ["blood", "python"]
        for backend in order:
            filt = engines[backend]
            filt.reset()
            output = None
            start = time.perf_counter_ns()
            output = run_filter(filt, size, data)
            elapsed_ns = time.perf_counter_ns() - start
            if len(output) != COUNT:
                raise RuntimeError("Unexpected output length")
            for x, y in zip(oracle, output):
                if not math.isclose(x, y, rel_tol=1e-12, abs_tol=1e-12):
                    raise RuntimeError(f"Different output for {method} at batch {size}")
                max_error = max(max_error, abs(x-y))
            if i >= 2:
                timings[backend].append(elapsed_ns)
    py, native = timings["python"], timings["blood"]
    return dict(method=method, batch=size, max_abs_error=max_error,
                python_ms=round(median(py)/1e6, 4), blood_ms=round(median(native)/1e6, 4),
                paired_speedup=round(median(a/b for a, b in zip(py, native)), 4),
                times_ns=timings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional JSON destination (must be new)")
    parser.add_argument("--rounds", default=10, type=int, help="even number of paired rounds")
    args = parser.parse_args()
    if args.rounds < 2 or args.rounds % 2:
        parser.error("--rounds must be a positive even integer")
    if args.out and args.out.exists():
        parser.error("Choose a fresh output path to preserve the existing run")
    if not LIBRARY.exists():
        parser.error("Run build.py first")
    meta = json.loads(LIBRARY.with_name("build.json").read_text())
    sources = {p.name: digest(p) for p in (ROOT / "native").glob("*.blood")}
    if meta["source_sha256"] != sources or meta["binary_sha256"] != digest(LIBRARY):
        parser.error("Native source or library changed since build. Rerun build.py.")
    rng = random.Random(SEED)
    values = [10*math.sin(i*.004) + rng.gauss(0, 1) + (9 if i % 211 == 3 else 0)
              for i in range(COUNT)]
    result = dict(utc=datetime.now(timezone.utc).isoformat(), system=platform.platform(),
                  cpu=cpu(), python=platform.python_version(), compiler=meta["compiler"],
                  mode=meta["mode"], seed=SEED, samples=COUNT, rounds=args.rounds,
                  source_sha256={**sources, **{p.name: digest(p) for p in ROOT.glob("*.py")}},
                  results=[])
    print("method   batch    Python ms    Blood ms    paired ratio    max error")
    gc.disable()
    try:
        for method in METHODS:
            for size in SIZES:
                row = measure(method, size, values, args.rounds)
                result["results"].append(row)
                print(f"{method:8s} {size:5d} {row['python_ms']:12.3f} {row['blood_ms']:11.3f}"
                      f" {row['paired_speedup']:14.3f}x {row['max_abs_error']:12.3g}", flush=True)
    finally:
        gc.enable()
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    main()

