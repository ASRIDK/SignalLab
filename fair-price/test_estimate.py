"""Numerical, causal and end-to-end checks for the price experiment."""
import json
from pathlib import Path
import tempfile
import unittest

from check_pairs import check
from estimate import METHODS, Q, R, HORIZON, compare, experiment, online, replay, simulate, twins, score


class EstimateTests(unittest.TestCase):
    params = (.4, .75)

    def test_seed(self):
        self.assertEqual(simulate(100), simulate(100))
        self.assertNotEqual(simulate(100), simulate(101))

    def test_constant(self):
        self.assertEqual(list(online([12.]*100, *self.params)), [(12.,)*4]*100)

    def test_one_step(self):
        _, ema, kf, guard = list(online([50.,50.2], *self.params))[-1]
        self.assertAlmostEqual(ema, 50.08)
        self.assertAlmostEqual(kf, 50 + .2*(R+Q)/(2*R+Q))
        self.assertEqual(kf, guard)

    def test_unseen_future(self):
        path = simulate(88).quotes
        for split in (1, 25, 77, 564):
            altered = path[:split]+[99.]*20
            self.assertEqual(replay(altered,*self.params)[:split], replay(path,*self.params)[:split])

    def test_delay(self):
        series = [2.,3.,5.,8.,13.]
        expected = list(online(series, *self.params))
        self.assertEqual(replay(series,*self.params,3),[None]*3+expected[:2])
        self.assertEqual(replay(series,*self.params,10),[None]*5)
        with self.assertRaises(ValueError):
            replay(series,*self.params,-1)

    def test_scoring_delay_must_fit_the_event_window(self):
        sample = simulate(88)
        score(sample, self.params, HORIZON-1)
        for invalid in (-1, HORIZON, 20, 45, 0.5, True):
            with self.subTest(delay=invalid), self.assertRaises(ValueError):
                score(sample, self.params, invalid)

    def test_identical_observations(self):
        a,b = twins(self.params).values()
        for m in METHODS:
            self.assertEqual(a[m][:17],b[m][:17])
        self.assertNotEqual(a["truth"][16], b["truth"][16])
        self.assertGreater(b["Confirm"][17]-a["Confirm"][17],1.)

    def test_two_bad_ticks(self):
        y = list(online([50.,52.,52.,50.], *self.params))
        self.assertEqual(y[1][3],50.)
        self.assertEqual(y[2][3],52.)  # confirmation can be wrong

    def test_paired_equal(self):
        self.assertEqual(compare([{"Confirm":{"mae":.4},"EMA":{"mae":.4}}]*5),[0.]*3)

    def test_snapshot_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/"sample"
            folder.mkdir()
            (folder/"meta.json").write_text(json.dumps({"mode":"public"}))
            book=dict(venue="Kalshi",start=1,received=2,levels=[[[.39,5]],[[.41,5]]])
            pair=dict(status="Ready",sameGame=True,knownMs=3,books=[book,dict(book,venue="Polymarket"),{}])
            rows=[pair,dict(pair,knownMs=4,status="Check clock"),dict(pair,knownMs=5),
                  dict(pair,knownMs=6,sameGame=False),dict(pair,knownMs=1)]
            (folder/"books.jsonl").write_text("\n".join(map(json.dumps,rows)))
            stats=check(Path(d))
            self.assertEqual((stats["observations"],stats["segments"]),(2,2))
            self.assertEqual(stats["mean_absolute_gap"]["Quote"],0.)

    def test_benchmark(self):
        data, rows = experiment()
        self.assertEqual(len(rows),800)
        self.assertEqual({r["seed"] for r in rows}, set(range(100,140)))
        self.assertEqual((data["alpha"],data["threshold"]),self.params)
        s=data["cases"]["Main"]["scores"]
        self.assertLess(s["Confirm"]["mae"],s["EMA"]["mae"])
        self.assertGreater(s["Confirm"]["rmse"],s["EMA"]["rmse"])
        self.assertGreater(s["Confirm"]["jump"],s["EMA"]["jump"])
        json.dumps(data, allow_nan=False)


if __name__=="__main__":
    unittest.main()
