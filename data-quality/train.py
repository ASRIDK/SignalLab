"""Train an interpretable tree, select the threshold on validation, score once."""
import csv
from dataclasses import astuple
import json

from sklearn.tree import DecisionTreeClassifier

from audit import COLUMNS, FEATURES, HERE, MODEL, Stream, evaluate, fixed_rules, process
from simulate import ERRORS, quotes


def prepare(split):
    stream = Stream()
    for quote, label in quotes(split):
        hard, features = stream.inspect(quote)
        yield quote, hard, features, label


def compress(tree, node=0):
    """Export a tiny data-only tree using integer leaf counts."""
    if tree.children_left[node] == -1:
        n = int(tree.n_node_samples[node])
        positive = int(round(n * float(tree.value[node][0][1])))
        return {"samples": n, "positive": positive}
    return {
        "feature": FEATURES[tree.feature[node]],
        "cutoff": float(tree.threshold[node]),
        "left": compress(tree, tree.children_left[node]),
        "right": compress(tree, tree.children_right[node]),
    }


def fit():
    soft = [(features, label) for _, hard, features, label in prepare("train") if not hard]
    x = [[values[key] for key in FEATURES] for values, _ in soft]
    y = [int(label != "clean") for _, label in soft]
    estimator = DecisionTreeClassifier(max_depth=4, min_samples_leaf=30, random_state=10)
    estimator.fit(x, y)
    tree = compress(estimator.tree_)
    return estimator, tree, len(soft)


def assess(rows, tree, method, threshold=1, limits=(20, 25)):
    predictions = []
    for q, hard, features, label in rows:
        if hard:
            review, reason = True, hard
        elif method in ("Rules", "Tuned"):
            review, reason = fixed_rules(features, *limits), "gap or spread"
        else:
            score, reason = evaluate(tree, features)
            review = score >= threshold
        predictions.append((q, label, review, reason))
    return predictions


def metrics(predictions):
    tp = sum(label != "clean" and review for _, label, review, _ in predictions)
    fp = sum(label == "clean" and review for _, label, review, _ in predictions)
    fn = sum(label != "clean" and not review for _, label, review, _ in predictions)
    return dict(correct_alerts=tp, false_alerts=fp, missed=fn, total=len(predictions),
                precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn),
                f1=2 * tp / max(1, 2 * tp + fp + fn),
                review_rate=(tp + fp) / len(predictions))


def check_parity(model, estimator):
    """No label can affect inference. Compare the portable tree with the fitted model."""
    count = 0
    for name in ("train", "validation", "test", "stress", "demo"):
        rows = [values for _, hard, values, _ in prepare(name) if not hard]
        x = [[row[key] for key in FEATURES] for row in rows]
        expected = estimator.predict_proba(x)[:, 1]
        for features, probability in zip(rows, expected):
            if abs(evaluate(model["tree"], features)[0] - probability) > 1e-12:
                raise AssertionError(f"Portable score differs on {name}")
        count += len(rows)
    return count


def chart(records):
    """Show recall and the proportion of trustworthy alerts on one shared scale."""
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="930" height="416" viewBox="0 0 930 416">',
        '<title>Quote review under two synthetic market settings</title>',
        '<desc>Tree precision falls from 82.4 percent in the held-out test to 9.7 percent under stress. Recall falls from 60.2 to 47.9 percent.</desc>',
        '<rect width="930" height="416" rx="14" fill="#121e2c"/>',
        '<g font-family="sans-serif" fill="#edf2f6">',
        '<text x="34" y="46" font-size="21" font-weight="bold">Can the review queue be trusted?</text>',
    ]
    for x, label, colour in ((594, "Precision", "#70d5c6"), (750, "Recall", "#f7b380")):
        svg.append(f'<circle cx="{x}" cy="40" r="6" fill="{colour}"/>')
        svg.append(f'<text x="{x + 14}" y="45" font-size="16">{label}</text>')
    for i, (split, title) in enumerate((("test", "Held-out test"), ("stress", "Stress test"))):
        start = 35 + 452 * i
        svg.append(f'<text x="{start}" y="96" font-size="18" font-weight="bold">{title}</text>')
        for tick in (0, 25, 50, 75, 100):
            x = start + 75 + tick * 2.75
            svg.append(f'<path d="M{x} 120v235" stroke="#304050"/>')
            svg.append(f'<text x="{x}" y="382" font-size="13" text-anchor="middle" fill="#bdcbd9">{tick}%</text>')
        for row, name in enumerate(("Rules", "Tuned", "Tree")):
            y = 150 + 80 * row
            svg.append(f'<text x="{start}" y="{y + 10}" font-size="16">{name}</text>')
            for key, offset, colour in (("precision", -7, "#70d5c6"), ("recall", 14, "#f7b380")):
                score = records[split, name][key]
                x = start + 75
                width = score * 275
                svg.append(f'<rect x="{x}" y="{y+offset-6}" height="12" width="{width:.2f}" fill="{colour}" rx="2"/>')
                svg.append(f'<text x="{x+width+8:.2f}" y="{y+offset+5}" font-size="13" fill="{colour}">{score:.1%}</text>')
    return "\n".join(svg + ["</g></svg>", ""])



