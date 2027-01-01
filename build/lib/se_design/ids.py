"""Lowercase ULID helpers for project instance identifiers.

A valid instance ID is 26 characters of lowercase Crockford Base32:
10 timestamp characters followed by 16 random characters. The alphabet
excludes I, L, O, and U. The first character is 0 through 7 because the
timestamp is 48 bits.
"""
from __future__ import annotations

import re
import secrets
import time

ULID_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"
ULID_RE = re.compile(r"^[0-7][0-9a-hjkmnp-tv-z]{25}$")
_MAX_TIMESTAMP_MS = (1 << 48) - 1


class IdError(ValueError):
    """Raised when an instance ID is not a valid lowercase ULID."""


def _encode_base32(value: int, length: int) -> str:
    chars = []
    for _ in range(length):
        chars.append(ULID_ALPHABET[value & 31])
        value >>= 5
    return "".join(reversed(chars))


def encode_ulid(timestamp_ms: int, randomness: bytes) -> str:
    """Build a lowercase ULID from a millisecond timestamp and 10 random bytes."""
    if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int):
        raise IdError("ULID timestamp must be an integer number of milliseconds")
    if not 0 <= timestamp_ms <= _MAX_TIMESTAMP_MS:
        raise IdError("ULID timestamp must fit in 48 unsigned bits")
    if not isinstance(randomness, (bytes, bytearray)) or len(randomness) != 10:
        raise IdError("ULID randomness must be exactly 10 bytes")
    value = (timestamp_ms << 80) | int.from_bytes(bytes(randomness), "big")
    return _encode_base32(value, 26)


def new_ulid(timestamp_ms: int | None = None, randomness: bytes | None = None) -> str:
    """Generate a lowercase ULID. Optional inputs exist for tests and fixtures."""
    if timestamp_ms is None:
        timestamp_ms = time.time_ns() // 1_000_000
    if randomness is None:
        randomness = secrets.token_bytes(10)
    return encode_ulid(timestamp_ms, randomness)


def is_ulid(value) -> bool:
    """Return True only for a canonical 26-character lowercase ULID string."""
    return isinstance(value, str) and ULID_RE.fullmatch(value) is not None


def validate_ulid(value, where: str = "id") -> str:
    """Return value when it is a valid lowercase ULID, else raise IdError."""
    if isinstance(value, str) and is_ulid(value):
        return value
    raise IdError(
        f"{where}: {value!r} is not a lowercase ULID; "
        "expected 26 Crockford Base32 characters matching ^[0-7][0-9a-hjkmnp-tv-z]{25}$"
    )


def normalize_ulid(value, where: str = "id") -> str:
    """Return the canonical ID. Uppercase or non-ULID input is rejected, not changed."""
    return validate_ulid(value, where)
