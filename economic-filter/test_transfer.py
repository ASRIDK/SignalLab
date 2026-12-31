"""Regression checks on the two-country replay and its published summary."""
import csv
from decimal import Decimal
import io
from statistics import median
import unittest

from benchmark import OUT
from transfer import SERIES, final_run, study, write_csv
from transfer_chart import PAGE, refresh


class TransferChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.details = study()

    def test_return_below_the_target_and_end_censoring(self):
        self.assertEqual(final_run([.4, .8, .7, .85, .91, 1]), 3)
        self.assertEqual(final_run([.8, .7, .8]), 2)
        self.assertEqual(final_run([.8, .9, 1]), 0)
        self.assertIsNone(final_run([.4, .8, .7]))
        self.assertIsNone(final_run([0, .7, .79]))

    def test_published_results_and_balanced_cases(self):
        stream = io.StringIO()
        write_csv(stream, self.rows)
        self.assertEqual(stream.getvalue(), (OUT / "transfer.csv").read_text())
        self.assertEqual(len(self.rows), 54)
        keys = {(r["country"], r["method"], r["month"], r["change_pp"]) for r in self.details}
        self.assertEqual(len(keys), 2 * 3 * 364)
        self.assertEqual(len(self.details), len(keys))
        for row in self.rows:
            expected = {"all": 364, "2025": 28}.get(row["year"], 48)
            self.assertEqual(row["cases"], expected)
            self.assertEqual((row["never_reached"], row["below_at_end"]), (0, 0))

    def test_decimal_median_delays(self):
        # Independent three-month windows, evaluated exactly in decimal.
        for country, source in SERIES.items():
            with source.open() as stream:
                values = {r["month"]: Decimal(r["annual_pct"]) for r in csv.DictReader(stream)}
            dates, original = list(values), list(values.values())
            for row in self.details:
                if row["country"] != country or row["method"] != "Median":
                    continue
                i = dates.index(row["month"])
                change = Decimal(row["change_pp"])
                base = original[i-2:i+6]
                shift = base[:2] + [v + change for v in base[2:]]
                hits = [(median(shift[j:j+3]) - median(base[j:j+3])) / change >= Decimal("0.8")
                        for j in range(6)]
                self.assertEqual(row["delay_months"], hits.index(True))
                self.assertEqual(row["through_end_month"], next(j for j in range(6) if all(hits[j:])))

    def test_explorer_uses_published_measurements(self):
        page = PAGE.read_text(encoding="utf-8")
        with (OUT / "transfer.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(refresh(page, rows), page)
        with self.assertRaisesRegex(ValueError, "year order"):
            refresh(page, reversed(rows))
        rows[0]["mean_peak_pp"] = "2.5"
        with self.assertRaisesRegex(ValueError, "chart scale"):
            refresh(page, rows)

    def test_unchanged_one_point_guard(self):
        # Totals from a separate 40-digit, precision-weighted reference.
        guard = {r["country"]: r for r in self.rows if r["year"] == "all" and r["method"] == "Guarded"}
        for code, peak, first, final, slips, alerted, untouched in [
            ("FR", .330019799, 648, 727, 35, 356, 2),
            ("DE", .580656017, 676, 747, 34, 322, 11),
        ]:
            row = guard[code]
            self.assertAlmostEqual(row["mean_peak_pp"], peak, delta=5e-7)
            self.assertAlmostEqual(row["first_month"], first / 364)
            self.assertAlmostEqual(row["through_end_month"], final / 364)
            self.assertEqual(row["fell_back"], slips)
            self.assertEqual(row["final_month_only"], 5)
            self.assertEqual(row["first_reviews"], alerted)
            self.assertEqual(row["clean_reviews"], untouched)

    def test_french_export_is_consistent(self):
        names = {"Guarded": "Guarded Kalman", "Kalman": "Ordinary Kalman", "Median": "Trailing median"}
        with (OUT / "trials.csv").open() as stream:
            original = list(csv.DictReader(stream))
        for old, new in zip(original, (r for r in self.details if r["country"] == "FR"), strict=True):
            self.assertEqual(old["method"], names[new["method"]])
            for key in ("month", "change_pp", "flagged", "peak_spike_pp", "delay_months"):
                self.assertEqual(old[key], str(new[key]))
