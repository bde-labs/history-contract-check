"""Replay validated synthetic events and compare claims."""

from typing import Any
from .constants import CANONICAL, is_prime


def finding(target: str, rule: str, severity: str, message: str) -> dict[str, str]:
    return {"target": target, "rule_id": rule, "severity": severity, "message": message}


def check_config(data: dict[str, Any]) -> list[dict[str, str]]:
    findings = []
    for key, expected in CANONICAL.items():
        if key not in data:
            continue
        actual = data[key]
        equal = actual.lower() == expected.lower() if isinstance(expected, str) else actual == expected
        if not equal:
            findings.append(finding(key, "constants", "error", f"expected {expected}, got {actual}"))
        if key in ("history_buffer_length", "history_serve_window") and not is_prime(actual):
            findings.append(finding(key, "constants", "warning", f"{actual} is not prime"))
    return findings


def check_events(data: dict[str, Any]) -> list[dict[str, str]]:
    history = data["contract"] == "history_storage"
    ring: dict[int, tuple[int, str]] = {}
    current = 0
    findings = []
    for index, event in enumerate(data["events"]):
        op = event["op"]
        if op == "set":
            timestamp = event["timestamp"]
            ring[timestamp % 8191] = (timestamp, event["root"].lower())
        elif op == "block":
            current = event["number"]
            if current >= data["activation_block"]:
                ring[(current - 1) % 8191] = (current - 1, event["parent_hash"].lower())
        else:
            raw = bytes.fromhex(event["calldata"][2:])
            claim = event["claim"].lower()
            if len(raw) != 32:
                expected, reason = "revert", f"calldata length {len(raw)} != 32 bytes"
            else:
                q = int.from_bytes(raw, "big")
                slot = q % 8191
                if history:
                    low, high = max(0, current - 8191), current - 1
                    if q >= current or current - q > 8191:
                        expected, reason = "revert", f"block {q} outside window [{low}, {high}] at block {current}"
                    elif slot in ring and ring[slot][0] == q:
                        expected, reason = f"hash:{ring[slot][1]}", f"block {q} stored in slot {slot}"
                    else:
                        expected, reason = "zero", f"block {q} in window [{low}, {high}] but not stored"
                elif q == 0:
                    expected, reason = "revert", "timestamp 0 reverts"
                elif slot not in ring or ring[slot][0] != q:
                    expected, reason = "revert", f"timestamp {q} not stored in slot {slot}"
                else:
                    expected, reason = f"root:{ring[slot][1]}", f"slot {slot} holds root for timestamp {q}"
            if claim != expected:
                findings.append(finding(str(index), "history-get" if history else "beacon-get", "error", f"expected {expected}, got {claim} ({reason})"))
    return findings
