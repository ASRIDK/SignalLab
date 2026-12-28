"""Recreate the French all-items annual HICP series from a local JSON-stat file."""
import csv
import json
import sys
from pathlib import Path


def select(document):
    keys = ["freq", "unit", "coicop", "geo", "time"]
    codes = ["M", "RCH_A", "CP00", "FR"]
    if document["id"] != keys:
        raise ValueError(f"Expected ordered dimensions {keys}")
    dimensions = document["dimension"]
    offset = 0
    for key, size, code in zip(keys, document["size"], codes):
        offset = offset * size + dimensions[key]["category"]["index"][code]
    offset *= document["size"][-1]
    times = dimensions["time"]["category"]["index"]
    for month, i in sorted(times.items()):
        if "2000-01" <= month <= "2025-12":
            key = str(offset + i)
            if document.get("status", {}).get(key):
                raise ValueError(f"Check the status flag for {month} before exporting.")
            yield month, document["value"][key]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python extract.py source.json > series.csv")
    series = list(select(json.loads(Path(sys.argv[1]).read_bytes())))
    if len(series) != 312:
        raise ValueError("Expected 312 monthly French readings.")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("month", "annual_pct"))
    writer.writerows(series)
