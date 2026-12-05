"""Canonical mainnet constants and integer primality checks."""

CANONICAL = {
    "system_address": "0xfffffffffffffffffffffffffffffffffffffffe",
    "beacon_roots_address": "0x000F3df6D732807Ef1319fB7B8bB8522d0Beac02",
    "history_storage_address": "0x0000F90827F1C53a10cb7A02335B175320002935",
    "history_buffer_length": 8191,
    "history_serve_window": 8191,
    "blockhash_serve_window": 256,
}
BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in BASES:
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for base in BASES:
        x = pow(base, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True
