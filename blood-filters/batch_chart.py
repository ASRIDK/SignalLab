"""Refresh the offline explorer using only the two recorded synthetic streams."""
import json
from pathlib import Path

from batch_report import BACKENDS, RECORD, summarize

PAGE = Path(__file__).resolve().parents[1] / "index.html"
MARK = "const batchSweep = "


def chart(rows):
    sweep = {}
    for method, data in summarize(rows).items():
        samples = data["samples"]
        if data["cutoff"] is None:
            raise ValueError(f"No qualifying batch for {method}. Review the explorer copy.")
        points = [[s[b]["ms"] for s in samples] for b in BACKENDS]
        if not all(0 < ms <= 18 for col in points for ms in col):
            raise ValueError("Check batch chart bounds")
        labels = [str(s["batch"]) for s in samples]
        sweep[method] = dict(labels=labels, points=points, unit="Batch",
                             cutoff=data["cutoff"], index=labels.index(str(data["cutoff"])),
                             pairedRatios=[s["ratios"] for s in samples],
                             p95=[[s[b]["p95"] for s in samples] for b in BACKENDS])
    return sweep


def refresh(html, rows):
    lines = html.splitlines(keepends=True)
    matches = [i for i, line in enumerate(lines) if line.startswith(MARK)]
    if len(matches) != 1:
        raise ValueError("Expected one batch study in the explorer")
    lines[matches[0]] = MARK + json.dumps(chart(rows), separators=(",", ":"), allow_nan=False) + ";\n"
    return "".join(lines)


if __name__ == "__main__":
    page = PAGE.read_text(encoding="utf-8")
    refreshed = refresh(page, json.loads(RECORD.read_text())["rows"])
    if refreshed != page:
        PAGE.write_text(refreshed, encoding="utf-8")
