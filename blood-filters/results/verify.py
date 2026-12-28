"""Audit the recorded timing table without compiling Blood or timing fresh code."""
import hashlib
import json
from pathlib import Path
from statistics import median


RESULTS = Path(__file__).resolve().parent
ROOT = RESULTS.parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(name):
    record = json.loads((RESULTS / name).read_text(encoding="utf-8"))
    require(record["samples"] == 65536 and record["rounds"] == 10, "Unexpected benchmark size")
    for filename, expected in record["source_sha256"].items():
        folder = ROOT if filename.endswith(".py") else ROOT / "native"
        path = folder / Path(filename).name
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"Source changed {path.name}")
    output = {}
    for row in record["results"]:
        key = row["method"], row["batch"]
        require(key not in output, f"Duplicate result {key}")
        py = row["times_ns"]["python"]
        native = row["times_ns"]["blood"]
        require(len(py) == len(native) == record["rounds"], f"Incomplete timing pairs for {key}")
        require(all(t > 0 for t in py + native), f"Invalid timing for {key}")
        require(row["max_abs_error"] == 0, f"Parity mismatch for {key}")
        a, b = median(py)/1e6, median(native)/1e6
        ratio = median(x/y for x, y in zip(py, native))
        require(round(a, 4) == row["python_ms"] and round(b, 4) == row["blood_ms"],
                f"Median mismatch for {key}")
        require(round(ratio, 4) == row["paired_speedup"], f"Ratio mismatch for {key}")
        output[key] = (a, b, ratio)
    return output


def main():
    first = rows("timings.json")
    second = rows("validation.json")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    require(len(first) == len(second) == 12, "Unexpected row count")
    for name in ("EMA", "Kalman", "Clipped"):
        for batch in (1, 64, 1024, 65536):
            key = name.lower(), batch
            a, b, r = first[key]
            repeat = second[key][-1]
            row = f"| {name} | {batch:,} | {a:.3f} | {b:.3f} | {r:.2f}× | {repeat:.2f}× |"
            require(readme.count(row) == 1, f"Table mismatch for {key}")
    print("Both run records match their sources. All 12 rows match the recorded timings.")


if __name__ == "__main__":
    main()

