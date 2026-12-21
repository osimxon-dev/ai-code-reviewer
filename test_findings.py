import json
import unittest

from findings import parse_findings


class ParseFindingsTest(unittest.TestCase):
    def setUp(self):
        self.finding = {
            "file": "src/app.py",
            "line": 1,
            "severity": "high",
            "summary": "Total is reset",
            "failure_scenario": "The second item erases the first item's total",
        }
        self.added_lines = {"src/app.py": {1, 3}, "other.py": {2}}

    def test_empty_array(self):
        self.assertEqual(parse_findings("[]", {}), ([], []))

    def test_invalid_response_raises_value_error(self):
        for raw in ("", "[", "[NaN]", "[Infinity]", "[-Infinity]", "{}", "null", '"text"'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    parse_findings(raw, self.added_lines)

    def test_deeply_nested_response_raises_value_error(self):
        with self.assertRaises(ValueError):
            parse_findings("[" * 100_000, {})

    def test_rejects_invalid_items(self):
        missing = self.finding.copy()
        del missing["summary"]
        cases = [
            (None, "expected an object"),
            (missing, "missing or extra fields"),
            (dict(self.finding, extra="value"), "missing or extra fields"),
            (dict(self.finding, file=[]), "file must be a string"),
            (dict(self.finding, line=True), "line must be an integer"),
            (dict(self.finding, line=1.0), "line must be an integer"),
            (dict(self.finding, line="1"), "line must be an integer"),
            (dict(self.finding, severity=[]), "invalid severity"),
            (dict(self.finding, severity="critical"), "invalid severity"),
            (dict(self.finding, file="missing.py"), "file not in diff"),
            (dict(self.finding, line=2), "line not added"),
        ]
        for field in ("summary", "failure_scenario"):
            for value in (None, "", " \t\n"):
                cases.append((dict(self.finding, **{field: value}),
                              f"{field} must be a non-empty string"))

        for item, reason in cases:
            with self.subTest(item=item):
                accepted, rejected = parse_findings(json.dumps([item]), self.added_lines)
                self.assertEqual(accepted, [])
                self.assertEqual(rejected, [{"finding": item, "reason": reason}])

    def test_mixed_response_preserves_items_and_order(self):
        medium = dict(self.finding, severity="medium", line=3)
        low = dict(self.finding, severity="low", file="other.py", line=2)
        invalid = dict(self.finding, line=2)
        raw = json.dumps([self.finding, invalid, medium, None, low])

        accepted, rejected = parse_findings(raw, self.added_lines)

        self.assertEqual(accepted, [self.finding, medium, low])
        self.assertEqual(rejected, [
            {"finding": invalid, "reason": "line not added"},
            {"finding": None, "reason": "expected an object"},
        ])
