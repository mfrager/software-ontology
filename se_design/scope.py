"""Resolve and validate project scope targets for requirement inputs and plans."""
from __future__ import annotations

import re
from dataclasses import dataclass

from rdflib import URIRef

from .ids import is_ulid
from .schema import ProjectSchema, SchemaNode, is_identified


class ScopeError(ValueError):
    """Raised when a scope descriptor or target is invalid."""


@dataclass(frozen=True)
class ScopeResolution:
    kind: str
    path: str | None
    target_iri: URIRef
    schema_node: SchemaNode | None = None


def _slug(value) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return text[:60] or "item"


def _resource_iri(base_iri: str, path_parts: list[str]) -> URIRef:
    return URIRef(base_iri + "-".join(_slug(part) for part in path_parts))


def _item_selector(value, node: SchemaNode, index: int) -> str:
    if is_identified(node):
        if isinstance(value, dict) and value.get("id") is not None:
            ident = str(value.get("id"))
            if is_ulid(ident):
                return ident
    if isinstance(value, dict):
        for key in ("name", "title"):
            if value.get(key):
                return f"{index + 1}-{_slug(value[key])}"
    return str(index + 1)


def _canonical_selector(value, node: SchemaNode, index: int) -> str:
    if is_identified(node) and isinstance(value, dict) and value.get("id") is not None:
        return str(value.get("id"))
    if isinstance(value, dict):
        for key in ("id", "name", "title"):
            if value.get(key) is not None and str(value[key]).strip():
                return str(value[key])
    return str(index)


def _find_array_index(node: SchemaNode, array: list, selector: str, where: str) -> int:
    if selector.lstrip("-").isdigit():
        idx = int(selector)
        if 0 <= idx < len(array):
            return idx
    if node.item is not None and node.item.kind == "dictionary":
        for idx, item in enumerate(array):
            if not isinstance(item, dict):
                continue
            for key in ("id", "name", "title", "term", "question"):
                if key in item and str(item[key]) == selector:
                    return idx
    raise ScopeError(f"{where}: cannot find a project part at {selector!r}")


def _walk_target(
    schema: ProjectSchema,
    data,
    segments: list[str],
    *,
    base_iri: str,
) -> tuple[str, list[str], URIRef, SchemaNode]:
    node = schema.root
    current = data
    path_parts: list[str] = []
    canonical: list[str] = []
    index = 0
    while index < len(segments):
        seg = segments[index]
        where = "/".join(segments[:index]) or "/"
        if node.kind == "dictionary":
            if not isinstance(current, dict):
                raise ScopeError(f"{where}: parent is not present")
            child = node.child_by_key(seg)
            if child is None:
                allowed = ", ".join(c.key for c in node.children if c.key)
                raise ScopeError(f"unknown field {seg!r} at {where}; allowed: {allowed}")
            if seg not in current or current[seg] is None:
                raise ScopeError(f"{where}: parent {seg!r} is not present; add it first")
            current = current[seg]
            canonical.append(seg)
            if child.kind == "dictionary":
                if is_identified(child):
                    ident = current.get("id") if isinstance(current, dict) else None
                    if not isinstance(ident, str) or not is_ulid(ident):
                        raise ScopeError(f"{where}/{seg}: missing lowercase ULID id")
                    path_parts.append(ident)
                else:
                    path_parts.append(child.key or seg)
            elif child.kind == "array":
                path_parts.append(child.key or seg)
            node = child
            index += 1
            if index == len(segments):
                if node.kind == "value" or node.kind == "array":
                    raise ScopeError(f"{'/'.join(segments)}: scope target must be a project part resource")
                if not isinstance(current, dict):
                    raise ScopeError(f"{'/'.join(segments)}: scope target is not a resource")
                return "/".join(canonical), path_parts, _resource_iri(base_iri, path_parts), node
            continue
        if node.kind == "array":
            if not isinstance(current, list):
                raise ScopeError(f"{where}: expected an array")
            if node.item is None:
                raise ScopeError(f"{where}: array has no item shape")
            idx = _find_array_index(node, current, seg, where)
            entry = current[idx]
            if node.item.kind != "dictionary" or not isinstance(entry, dict):
                raise ScopeError(f"{where}: scope target must be a project part resource")
            selector = _item_selector(entry, node.item, idx)
            canonical_selector = _canonical_selector(entry, node.item, idx)
            path_parts.append(selector)
            canonical.append(canonical_selector)
            node = node.item
            current = entry
            index += 1
            if index == len(segments):
                return "/".join(canonical), path_parts, _resource_iri(base_iri, path_parts), node.item
            continue
        raise ScopeError(f"{where}: cannot descend into a value")
    raise ScopeError("scope target is empty")


