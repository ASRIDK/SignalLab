"""Paired interventions on published values. No fitting or external services."""
from csv import DictWriter
from math import isclose
from pathlib import Path
from statistics import mean

from level import DEFAULT, LocalLevel, TrailingMedian, read_series

OUT = Path(__file__).parent / "results"
HORIZON = 6
SHOCKS = (-4.0, -2.0, 2.0, 4.0)


def reached(fraction):
    """Include exact 80% ties after binary subtraction of decimal rates."""
    return fraction >= 0.8 or isclose(fraction, 0.8, rel_tol=0, abs_tol=1e-12)


def apply(factory, values):
    model = factory()
    return [model.step(x) for x in values]


def trials(factory, months, values, *, include_path=False):
    values = list(values)
    clean = apply(factory, values)
    for i in range(len(values) - HORIZON + 1):
        if months[i] < "2018-01":
            continue
        for change in SHOCKS:
            shift = values[:i] + [v + change for v in values[i:i + HORIZON]]
            spike = values[:i] + [shift[i]] + values[i + 1:i + HORIZON]
            signal = apply(factory, shift)[i:]
            fault = apply(factory, spike)[i:]
            if signal[0] != fault[0]:
                raise AssertionError("A future value changed the first response")
            # Difference between two replays of the same filter isolates the intervention.
            effect = [(p.estimate - clean[i + j].estimate) / change for j, p in enumerate(signal)]
            delay = next((j for j, fraction in enumerate(effect) if reached(fraction)), None)
            displacement = [abs(p.estimate - clean[i+j].estimate) for j, p in enumerate(fault)]
            row = dict(month=months[i], change_pp=change, flagged=fault[0].status == "review",
                       peak_spike_pp=round(max(displacement), 6), delay_months=delay)
            if include_path:
                row["response"] = tuple(effect)
            yield row


def render(values, months):
    """Two charts on the same axis. The first changed measurement is identical."""
    index = months.index("2019-04")
    body = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="350" viewBox="0 0 960 350">',
            '<title>One reported spike and one persistent increase in French HICP</title>',
            '<desc>Both interventions add three percentage points in April 2019. The guard waits one month before following a persistent change.</desc>',
            '<rect width="960" height="350" rx="14" fill="#121e2c"/>',
            '<g font-family="sans-serif" fill="#edf2f6">']
    colors = ("#8d9eb7", "#f7b380", "#70d5c6")
    for col, duration in enumerate((1, 7)):
        x0 = 66 + col * 462
        title = "One bad reading" if duration == 1 else "Persistent change"
        body.append(f'<text x="{x0}" y="42" font-size="21" font-weight="bold">{title}</text>')
        sample = list(values[:index + 7])
        for i in range(index, index + duration):
            sample[i] += 3
        xs = [x0 + 41 * i for i in range(10)]
        for y in (0, 2, 4, 6):
            py = 248 - y * 30
            body.append(f'<path d="M{x0} {py}h369" stroke="#304050"/>')
            body.append(f'<text x="{x0 - 12}" y="{py + 4}" fill="#b9c9d7" text-anchor="end" font-size="13">{y}%</text>')
        for k, label in ((0, "Jan 2019"), (3, "Apr"), (6, "Jul"), (9, "Oct")):
            body.append(f'<text x="{xs[k]}" y="274" font-size="14" fill="#b9c9d7" text-anchor="middle">{label}</text>')
        body.append(f'<path d="M{xs[3]} 64v184" stroke="#f1c394" stroke-dasharray="3 4"/>')
        for color, factory in zip(colors, (None, lambda: LocalLevel(False), LocalLevel)):
            estimates = sample if factory is None else [r.estimate for r in apply(factory, sample)]
            points = " ".join(f"{x},{248-y*30:.2f}" for x,y in zip(xs, estimates[-10:]))
            body.append(f'<polyline points="{points}" stroke="{color}" stroke-width="3" fill="none"/>')
    for x, label, color in zip((86, 368, 632), ("Altered observation", "Ordinary Kalman", "Guarded Kalman"), colors):
        body.append(f'<path d="M{x} 314h22" stroke="{color}" stroke-width="4"/>')
        body.append(f'<text x="{x+32}" y="319" font-size="15">{label}</text>')
    return "\n".join(body + ["</g></svg>", ""])


def main():
    OUT.mkdir(exist_ok=True)
    months, values = zip(*read_series(DEFAULT))
    models = {
        "Trailing median": TrailingMedian,
        "Ordinary Kalman": lambda: LocalLevel(False),
        "Guarded Kalman": LocalLevel,
    }
    summary = ["# Paired intervention results", "",
               "All three methods see the same intervention in the same month. Each trial restarts on the unmodified history. See the [experiment design](../README.md) for definitions.", "",
               "| Method | Trials | Mean peak spike impact (pp) | Mean delay to 80% (months)¹ | Shifts missed |",
               "|---|---:|---:|---:|---:|"]
    rows = []
    for name, factory in models.items():
        records = list(trials(factory, months, values))
        rows.extend({"method": name, **r} for r in records)
        delays = [r["delay_months"] for r in records if r["delay_months"] is not None]
        peak = mean(r["peak_spike_pp"] for r in records)
        waiting = f"{mean(delays):.3f}" if delays else "n/a"
        summary.append(f"| {name} | {len(records)} | {peak:.3f} | {waiting} | {len(records)-len(delays)} |")
    with (OUT / "trials.csv").open("w", newline="") as out:
        writer = DictWriter(out, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary += ["", "¹ Mean over shifts that reached the target within the six observations. Delay zero means an immediate response. An empty delay in the [trial table](trials.csv) means the target was missed.", "",
                "## What changing the review threshold costs", "",
                "| Threshold (pp) | First reading flagged | Alerts on 96 untouched months |",
                "|---|---:|---:|"]
    for threshold in (0.6, 1.0, 1.5, 2.5):
        def factory():
            return LocalLevel(threshold=threshold)
        records = list(trials(factory, months, values))
        reviewed = sum(r["flagged"] for r in records)
        baseline = apply(factory, values)
        untouched = [m for m, r in zip(months, baseline) if m >= "2018-01" and r.status == "review"]
        summary.append(f"| {threshold:.1f} | {reviewed}/{len(records)} | {len(untouched)} |")
        if threshold == 1.0:
            alerts = ", ".join(untouched)
    summary += ["", f"At the one-point threshold the unmodified series triggered reviews in {alerts}. No error labels exist for these months. The intervention labels only identify the changes introduced by this experiment.", "",
                "The first reading is identical in a one-off spike and a lasting shift. The review count applies to both. The chart adds three percentage points starting in April 2019 for illustration only.", "",
                "![Paired spike and persistent step](paired.svg)", "",
                "Source data © European Union, Eurostat, [prc_hicp_manr](https://doi.org/10.2908/PRC_HICP_MANR). This project modified the series for simulation. Eurostat bears no responsibility for these changes or conclusions.", ""]
    (OUT / "paired.svg").write_text(render(values, months), encoding="utf-8")
    (OUT / "RESULTS.md").write_text("\n".join(summary), encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
