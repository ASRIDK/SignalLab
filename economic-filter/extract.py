"""Extract an all-items annual HICP series from a Eurostat JSON-stat snapshot."""
import argparse
import csv
import json
import math
import sys
from pathlib import Path


def select(document, geo="FR"):
    keys = ["freq", "unit", "coicop", "geo", "time"]
    codes = ["M", "RCH_A", "CP00", geo]
    if document["id"] != keys or len(document["size"]) != len(keys):
        raise ValueError(f"Expected ordered dimensions {keys}")
    dimensions = document["dimension"]
    offset = 0
    for key, size, code in zip(keys[:-1], document["size"][:-1], codes, strict=True):
        index = dimensions[key]["category"]["index"].get(code)
        if not isinstance(index, int) or not 0 <= index < size:
            raise ValueError(f"Invalid or missing {key} index for {code}")
        offset = offset * size + index
    offset *= document["size"][-1]
    times = dimensions["time"]["category"]["index"]
    if sorted(times.values()) != list(range(document["size"][-1])):
        raise ValueError("Invalid time index")
    for year in range(2000, 2026):
        for number in range(1, 13):
            month = f"{year}-{number:02d}"
            if month not in times:
                raise ValueError(f"Missing month {month}")
            key = str(offset + times[month])
            if document.get("status", {}).get(key):
                raise ValueError(f"Check the {geo} status flag for {month} before exporting.")
            value = document["value"].get(key)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Invalid {geo} reading for {month}")
            yield month, value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="JSON file or - for stdin")
    parser.add_argument("--geo", choices=("FR", "DE"), default="FR")
    args = parser.parse_args()
    raw = sys.stdin.buffer.read() if args.source == "-" else Path(args.source).read_bytes()
    series = list(select(json.loads(raw), args.geo))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("month", "annual_pct"))
    writer.writerows(series)
