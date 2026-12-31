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

## Two-country replication

The original test treated eight French median responses of exactly 80% as a month late due to floating-point subtraction. Counting ties within an absolute tolerance of 10⁻¹² on the response fraction corrected the mean delay from 1.088 to 1.066 months. Neither Kalman result changed. The tests now evaluate all 728 median delays with decimal arithmetic.

An independent 40-digit calculation combined the prior and observation by inverse variance. It agreed on mean peak impact within 0.0000005 points, both delay totals, reviews and returns below 80% for the fixed guard in each country. The published means use peaks rounded to six decimals per trial. Each response path is relative to the same method’s clean run.

Run `python3 -B -m unittest -v`, `python3 -B benchmark.py` and `python3 -B transfer.py` to check and regenerate the tables.
