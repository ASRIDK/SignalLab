"""Stateful one-dimensional filters. One instance per independent signal."""
from array import array
from dataclasses import dataclass
from math import isfinite
from typing import Iterable


@dataclass(frozen=True)
class Parameters:
    method: str
    alpha: float = 0.2
    q: float = 0.04
    r: float = 1.0
    limit: float = 2.0

    def __post_init__(self):
        if self.method not in ("ema", "kalman", "clipped"):
            raise ValueError("method must be ema, kalman or clipped")
        if not (0 < self.alpha <= 1):
            raise ValueError("alpha must be in (0, 1]")
        if not (0 <= self.q <= 1e100 and 1e-100 <= self.r <= 1e100):
            raise ValueError("q must be in [0, 1e100] and r in [1e-100, 1e100]")
        if not 0 < self.limit <= 1e100:
            raise ValueError("limit must be in (0, 1e100]")


def _python_batch(data, x, p, params):
    """Update using only the current measurement and previous state."""
    out = []
    gain = params.alpha
    use_kalman = params.method != "ema"
    clip = params.method == "clipped"
    q, r, limit = params.q, params.r, params.limit
    for value in data:
        residual = value - x
        if use_kalman:
            prior = p + q
            gain = prior / (prior + r)
            p = gain * r
            if clip:
                if residual > limit:
                    residual = limit
                elif residual < -limit:
                    residual = -limit
        x += gain * residual
        out.append(x)
    return out, x, p


class Filter:
    """Pass measurements in time order. Reuse an instance to continue a stream."""

    def __init__(self, method: str, *, backend: str = "python",
                 alpha: float = 0.2, q: float = 0.04, r: float = 1.0,
                 limit: float = 2.0):
        self._params = Parameters(method, float(alpha), float(q), float(r), float(limit))
        if backend == "python":
            self._batch = _python_batch
        elif backend == "blood":
            from _blood import load_kernel
            self._batch = load_kernel()
        else:
            raise ValueError("backend must be python or blood")
        self.reset()

    def reset(self):
        self._x = None
        self._p = self._params.r

    def update(self, value: float) -> float:
        """Consume a single measurement and return its estimate."""
        return self.apply((value,))[0]

    def apply(self, values: Iterable[float]) -> list[float]:
        """Return one estimate per sample. Invalid batches leave state unchanged."""
        data = array("d", values)
        if not data:
            return []
        for v in data:
            if not isfinite(v) or abs(v) > 1e100:
                raise ValueError("measurements must be finite and at most 1e100 in magnitude")
        x = self._x
        if x is None:
            # First reading anchors the stream. Its residual will be zero.
            x = data[0]
            # Start subsequent updates with variance r, not a second update on x.
            out, x, p = self._batch(memoryview(data)[1:], x, self._p, self._params)
            out.insert(0, data[0])
        else:
            out, x, p = self._batch(data, x, self._p, self._params)
        self._x, self._p = x, p
        return out

