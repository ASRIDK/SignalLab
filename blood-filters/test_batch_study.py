"""Audit the recorded batch study without loading the native library."""
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import unittest

import batch_study as study
import batch_report as report
import batch_chart as chart


METHODS = ("ema", "kalman", "clipped")
GRID = tuple(product((1, 2), METHODS, study.SIZES))


def qualifies(row):
    ratios = sorted(Fraction(p, b) for p, b in zip(row["python_ns"], row["blood_ns"]))
    # With ten sorted pairs, the second slowest must already be a strict win.
    return ratios[1] > 1 and (ratios[4] + ratios[5]) / 2 >= Fraction(11, 10)


class TestBatchStudy(unittest.TestCase):
    def test_recorded_study(self):
        self.assertEqual(study.METHODS, METHODS)
        self.assertEqual(study.SIZES, tuple(sorted(set(study.SIZES))))
        path = Path(__file__).parent / "results" / "batches.json"
        report = json.loads(path.read_text(encoding="utf-8"))
        meta = report["metadata"]
        self.assertEqual(meta["compiler"].split()[:2], ["blood", "0.0.25"])
        self.assertEqual(meta["samples"], 65536)
        self.assertEqual(meta["seeds"], list(study.SEEDS))
        sources = meta["source_sha256"]
        self.assertEqual(set(sources), {"lib.blood", "package.blood", "benchmark.py",
                                       "_blood.py", "build.py", "filters.py", "batch_study.py"})
        for name, digest in sources.items():
            folder = study.ROOT / "native" if name.endswith(".blood") else study.ROOT
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(meta["sizes"], list(study.SIZES))
        self.assertEqual((meta["rounds"], meta["calls"]), (10, 128))
        self.assertEqual(len(set(meta["seeds"])), 2)
        self.assertGreaterEqual(meta["samples"], 128 * max(study.SIZES))
        rows = report["rows"]
        keys = [(r["run"], r["method"], r["batch"]) for r in rows]
        self.assertCountEqual(keys, GRID)
        passing = set()
        for key, row in zip(keys, rows):
            with self.subTest(key=key):
                self.assertEqual(row["max_abs_error"], 0)
                self.assertEqual(set(row["latency_ns"]), {"python", "blood"})
                for backend in ("python", "blood"):
                    timings = row[backend + "_ns"]
                    latency = row["latency_ns"][backend]
                    self.assertEqual(len(timings), 10)
                    self.assertEqual(len(latency), 128)
                    self.assertEqual(latency, sorted(latency))
                    self.assertTrue(all(type(t) is int and t > 0 for t in timings + latency))
                if qualifies(row):
                    passing.add(key)
        for method in METHODS:
            # The last failing size rules out every size up to and including it.
            failed = [size for run, m, size in set(GRID) - passing if m == method]
            expected = min((s for s in study.SIZES if s > max(failed, default=0)), default=None)
            self.assertEqual(study.minimum(rows, method), expected, method)

    def setUp(self):
        self.rows = [
            dict(run=run, method=method, batch=size,
                 python_ns=[110] * 10, blood_ns=[100] * 10, max_abs_error=0,
                 latency_ns={b: [100] * 128 for b in ("python", "blood")})
            for run, method, size in reversed(GRID)
        ]
        self.last = self.rows[0]  # Run 2, clipped, largest size.

    def test_exact_threshold_and_strict_wins(self):
        self.last["python_ns"][:1] = [100]
        self.assertEqual(study.minimum(self.rows, "clipped"), study.SIZES[0])
        self.last["python_ns"][1] = 100
        self.assertIsNone(study.minimum(self.rows, "clipped"))
        self.assertEqual(study.minimum(self.rows, "ema"), study.SIZES[0])

    def test_median_of_paired_ratios(self):
        # All ten win. Ratio of medians is 1.50, median of paired ratios is 1.01.
        self.last["python_ns"] = [101] * 4 + [150] * 2 + [202] * 4
        self.last["blood_ns"] = [100] * 6 + [200] * 4
        self.assertIsNone(study.minimum(self.rows, "clipped"))

    def test_rounding_does_not_decide_a_close_margin(self):
        self.last.update(python_ns=[10999] * 10, blood_ns=[10000] * 10)
        self.assertIsNone(study.minimum(self.rows, "clipped"))

    def test_published_summary_and_pooled_latency(self):
        data = json.loads(report.RECORD.read_text())
        summary = report.summarize(data["rows"])
        self.assertEqual(report.table(summary), (report.RESULTS / "BATCHES.md").read_text())
        for row in self.rows:
            low = 1 if row["run"] == 1 else 129
            row["latency_ns"]["python"] = list(range(low, low + 128))
        example = report.summarize(self.rows)["ema"]["samples"][0]["python"]
        self.assertEqual(example["p50"], 0.1285)
        self.assertEqual(example["p95"], 0.244)
        self.assertEqual(example["worst"], 0.256)
        self.last["max_abs_error"] = 1
        with self.assertRaisesRegex(ValueError, "parity"):
            report.summarize(self.rows)

    def test_larger_batch_reverts_in_one_run(self):
        row = next(r for r in self.rows if r["run"] == 1 and r["method"] == "clipped"
                   and r["batch"] == study.SIZES[-2])
        row["python_ns"] = [109] * 10
        self.assertEqual(study.minimum(self.rows, "clipped"), study.SIZES[-1])

    def test_missing_or_duplicate_record(self):
        for grid in (self.rows[1:], self.rows + [self.last]):
            with self.assertRaises(ValueError):
                study.minimum(grid, "clipped")

    def test_explorer_replays_raw_results(self):
        page = chart.PAGE.read_text(encoding="utf-8")
        rows = json.loads(report.RECORD.read_text())["rows"]
        self.assertEqual(chart.refresh(page, rows), page)
        for method, data in chart.chart(rows).items():
            self.assertEqual(int(data["labels"][data["index"]]), study.minimum(rows, method))
            # The explorer reserves 'ratios' for method-by-index display strings.
            self.assertNotIn("ratios", data)
            self.assertEqual(len(data["pairedRatios"]), len(study.SIZES))
            self.assertTrue(all(len(pair) == 2 for pair in data["pairedRatios"]))
        with self.assertRaisesRegex(ValueError, "one batch study"):
            chart.refresh("", rows)

    def test_invalid_timings(self):
        for key in ("python_ns", "blood_ns"):
            for bad in ([100] * 9, [100] * 11, [0] * 10, [-1] * 10, [True] * 10, [1.5] * 10):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    study.minimum([dict(self.last, **{key: bad})] + self.rows[1:], "clipped")


if __name__ == "__main__":
    unittest.main()
