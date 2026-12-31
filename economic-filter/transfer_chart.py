"""Embed checked annual and overall results in the offline explorer."""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "index.html"
MARK = "const inflation = "
AXES = ("mean_peak_pp", "first_month", "through_end_month")
YEARS = [str(n) for n in range(2018, 2026)]


def chart(rows):
    data = {"years": YEARS}
    rows = list(rows)
    if len(rows) != 54:
        raise ValueError("Expected 54 method, country and time combinations")
    for code in ("FR", "DE"):
        data[code] = {}
        for name in ("Kalman", "Guarded", "Median"):
            selected = [r for r in rows if r["country"] == code and r["method"] == name]
            if [r["year"] for r in selected] != YEARS + ["all"]:
                raise ValueError("Check year order and coverage")
            values = []
            for row in selected:
                if int(row["never_reached"]) or int(row["below_at_end"]):
                    raise ValueError("Revise chart captions for incomplete responses")
                point = [float(row[key]) for key in AXES]
                if not all(0 <= v <= 2.4 for v in point):
                    raise ValueError("Review chart scale")
                values.append(point)
            data[code][name] = dict(points=values[:-1], overall=values[-1],
                                    fell=int(selected[-1]["fell_back"]))
    return data


def refresh(page, rows):
    lines = page.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.startswith(MARK)]
    if len(matches) != 1:
        raise ValueError("Expected one inflation dataset in the explorer")
    lines[matches[0]] = MARK + json.dumps(chart(rows), separators=(",", ":"), allow_nan=False) + ";\n"
    return "".join(lines)


if __name__ == "__main__":
    page = PAGE.read_text(encoding="utf-8")
    with (HERE / "results" / "transfer.csv").open() as stream:
        result = refresh(page, csv.DictReader(stream))
    if result != page:
        PAGE.write_text(result, encoding="utf-8")
