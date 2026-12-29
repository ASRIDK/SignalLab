"""Refresh only the irregular-arrivals chart in the standalone SignalLab explorer."""
from pathlib import Path
import json

from timing import SEEDS, study

PAGE = Path(__file__).resolve().parents[1] / "index.html"
MARK = "const irregularFeed = "


def chart(data, records):
    result = data["cases"]["Combined"]
    methods = ["EMA", "Confirm"]
    series = {method: {} for method in methods}
    for row in records:
        if row["case"] == "Combined" and row["policy"] == "update" and row["method"] in methods:
            selected = series[row["method"]]
            if row["seed"] in selected:
                raise ValueError("Duplicate seed in timing chart")
            selected[row["seed"]] = round(row["mae"], 7)
    if any(set(values) != set(SEEDS) for values in series.values()):
        raise ValueError("Missing or unexpected path in timing chart")
    points = [[values[i] for i in SEEDS] for values in series.values()]
    values = [round(result["scores"]["update"][key]["mae"], 8) for key in methods]
    wins = result["paired_mae"]["Confirm - EMA"]["wins"]
    return dict(points=points, values=values, labels=list(map(str, SEEDS)), unit="Seed",
                finding=f"Confirm had lower average absolute error on {wins} of {len(SEEDS)} paths. "
                        "EMA still had lower RMSE and smaller errors on the first tick of real jumps.")


def refresh(html, data, records):
    lines = html.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.startswith(MARK)]
    if len(matches) != 1:
        raise ValueError("Expected one timing chart in the explorer")
    payload = json.dumps(chart(data, records), allow_nan=False, separators=(",", ":"))
    lines[matches[0]] = MARK + payload + ";\n"
    return "".join(lines)


if __name__ == "__main__":
    source = PAGE.read_text(encoding="utf-8")
    refreshed = refresh(source, *study())
    if source != refreshed:
        PAGE.write_text(refreshed, encoding="utf-8")
    print("Irregular feed chart matches the timing study.")
