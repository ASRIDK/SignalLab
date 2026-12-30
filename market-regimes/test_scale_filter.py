"""Causality, robustness and numerical checks for the return scale filter."""
import unittest

from scale_filter import normalize, training_reference


class ScaleFilterTests(unittest.TestCase):
    def test_reference_pools_absolute_returns_and_ignores_labels(self):
        for label in (0, 1):
            paths = [([-9.], [label]), ([-1., -3., 5.], [1 - label] * 3)]
            self.assertEqual(training_reference(paths), 4.)

    def test_matches_sorted_history(self):
        returns = [(-1)**i * (1 + (37 * i) % 103) / 10 for i in range(520)]
        reference = 3.
        actual = list(normalize(iter(returns), reference))
        self.assertEqual(len(actual), len(returns))
        for t, value in enumerate(returns):
            history = returns[max(0, t - 200):t]
            sample = sorted([abs(x) for x in history] + [reference] * 50)
            n = len(sample)
            middle = (sample[(n - 1) // 2] + sample[n // 2]) / 2
            expected = max(.5, min(2., middle / reference))
            self.assertAlmostEqual(actual[t][1], expected, msg=f"scale at {t}")
            self.assertAlmostEqual(actual[t][0], value / expected, msg=f"return at {t}")

    def test_current_and_future_returns_cannot_change_scale(self):
        prefix = [3.] * 50
        high = list(normalize(prefix + [20.] * 100, 2.))
        low = list(normalize(prefix + [0.] * 100, 2.))
        self.assertEqual(high[:50], low[:50])
        # At t=50, exactly half the history including the reference copies is 3.
        self.assertEqual(high[50], (16., 1.25))
        self.assertEqual(low[50], (0., 1.25))

    def test_stream_does_not_read_ahead(self):
        def stream():
            yield -3.
            self.fail("read the next return before yielding the first result")

        self.assertEqual(next(normalize(stream(), 2.)), (-3., 1.))

    def test_oldest_observation_expires_after_200_steps(self):
        series = [1.5] * 125 + [1.] * 77
        result = list(normalize(series, 1.))
        self.assertEqual(result[200], (.8, 1.25))
        self.assertEqual(result[201], (1., 1.))

    def test_isolated_shock_preserves_scale(self):
        series = [1.] * 200 + [-1e9] + [1.] * 201
        self.assertEqual(list(normalize(series, 1.)), [(x, 1.) for x in series])

    def test_clipping_and_reset_between_paths(self):
        for value, bound in ((-12., 2.), (.25, .5)):
            result = list(normalize([value] * 201, 2.))
            self.assertEqual(result[0], (value, 1.))
            self.assertEqual(result[-1], (value / bound, bound))
        self.assertEqual(list(normalize([], 2.)), [])

    def test_invalid_reference(self):
        for reference in (0., -1., float("inf"), float("-inf"), float("nan")):
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                list(normalize([1.], reference))

    def test_unusable_training_data(self):
        with self.assertRaises(ValueError):
            training_reference([])
        for series in ([], [0.], [float("inf")], [float("nan")], [1., 3., float("inf")]):
            with self.subTest(series=series), self.assertRaises(ValueError):
                training_reference([(series, [0] * len(series))])

    def test_nonfinite_return(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                list(normalize([1., value], 1.))


if __name__ == "__main__":
    unittest.main()
