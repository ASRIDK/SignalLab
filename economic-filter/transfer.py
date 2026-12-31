"""Replay the same interventions and one-point threshold on France and Germany."""
import argparse
import csv
import sys
from pathlib import Path
from statistics import mean

from benchmark import HORIZON, OUT, apply, reached, trials
from level import DEFAULT, LocalLevel, TrailingMedian, read_series

SERIES = {"FR": DEFAULT, "DE": DEFAULT.with_name("de_hicp.csv")}
METHODS = {"Median": TrailingMedian, "Kalman": lambda: LocalLevel(guard=False),
           "Guarded": lambda: LocalLevel(threshold=1.0)}
YEARS = tuple(str(i) for i in range(2018, 2026))


def final_run(response):
    """First index at or above 80% for all remaining observations, if any."""
    start = None
    for i, fraction in enumerate(response):
        if not reached(fraction):
            start = None
        elif start is None:
            start = i
    return start


def cases(country, path):
    months, values = zip(*read_series(path))
    expected = tuple(f"{y}-{m:02}" for y in range(2000, 2026) for m in range(1, 13))
    if months != expected or None in values:
        raise ValueError(f"{country} requires every monthly reading from 2000 to 2025")
    for method, factory in METHODS.items():
        clean = apply(factory, values)
        alerts = {m for m, r in zip(months, clean) if m >= "2018-01" and r.status == "review"}
        records = []
        for row in trials(factory, months, values, include_path=True):
            path_values = row.pop("response")
            last = final_run(path_values)
            first = row["delay_months"]
            records.append(dict(country=country, method=method, **row,
                                through_end_month=last, fell_back=first is not None and last != first,
                                **{f"fraction_{i}": v for i, v in enumerate(path_values)}))
        yield records, alerts


def summarize(records, alerts, year):
    selected = [r for r in records if year == "all" or r["month"].startswith(year)]
    if not selected:
        raise ValueError(f"No observations for {year}")

    def average(key):
        observed = [r[key] for r in selected if r[key] is not None]
        return round(mean(observed), 8) if observed else None

    return dict(country=selected[0]["country"], method=selected[0]["method"], year=year,
                cases=len(selected), mean_peak_pp=average("peak_spike_pp"),
                worst_peak_pp=max(r["peak_spike_pp"] for r in selected),
                first_month=average("delay_months"), through_end_month=average("through_end_month"),
                never_reached=sum(r["delay_months"] is None for r in selected),
                below_at_end=sum(r["through_end_month"] is None for r in selected),
                fell_back=sum(r["fell_back"] for r in selected),
                final_month_only=sum(r["through_end_month"] == HORIZON - 1 for r in selected),
                first_reviews=sum(r["flagged"] for r in selected),
                clean_reviews=sum(year == "all" or m.startswith(year) for m in alerts))


def study():
    totals, detail = [], []
    for country, path in SERIES.items():
        for records, alerts in cases(country, path):
            totals.extend(summarize(records, alerts, y) for y in (*YEARS, "all"))
            detail.extend(records)
    return totals, detail


def write_csv(stream, rows):
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", action="store_true", help="Print all response paths to stdout")
    args = parser.parse_args()
    totals, detail = study()
    if args.trials:
        write_csv(sys.stdout, detail)
    else:
        OUT.mkdir(exist_ok=True)
        with (OUT / "transfer.csv").open("w", newline="", encoding="utf-8") as file:
            write_csv(file, totals)
