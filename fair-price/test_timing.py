"""Receipt-clock study design, scoring alignment and paired regression checks."""
import json
import unittest

from clock_replay import Delivery
from estimate import METHODS, Tape, WARMUP, score, simulate
from timing import CASES, PARAMS, POLICIES, SEEDS, deliveries, evaluate, paired, study


class TimingTests(unittest.TestCase):
    def test_matched_scenarios_do_not_depend_on_prices(self):
        def schedule(quotes, case):
            return {d.source: d.arrival for d in deliveries(quotes, 200, case)}
        quotes = simulate(200).quotes
        regular, loss, jitter, both = [schedule(quotes, case) for case in CASES]
        self.assertEqual(list(regular), list(range(len(quotes))))
        self.assertEqual(set(jitter), set(regular))
        self.assertEqual(both, {s: jitter[s] for s in loss})
        self.assertEqual(both, schedule([0.] * len(quotes), "Combined"))
        self.assertEqual(both[0], 0)
        self.assertTrue(all(0 <= arrival - source <= 3 for source, arrival in both.items()))

    def test_regular_matches_previous_scorer_for_every_method(self):
        for seed in (200, 239):
            tape = simulate(seed)
            baseline = score(tape, PARAMS)
            _, scores = evaluate(tape, deliveries(tape.quotes, seed, "Regular"))
            for policy in POLICIES:
                for method in METHODS:
                    for key in ("mae", "rmse", "jump"):
                        self.assertEqual(scores[policy][method][key], baseline[method][key])

    def test_silence_counts_against_current_truth_and_jump_time(self):
        # A jump at the first scored tick becomes visible two ticks later.
        truth = [50.] * WARMUP + [52.] * 8
        tape = Tape(truth, truth, {WARMUP: ("jump", 2.)})
        feed = [Delivery(0, 0, 50.), Delivery(WARMUP, WARMUP+2, 52.),
                Delivery(WARMUP+7, len(truth), 52.)]
        counts, result = evaluate(tape, feed)
        self.assertEqual((counts["beyond"], counts["scored"], counts["jumps"]), (1, 8, 1))
        for policy in POLICIES:
            self.assertEqual(result[policy]["Quote"], dict(mae=.5, rmse=1., jump=2.))

    def test_reject_ambiguous_simulated_sources_and_unscorable_history(self):
        tape = simulate(201)
        first = Delivery(0, 0, 50.)
        for feed in ([], [first, first], [Delivery(841, 841, 50.)]):
            with self.assertRaises(ValueError):
                evaluate(tape, feed)
        with self.assertRaises(ValueError):
            list(deliveries(tape.quotes, 200, "typo"))

    def test_paired_interval_is_reproducible_and_preserves_sign(self):
        self.assertEqual(paired([-.5]*4), dict(mean=-.5, lower=-.5, upper=-.5, wins=4))
        with self.assertRaises(ValueError):
            paired([])

    @classmethod
    def setUpClass(cls):
        cls.data, cls.records = study()

    def test_denominators_and_source_accounting(self):
        self.assertEqual(len(self.records), 1920)
        self.assertEqual({row["seed"] for row in self.records}, set(SEEDS))
        self.assertTrue(set(SEEDS).isdisjoint(range(140)))
        for result in self.data["cases"].values():
            flow = result["counts"]
            self.assertEqual(flow["sources"], sum(flow[k] for k in ("dropped", "beyond", "stale", "accepted")))
            self.assertEqual(flow["accepted"], flow["sources"] - flow["silent"] + flow["burst_extra"])
            self.assertEqual((flow["scored"], flow["jumps"]), (32400, 375))
            self.assertEqual(len({result["scores"][p]["Quote"]["mae"] for p in POLICIES}), 1)
        self.assertEqual(self.data["cases"]["Combined"]["counts"]["accepted"], 20899)
        json.dumps(self.data, allow_nan=False)

    def test_controls_separate_silence_from_lost_batch_members(self):
        cases = self.data["cases"]
        self.assertEqual(cases["Dropouts"]["scores"]["latest"], cases["Dropouts"]["scores"]["update"])
        scores = cases["Combined"]["scores"]
        self.assertAlmostEqual(scores["update"]["Confirm"]["mae"], .155109, places=6)
        self.assertAlmostEqual(scores["update"]["EMA"]["mae"], .161719, places=6)
        self.assertGreater(scores["update"]["Confirm"]["jump"], scores["update"]["EMA"]["jump"])
        self.assertGreater(scores["update"]["Confirm"]["rmse"], scores["update"]["EMA"]["rmse"])
        self.assertGreater(scores["update"]["Kalman"]["mae"], scores["repeat"]["Kalman"]["mae"])
        diff = cases["Combined"]["paired_mae"]
        self.assertGreater(diff["latest - repeat"]["lower"], 0)
        self.assertLess(diff["update - latest"]["upper"], 0)
        self.assertEqual(diff["Confirm - EMA"]["wins"], 35)