def _find_by_ulid(schema: ProjectSchema, data, target: str, base_iri: str) -> tuple[str, list[str], URIRef, SchemaNode]:
    matches: list[tuple[str, list[str], URIRef, SchemaNode]] = []
    stack: list[tuple[SchemaNode, object, list[str], list[str], list[str]]] = [
        (schema.root, data, [], [], [])
    ]
    while stack:
        node, value, path_parts, canonical, segments = stack.pop()
        if node.kind == "dictionary" and isinstance(value, dict):
            if value.get("id") == target:
                matches.append(
                    (
                        "/".join(canonical),
                        list(path_parts),
                        _resource_iri(base_iri, path_parts),
                        node,
                    )
                )
            for child in reversed(node.children):
                key = child.key
                if key is None or key not in value or value[key] is None:
                    continue
                child_value = value[key]
                if child.kind == "dictionary":
                    if is_identified(child):
                        ident = child_value.get("id") if isinstance(child_value, dict) else None
                        if not isinstance(ident, str):
                            continue
                        child_parts = path_parts + [ident]
                    else:
                        child_parts = path_parts + [key]
                    stack.append(
                        (
                            child,
                            child_value,
                            child_parts,
                            canonical + [key],
                            segments + [key],
                        )
                    )
                elif child.kind == "array":
                    stack.append(
                        (
                            child,
                            child_value,
                            path_parts + [key],
                            canonical + [key],
                            segments + [key],
                        )
                    )
        elif node.kind == "array" and isinstance(value, list) and node.item is not None:
            for idx in range(len(value) - 1, -1, -1):
                entry = value[idx]
                if node.item.kind != "dictionary" or not isinstance(entry, dict):
                    continue
                selector = _item_selector(entry, node.item, idx)
                canonical_selector = _canonical_selector(entry, node.item, idx)
                stack.append(
                    (
                        node.item,
                        entry,
                        path_parts + [selector],
                        canonical + [canonical_selector],
                        segments + [str(idx)],
                    )
                )
    if not matches:
        raise ScopeError(f"unknown project instance ID {target!r}")
    if len(matches) > 1:
        raise ScopeError(f"ambiguous project instance ID {target!r}")
    return matches[0]


def resolve_scope_target(
    schema: ProjectSchema,
    data: dict,
    target: str,
    *,
    base_iri: str,
    project_iri: URIRef,
) -> ScopeResolution:
    """Resolve a part target path or instance ID to a canonical path and RDF IRI."""
    if not isinstance(target, str) or not target.strip():
        raise ScopeError("part scope needs a non-empty target path or instance ID")
    raw = target.strip()
    if raw == "project":
        return ScopeResolution("project", None, project_iri, schema.root)
    if is_ulid(raw):
        path, _parts, iri, node = _find_by_ulid(schema, data, raw, base_iri)
        return ScopeResolution("part", path, iri, node)
    segments = [seg for seg in raw.strip("/").split("/") if seg]
    if not segments:
        raise ScopeError("part scope target is empty")
    path, _parts, iri, node = _walk_target(schema, data, segments, base_iri=base_iri)
    return ScopeResolution("part", path, iri, node)


def resolve_scope(
    schema: ProjectSchema,
    data: dict,
    scope: dict,
    *,
    base_iri: str,
    project_iri: URIRef,
) -> ScopeResolution:
    """Validate a JSON scope object and return its canonical resolution."""
    if not isinstance(scope, dict):
        raise ScopeError("scope must be a JSON object")
    kind = scope.get("kind")
    if kind == "project":
        target = scope.get("target")
        if target not in (None, ""):
            raise ScopeError("project scope must not have a target")
        return ScopeResolution("project", None, project_iri, schema.root)
    if kind == "part":
        target = scope.get("target")
        if not isinstance(target, str) or not target.strip():
            raise ScopeError("part scope needs a target path or instance ID")
        return resolve_scope_target(
            schema, data, target, base_iri=base_iri, project_iri=project_iri
        )
    raise ScopeError(f"invalid scope kind {kind!r}; expected 'project' or 'part'")
