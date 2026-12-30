"""Remove a common scale using only observations preceding each tick."""
from bisect import bisect_left, insort
from collections import deque
from math import isfinite
from statistics import median

HISTORY = 200
ANCHORS = 50
LOW, HIGH = 0.5, 2.0


def _magnitude(value):
    if not isfinite(value):
        raise ValueError("Expected finite returns")
    return abs(value)


def training_reference(paths):
    """Pool observations from training only. Labels play no role here."""
    sample = [_magnitude(x) for returns, _ in paths for x in returns]
    if not sample:
        raise ValueError("Expected at least one training observation")
    reference = median(sample)
    if not isfinite(reference) or reference <= 0:
        raise ValueError("Expected a finite positive training median")
    return reference


def normalize(returns, reference):
    """Yield (normalized return, applied scale). Start a new stream per path."""
    if not isfinite(reference) or reference <= 0:
        raise ValueError("Expected a finite positive training median")
    history = deque()
    ordered = [reference] * ANCHORS
    for value in returns:
        magnitude = _magnitude(value)
        n = len(ordered)
        # Already sorted. The divided halves keep their sum within float range.
        mid = ordered[n // 2]
        if n % 2 == 0:
            left = ordered[n // 2 - 1]
            mid = left + (mid - left) / 2
        scale = min(HIGH, max(LOW, mid / reference))
        yield value / scale, scale

        # Do this after yielding so even the current tick cannot set its own scale.
        if len(history) == HISTORY:
            ordered.pop(bisect_left(ordered, history.popleft()))
        history.append(magnitude)
        insort(ordered, magnitude)
