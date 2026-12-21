import json


_FIELDS = {"file", "line", "severity", "summary", "failure_scenario"}
_SEVERITIES = {"high", "medium", "low"}


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def _rejection_reason(item, added_lines):
    if not isinstance(item, dict):
        return "expected an object"
    if item.keys() != _FIELDS:
        return "missing or extra fields"

    path = item["file"]
    line = item["line"]
    severity = item["severity"]
    if not isinstance(path, str):
        return "file must be a string"
    if type(line) is not int:
        return "line must be an integer"
    if not isinstance(severity, str) or severity not in _SEVERITIES:
        return "invalid severity"
    for field in ("summary", "failure_scenario"):
        value = item[field]
        if not isinstance(value, str) or not value.strip():
            return f"{field} must be a non-empty string"

    if path not in added_lines:
        return "file not in diff"
    if line not in added_lines[path]:
        return "line not added"
    return None


def parse_findings(
    raw: str, added_lines: dict[str, set[int]]
) -> tuple[list[dict], list[dict]]:
    try:
        items = json.loads(raw, parse_constant=_reject_constant)
    except RecursionError as error:
        raise ValueError("JSON nesting is too deep") from error
    if not isinstance(items, list):
        raise ValueError("Expected a JSON array of findings")

    accepted = []
    rejected = []
    for item in items:
        reason = _rejection_reason(item, added_lines)
        if reason is None:
            accepted.append(item)
        else:
            rejected.append({"finding": item, "reason": reason})
    return accepted, rejected
