"""Replay two studies through the shared library without changing either reference."""
from pathlib import Path
import math
import sys

ROOT = Path(__file__).resolve().parent
for folder in ("economic-filter","fair-price","blood-filters"):
    sys.path.insert(0,str(ROOT/folder))

from level import LocalLevel, read_series, DEFAULT
from estimate import online, simulate, Q, R
from filters import Filter
from _blood import LIBRARY


def verify(values,reference,**options):
    backends = ("python","blood") if LIBRARY.exists() else ("python",)
    error = 0.
    for backend in backends:
        actual = Filter(backend=backend,**options).apply(values)
        for t,(a,b) in enumerate(zip(actual,reference,strict=True)):
            if not math.isclose(a,b,abs_tol=1e-10,rel_tol=0.):
                raise ValueError(f"{backend} disagrees with {options['method']} reference at index {t}")
            error = max(error,abs(a-b))
    return error


def main():
    print("Backends checked:", "Python and Blood" if LIBRARY.exists() else "Python only (no native build)")
    for label, path in (("French", DEFAULT), ("German", DEFAULT.with_name("de_hicp.csv"))):
        series = [x for _,x in read_series(path)]
        if None in series:
            raise ValueError("This parity check requires a complete monthly sequence")
        level = LocalLevel(guard=False)
        reference = [level.step(x).estimate for x in series]
        err = verify(series,reference,method="kalman",q=level.q,r=level.r)
        print(f"{label} HICP · {len(series)} monthly estimates · maximum difference {err:.3g}")
    count = 0
    worst = {"ema":0.0, "kalman":0.0}
    for seed in range(100,140):
        tape = simulate(seed)
        _,ema,kf,_ = zip(*online(tape.quotes,.40,.75))
        d1 = verify(tape.quotes,ema,method="ema",alpha=.40)
        d2 = verify(tape.quotes,kf,method="kalman",q=Q,r=R)
        worst["ema"] = max(worst["ema"],d1)
        worst["kalman"] = max(worst["kalman"],d2)
        count += len(ema) + len(kf)
    print(f"40 independent price streams · {count} estimates · max difference by method {worst}")


if __name__ == "__main__":
    main()
