# Review record

1. **Series identity** — Checked JSON-stat dimension order, country index 15, annual percentage units and the all-items category before extraction.
2. **Completeness** — Verified 312 consecutive months, endpoint values, no source flags and a stable CSV hash.
3. **Input integrity** — Rejected duplicate months, missing rows, malformed columns and nonfinite numeric values. A blank reading remains distinct from zero.
4. **Arithmetic** — Checked a hand-computed two-observation Kalman update and uncertainty growth through a gap.
5. **Direction** — Exercised upward and downward anomalies, exact threshold ties and opposite-sign confirmation.
6. **Causality** — Compared output on every prefix of a mixed sequence with the corresponding prefix from the complete input.
7. **Paired simulations** — Corrected a tuple/list mismatch, then verified balanced signs, 364 unique interventions and identical first responses for short and lasting changes.
8. **Baseline review** — Added the trailing median comparison and counted shifts that were unresolved after six observations.
9. **Stress review** — Compared four alert thresholds and traced the largest guard failure to two consecutive surprises in March and April 2022.
10. **Delivery** — Checked all six chart lines and regenerated the results offline. The chart test now looks inside nested SVG groups.

Use `python3 -B -m unittest -v test_level` and `python3 -B benchmark.py` to reproduce the checks and tables.
