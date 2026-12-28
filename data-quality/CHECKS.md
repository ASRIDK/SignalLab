# Review record

1. **Input contract** — Rejected malformed CSV rows, non-finite prices and invalid identifiers. An incomplete row reports its line number.
2. **Book state** — Verified that hard failures leave the last usable comparison intact and that instrument changes cannot leak state.
3. **Feature arithmetic** — Compared the gap, spread, jump, imbalance and size ratio against hand-computed examples.
4. **Causality** — Replayed prefixes independently. Their decisions matched the same rows in the full replay.
5. **Leakage** — Excluded identifiers, timestamps and injected labels from model features. Checked split clocks and symbol sets for overlap.
6. **Synthetic realism** — Added legitimate repeated prices and a noisier stress stream. This exposed the failure on stale quotes.
7. **Baseline quality** — Added a 49-setting validation sweep for the simpler rule policy alongside fixed thresholds.
8. **Operational trade-offs** — Recorded both error types, review burden, scores by fault class and examples of the first misses and false alarms.
9. **Portable inference** — Applied the training library’s float32 input convention. Checked 55,621 leaf frequencies within absolute tolerance 1e−12.
10. **Reproduction** — Rebuilt the model and reports, checked file hashes across runs, verified the example CSV and executed the unit tests without third-party imports.

The evaluation is synthetic, with one seed per split. No result validates use on a live market feed.
