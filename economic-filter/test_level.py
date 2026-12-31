from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from benchmark import apply, render, trials
from level import DEFAULT, LocalLevel, TrailingMedian, read_series


class FilterChecks(unittest.TestCase):
    def test_snapshot(self):
        points = list(read_series(DEFAULT))
        self.assertEqual(len(points), 312)
        self.assertEqual(points[0], ("2000-01", 1.7))
        self.assertEqual(points[-1], ("2025-12", 0.7))
        self.assertTrue(all(y is not None for _, y in points))
        # Line endings can change in a Windows checkout.
        self.assertEqual(sha256(DEFAULT.read_text().encode()).hexdigest(),
                         "1953771595f49e15011fc4abefa76f344f937f92999708fa8f2b3b8c15916ab8")

    def test_one_step_arithmetic(self):
        model = LocalLevel(guard=False, q=1, r=1)
        self.assertEqual(model.step(2).estimate, 2)
        self.assertAlmostEqual(model.step(5).estimate, 4)
        self.assertAlmostEqual(model.p, 2/3)

    def test_future_cannot_change_past(self):
        for factory in (LocalLevel, TrailingMedian):
            points = [0, 0.1, 2, 1.9, None, 2.4, -2, 3, 5]
            complete = apply(factory, points)
            for i in range(len(points)):
                self.assertEqual(complete[:i], apply(factory, points[:i]))

    def test_opposite_sign_requires_fresh_confirmation(self):
        result = apply(LocalLevel, [1, 4, -2, -2])
        self.assertEqual([x.status for x in result], ["initial", "review", "review", "confirmed"])
        self.assertEqual(result[2].estimate, 1)
        self.assertLess(result[-1].estimate, 0)

    def test_missing_month_resets_confirmation(self):
        result = apply(LocalLevel, [None, 1, 4, None, 4, 4])
        self.assertEqual([x.status for x in result], ["missing", "initial", "review", "missing", "review", "confirmed"])
        self.assertIsNone(result[0].estimate)
        self.assertEqual(result[3].estimate, 1)

    def test_gap_increases_uncertainty(self):
        model = LocalLevel()
        model.step(1)
        p = model.p
        model.step(None)
        self.assertGreater(model.p, p)

    def test_one_off(self):
        for offset in (-4.0, -1.0, 1.0, 4.0):
            estimates = apply(LocalLevel, [0.0, offset, 0.0])
            self.assertEqual([p.estimate for p in estimates], [0.0] * 3)
            self.assertEqual(estimates[1].status, "review")

    def test_zero_effect_raw_control(self):
        clean = [1.5] * 12
        self.assertEqual([p.estimate for p in apply(LocalLevel, clean)], clean)

    def test_bad_values_and_variance(self):
        for v in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                LocalLevel(q=v)
        with self.assertRaises(ValueError):
            LocalLevel().step(float("nan"))

    def test_csv_errors(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "in.csv"
            for bad in ["2020-03,1", "2020-01,2", "2020-02,nan", "2020-02,1,b", "2020-02"]:
                path.write_text("month,annual_pct\n2020-01,1\n" + bad)
                with self.assertRaises(ValueError):
                    list(read_series(path))
            path.write_text("month,annual_pct\n2020-01,\n2020-02,1\n")
            self.assertEqual(list(read_series(path)), [("2020-01", None), ("2020-02", 1)])

    def test_balanced_pairs(self):
        months, levels = zip(*read_series(DEFAULT))
        samples = list(trials(LocalLevel, months, levels))
        self.assertEqual(len(samples), 364)
        self.assertEqual(sum(r["change_pp"] for r in samples), 0)
        self.assertEqual(samples[-1]["month"], "2025-07")
        self.assertEqual(len({(r["month"], r["change_pp"]) for r in samples}), 364)

    def test_exact_eighty_percent_counts_at_first_crossing(self):
        # Median changes by exactly -1.6 pp at month one, a fraction of 0.8.
        dates = ["2017-12"] + [f"2018-{i:02}" for i in range(1, 7)]
        for following, delay in [(1.6, 1), (1.60001, 2)]:
            values = [0.9, 1.2, following, 1.7, 1.7, 1.7, 1.7]
            row = next(r for r in trials(TrailingMedian, dates, values) if r["change_pp"] == -2)
            self.assertEqual(row["delay_months"], delay)

    def test_chart(self):
        months, values = zip(*read_series(DEFAULT))
        svg = ElementTree.fromstring(render(values, months))
        self.assertEqual(len(svg.findall(".//{*}polyline")), 6)


if __name__ == "__main__":
    unittest.main()
