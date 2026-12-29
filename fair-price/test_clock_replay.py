"""Receipt-time behavior with no access to the latent price."""
import unittest

from clock_replay import Delivery, Tick, replay_clock
from estimate import online, replay


PARAMS = (.4, .75)


class ClockReplayTests(unittest.TestCase):
    def test_constant_latency_matches_existing_replay(self):
        quotes = [50., 50., 51., 51.2, 50.8]
        for lag in (0, 1, 3, 5, 10):
            with self.subTest(lag=lag):
                feed = (Delivery(i, i + lag, x) for i, x in enumerate(quotes))
                rows = replay_clock(feed, len(quotes), *PARAMS)
                expected = replay(quotes, *PARAMS, delay=lag)
                self.assertEqual([r.update for r in rows], expected)
                self.assertEqual([r.latest for r in rows], expected)
                self.assertEqual([r.repeat for r in rows], expected)

    def test_no_history(self):
        self.assertEqual(replay_clock([], 0, *PARAMS), [])
        self.assertEqual(replay_clock([], 3, *PARAMS),
                         [Tick(None, 0, 0, None, None, None)] * 3)

    def test_silence_cannot_confirm_a_spike(self):
        feed = [Delivery(0, 0, 50.), Delivery(1, 1, 51.4), Delivery(3, 3, 50.)]
        rows = replay_clock(feed, 4, *PARAMS)
        self.assertEqual(rows[2].update, rows[1].update)
        self.assertEqual([r.update[3] for r in rows], [50., 50., 50., 50.])
        self.assertEqual([r.repeat[3] for r in rows], [50., 50., 51.4, 51.4])
        self.assertEqual((rows[2].source, rows[2].fresh, rows[2].stale), (1, 0, 0))

    def test_duplicate_source_and_new_equal_price_are_distinct(self):
        feed = [Delivery(0, 0, 50.), Delivery(1, 1, 51.4),
                Delivery(1, 2, 51.4), Delivery(2, 3, 51.4)]
        rows = replay_clock(feed, 4, *PARAMS)
        self.assertEqual([(r.fresh, r.stale) for r in rows], [(1, 0), (1, 0), (0, 1), (1, 0)])
        self.assertEqual([r.update[3] for r in rows], [50., 50., 50., 51.4])

    def test_same_tick_batch_and_late_older_observation(self):
        feed = [Delivery(0, 1, 50.), Delivery(3, 3, 51.2), Delivery(2, 3, 51.),
                Delivery(2, 3, 51.), Delivery(1, 4, 40.)]
        rows = replay_clock(feed, 5, *PARAMS)
        self.assertEqual(rows, replay_clock(reversed(feed), 5, *PARAMS))
        new = list(online([50., 51., 51.2], *PARAMS))
        naive = list(online([50., 50., 51.2, 51.2], *PARAMS))
        single = list(online([50., 51.2], *PARAMS))[-1]
        self.assertEqual(rows[3], Tick(3, 2, 1, new[-1], single, naive[2]))
        self.assertEqual(rows[4], Tick(3, 0, 1, new[-1], single, naive[3]))
        self.assertAlmostEqual(rows[3].update[3], 51.1)
        self.assertEqual(rows[3].latest[3], 50.)
        self.assertEqual(rows[4].repeat[3], 51.2)

    def test_equal_observed_price_but_different_evidence(self):
        feed = [Delivery(0, 0, 50.), Delivery(1, 2, 51.4), Delivery(2, 2, 51.4)]
        rows = replay_clock(feed, 4, *PARAMS)
        for row in rows:
            self.assertEqual(row.update[0], row.latest[0])
            self.assertEqual(row.latest[0], row.repeat[0])
        self.assertEqual(rows[2].update[3], 51.4)  # two genuine observations
        self.assertEqual(rows[2].latest[3], 50.)
        self.assertEqual(rows[3].latest[3], 50.)  # still only one
        self.assertEqual(rows[3].repeat[3], 51.4)

    def test_later_receipts_cannot_change_an_earlier_tick(self):
        feed = [Delivery(1, 7, 42.), Delivery(3, 3, 54.), Delivery(0, 2, 50.),
                Delivery(5, 8, 77.), Delivery(2, 3, 52.)]
        full = replay_clock(feed, 10, *PARAMS)
        for stop in range(11):
            prefix = [d for d in feed if d.arrival < stop]
            self.assertEqual(replay_clock(prefix, stop, *PARAMS), full[:stop])
            self.assertEqual(replay_clock(feed, stop, *PARAMS), full[:stop])

    def test_conflict_detected_even_when_older_source_is_stale(self):
        feed = [Delivery(2, 2, 80.), Delivery(0, 3, 40.), Delivery(0, 4, 50.)]
        self.assertEqual(replay_clock(feed, 4, *PARAMS), replay_clock(feed[:2], 4, *PARAMS))
        with self.assertRaises(ValueError):
            replay_clock(feed, 5, *PARAMS)

    def test_invalid_clocks_and_quotes(self):
        for bad in (-1, 1.5, True, None, "1"):
            with self.subTest(clock=bad):
                with self.assertRaises(ValueError):
                    replay_clock([], bad, *PARAMS)
                for d in (Delivery(bad, 2, 50.), Delivery(0, bad, 50.)):
                    with self.assertRaises(ValueError):
                        replay_clock([d], 3, *PARAMS)
        with self.assertRaises(ValueError):
            replay_clock([Delivery(2, 1, 50.)], 3, *PARAMS)
        for bad in (float('nan'), float('inf'), -float('inf'), None, True, '50', 10**400):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                replay_clock([Delivery(0, 0, bad)], 1, *PARAMS)
