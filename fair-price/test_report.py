"""Verify that the offline timing panels and published summary stay in sync."""
import json
from pathlib import Path
import unittest

from report import timing_section
from timing import CASES, POLICIES, study


ROOT = Path(__file__).parent


class ReportTests(unittest.TestCase):
    def test_timing_panels_match_the_current_study(self):
        stored = json.loads((ROOT / "timing.json").read_text(encoding="utf-8"))
        rebuilt, _ = study()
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
