# Quote review results

Trained on 23,762 structurally valid synthetic rows. The [validation sweep](validation.csv) selected a threshold of 0.40 on leaf frequency. The exported tree matched 55,621 scikit-learn scores to absolute tolerance 1e−12.

Rules use a 20 bp reference gap or a 25 bp spread. Tuned uses a 12 bp gap or a 25 bp spread chosen from 49 validation settings.

| Split | Review policy | Correct alerts | False alerts | Missed | Precision | Recall | F1 | Rows reviewed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| test | Rules | 257 | 18 | 231 | 93.5% | 52.7% | 0.674 | 2.3% |
| test | Tuned | 295 | 78 | 193 | 79.1% | 60.5% | 0.685 | 3.1% |
| test | Tree | 294 | 63 | 194 | 82.4% | 60.2% | 0.696 | 3.0% |
| stress | Rules | 59 | 659 | 58 | 8.2% | 50.4% | 0.141 | 6.0% |
| stress | Tuned | 82 | 1393 | 35 | 5.6% | 70.1% | 0.103 | 12.3% |
| stress | Tree | 56 | 520 | 61 | 9.7% | 47.9% | 0.162 | 4.8% |

Each split contains 12,000 rows. All three policies apply the same hard checks before the soft decision. The stress run changes fault prevalence, normal quote volatility and the rate of legitimate repeat prices together.

## Alerts by injected fault

| Split | Policy | Fault | Caught / injected |
|---|---|---|---:|
| test | Rules | stale | 0 / 141 |
| test | Rules | wide | 83 / 112 |
| test | Rules | biased | 55 / 116 |
| test | Rules | crossed | 42 / 42 |
| test | Rules | empty | 31 / 31 |
| test | Rules | reordered | 22 / 22 |
| test | Rules | unit | 24 / 24 |
| test | Tuned | stale | 2 / 141 |
| test | Tuned | wide | 84 / 112 |
| test | Tuned | biased | 90 / 116 |
| test | Tuned | crossed | 42 / 42 |
| test | Tuned | empty | 31 / 31 |
| test | Tuned | reordered | 22 / 22 |
| test | Tuned | unit | 24 / 24 |
| test | Tree | stale | 0 / 141 |
| test | Tree | wide | 77 / 112 |
| test | Tree | biased | 98 / 116 |
| test | Tree | crossed | 42 / 42 |
| test | Tree | empty | 31 / 31 |
| test | Tree | reordered | 22 / 22 |
| test | Tree | unit | 24 / 24 |
| stress | Rules | stale | 6 / 42 |
| stress | Rules | wide | 26 / 31 |
| stress | Rules | biased | 8 / 25 |
| stress | Rules | crossed | 7 / 7 |
| stress | Rules | empty | 6 / 6 |
| stress | Rules | reordered | 3 / 3 |
| stress | Rules | unit | 3 / 3 |
| stress | Tuned | stale | 16 / 42 |
| stress | Tuned | wide | 27 / 31 |
| stress | Tuned | biased | 20 / 25 |
| stress | Tuned | crossed | 7 / 7 |
| stress | Tuned | empty | 6 / 6 |
| stress | Tuned | reordered | 3 / 3 |
| stress | Tuned | unit | 3 / 3 |
| stress | Tree | stale | 0 / 42 |
| stress | Tree | wide | 18 / 31 |
| stress | Tree | biased | 19 / 25 |
| stress | Tree | crossed | 7 / 7 |
| stress | Tree | empty | 6 / 6 |
| stress | Tree | reordered | 3 / 3 |
| stress | Tree | unit | 3 / 3 |

## First errors in stream order

- **test · Miss**. H01 at 1720000002001 had label *stale*. The decision path was `gap_bp 5.52616405 <= 11.1032267 and jump_bp 0 <= 0.000106 and imbalance 0.176136002 <= 0.779738992 and imbalance 0.176136002 <= 0.708882481`.
- **test · False alarm**. H00 at 1720000008000 had label *clean*. The decision path was `gap_bp 11.6289721 > 11.1032267 and jump_bp 8.01024532 <= 9.21056986 and jump_bp 8.01024532 > 3.27882206 and size_ratio 0.54983598 <= 1.05810195`.
- **stress · Miss**. X03 at 1730000012003 had label *biased*. The decision path was `gap_bp 4.92602682 <= 11.1032267 and jump_bp 15.0197163 > 0.000106 and gap_bp 4.92602682 <= 7.37202644 and spread_bp 9.92913914 <= 12.7850738`.
- **stress · False alarm**. X04 at 1730000004004 had label *clean*. The decision path was `gap_bp 14.1464176 > 11.1032267 and jump_bp 25.7421703 > 9.21056986 and gap_bp 14.1464176 <= 15.0190315 and spread_bp 27.4472332 > 25.5868006`.

Scores are frequencies within training leaves. Their interpretation can change on a different feed. [Read the protocol](../README.md) before comparing results.
