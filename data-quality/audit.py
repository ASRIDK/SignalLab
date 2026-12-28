"""Audit one chronological CSV of synthetic or user-supplied quotes, fully offline."""
import argparse
import csv
import json
import math
import re
import sys
from struct import pack, unpack
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).parent
COLUMNS = ["symbol", "timestamp_ms", "bid", "ask", "bid_size", "ask_size", "reference_mid"]
FEATURES = ["gap_bp", "spread_bp", "jump_bp", "imbalance", "size_ratio"]
MODEL = HERE / "tree.json"


@dataclass(frozen=True)
class Quote:
    symbol: str
    timestamp_ms: int
    bid: float
    ask: float
    bid_size: int
    ask_size: int
    reference_mid: float

    @property
    def mid(self):
        return (self.bid + self.ask) / 2


def parse(row):
    """Reject malformed input. Numeric but invalid quotes go to the rule checks."""
    if set(row) != set(COLUMNS) or any(row[k] is None for k in COLUMNS):
        raise ValueError("Wrong number of fields")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,31}", row["symbol"]):
        raise ValueError("Invalid symbol")
    q = Quote(row["symbol"], int(row["timestamp_ms"]), float(row["bid"]), float(row["ask"]),
              int(row["bid_size"]), int(row["ask_size"]), float(row["reference_mid"]))
    if not all(math.isfinite(x) and abs(x) <= 1e12 for x in (q.bid, q.ask, q.reference_mid)):
        raise ValueError("Expected finite prices within ±10^12")
    if not 0 <= q.timestamp_ms <= 2**63 - 1 or max(abs(q.bid_size), abs(q.ask_size)) > 10**12:
        raise ValueError("Invalid time or size")
    return q


class Stream:
    """Track only the last structurally valid quote for each instrument."""

    def __init__(self):
        self.last = {}

    def inspect(self, q):
        prev = self.last.get(q.symbol)
        if min(q.bid, q.ask, q.reference_mid) < 1e-8:
            return "invalid price or reference", None
        if q.ask < q.bid:
            return "crossed quote", None
        if min(q.bid_size, q.ask_size) <= 0:
            return "nonpositive displayed size", None
        if prev is not None and q.timestamp_ms <= prev.timestamp_ms:
            return "time did not advance", None
        self.last[q.symbol] = q
        values = {
            "gap_bp": 1e4 * abs(q.mid / q.reference_mid - 1),
            "spread_bp": 1e4 * (q.ask - q.bid) / q.mid,
            "jump_bp": 1e4 * abs(q.mid / prev.mid - 1) if prev else 0.0,
            "imbalance": abs(q.bid_size - q.ask_size) / (q.bid_size + q.ask_size),
            "size_ratio": (q.bid_size + q.ask_size) / (prev.bid_size + prev.ask_size) if prev else 1.0,
        }
        # The training library converts inputs to 32-bit floats. Rounding also
        # keeps exported split decisions stable on older Python versions.
        return "", {name: round(x, 6) for name, x in values.items()}


def fixed_rules(features, gap=20, spread=25):
    return features["gap_bp"] >= gap or features["spread_bp"] >= spread


def evaluate(root, features):
    """Return one leaf frequency and its full explanation, with no ML runtime."""
    node = root
    path = []
    while "feature" in node:
        name, cutoff = node["feature"], node["cutoff"]
        # Match the float32 conversion performed by scikit-learn at inference.
        x = unpack("f", pack("f", features[name]))[0]
        left = x <= cutoff
        relation = "<=" if left else ">"
        path.append(f"{name} {x:.9g} {relation} {cutoff:.9g}")
        node = node["left" if left else "right"]
    return node["positive"] / node["samples"], " and ".join(path)


def audit(stream, q, model):
    hard, features = stream.inspect(q)
    if hard:
        return "review", "", "rule: " + hard
    score, path = evaluate(model["tree"], features)
    return ("review" if score >= model["threshold"] else "pass", f"{score:.5f}", "tree: " + path)


def process(source, destination, model):
    reader = csv.DictReader(source)
    if reader.fieldnames != COLUMNS:
        raise ValueError(f"Expected CSV header {','.join(COLUMNS)}")
    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow([*COLUMNS, "disposition", "score", "reason"])
    stream = Stream()
    for row in reader:
        try:
            q = parse(row)
        except ValueError as exc:
            raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
        writer.writerow([q.symbol, q.timestamp_ms, q.bid, q.ask, q.bid_size, q.ask_size,
                         q.reference_mid, *audit(stream, q, model)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=HERE / "examples" / "quotes.csv")
    args = parser.parse_args()
    model = json.loads(MODEL.read_text())
    with args.source.open(encoding="utf-8-sig", newline="") as stream:
        process(stream, sys.stdout, model)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error) as exc:
        raise SystemExit(str(exc)) from exc
