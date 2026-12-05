# history-contract-check

Check synthetic beacon-root and history-storage logs against the EIP-4788 and EIP-2935 rings.

[![Checks](https://github.com/bde-labs/history-contract-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/history-contract-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing. Pass a file on your machine.
uvx --from git+https://github.com/bde-labs/history-contract-check history-contract-check events path/to/log.json

# Or install as a CLI command, then pass a local file
pipx install git+https://github.com/bde-labs/history-contract-check
history-contract-check events path/to/log.json

# Or clone the repository and run on a bundled sample
git clone https://github.com/bde-labs/history-contract-check.git && cd history-contract-check
python3 -B -m history_contract_check events samples/beacon-valid.json
```

`uvx` and `pipx` do not ship the bundled samples. Pass a file that already exists on your machine. After you clone the repository, `events samples/beacon-valid.json` prints no lines and exits 0. A claim that differs exits 1. A bad command, including a missing mode, exits 2 and names the required mode on standard error.

This offline checker uses synthetic data only. It never calls a node. It models EIP-4788 and EIP-2935 as specified for mainnet. Chains that change contracts or slot times need different expectations. Nothing in the output is a statement about security, funds, or consensus.

Run `python3 -B -m history_contract_check events LOG.json` or `python3 -B -m history_contract_check config CONFIG.json`. Use `-` for UTF-8 JSON on standard input. Add `--json` for a JSON result. Exit 0 means no errors, including when warnings exist. Exit 1 means a claim or constant differs. Exit 2 means invalid input or command usage. Invalid input produces no standard output.

An events object has `contract` and `events`. For `beacon_roots`, events are `set` objects with `timestamp` and `root`, or `get` objects with `calldata` and `claim`. The checker models the 8191-slot timestamp and root ring. A get must contain 32 bytes and a nonzero timestamp matching the stored timestamp. Claims are `revert` or `root:0x` followed by 64 hex digits.

For `history_storage`, the object also requires `activation_block`. Events are `block` objects with `number` and `parent_hash`, or `get` objects with `calldata` and `claim`. Blocks must increase, and a get needs a preceding block. Active blocks store their parent hash in an 8191-slot ring. A read outside the preceding 8191 blocks reverts; an unwritten entry inside the window is zero. Claims are `revert`, `zero`, or `hash:0x` followed by 64 hex digits. Addresses are 20 bytes; roots and hashes are 32 bytes. Calldata is even-length hex with a lowercase `0x` prefix.

A config object may contain any of `system_address`, `beacon_roots_address`, `history_storage_address`, `history_buffer_length`, `history_serve_window`, and `blockhash_serve_window`. Present values are compared with canonical mainnet constants. The two history lengths also produce a warning if not prime.

With 12-second slots, 8191 is prime and coprime with 12. The first timestamp collision is `12 * 8191 = 98,292` seconds, about 27.3 hours. For 8192, `gcd(12, 8192) = 4`, so the collision is after `12 * 2048 = 24,576` seconds, about 6.8 hours. The 27.3-hour figure assumes 12-second slots.

Run `bash check` to execute the tests and sample checks.

## Contributing

Bug reports and sanitized fixtures are welcome. Open an [issue](https://github.com/bde-labs/history-contract-check/issues) or start a [discussion](https://github.com/bde-labs/history-contract-check/discussions). Run `bash check` from the repository root to verify all tests offline.
