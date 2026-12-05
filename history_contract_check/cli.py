"""Command line entry point."""

import argparse
import json
import sys
from typing import Any
from .replay import check_config, check_events
from .schema import validate_config, validate_events


def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise ValueError("invalid JSON constant")


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="mode", required=True)
    for mode in ("events", "config"):
        sub = subparsers.add_parser(mode)
        sub.add_argument("path")
        sub.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.path == "-":
            raw = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args.path, encoding="utf-8") as stream:
                raw = stream.read()
        data = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
        if args.mode == "events":
            validate_events(data)
            findings = check_events(data)
        else:
            validate_config(data)
            findings = check_config(data)
    except (ValueError, OSError, UnicodeDecodeError, RecursionError) as exc:
        print(f"error: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 2
    errors = sum(item["severity"] == "error" for item in findings)
    warnings = sum(item["severity"] == "warning" for item in findings)
    if args.json:
        payload = {"mode": args.mode, "ok": errors == 0, "error_count": errors, "warning_count": warnings, "findings": findings}
        if args.mode == "events":
            payload["contract"] = data["contract"]
        print(json.dumps(payload, sort_keys=True))
    else:
        for item in findings:
            print(f"{item['target']} {item['rule_id']} {item['severity']}: {item['message']}")
    return int(errors > 0)
