"""Strict validation of input documents."""

import re
from typing import Any
from .constants import CANONICAL

ADDRESS = r"0x[0-9a-fA-F]{40}"
HASH = r"0x[0-9a-fA-F]{64}"
CALLDATA = r"0x(?:[0-9a-fA-F]{2})*"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def keys(value: Any, required: set[str], optional: set[str] = frozenset()) -> None:
    require(isinstance(value, dict), "expected object")
    require(required <= value.keys() and value.keys() <= required | optional, "invalid object keys")


def integer(value: Any, low: int, high: int) -> None:
    require(type(value) is int and low <= value < high, "invalid integer")


def pattern(value: Any, expression: str) -> None:
    require(isinstance(value, str) and re.fullmatch(expression, value) is not None, "invalid hex or claim")


def validate_config(data: Any) -> None:
    keys(data, set(), set(CANONICAL))
    for key, value in data.items():
        if key.endswith("address"):
            pattern(value, ADDRESS)
        else:
            integer(value, 1, 2**64)


def validate_events(data: Any) -> None:
    require(isinstance(data, dict), "expected object")
    contract = data.get("contract")
    require(contract in ("beacon_roots", "history_storage"), "invalid contract")
    history = contract == "history_storage"
    keys(data, {"contract", "events", "activation_block"} if history else {"contract", "events"})
    if history:
        integer(data["activation_block"], 1, 2**256)
    require(isinstance(data["events"], list), "events must be a list")
    previous = None
    for event in data["events"]:
        require(isinstance(event, dict), "expected event object")
        op = event.get("op")
        if op == "get":
            keys(event, {"op", "calldata", "claim"})
            pattern(event["calldata"], CALLDATA)
            claim_pattern = r"(?:revert|zero|hash:0x[0-9a-fA-F]{64})" if history else r"(?:revert|root:0x[0-9a-fA-F]{64})"
            pattern(event["claim"], claim_pattern)
            require(not history or previous is not None, "get before block")
        elif op == "set" and not history:
            keys(event, {"op", "timestamp", "root"})
            integer(event["timestamp"], 0, 2**256)
            pattern(event["root"], HASH)
        elif op == "block" and history:
            keys(event, {"op", "number", "parent_hash"})
            integer(event["number"], 1, 2**256)
            require(previous is None or event["number"] > previous, "blocks must strictly increase")
            previous = event["number"]
            pattern(event["parent_hash"], HASH)
        else:
            raise ValueError("invalid event operation")