def main():
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    estimator, tree, fit_size = fit()
    validation = list(prepare("validation"))
    candidates = []
    for threshold in (0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.70, 0.90):
        row = metrics(assess(validation, tree, "Tree", threshold))
        candidates.append({"threshold": threshold, **row})
    best = max(candidates, key=lambda x: (x["f1"], -x["review_rate"], x["threshold"]))
    # Give a simple threshold model the same chance to adapt to the data.
    options = []
    for gap in (5, 8, 10, 12, 15, 20, 30):
        for spread in (8, 12, 16, 20, 25, 30, 40):
            score = metrics(assess(validation, tree, "Tuned", limits=(gap, spread)))
            options.append((score["f1"], -score["review_rate"], gap, spread))
    _, _, gap, spread = max(options)
    model = {"threshold": best["threshold"], "tree": tree}
    verified = check_parity(model, estimator)
    MODEL.write_text(json.dumps(model, indent=2) + "\n")
    examples = HERE / "examples"
    examples.mkdir(exist_ok=True)
    with (examples / "quotes.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(COLUMNS)
        for quote, _ in quotes("demo"):
            writer.writerow(astuple(quote))
    with (examples / "quotes.csv").open(newline="") as src, (examples / "review.csv").open("w", newline="") as dst:
        process(src, dst, model)
    with (out / "validation.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(candidates[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(candidates)

    report = ["# Quote review results", "",
              f"Trained on {fit_size:,} structurally valid synthetic rows. The [validation sweep](validation.csv) selected a threshold of {model['threshold']:.2f} on leaf frequency. The exported tree matched {verified:,} scikit-learn scores to absolute tolerance 1e−12.", "",
              f"Rules use a 20 bp reference gap or a 25 bp spread. Tuned uses a {gap} bp gap or a {spread} bp spread chosen from 49 validation settings.", "",
              "| Split | Review policy | Correct alerts | False alerts | Missed | Precision | Recall | F1 | Rows reviewed |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    details, errors, records = [], [], {}
    for split in ("test", "stress"):
        rows = list(prepare(split))
        for method in ("Rules", "Tuned", "Tree"):
            predictions = assess(rows, tree, method, model["threshold"], (gap, spread) if method == "Tuned" else (20, 25))
            m = metrics(predictions)
            records[split, method] = m
            report.append(f"| {split} | {method} | {m['correct_alerts']} | {m['false_alerts']} | {m['missed']} | {m['precision']:.1%} | {m['recall']:.1%} | {m['f1']:.3f} | {m['review_rate']:.1%} |")
            for kind in ERRORS:
                group = [review for _, label, review, _ in predictions if label == kind]
                details.append(f"| {split} | {method} | {kind} | {sum(group)} / {len(group)} |")
            if method == "Tree":
                for triggered in (False, True):
                    for q, label, review, reason in predictions:
                        if review == triggered and (label == "clean") == triggered:
                            kind = "False alarm" if triggered else "Miss"
                            errors.append(f"- **{split} · {kind}**. {q.symbol} at {q.timestamp_ms} had label *{label}*. The decision path was `{reason}`.")
                            break
    report += ["", "Each split contains 12,000 rows. All three policies apply the same hard checks before the soft decision. The stress run changes fault prevalence, normal quote volatility and the rate of legitimate repeat prices together.", "",
               "## Alerts by injected fault", "",
               "| Split | Policy | Fault | Caught / injected |", "|---|---|---|---:|", *details,
               "", "## First errors in stream order", "", *errors, "",
               "Scores are frequencies within training leaves. Their interpretation can change on a different feed. [Read the protocol](../README.md) before comparing results.", ""]
    (out / "comparison.svg").write_text(chart(records), encoding="utf-8")
    (out / "RESULTS.md").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report[:14]))


if __name__ == "__main__":
    main()
