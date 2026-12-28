"""Fictional two-venue quotes with source-side faults. No real trading data."""
from dataclasses import replace
from math import exp
from random import Random

from audit import Quote

# Distinct clocks, symbols and random streams. Generate each split independently.
SPLITS = {
    "train": (31, "T", 1_700_000_000_000, 20, 1200, 0.05, 1.0),
    "validation": (47, "V", 1_710_000_000_000, 10, 800, 0.04, 1.0),
    "test": (53, "H", 1_720_000_000_000, 12, 1000, 0.04, 1.0),
    "stress": (71, "X", 1_730_000_000_000, 12, 1000, 0.01, 2.2),
    "demo": (82, "D", 1_740_000_000_000, 2, 15, 0.20, 1.0),
}
ERRORS = ["stale", "wide", "biased", "crossed", "empty", "reordered", "unit"]
WEIGHTS = [30, 20, 25, 8, 7, 5, 5]


def inject(rng, q, prev, kind):
    if kind == "stale":
        return replace(q, bid=prev.bid, ask=prev.ask)
    if kind == "wide":
        return replace(q, ask=round(q.ask * (1 + rng.uniform(0.001, 0.004)), 6))
    if kind == "biased":
        ratio = exp(rng.choice([-1, 1]) * rng.uniform(0.0007, 0.0030))
        return replace(q, bid=round(q.bid * ratio, 6), ask=round(q.ask * ratio, 6))
    if kind == "crossed":
        return replace(q, ask=q.bid, bid=q.ask)
    if kind == "empty":
        return replace(q, bid_size=0)
    if kind == "reordered":
        return replace(q, timestamp_ms=prev.timestamp_ms - 1)
    if kind == "unit":
        return replace(q, bid=round(q.bid * 100, 6), ask=round(q.ask * 100, 6))
    raise ValueError(kind)


def quotes(split):
    seed, prefix, origin, n_symbols, n_steps, rate, scale = SPLITS[split]
    prices = Random(seed)
    injections = Random(seed + 500)
    levels = [prices.uniform(30, 190) for _ in range(n_symbols)]
    previous = {}
    for step in range(n_steps):
        for i, level in enumerate(levels):
            symbol = f"{prefix}{i:02}"
            volatile = prices.random() < 0.04
            sigma = scale * (3 if volatile else 1)
            level *= exp(prices.gauss(0, 0.00045 * sigma))
            levels[i] = level
            mid = level * exp(prices.gauss(0, 0.00018 * sigma))
            ref = level * exp(prices.gauss(0, 0.00016 * sigma))
            width = mid * prices.uniform(0.00012, 0.00085) * sigma
            q = Quote(symbol, origin + step * 1000 + i, round(mid - width/2, 6),
                      round(mid + width/2, 6), prices.randint(1, 500), prices.randint(1, 500),
                      round(ref, 6))
            # A quiet, legitimate book can send the same prices again.
            if step and prices.random() < (0.2 if split == "stress" else 0.06):
                old = previous[symbol]
                q = replace(q, bid=old.bid, ask=old.ask)
            issue = "clean"
            observed = q
            if step and injections.random() < rate:
                issue = injections.choices(ERRORS, WEIGHTS, k=1)[0]
                observed = inject(injections, q, previous[symbol], issue)
            previous[symbol] = q
            yield observed, issue
