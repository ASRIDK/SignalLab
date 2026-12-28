"""Optional read-only cross-venue check. Prints aggregates only, stores nothing."""
import argparse
import json
from pathlib import Path
from statistics import mean

from estimate import METHODS, online, tune


def midpoint(book, cutoff):
    if not book or not book["start"] <= book["received"] <= cutoff:
        return None
    bids, asks = book["levels"]
    if not bids or not asks:
        return None
    bid, ask = float(bids[0][0]), float(asks[0][0])
    if not (0 <= bid < ask <= 1):
        return None
    return (bid + ask)*50  # 0–100 price units


def valid_pair(row, last_time):
    if row.get("status") != "Ready" or row.get("sameGame") is not True:
        return None
    now = row["knownMs"]
    if now <= last_time:
        return None
    # In this specific capture schema, books 0 and 1 map to the SAME outcome.
    first, second, _ = row["books"]
    if not first or not second or (first["venue"], second["venue"]) != ("Kalshi","Polymarket"):
        return None
    a, b = midpoint(first, now), midpoint(second, now)
    if a is None or b is None:
        return None
    return now, a, b


def check(folder):
    params = tune()  # only synthetic calibration
    sessions, count, new_segments = 0, 0, 0
    errors = {m: [] for m in METHODS}

    def evaluate(segment):
        if segment:
            estimates = online((p[0] for p in segment), *params)
            for output, (_, ref) in zip(estimates, segment):
                for name, value in zip(METHODS, output):
                    errors[name].append(abs(value - ref))

    for quotes in sorted(folder.glob("*/books.jsonl")):
        meta = quotes.parent/"meta.json"
        if not meta.is_file() or json.loads(meta.read_text()).get("mode") != "public":
            continue
        segment, previous, eligible = [], -1, 0
        with quotes.open() as stream:
            for line in stream:
                pair = valid_pair(json.loads(line), previous)
                if pair is None:
                    evaluate(segment)
                    segment = []
                    continue
                previous, a, b = pair
                if not segment:
                    new_segments += 1
                segment.append((a, b))
                eligible += 1
        evaluate(segment)
        sessions += eligible > 0
        count += eligible
    if not count:
        raise ValueError("No matching public pairs found.")
    return {"sessions": sessions, "observations": count, "segments": new_segments,
            "mean_absolute_gap": {m: mean(errors[m]) for m in METHODS}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sessions_folder", type=Path)
    print(json.dumps(check(parser.parse_args().sessions_folder), indent=2))
