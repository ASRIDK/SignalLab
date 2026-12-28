"""One-pass local-level estimators. All values are in percentage points."""
import argparse
import csv
import math
import statistics
import sys
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DEFAULT = Path(__file__).parent / "data" / "fr_hicp.csv"


@dataclass(frozen=True)
class Update:
    estimate: float | None
    status: str
    innovation: float | None = None


class LocalLevel:
    """Scalar Kalman update with an optional one-observation pause for large moves."""

    def __init__(self, guard=True, threshold=1.0, q=0.25**2, r=0.20**2):
        if not all(math.isfinite(x) and x > 0 for x in (threshold, q, r)):
            raise ValueError("Threshold and variances must be finite and positive.")
        self.guard, self.threshold = guard, threshold
        self.q, self.r = q, r
        self.x, self.p = None, r
        self.pending_sign = 0

    def step(self, value):
        if value is not None and not math.isfinite(value):
            raise ValueError("Provide a finite reading or None.")
        if self.x is not None:
            self.p += self.q
        if value is None:
            self.pending_sign = 0
            return Update(self.x, "missing")
        if self.x is None:
            self.x = value
            return Update(value, "initial")

        delta = value - self.x
        sign = 1 if delta > 0 else -1
        status = "updated"
        if self.guard and abs(delta) >= self.threshold:
            if self.pending_sign != sign:
                self.pending_sign = sign
                return Update(self.x, "review", delta)
            status = "confirmed"
        self.pending_sign = 0
        gain = self.p / (self.p + self.r)
        self.x += gain * delta
        self.p *= 1 - gain
        return Update(self.x, status, delta)


class TrailingMedian:
    """Median of available values in the last three calendar months."""

    def __init__(self):
        self.window = deque(maxlen=3)

    def step(self, value):
        self.window.append(value)
        seen = [x for x in self.window if x is not None]
        return Update(statistics.median(seen) if seen else None, "median")


def read_series(path):
    previous = None
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["month", "annual_pct"]:
            raise ValueError("Expected month,annual_pct headers.")
        for row in reader:
            month = row["month"]
            date = datetime.strptime(month, "%Y-%m")
            index = date.year * 12 + date.month
            if date.strftime("%Y-%m") != month or previous is not None and index != previous + 1:
                raise ValueError(f"Expected consecutive YYYY-MM dates, got {month}.")
            previous = index
            if None in row or row["annual_pct"] is None:
                raise ValueError(f"Malformed row for {month}.")
            cell = row["annual_pct"].strip()
            level = float(cell) if cell else None
            if level is not None and not math.isfinite(level):
                raise ValueError(f"Nonfinite observation in {month}.")
            yield month, level
    if previous is None:
        raise ValueError("CSV contains no observations.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--threshold", type=float, default=1.0, help="Review threshold in percentage points")
    args = parser.parse_args()
    model = LocalLevel(threshold=args.threshold)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(("month", "annual_pct", "estimate_pct", "status", "innovation_pp"))
    for month, value in read_series(args.source):
        update = model.step(value)
        out.writerow([month, value, None if update.estimate is None else round(update.estimate, 4),
                      update.status, None if update.innovation is None else round(update.innovation, 4)])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
