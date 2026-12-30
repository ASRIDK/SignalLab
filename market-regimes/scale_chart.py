"""Refresh the scale experiment embedded in the offline explorer."""
import json
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).parent
PAGE = ROOT.parent / "index.html"
MARK = "const scaleAdaptation = "


def chart(data):
    case = data["cases"]["Higher"]
    labels = [r["seed"] for r in case["paths"]]
    if labels != list(range(300, 340)):
        raise ValueError("Check scale experiment seed order and coverage")
    methods = ["HMM", "Scaled HMM"]
    points = [[r[m] for r in case["paths"]] for m in methods]
    if not all(0 <= v <= .35 for col in points for v in col):
        raise ValueError("Review the scale chart range")
    values = [round(fmean(col), 8) for col in points]
    count = sum(b < a for a, b in zip(*points))
    rolling = case["scores"]["Scaled rolling"]["brier"]
    finding = (f"Scaling lowered HMM error on {count} of 40 paths. "
               f"Rolling variance with the same scaling averaged {rolling:.4f}. "
               "The scaled HMM lost accuracy under heavy tails.")
    return dict(methods=methods, labels=list(map(str, labels)), unit="Seed", values=values,
                points=[[round(v, 7) for v in col] for col in points], finding=finding)


def refresh(html, data):
    lines = html.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.startswith(MARK)]
    if len(matches) != 1:
        raise ValueError("Expected one scale experiment in the explorer")
    lines[matches[0]] = MARK + json.dumps(chart(data), separators=(",", ":"), allow_nan=False) + ";\n"
    return "".join(lines)


if __name__ == "__main__":
    page = PAGE.read_text(encoding="utf-8")
    refreshed = refresh(page, json.loads((ROOT / "scale.json").read_text(encoding="utf-8")))
    if refreshed != page:
        PAGE.write_text(refreshed, encoding="utf-8")
