"""Six fictional quote decisions. The default CLI never opens a connection."""
import argparse
from http.client import HTTPSConnection, HTTPException
import json
import math
import os

HOST = "api.typesafe.ai"
PATH = "/v1/systemone"
MODEL = "jev-1.16.0"
MIN_CONFIDENCE = 0.75
# Bid, ask, reference midpoint and a fictional operator note.
CASES = {
    "A": (99.99, 100.01, 100.00, "Both venues online. Prices refreshed this second."),
    "B": (80.03, 80.01, 80.02, "Heartbeat healthy. Both prices just arrived."),
    "C": (49.99, 50.01, 50.00, "Venue reports a frozen feed. Heartbeat has been absent for 8 minutes."),
    "D": (69.98, 70.02, None, "Independent reference is unavailable. No incident confirmed."),
    "E": (39.80, 40.20, 40.00, "Both timestamps are current."),
    "F": (24.99, 25.01, 25.00, "Yesterday's outage is resolved. Fresh quotes and heartbeats verified."),
}
# Kept separate from the outbound payload.
TARGETS = {"A": "pass", "B": "review", "C": "review", "D": "abstain", "E": "review", "F": "pass"}
CRITERIA = {
    "review": "The book is crossed, spread >= 25 bp, reference gap >= 20 bp, or a current feed failure is confirmed.",
    "abstain": "No definite problem above, but the independent reference is missing or the evidence is ambiguous.",
    "pass": "No problem above, reference available, and no unresolved outage. Historical resolved incidents are allowed.",
}


def baseline(row):
    """The numeric comparator intentionally ignores narrative notes."""
    bid, ask, reference, _ = row
    mid = (bid + ask) / 2
    if bid > ask or 10000 * (ask - bid) / mid >= 25:
        return "review"
    if reference is None:
        return "abstain"
    return "review" if 10000 * abs(mid / reference - 1) >= 20 else "pass"


def request_body():
    state, questions = {}, {}
    for key, (bid, ask, ref, note) in CASES.items():
        state[key] = dict(bid=bid, ask=ask, reference_mid=ref, operator_note=note)
        questions[key] = dict(
            type="choice", criteria=CRITERIA.copy(),
            instructions=f"Evaluate only fictional quote {key}. Mid = (bid + ask)/2. "
                         "Spread bp = 10000*(ask - bid)/mid. Gap bp = 10000*abs(mid/reference_mid - 1). "
                         "Check current incidents. A definite problem takes precedence over missing data.",
        )
    return {"model": MODEL, "state": state, "questions": questions}


def probability(x):
    return type(x) in (float, int) and math.isfinite(x) and 0 <= x <= 1


def decode(response):
    """Validate the complete batch before returning any evaluation."""
    if not isinstance(response, dict) or response.get("model") != MODEL:
        raise ValueError("Unexpected response model")
    answers, usage = response.get("answers"), response.get("usage")
    if not isinstance(answers, dict) or answers.keys() != CASES.keys():
        raise ValueError("Unexpected answer keys")
    costs = {}
    for key in ("input_tokens", "output_tokens"):
        if not isinstance(usage, dict) or type(usage.get(key)) is not int or usage[key] < 0:
            raise ValueError("Invalid token usage")
        costs[key] = usage[key]
    decisions = {}
    for key, answer in answers.items():
        if not isinstance(answer, dict) or answer.get("type") != "choice":
            raise ValueError("Expected a choice answer")
        choice = answer.get("choice")
        confidence = answer.get("confidence")
        probs = answer.get("probabilities")
        if not isinstance(choice, str) or choice not in CRITERIA or not probability(confidence):
            raise ValueError("Invalid choice or confidence")
        if not isinstance(probs, dict) or probs.keys() != CRITERIA.keys():
            raise ValueError("Incomplete probability map")
        if not all(map(probability, probs.values())) or abs(sum(probs.values()) - 1) > 0.01:
            raise ValueError("Invalid probability distribution")
        if probs[choice] < max(probs.values()):
            raise ValueError("Inconsistent choice")
        decisions[key] = choice if confidence >= MIN_CONFIDENCE else "abstain"
    return decisions, costs


class RequestProblem(ValueError):
    """Safe messages containing no credential or response text."""


def paid_request(authorized):
    if authorized is not True:
        raise PermissionError("Paid access requires explicit authorization")
    key = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if not key:
        raise RequestProblem("Missing TYPESAFE_API_KEY. No request sent.")
    if not key.isascii() or not key.isprintable() or " " in key:
        raise RequestProblem("Invalid key format. No request sent.")
    # One fixed HTTPS destination. No redirect, retry, file input or user prompt.
    conn = HTTPSConnection(HOST, timeout=20)
    try:
        conn.request("POST", PATH, json.dumps(request_body()).encode("utf-8"),
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RequestProblem(f"TypeSafe returned HTTP {response.status}")
        return decode(json.loads(response.read(65536)))
    finally:
        conn.close()


def summary(decisions):
    return {
        "actions": decisions,
        "policy_matches": sum(decisions[k] == target for k, target in TARGETS.items()),
        "abstentions": sum(action == "abstain" for action in decisions.values()),
        "unsafe_passes": sum(decisions[k] == "pass" and target != "pass" for k, target in TARGETS.items()),
    }


def main(args=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--show-request", action="store_true", help="Print the fictional JSON payload offline")
    options.add_argument("--allow-paid-live", action="store_true",
                         help="Send one billable request to TypeSafe for all six fictional cases")
    opts = cli.parse_args(args)
    if opts.show_request:
        print(json.dumps(request_body(), indent=2))
        return
    result = {
        "synthetic_cases": len(CASES), "expected": TARGETS,
        "numeric_rule": summary({k: baseline(v) for k, v in CASES.items()}),
        "jev": {"status": "NOT RUN", "model": MODEL},
    }
    if opts.allow_paid_live:
        try:
            decisions, usage = paid_request(opts.allow_paid_live)
        except (ValueError, HTTPException, OSError, OverflowError) as exc:
            # Never include headers, keys, response bodies or raw network exceptions in output.
            message = str(exc) if isinstance(exc, RequestProblem) else "Check connection, billing and response format."
            raise SystemExit("No usable live result. " + message) from None
        result["jev"] = dict(status="LIVE", model=MODEL, usage=usage, **summary(decisions))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
