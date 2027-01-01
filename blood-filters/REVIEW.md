# Verification notes

These checks were performed on the release candidate on an Apple M5, macOS 26.6.2 arm64, Python 3.13.8 and Blood 0.0.25. No native binary or local compiler is included.

The [batch sweep](batch_study.py) keeps the original timer and native build. The [independent checks](test_batch_study.py) verify the seven source hashes, both grids of ten paired measurements and all 30,720 latency samples. They recompute the cutoffs with exact rational arithmetic and test ties, missing rows, an isolated larger-size failure and a ratio that rounds up to the threshold.

| Pass | Concern | Check or improvement |
|---|---|---|
| 1 | C interface | Checked the emitted header against the ctypes signature and reserved separate input, output and state buffers. |
| 2 | Native math | Added analytic tests for halving an EMA residual, Kalman variance, two-sided clipping and buffer mismatch. All four passed. |
| 3 | Numerics | Used the equivalent variance update gain × measurement variance to avoid subtracting a gain near one from one. Confirmed the zero-process-noise case matches the running average. |
| 4 | Bad samples | Rejected invalid batches before updating state. A test inserts NaN, infinities and an extreme measurement and verifies the next result. |
| 5 | Time order | Checked sequential and chunked processing against a single batch. Changed future measurements after the 80th sample and verified the previous outputs stayed fixed. |
| 6 | Optional compiler | Ran the Python suite without a shared library. Seven checks passed and native parity was explicitly skipped. |
| 7 | Cross-language behavior | Built a release library from a fresh staged copy. All eight Python tests passed, including 105 parameterized stream comparisons over 67,710 samples. Blood check and lint were clean. |
| 8 | Usability | Reproduced the synthetic glitch and step experiment using both backends. SVGs matched byte for byte. Inspected the rendered chart at 1080 × 500. |
| 9 | Overhead | Added single updates and small batches to the timing matrix. The trial showed a reversal for single updates, so the wrapper defaults to Python. |
| 10 | Timing stability | Repeated ten alternating pairs per method and batch size twice. Both runs reported zero maximum absolute difference in all 12 settings. |
| 11 | Reporting | Recomputed medians and paired ratios from raw nanoseconds. Fixed double rounding in the Kalman rows and added a verifier for the source checksums and published table. |

Run `python3 results/verify.py` from the project directory to audit the saved benchmark. This validates the recorded data and table independently of the current machine’s speed. Run [the build and test commands](README.md#run-the-native-implementation) to evaluate a different machine.

