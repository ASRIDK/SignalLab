"""Verify the frozen scale study and its standalone explorer data."""
import json
import unittest

from regimes import simulate, train
from scale_chart import chart, refresh, PAGE
from scale_study import ROOT, CASES, METHODS, SEEDS, STEP, inputs, infer, study


class ScaleStudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = study()

    def test_schedule_changes_scale_only_at_boundary(self):
        x, y = simulate(300)
        high = [v*1.7 for v in x]
        self.assertEqual(inputs(300, "Step up"), (x[:STEP]+high[STEP:], y))
        self.assertEqual(inputs(300, "Step down"), (high[:STEP]+x[STEP:], y))
        with self.assertRaises(ValueError):
            inputs(300, "unknown")

    def test_causal_predictions(self):
        params = (*train(), self.data["reference"])
        x, _ = inputs(301, "Step up")
        expected = infer(x, *params)
        for t in (1, 50, 201, 500, 699):
            actual = infer(x[:t]+[100.]*10, *params)
            for m in METHODS:
                self.assertEqual(actual[m][:t], expected[m][:t])

    def test_saved_study_is_reproducible(self):
        def rounded(data):
            return json.loads(json.dumps(data), parse_float=lambda raw: round(float(raw), 10))
        stored = json.loads((ROOT / "scale.json").read_text(encoding="utf-8"))
        self.assertEqual(rounded(stored), rounded(self.data))
        for name in CASES:
            case = stored["cases"][name]
            self.assertEqual([r["seed"] for r in case["paths"]], list(SEEDS))
            if name.startswith("Step"):
                self.assertTrue(all(len(case["post_change"][m]) == 2 for m in METHODS))

    def test_primary_improvement_and_regression(self):
        cases = self.data["cases"]
        self.assertLess(cases["Higher"]["vs_fixed"]["interval"][1], 0)
        self.assertGreater(cases["Heavy tails"]["vs_fixed"]["interval"][0], 0)
        self.assertLess(cases["Higher"]["vs_rolling"]["interval"][0], 0)
        self.assertGreater(cases["Higher"]["vs_rolling"]["interval"][1], 0)

    def test_offline_chart_matches_the_experiment(self):
        page = PAGE.read_text(encoding="utf-8")
        self.assertEqual(page, refresh(page, self.data))
        self.assertEqual(chart(self.data)["methods"], ["HMM", "Scaled HMM"])
        with self.assertRaises(ValueError):
            refresh(page + page, self.data)
        copy = json.loads(json.dumps(self.data))
        copy["cases"]["Higher"]["paths"].pop()
        with self.assertRaises(ValueError):
            chart(copy)


if __name__ == "__main__":
    unittest.main()
