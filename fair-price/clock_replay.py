"""Replay delayed observations on the clock of the receiver."""
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite

from estimate import online


@dataclass(frozen=True)
class Delivery:
    source: int
    arrival: int
    price: float


@dataclass(frozen=True)
class Tick:
    source: int | None
    fresh: int
    stale: int
    update: tuple | None
    latest: tuple | None
    repeat: tuple | None


def _stepper(alpha, threshold):
    """Feed the existing generator one measurement at a time, with no lookahead."""
    inbox = deque()
    stream = online(iter(inbox.popleft, None), alpha, threshold)

    def step(price):
        inbox.append(price)
        return next(stream)

    return step


def _check_clock(value):
    if type(value) is not int or value < 0:
        raise ValueError("Clocks must be nonnegative integer ticks")


def _check_price(price):
    if type(price) in (int, float):
        try:
            if isfinite(price):
                return
        except OverflowError:
            pass
    raise ValueError("Expected a finite numeric quote")


def replay_clock(deliveries: Iterable[Delivery], ticks: int, alpha: float,
                 threshold: float) -> list[Tick]:
    """Group arrivals on [0, ticks) and process ties in increasing source order.

    The update path consumes every new source once and holds its output through
    silence. The latest path takes only the newest fresh quote per batch. The
    repeat path takes that same quote and feeds it again on every silent tick.
    All three paths use the original per-observation filter parameters.
    """
    _check_clock(ticks)
    buckets = [[] for _ in range(ticks)]
    for d in deliveries:
        _check_clock(d.arrival)
        if d.arrival >= ticks:
            continue
        _check_clock(d.source)
        if d.source > d.arrival:
            raise ValueError("A quote cannot arrive before its source tick")
        _check_price(d.price)
        buckets[d.arrival].append(d)

    update = _stepper(alpha, threshold)
    latest = _stepper(alpha, threshold)
    repeat = _stepper(alpha, threshold)
    source = estimate = single = None
    seen = {}
    rows = []
    for arrivals in buckets:
        fresh = 0
        for d in sorted(arrivals, key=lambda item: item.source):
            if seen.setdefault(d.source, d.price) != d.price:
                raise ValueError(f"Conflicting prices at source tick {d.source}")
            if source is not None and d.source <= source:
                continue
            source = d.source
            estimate = update(d.price)
            fresh += 1
        if fresh:
            single = latest(seen[source])
        naive = repeat(seen[source]) if source is not None else None
        rows.append(Tick(source, fresh, len(arrivals) - fresh, estimate, single, naive))
    return rows
