"""Canonical JSON and SHA-256 helpers for content-addressed LLM resources."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

CONTENT_KINDS = frozenset(
    {
        "message",
        "array",
        "tool",
        "toolcall",
        "toolresult",
        "schema",
        "output",
        "prompt",
        "packet",
    }
)
KIND_RE = re.compile(r"^[a-z][a-z0-9-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class DigestError(ValueError):
    """Raised when content cannot be canonicalized or a content IRI is invalid."""


def normalize_text(text: str) -> str:
    """Normalize line endings to one Unix newline."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return normalize_text(value)
    if isinstance(value, dict):
        return {str(key): _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    return value


def canonical_json(value: Any) -> str:
    """Return canonical JSON: sorted keys, no extra whitespace, stable arrays.

    Strings use normalized Unix line endings. Arrays keep their given order.
    Non-finite numbers and values that JSON cannot encode raise DigestError.
    """
    try:
        normalized = _normalize(value)
        return json.dumps(
            normalized,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise DigestError(f"cannot encode value as canonical JSON: {exc}") from exc


def sha256_hex(data: str | bytes | bytearray) -> str:
    """Return the lowercase SHA-256 hex digest of text or bytes."""
    if isinstance(data, str):
        raw = normalize_text(data).encode("utf-8")
    elif isinstance(data, (bytes, bytearray)):
        raw = bytes(data)
    else:
        raise DigestError("sha256_hex expects str or bytes")
    return hashlib.sha256(raw).hexdigest()


def content_digest(value: Any) -> str:
    """Return a prefixed digest such as ``sha256:<hex>`` for a value.

    For JSON values the digest is over canonical JSON. Text and bytes use their
    normalized UTF-8 or raw bytes directly.
    """
    if isinstance(value, (str, bytes, bytearray)):
        hex_value = sha256_hex(value)
    else:
        hex_value = sha256_hex(canonical_json(value))
    return f"sha256:{hex_value}"


def digest_hex(value: Any) -> str:
    """Return the bare lowercase SHA-256 hex digest for a value."""
    return content_digest(value).split(":", 1)[1]


def content_iri(kind: str, value: Any) -> str:
    """Return ``urn:se-design:llm:<kind>:<sha256>`` for immutable content."""
    if not isinstance(kind, str) or kind not in CONTENT_KINDS or not KIND_RE.fullmatch(kind):
        allowed = ", ".join(sorted(CONTENT_KINDS))
        raise DigestError(f"unknown content kind {kind!r}; expected one of: {allowed}")
    return f"urn:se-design:llm:{kind}:{digest_hex(value)}"


def is_content_iri(value: Any) -> bool:
    """Return True when value is a valid content-addressed LLM IRI."""
    if not isinstance(value, str):
        return False
    prefix = "urn:se-design:llm:"
    if not value.startswith(prefix):
        return False
    rest = value[len(prefix):]
    if ":" not in rest:
        return False
    kind, digest = rest.split(":", 1)
    return kind in CONTENT_KINDS and SHA256_RE.fullmatch(digest) is not None
