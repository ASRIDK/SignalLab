"""Verify that the offline timing panels and published summary stay in sync."""
import json
from pathlib import Path
import unittest

from report import timing_section
from timing import CASES, POLICIES, study
from timing_chart import PAGE, chart, refresh


ROOT = Path(__file__).parent


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stored = json.loads((ROOT / "timing.json").read_text(encoding="utf-8"))
        cls.rebuilt, cls.records = study()

    def test_all_saved_metrics_match_to_ten_decimal_places(self):
        def rounded(data):
            return json.loads(json.dumps(data), parse_float=lambda raw: round(float(raw), 10))
        self.assertEqual(rounded(self.stored), rounded(self.rebuilt))

    def test_explorer_pairs_and_axis_cover_the_fresh_seeds(self):
        rebuilt, records = self.rebuilt, self.records
        explorer = PAGE.read_text(encoding="utf-8")
        self.assertEqual(refresh(explorer, rebuilt, records), explorer)
        series = chart(rebuilt, records)
        self.assertEqual(series["labels"], list(map(str, range(200, 240))))
        self.assertTrue(all(.12 <= v <= .20 for col in series["points"] for v in col))
        with self.assertRaises(ValueError):
            chart(rebuilt, records[:-2])
        with self.assertRaises(ValueError):
            refresh("", rebuilt, records)

    def test_timing_panels_match_the_current_study(self):
        stored, rebuilt = self.stored, self.rebuilt
        # Compare at display precision so small platform-specific rounding is harmless.
        section = timing_section(stored)
        self.assertEqual(section, timing_section(rebuilt))
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn(section, page)
        self.assertIn('id="tick" type="range"', page)
        self.assertEqual(section.count(" checked>"), 1)
        self.assertIn('aria-controls="feed-Combined" checked>', section)
        self.assertIn('<div id="feed-Combined">', section)
        for name in CASES:
            with self.subTest(case=name):
                self.assertIn(f'aria-controls="feed-{name}"', section)
                panel = section.split(f'<div id="feed-{name}"')[1].split('</table>')[0]
                case = stored["cases"][name]
                for policy in POLICIES:
                    value = case["scores"][policy]["Confirm"]["mae"]
                    self.assertIn(f'Confirm · {policy}</td><td>{value:.4f}', panel)
                diff = case["paired_mae"]["Confirm - EMA"]
                self.assertIn(f'{diff["lower"]:+.5f} to {diff["upper"]:+.5f}', panel)
