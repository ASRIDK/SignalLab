from dataclasses import replace
from io import StringIO
import json
import unittest

from audit import (COLUMNS, FEATURES, HERE, MODEL, Quote, Stream, audit, evaluate, fixed_rules,
                   parse, process)
from simulate import ERRORS, SPLITS, quotes

MODEL_DATA = json.loads(MODEL.read_text())
BASE = Quote("ABC", 100, 99.95, 100.05, 80, 120, 100)


class QuoteChecks(unittest.TestCase):
    def test_features_by_hand(self):
        stream = Stream()
        hard, first = stream.inspect(BASE)
        self.assertFalse(hard)
        self.assertEqual(list(first), FEATURES)
        self.assertEqual(first, dict(gap_bp=0, spread_bp=10, jump_bp=0, imbalance=0.2, size_ratio=1.0))
        _, nxt = stream.inspect(replace(BASE, timestamp_ms=101, bid=100.05, ask=100.15, bid_size=280))
        self.assertEqual((nxt["gap_bp"], nxt["jump_bp"], nxt["size_ratio"]), (10.0, 10.0, 2.0))

    def test_streams_do_not_mix(self):
        stream = Stream()
        stream.inspect(BASE)
        _, values = stream.inspect(replace(BASE, symbol="XYZ", bid=79, ask=81, reference_mid=80))
        self.assertEqual(values["jump_bp"], 0)

    def test_basic_rejections_precede_model(self):
        for changes in ({"ask": 95}, {"bid_size": 0}, {"reference_mid": 0}, {"bid": -1}):
            decision, score, reason = audit(Stream(), replace(BASE, **changes), {})
            self.assertEqual(decision, "review")
            self.assertTrue(reason.startswith("rule:"))
            self.assertEqual(score, "")

    def test_invalid_rows_do_not_poison_state(self):
        stream = Stream()
        stream.inspect(BASE)
        for q in (replace(BASE, timestamp_ms=99), BASE, replace(BASE, ask=92, timestamp_ms=103)):
            self.assertTrue(stream.inspect(q)[0])
        hard, f = stream.inspect(replace(BASE, timestamp_ms=101))
        self.assertFalse(hard)
        self.assertEqual(f["jump_bp"], 0)

    def test_schema(self):
        for bad in ["=FORMULA", "_ABC", "A+,B"]:
            row = dict(zip(COLUMNS, [bad, "10", "90", "91", "3", "7", "90.5"]))
            with self.assertRaises(ValueError):
                parse(row)
        for bad in ["nan", "inf", "1e90", ""]:
            row = dict(zip(COLUMNS, ["ABC", "10", bad, "91", "3", "7", "90.5"]))
            with self.assertRaises(ValueError):
                parse(row)

    def test_malformed_csv_location(self):
        src = StringIO(",".join(COLUMNS) + "\nXYZ,1001,90,91,5,7\n")
        with self.assertRaisesRegex(ValueError, "CSV line 2"):
            process(src, StringIO(), MODEL_DATA)
        with self.assertRaisesRegex(ValueError, "header"):
            process(StringIO("symbol,bid,ask\n"), StringIO(), MODEL_DATA)

    def test_fixed_rule_boundaries(self):
        self.assertTrue(fixed_rules({"gap_bp": 20, "spread_bp": 0}))
        self.assertTrue(fixed_rules({"gap_bp": 0, "spread_bp": 25}))
        self.assertFalse(fixed_rules({"gap_bp": 19, "spread_bp": 24}))

    def test_portable_tree_equality_goes_left(self):
        leaf = {"feature": "gap_bp", "cutoff": 1.0, "left": {"positive": 1, "samples": 5},
                "right": {"positive": 2, "samples": 5}}
        self.assertEqual(evaluate(leaf, {"gap_bp": 1})[0], 0.2)
        self.assertEqual(evaluate(leaf, {"gap_bp": 1.01})[0], 0.4)

    def test_fixture(self):
        doc = HERE / "examples"
        out = StringIO()
        with (doc / "quotes.csv").open(newline="") as src:
            process(src, out, MODEL_DATA)
        self.assertEqual(out.getvalue(), (doc / "review.csv").read_text())
        self.assertIn("review,,rule:", out.getvalue())
        self.assertIn("review,0.", out.getvalue())

    def test_causality(self):
        def replay(rows):
            stream = Stream()
            return [audit(stream, q, MODEL_DATA) for q in rows]
        sample = [q for q, _ in quotes("demo")]
        complete = replay(sample)
        for length in (1, 3, 10, 20):
            self.assertEqual(complete[:length], replay(sample[:length]))

    def test_split_isolation(self):
        touched = set()
        end = -1
        for split, (_, _, _, symbols, steps, _, _) in SPLITS.items():
            observations = list(quotes(split))
            names = {q.symbol for q, _ in observations}
            self.assertTrue(touched.isdisjoint(names))
            touched.update(names)
            self.assertEqual(len(observations), symbols * steps)
            self.assertGreater(min(q.timestamp_ms for q, _ in observations), end)
            end = max(q.timestamp_ms for q, _ in observations)
            if split != "demo":
                self.assertEqual({label for _, label in observations}, set(ERRORS) | {"clean"})

    def test_model_only_uses_numeric_features(self):
        def count(node):
            if "feature" in node:
                self.assertIn(node["feature"], FEATURES)
                return count(node["left"]) + count(node["right"])
            self.assertGreaterEqual(node["samples"], 30)
            self.assertLessEqual(node["positive"], node["samples"])
            return node["samples"]
        self.assertEqual(count(MODEL_DATA["tree"]), 23762)
        self.assertTrue({"symbol", "timestamp_ms", "label"}.isdisjoint(FEATURES))


if __name__ == "__main__":
    unittest.main()
