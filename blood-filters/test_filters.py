"""Run with python3 -m unittest -v. Native checks activate after a local build."""
import math
import random
import unittest

from _blood import LIBRARY
from filters import Filter


METHODS = ("ema", "kalman", "clipped")
BACKENDS = ("python", "blood") if LIBRARY.exists() else ("python",)


class TestFilters(unittest.TestCase):
    def test_closed_form_ema(self):
        for backend in BACKENDS:
            self.assertEqual(Filter("ema", backend=backend, alpha=.5).apply([0, 8, 8, 0]),
                             [0., 4., 6., 3.])

    def test_static_kalman_matches_running_average(self):
        # q=0 with identical measurement variance gives equal weight to all readings.
        readings = [1, 5, 6, 2, -3, 10, 4]
        for backend in BACKENDS:
            f = Filter("kalman", backend=backend, q=0., r=2.)
            for i, out in enumerate(f.apply(readings), 1):
                self.assertAlmostEqual(out, sum(readings[:i]) / i)

    def test_outlier_limit(self):
        for backend in BACKENDS:
            for sign in (-1, 1):
                f = Filter("clipped", backend=backend, q=0., limit=2.)
                self.assertEqual(f.apply([0., sign * 500.]), [0., sign * 1.])

    def test_empty_reset_and_generator(self):
        for backend in BACKENDS:
            for name in METHODS:
                f = Filter(name, backend=backend)
                self.assertEqual(f.apply([]), [])
                self.assertEqual(f.apply(2. for _ in range(9)), [2.] * 9)
                self.assertEqual(f.apply([]), [])
                f.reset()
                self.assertEqual(f.update(-6.), -6.)

    def test_one_by_one_chunks_and_future_independence(self):
        rng = random.Random(12)
        signal = [rng.gauss(0, 1) for _ in range(550)]
        for backend in BACKENDS:
            for name in METHODS:
                f = Filter(name, backend=backend)
                target = f.apply(signal)
                f.reset()
                self.assertEqual([f.update(v) for v in signal], target)
                f.reset()
                pieces = [f.apply(signal[i:i+17]) for i in range(0, len(signal), 17)]
                self.assertEqual([v for part in pieces for v in part], target)
                f.reset()
                self.assertEqual(f.apply(signal[:80] + [4e8] * 50)[:80], target[:80])

    def test_validation_is_atomic(self):
        for backend in BACKENDS:
            f = Filter("ema", backend=backend, alpha=.5)
            f.update(0)
            for invalid in [math.inf, -math.inf, math.nan, 1e105]:
                with self.assertRaises(ValueError):
                    f.apply([1., invalid])
            self.assertEqual(f.update(2), 1.)

    def test_invalid_configuration(self):
        for kwargs in ({"alpha": 0.}, {"alpha": 2.}, {"q": -1.}, {"q": math.nan},
                       {"r": 0.}, {"limit": -1.}, {"backend": "unknown"}):
            with self.assertRaises(ValueError):
                Filter("ema", **kwargs)
        with self.assertRaises(ValueError):
            Filter("other")

    @unittest.skipUnless(LIBRARY.exists(), "build the native backend to check parity")
    def test_randomized_parity(self):
        rng = random.Random(8533)
        for method in METHODS:
            for n in (1, 2, 8, 31, 119, 257, 4096):
                for _ in range(5):
                    params = dict(alpha=rng.uniform(.001, 1.), q=10**rng.uniform(-5, 1),
                                  r=10**rng.uniform(-2, 2), limit=rng.uniform(.02, 5))
                    data = [rng.uniform(-20, 20) for _ in range(n)]
                    ref = Filter(method, **params).apply(data)
                    native = Filter(method, backend="blood", **params).apply(data)
                    self.assertEqual(len(native), len(ref))
                    for a, b in zip(ref, native):
                        self.assertTrue(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12))


if __name__ == "__main__":
    unittest.main()

