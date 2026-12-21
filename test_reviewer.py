import io
import json
import unittest
import urllib.error
from unittest import mock

import reviewer

FILES = [{"path": "a.py", "content": "x = 1\ny = x / 0\n", "added_lines": {2}}]
FINDING = {"file": "a.py", "line": 2, "severity": "high",
           "summary": "Division by zero", "failure_scenario": "Always raises"}


def reply(text, finish="STOP"):
    body = {"candidates": [{"finishReason": finish,
                            "content": {"parts": [{"text": text}]}}],
            "usageMetadata": {"totalTokenCount": 7}}
    return io.BytesIO(json.dumps(body).encode())


class ReviewTest(unittest.TestCase):
    def run_review(self, response, files=FILES):
        with mock.patch("reviewer.collect", return_value=("diff", files)), \
             mock.patch("urllib.request.urlopen", return_value=response) as send:
            self.send = send
            return reviewer.review(".", "base", "head", "secret-key", "m")

    def test_finding_is_returned_with_usage(self):
        result = self.run_review(reply(json.dumps([FINDING])))
        self.assertEqual(result["findings"], [FINDING])
        self.assertEqual(result["usage"], {"totalTokenCount": 7})

    def test_key_is_sent_only_in_header(self):
        self.run_review(reply("[]"))
        request = self.send.call_args.args[0]
        self.assertEqual(request.get_header("X-goog-api-key"), "secret-key")
        self.assertNotIn("secret-key", request.full_url)
        self.assertNotIn(b"secret-key", request.data)

    def test_prompt_marks_added_lines(self):
        prompt = reviewer.build_prompt("diff", FILES)
        self.assertIn("1  x = 1\n2+ y = x / 0", prompt)

    def test_nothing_added_means_no_request(self):
        result = self.run_review(reply("[]"), files=[])
        self.assertEqual(result["status"], "skipped")
        self.send.assert_not_called()

    def test_all_findings_rejected_is_not_a_clean_review(self):
        wrong_line = dict(FINDING, line=1)
        result = self.run_review(reply(json.dumps([wrong_line])))
        self.assertEqual(result["status"], "all_rejected")
        self.assertEqual(self.run_review(reply("[]"))["status"], "reviewed")

    def test_request_asks_for_json_with_schema(self):
        self.run_review(reply("[]"))
        body = json.loads(self.send.call_args.args[0].data)
        config = body["generationConfig"]
        self.assertEqual(config["responseMimeType"], "application/json")
        self.assertEqual(config["responseJsonSchema"], reviewer.SCHEMA)

    def test_key_is_hidden_in_error_message(self):
        error = urllib.error.HTTPError(
            "url", 400, "bad", {}, io.BytesIO(b"bad key secret-key"))
        with mock.patch("sys.argv", ["reviewer.py", "a", "b"]), \
             mock.patch.dict("os.environ", {"GEMINI_API_KEY": "secret-key"}), \
             mock.patch("reviewer.review", side_effect=error):
            with self.assertRaises(SystemExit) as stop:
                reviewer.main()
        self.assertIn("bad key ***", str(stop.exception))
        self.assertNotIn("secret-key", str(stop.exception))

    def test_key_from_a_file_is_stripped_and_a_broken_one_is_never_printed(self):
        with mock.patch("sys.argv", ["reviewer.py", "a", "b"]), \
             mock.patch("reviewer.review", side_effect=ValueError("stop")) as review:
            with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "secret-key\r\n"}):
                with self.assertRaises(SystemExit):
                    reviewer.main()
            self.assertEqual(review.call_args.args[3], "secret-key")
            with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "secret\nkey"}):
                with self.assertRaises(SystemExit) as stop:
                    reviewer.main()
            self.assertNotIn("secret", str(stop.exception))
            self.assertEqual(review.call_count, 1)

    def test_oversized_change_is_not_sent(self):
        big = [dict(FILES[0], content="x" * reviewer.MAX_PROMPT_CHARS)]
        with self.assertRaises(ValueError):
            self.run_review(reply("[]"), files=big)
        self.send.assert_not_called()

    def test_busy_server_is_retried_then_fails(self):
        busy = urllib.error.HTTPError("url", 503, "busy", {}, None)
        with mock.patch("time.sleep"), mock.patch("sys.stderr"):
            with mock.patch("urllib.request.urlopen",
                            side_effect=[busy, reply("[]")]) as send:
                reviewer.ask_gemini("p", "k", "m")
                self.assertEqual(send.call_count, 2)
            with mock.patch("urllib.request.urlopen", side_effect=busy) as send:
                with self.assertRaises(urllib.error.HTTPError):
                    reviewer.ask_gemini("p", "k", "m")
                self.assertEqual(send.call_count, 3)

    def test_bad_responses_are_failures_not_clean_reviews(self):
        for response in (reply("[]", "MAX_TOKENS"), reply("not json"),
                         io.BytesIO(b"{}"), io.BytesIO(b"<html>"),
                         io.BytesIO(b'{"candidates": [{"finishReason": "STOP",'
                                    b' "content": {"parts": [null]}}]}')):
            with self.assertRaises(ValueError):
                self.run_review(response)


if __name__ == "__main__":
    unittest.main()
