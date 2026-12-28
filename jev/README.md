# Can Jev use an operator note?

**Live Jev status — NOT RUN.** The offline exercise checks a decision policy, a fixed request format and the evaluation code. There are no measured TypeSafe results in this repository.

The [quote audit](../data-quality/README.md) struggled with stale prices. An ordinary-looking quote might come from a frozen feed. Here six invented records add a short note from an operator. Can a second reviewer distinguish a current failure from an old incident?

## Run offline

Python 3.11 or newer. No packages, credentials or network connection are required.

```sh
python3 -B compare.py
python3 -B compare.py --show-request
python3 -B -m unittest -v test_compare
```

| Case | What matters | Expected | Numeric check |
|---|---|---|---|
| A | Healthy feed and ordinary prices | pass | pass |
| B | Bid exceeds ask | review | review |
| C | A frozen feed still displays plausible prices | review | pass |
| D | Missing independent reference | abstain | abstain |
| E | Unusually large spread | review | review |
| F | Old outage resolved, heartbeat verified | pass | pass |

The numeric check matches **5 of 6** intended actions. Case C is the unsafe pass. It ignores operator notes by design. Jev would receive more information, so this is a test of a proposed workflow. It cannot establish model superiority or production accuracy. All six cases are visible in one batch.

The policy checks a crossed book, spread of at least 25 basis points, absolute midpoint gap of at least 20 basis points, or a confirmed current incident. Missing evidence without a definite issue calls for abstention. The optional model can abstain directly. Any model answer below 0.75 confidence also becomes an abstention. This illustrative threshold has no calibration evidence. An abstention keeps a decision with the human reviewer. No output authorizes an order or changes any real quote.

## Optional paid experiment

TypeSafe’s [billing guide](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) states that it does not offer free or trial credits. Input tokens incur charges. Check current terms and your own account before opting in. The script does not buy credits or create an account.

Only if you choose to incur a charge, provide `TYPESAFE_API_KEY` through your local environment. Keep it out of files and command history. Then run the following command separately.

```sh
python3 -B compare.py --allow-paid-live
```

This sends a single HTTPS POST to `api.typesafe.ai/v1/systemone` for `jev-1.16.0`. It includes exactly the six built-in quotes and six named choice questions. It sends no labels, real data, files or user-provided prompt. The API key goes in the authorization header. The client follows no redirects and makes no retries. A timeout does not guarantee that the provider did not charge for the request.

A validated response prints **LIVE**, token counts, actions, policy matches, abstentions and unsafe passes. Malformed batches, unexpected model names and incomplete answer sets fail closed. The software tests use artificial response objects and a mocked connection, with no live model scores.

## Contract check

The request and mock response were checked offline against the [official TypeSafe OpenAPI schema](https://api.typesafe.ai/openapi.json), version 0.2.0. The snapshot SHA-256 was `9effe21f1d0faf71176670bed554232678652a0332784f136649619dc989d917`. The shipped standard-library tests verify request fields, offline defaults, explicit opt-in, credential handling, the single-call limit, error handling, confidence thresholds and scoring. Endpoint availability and live model behavior remain unverified.
