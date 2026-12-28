"""An isolated bad reading and a real change look identical on the first update."""
import argparse
from pathlib import Path

from filters import Filter


WARMUP = 25
DURATION = 36
HEIGHT = 10
STYLES = {
    "ema": ("EMA", "#015CA5"),
    "kalman": ("Kalman", "#AC4200"),
    "clipped": ("Clipped Kalman", "#008069"),
}


def experiment(backend):
    glitch = [0.] * WARMUP + [HEIGHT] + [0.] * (DURATION - 1)
    step = [0.] * WARMUP + [HEIGHT] * DURATION
    curves = {}
    print("Method           Peak error on glitch   Samples to 90% of real step")
    for method, (title, _) in STYLES.items():
        transient = Filter(method, backend=backend).apply(glitch)
        permanent = Filter(method, backend=backend).apply(step)
        if transient[:WARMUP+1] != permanent[:WARMUP+1]:
            raise RuntimeError("Two identical stream prefixes produced different results")
        delay = next((i + 1 for i, x in enumerate(permanent[WARMUP:])
                      if x >= .9 * HEIGHT), None)
        print(f"{title:16s} {max(transient):16.3f} {str(delay):26s}")
        curves[method] = (transient, permanent)
    return (glitch, step), curves


def graphic(signals, curves):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 500" width="1080" height="500" role="img" aria-labelledby="name description">',
           '<title id="name">Filtering a spike versus tracking a real step</title>',
           '<desc id="description">Clipping rejects most of a temporary glitch, but takes longer to follow a permanent change.</desc>',
           '<rect width="1080" height="500" rx="14" fill="#F6F8F9"/>',
           '<g font-family="system-ui, sans-serif" fill="#172737">',
           '<text x="44" y="52" font-weight="650" font-size="27">When does a jump deserve a response?</text>',
           '<text x="44" y="82" font-size="16" fill="#465662">Both streams start at zero. Sample 1 reports a change of ten units.</text>']
    for side, label in enumerate(["One bad reading", "A permanent step"]):
        start = 80 + side * 524
        dx = 438 / DURATION

        def point(i, y):
            return f"{start + i * dx:.2f},{365 - y * 20:.2f}"
        out.append(f'<text x="{start}" y="132" font-weight="600" font-size="18">{label}</text>')
        for y in (0, 5, 10):
            yp = 365 - y * 20
            out.append(f'<path d="M{start},{yp}h438" stroke="#CAD3DB"/>')
            out.append(f'<text x="{start-12}" y="{yp+5}" font-size="14" text-anchor="end">{y}</text>')
        for i in [0, 6, 12, 18, 24, 30, 36]:
            out.append(f'<text x="{start+i*dx:.2f}" y="389" text-anchor="middle" font-size="14">{i}</text>')
        out.append(f'<text x="{start+219}" y="412" text-anchor="middle" font-size="14" fill="#465662">Samples since change</text>')
        for method in ["input", *STYLES]:
            ys = signals[side] if method == "input" else curves[method][side]
            color = "#7C8792" if method == "input" else STYLES[method][1]
            attr = 'stroke-dasharray="4 4"' if method == "input" else ""
            coords = " ".join(point(i, y) for i, y in enumerate(ys[WARMUP-1:]))
            out.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="2.7" {attr}/>')
    for x, (label, color) in zip((180, 352, 505, 684), [("Observed", "#7C8792"), *STYLES.values()]):
        attr = 'stroke-dasharray="4 4"' if label == "Observed" else ""
        out.append(f'<path d="M{x},461h32" stroke="{color}" stroke-width="3" {attr}/>')
        out.append(f'<text x="{x+42}" y="466" font-size="16">{label}</text>')
    return "\n".join(out + ["</g></svg>"]) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["python", "blood"], default="python")
    parser.add_argument("--svg", type=Path, help="Optional SVG output")
    args = parser.parse_args()
    signals, curves = experiment(args.backend)
    if args.svg:
        args.svg.write_text(graphic(signals, curves), encoding="utf-8")

