"""Shared search execution, filter validation, and deterministic ordering."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import engine
from .documents import FILTER_FIELDS, TERM_KINDS
from .errors import SearchError
from .index import ensure_index

DEFAULT_LIMIT = 10
MAX_LIMIT = 100
DEFAULT_FUSION = "rrf(k=60.0)"
FILTER_FIELD_SET = frozenset(FILTER_FIELDS)
TERM_KIND_SET = frozenset(TERM_KINDS)


def validate_filter_fields(filters: list[tuple[str, str]] | None) -> list[tuple[str, str]]:
    validated: list[tuple[str, str]] = []
    for item in filters or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise SearchError("search filters must be (field, value) pairs")
        field, value = str(item[0]), str(item[1])
        if field not in FILTER_FIELD_SET:
            raise SearchError(
                "unknown search filter field "
                f"{field!r}; allowed: {', '.join(sorted(FILTER_FIELD_SET))}"
            )
        if not value.strip():
            raise SearchError(f"empty value for search filter field {field!r}")
        validated.append((field, value))
    return validated


def validate_limit(limit: Any) -> int:
    try:
        value = int(limit)
    except (TypeError, ValueError) as exc:
        raise SearchError("--limit must be an integer") from exc
    if value < 1 or value > MAX_LIMIT:
        raise SearchError(f"--limit must be between 1 and {MAX_LIMIT}")
    return value


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _as_text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else ""
    return "" if value is None else str(value)


def normalize_hit(raw: dict) -> dict:
    hit = dict(raw)
    iri = str(hit.get("iri") or hit.get("id") or "")
    hit["iri"] = iri
    hit["id"] = str(hit.get("id") or iri)
    hit["term"] = _as_text(hit.get("term"))
    hit["termKind"] = _as_text(hit.get("termKind"))
    hit["label"] = _as_list(hit.get("label"))
    hit["altLabels"] = _as_list(hit.get("altLabels"))
    hit["description"] = _as_text(hit.get("description"))
    for key in (
        "sectionKey",
        "sectionPath",
        "sectionLabel",
        "module",
        "schemaScope",
        "domain",
        "range",
    ):
        hit[key] = _as_list(hit.get(key))
    try:
        hit["score"] = float(hit.get("score", 0.0) or 0.0)
    except (TypeError, ValueError):
        hit["score"] = 0.0
    return hit


def hit_matches_filters(
    hit: dict,
    filters: list[tuple[str, str]],
    term_kinds: list[str] | None = None,
) -> bool:
    for field, value in filters:
        values = _as_list(hit.get(field))
        if value not in values:
            return False
    if term_kinds and hit.get("termKind") not in term_kinds:
        return False
    return True


def sort_hits(hits: list[dict]) -> list[dict]:
    return sorted(hits, key=lambda item: (-float(item.get("score", 0.0)), str(item.get("iri", ""))))


def execute_search(
    index_dir: Path,
    backend: Any,
    query: str,
    *,
    filters: list[tuple[str, str]] | None = None,
    term_kinds: list[str] | None = None,
    limit: int = DEFAULT_LIMIT,
    fusion: str = "rrf",
    weights: tuple[float, float] | None = None,
) -> list[dict]:
    validated = validate_filter_fields(filters)
    if term_kinds:
        for kind in term_kinds:
            if kind not in TERM_KIND_SET:
                raise SearchError(
                    f"unknown termKind {kind!r}; allowed: {', '.join(TERM_KINDS)}"
                )
    limit_value = validate_limit(limit)
    raw = backend.search(
        index_dir,
        query,
        filters=validated,
        term_kinds=list(term_kinds or []) or None,
        limit=limit_value,
        fusion=fusion,
        weights=weights,
    )
    hits = [normalize_hit(item) for item in (raw or [])]
    hits = [hit for hit in hits if hit_matches_filters(hit, validated, term_kinds)]
    hits = sort_hits(hits)
    return hits[:limit_value]


def public_result(hit: dict) -> dict:
    labels = hit.get("label") or []
    return {
        "iri": str(hit.get("iri") or ""),
        "term": str(hit.get("term") or ""),
        "termKind": str(hit.get("termKind") or ""),
        "label": str(labels[0]) if labels else "",
        "description": str(hit.get("description") or ""),
        "sectionPath": sorted(str(item) for item in (hit.get("sectionPath") or [])),
        "score": float(hit.get("score", 0.0)),
    }


def search_documents(
    project_dir: Path,
    config: dict,
    schema,
    query: str,
    *,
    filters: list[tuple[str, str]] | None = None,
    term_kinds: list[str] | None = None,
    limit: int = DEFAULT_LIMIT,
    index_path: str | Path | None = None,
    backend: Any = None,
):
    manifest, index_dir = ensure_index(
        project_dir, config, schema=schema, index_path=index_path, backend=backend
    )
    active_backend = backend or engine.get_backend()
    hits = execute_search(
        index_dir,
        active_backend,
        query,
        filters=filters,
        term_kinds=term_kinds,
        limit=limit,
    )
    return manifest, index_dir, hits
