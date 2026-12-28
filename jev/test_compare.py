"""No live credentials or live network requests are used by these tests."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import unittest
from unittest.mock import patch

import compare as c


def mock_response():
    # Fixed software fixture only. Its values do not describe Jev performance.
    example = {"model": c.MODEL, "answers": {}, "usage": {"input_tokens": 0, "output_tokens": 0}}
    for key in c.CASES:
        example["answers"][key] = {
            "type": "choice", "choice": "review", "confidence": 0.8,
            "probabilities": {"pass": 0.10, "review": 0.85, "abstain": 0.05},
        }
    return example


class Contract(unittest.TestCase):
    def test_request_shape(self):
        body = c.request_body()
        self.assertEqual(set(body), {"model", "questions", "state"})
        self.assertEqual(body["model"], "jev-1.16.0")
        self.assertEqual(set(body["state"]), set("ABCDEF"))
        for key in c.CASES:
            self.assertEqual(set(body["state"][key]), {"bid", "ask", "reference_mid", "operator_note"})
            question = body["questions"][key]
            self.assertEqual(question["type"], "choice")
            self.assertEqual(set(question["criteria"]), {"pass", "review", "abstain"})
            self.assertIn(f"quote {key}.", question["instructions"])

    @patch("compare.HTTPSConnection")
    def test_default_and_preview_are_offline(self, connection):
        with patch.dict(c.os.environ, {"TYPESAFE_API_KEY": "test-placeholder"}):
            for args in ([], ["--show-request"]):
                out = StringIO()
                with redirect_stdout(out):
                    c.main(args)
                self.assertNotIn("test-placeholder", out.getvalue())
                if not args:
                    self.assertEqual(json.loads(out.getvalue())["jev"]["status"], "NOT RUN")
        connection.assert_not_called()

    @patch("compare.HTTPSConnection")
    def test_guard(self, connection):
        with self.assertRaises(PermissionError):
            c.paid_request(False)
        with patch.dict(c.os.environ, {}, clear=True), self.assertRaises(ValueError):
            c.paid_request(True)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            c.main(["--allow"])
        connection.assert_not_called()

    @patch("compare.HTTPSConnection")
    def test_mock_http_contract(self, connection):
        http = connection.return_value
        response = http.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps(mock_response()).encode()
        with patch.dict(c.os.environ, {"TYPESAFE_API_KEY": "test-placeholder"}):
            decisions, _ = c.paid_request(True)
        connection.assert_called_once_with("api.typesafe.ai", timeout=20)
        http.request.assert_called_once()
        method, path, body, headers = http.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/systemone"))
        self.assertEqual(headers["Authorization"], "Bearer test-placeholder")
        self.assertEqual(json.loads(body), c.request_body())
        self.assertEqual(len(decisions), 6)
        http.close.assert_called_once()

    @patch("compare.HTTPSConnection")
    def test_no_retry_or_error_body(self, connection):
        http = connection.return_value
        http.getresponse.return_value.status = 402
        with patch.dict(c.os.environ, {"TYPESAFE_API_KEY": "test-placeholder"}):
            with self.assertRaisesRegex(SystemExit, "HTTP 402"):
                c.main(["--allow-paid-live"])
        http.request.assert_called_once()
        http.getresponse.return_value.read.assert_not_called()

    @patch("compare.HTTPSConnection")
    def test_reject_bad_key_without_repeating_it(self, connection):
        with patch.dict(c.os.environ, {"TYPESAFE_API_KEY": "test placeholder"}):
            with self.assertRaises(SystemExit) as exc:
                c.main(["--allow-paid-live"])
        self.assertNotIn("placeholder", str(exc.exception))
        connection.assert_not_called()

    def test_mock_abstentions(self):
        example = mock_response()
        example["answers"]["A"]["confidence"] = 0.74
        example["answers"]["C"]["confidence"] = 0.75
        example["answers"]["B"].update(choice="abstain",
                                        probabilities={"pass": 0.1, "review": 0.1, "abstain": 0.8})
        decisions, _ = c.decode(example)
        self.assertEqual([decisions[k] for k in "ABC"], ["abstain", "abstain", "review"])

    def test_bad_contract(self):
        for field, value in (("choice", "maybe"), ("confidence", float("nan")), ("type", "noul"),
                             ("probabilities", {"pass": 1}), ("confidence", True)):
            bad = mock_response()
            bad["answers"]["A"][field] = value
            with self.assertRaises(ValueError):
                c.decode(bad)
        for key, value in (("model", "latest"), ("usage", {}), ("answers", {})):
            bad = mock_response()
            bad[key] = value
            with self.assertRaises(ValueError):
                c.decode(bad)

    def test_numeric_reference(self):
        scores = c.summary({key: c.baseline(row) for key, row in c.CASES.items()})
        self.assertEqual(scores["policy_matches"], 5)
        self.assertEqual(scores["unsafe_passes"], 1)
        self.assertEqual(scores["abstentions"], 1)
        self.assertEqual(scores["actions"]["C"], "pass")


if __name__ == "__main__":
    unittest.main()
