"""Project directory management and schema-aware JSON tree operations."""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from rdflib import BNode, Graph, RDF, URIRef

from .atomic import atomic_write_text
from .ids import IdError, is_ulid, new_ulid, validate_ulid
from .locking import project_lock
from .rdfjson import graph_to_json, json_to_graph, parse_turtle, serialize_turtle
from .schema import ProjectSchema, SchemaError, SchemaNode, is_identified, load_scheme, validate_value
from .storage import (
    StorageError,
    read_sharded_graph,
    safe_shard_dir,
    write_sharded_graph,
)


class ProjectError(ValueError):
    """Raised for project directory, path, or data errors."""


PROJECT_FILE = "project.json"
RDF_FILE = "instances.ttl"
DESIGN_DIR = "design"

IDENTITY_KEYS = ("id", "name", "title", "term", "question")


def slugify(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return text[:60] or "project"


@dataclass
class Location:
    node: SchemaNode
    parent: dict | list | None
    slot: str | int | None
    value: object
    is_root: bool = False
    is_item: bool = False


def split_path(path: str | None) -> list[str]:
    return [part for part in (path or "").strip("/").split("/") if part]


def _identity(value) -> str | None:
    if not isinstance(value, dict):
        return None
    for key in IDENTITY_KEYS:
        raw = value.get(key)
        if raw is not None and str(raw).strip():
            return str(raw).strip()
    return None


def _identity_keys(value) -> set[str]:
    if not isinstance(value, dict):
        return set()
    keys = []
    for key in ("id", "name"):
        if value.get(key) is not None and str(value[key]).strip():
            keys.append((key, str(value[key]).strip()))
    return set(keys)


def _find_array_index(node: SchemaNode, array: list, selector: str, path_prefix: str) -> int:
    if selector.lstrip("-").isdigit():
        idx = int(selector)
        if 0 <= idx < len(array):
            return idx
    if node.item is not None and node.item.kind == "dictionary":
        for idx, item in enumerate(array):
            if not isinstance(item, dict):
                continue
            for key in IDENTITY_KEYS:
                if key in item and str(item[key]) == selector:
                    return idx
    raise ProjectError(f"cannot find array item {selector!r} at {path_prefix or '/'}")


def resolve(schema: ProjectSchema, data: dict, path: str | None) -> Location:
    segments = split_path(path)
    if not segments:
        return Location(schema.root, None, None, data, is_root=True)

    node = schema.root
    current = data
    parent = None
    slot = None
    is_item = False
    i = 0
    while i < len(segments):
        seg = segments[i]
        prefix = "/".join(segments[:i])
        if node.kind == "dictionary":
            if current is None or not isinstance(current, dict):
                raise ProjectError(f"parent is not present at {prefix or '/'}; add the parent first")
            child = node.child_by_key(seg)
            if child is None:
                allowed = ", ".join(c.key for c in node.children if c.key)
                raise ProjectError(f"unknown field {seg!r} at {prefix or '/'}; allowed: {allowed}")
            parent, slot = current, seg
            current = current.get(seg)
            node = child
            i += 1
            is_item = False
            if i == len(segments):
                value = current if current is not None else _MISSING
                return Location(node, parent, slot, value, is_item=False)
            if current is None:
                raise ProjectError(f"parent is not present at {'/'.join(segments[:i])}; add the parent first")
            continue
        if node.kind == "array":
            if current is None or not isinstance(current, list):
                raise ProjectError(f"parent is not present at {prefix or '/'}; add the parent first")
            if i >= len(segments):
                raise ProjectError(f"missing array selector at {prefix or '/'}")
            idx = _find_array_index(node, current, seg, prefix)
            parent, slot = current, idx
            current = current[idx]
            node = node.item  # type: ignore[assignment]
            i += 1
            is_item = True
            if i == len(segments):
                return Location(node, parent, slot, current, is_item=True)
            if node.kind == "value":
                raise ProjectError(f"cannot descend into value at {'/'.join(segments[:i])}")
            continue
        raise ProjectError(f"cannot descend into value at {prefix or '/'}")
    return Location(node, parent, slot, current, is_item=is_item)


_MISSING = object()


def _ensure_unique(array: list, item_node: SchemaNode, path: str) -> None:
    if item_node.kind != "dictionary":
        return
    seen: dict[tuple[str, str], int] = {}
    for idx, item in enumerate(array):
        for key, value in _identity_keys(item):
            marker = (key, value)
            if marker in seen:
                raise ProjectError(
                    f"{path or '/'}: duplicate {key} {value!r} at items {seen[marker]} and {idx}"
                )
            seen[marker] = idx


def assign_missing_ids(node: SchemaNode, value, where: str = "") -> None:
    """Assign a new lowercase ULID to every identified dictionary that omits an id.

    Traversal is iterative so deep trees do not depend on the Python call stack.
    """
    stack = [(node, value, where)]
    while stack:
        current, current_value, current_path = stack.pop()
        if current.kind == "dictionary" and isinstance(current_value, dict):
            if is_identified(current) and "id" not in current_value:
                current_value["id"] = new_ulid()
            for child in reversed(current.children):
                if child.key in current_value and current_value[child.key] is not None:
                    child_path = (
                        f"{current_path}.{child.key}" if current_path else (child.key or "")
                    )
                    stack.append((child, current_value[child.key], child_path))
        elif current.kind == "array" and isinstance(current_value, list) and current.item is not None:
            if current.item.kind == "value":
                continue
            for i in range(len(current_value) - 1, -1, -1):
                item_path = (
                    f"{current_path}[{i}]" if current_path else f"[{i}]"
                )
                stack.append((current.item, current_value[i], item_path))


def add_element(schema: ProjectSchema, data: dict, path: str, payload, replace: bool = False) -> dict:
    loc = resolve(schema, data, path)
    if loc.is_root or loc.parent is None:
        raise ProjectError("add needs a field path below the project root")
    where = path.strip("/")
    if loc.node.kind == "array":
        if isinstance(loc.parent, list):
            raise ProjectError(f"{where}: cannot add to an existing array item; use update or a nested field")
        if loc.value is _MISSING or loc.value is None:
            arr = []
            existed = False
        elif isinstance(loc.value, list):
            arr = loc.value
            existed = True
        else:
            raise ProjectError(f"{where}: existing value is not an array")
        item_node = loc.node.item
        if item_node is None:
            raise ProjectError(f"{where}: array has no item shape")
        item_payload = copy.deepcopy(payload)
        assign_missing_ids(item_node, item_payload, where)
        validate_value(item_node, item_payload, where)
        _ensure_unique(arr + [item_payload], item_node, where)
        if not existed:
            loc.parent[loc.slot] = arr  # type: ignore[index]
        arr.append(item_payload)
        return {"action": "add", "path": where, "nodeKind": "array", "value": item_payload}

    if loc.node.kind == "dictionary":
        if loc.value is not _MISSING and not replace:
            raise ProjectError(f"{where}: element already exists; use update")
        existing_id = None
        if loc.value is not _MISSING and isinstance(loc.value, dict) and is_identified(loc.node):
            existing_id = loc.value.get("id")
            if isinstance(payload, dict) and existing_id is not None and "id" in payload and payload["id"] != existing_id:
                raise ProjectError(
                    f"{where}: cannot change id from {existing_id!r} to {payload['id']!r}"
                )
        dict_payload = copy.deepcopy(payload)
        if existing_id is not None and isinstance(dict_payload, dict) and "id" not in dict_payload:
            dict_payload["id"] = existing_id
        assign_missing_ids(loc.node, dict_payload, where)
        validate_value(loc.node, dict_payload, where)
        loc.parent[loc.slot] = dict_payload  # type: ignore[index]
        return {"action": "add", "path": where, "nodeKind": "dictionary", "value": dict_payload}

    if loc.value is not _MISSING and not replace:
        raise ProjectError(f"{where}: value already exists; use update")
    validate_value(loc.node, payload, where)
    loc.parent[loc.slot] = payload  # type: ignore[index]
    return {"action": "add", "path": where, "nodeKind": "value", "value": payload}


def _deep_merge(base: dict, patch: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def update_element(schema: ProjectSchema, data: dict, path: str, payload, replace: bool = False) -> dict:
    loc = resolve(schema, data, path)
    if loc.is_root or loc.parent is None:
        raise ProjectError("update needs a field or array-item path")
    if loc.value is _MISSING:
        raise ProjectError(f"{path.strip('/')}: element does not exist; use add")
    where = path.strip("/")
    if loc.node.kind == "dictionary":
        if not isinstance(payload, dict):
            raise ProjectError(f"{where}: update payload must be a JSON object")
        if is_identified(loc.node) and isinstance(loc.value, dict):
            existing_id = loc.value.get("id")
            if existing_id is not None and "id" in payload and payload["id"] != existing_id:
                raise ProjectError(
                    f"{where}: cannot change id from {existing_id!r} to {payload['id']!r}"
                )
            if replace:
                new_value = copy.deepcopy(payload)
                if existing_id is not None and "id" not in new_value:
                    new_value["id"] = existing_id
            else:
                new_value = _deep_merge(loc.value, payload)
                if existing_id is not None:
                    new_value["id"] = existing_id
        else:
            new_value = payload if replace else _deep_merge(loc.value, payload)  # type: ignore[arg-type]
            new_value = copy.deepcopy(new_value) if replace else new_value
        assign_missing_ids(loc.node, new_value, where)
        validate_value(loc.node, new_value, where)
        loc.parent[loc.slot] = new_value  # type: ignore[index]
    elif loc.node.kind == "array":
        if not isinstance(payload, list):
            raise ProjectError(f"{where}: update payload for an array must be a JSON array")
        new_value = copy.deepcopy(payload)
        assign_missing_ids(loc.node, new_value, where)
        validate_value(loc.node, new_value, where)
        loc.parent[loc.slot] = new_value  # type: ignore[index]
    else:
        validate_value(loc.node, payload, where)
        new_value = payload
        loc.parent[loc.slot] = new_value  # type: ignore[index]

    if isinstance(loc.parent, list) and loc.node.kind == "dictionary":
        _ensure_unique(loc.parent, loc.node, where.rsplit("/", 1)[0])
    elif isinstance(loc.parent, dict) and loc.node.kind == "array" and loc.node.item is not None:
        _ensure_unique(new_value, loc.node.item, where)
    return {"action": "update", "path": where, "nodeKind": loc.node.kind, "value": new_value}


def remove_element(schema: ProjectSchema, data: dict, path: str) -> dict:
    loc = resolve(schema, data, path)
    if loc.is_root or loc.parent is None or loc.slot is None:
        raise ProjectError("remove needs a field or array-item path")
    if loc.value is _MISSING:
        raise ProjectError(f"{path.strip('/')}: element does not exist")
    if isinstance(loc.parent, list):
        removed = loc.parent.pop(loc.slot)  # type: ignore[arg-type]
    else:
        removed = loc.parent.pop(loc.slot)  # type: ignore[arg-type]
    return {"action": "remove", "path": path.strip("/"), "nodeKind": loc.node.kind, "removed": removed}


def _looks_like_ulid(value) -> bool:
    if not isinstance(value, str) or len(value) != 26:
        return False
    alphabet = "0123456789abcdefghjkmnpqrstvwxyz"
    return all(ch.lower() in alphabet for ch in value)


def _hierarchy_id(raw, where: str, section: str) -> str:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise ProjectError(f"{section}: missing id at {where}")
    try:
        return validate_ulid(raw, where=where)
    except IdError as exc:
        raise ProjectError(f"{section}: {exc}") from exc


def _collect_identifier_values(data: dict) -> set[str]:
    ids: set[str] = set()
    stack = [data]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            ident = current.get("id")
            if isinstance(ident, str) and ident:
                ids.add(ident)
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return ids


def _known_owned_data_ids(data: dict) -> set[str]:
    ids: set[str] = set()
    data_section = data.get("data")
    if not isinstance(data_section, dict):
        return ids
    for collection in ("entities", "stores"):
        items = data_section.get(collection)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict):
                ident = item.get("id")
                if isinstance(ident, str) and is_ulid(ident):
                    ids.add(ident)
    return ids


def inspect_hierarchy(data: dict) -> dict:
    """Validate module and element hierarchies and return scale statistics.

    Traverses iteratively so very deep trees do not hit the Python call stack limit.
    """
    module_ids: dict[str, int] = {}
    deps: list[tuple[str, str]] = []
    module_count = 0
    module_depth = 0
    known_data_ids = _known_owned_data_ids(data)
    modules = data.get("modules")
    if modules is not None and not isinstance(modules, list):
        raise ProjectError("modules: expected a JSON array")
    stack = [
        (m, 1, f"modules[{i}]")
        for i, m in reversed(list(enumerate(modules or [])))
    ]
    while stack:
        item, depth, path = stack.pop()
        if not isinstance(item, dict):
            continue
        module_count += 1
        module_depth = max(module_depth, depth)
        ident = _hierarchy_id(item.get("id"), f"{path}.id", "modules")
        if ident in module_ids:
            raise ProjectError(f"modules: duplicate module id {ident!r}")
        module_ids[ident] = depth
        depends_on = item.get("dependsOn") or []
        if not isinstance(depends_on, list):
            raise ProjectError(f"modules: {ident!r} dependsOn must be an array")
        for dep in depends_on:
            if not isinstance(dep, str) or not dep.strip():
                raise ProjectError(f"modules: {ident!r} has invalid dependsOn target {dep!r}")
            try:
                target = validate_ulid(dep, where=f"{path}.dependsOn")
            except IdError as exc:
                raise ProjectError(f"modules: {exc}") from exc
            deps.append((ident, target))
        owned_data = item.get("ownedData") or []
        if not isinstance(owned_data, list):
            raise ProjectError(f"modules: {ident!r} ownedData must be an array")
        for ref in owned_data:
            if not isinstance(ref, str) or not ref.strip():
                raise ProjectError(f"modules: {ident!r} has invalid ownedData reference {ref!r}")
            if is_ulid(ref):
                if ref not in known_data_ids:
                    raise ProjectError(f"modules: {ident!r} owns unknown data {ref!r}")
            elif _looks_like_ulid(ref):
                raise ProjectError(f"modules: {ident!r} has invalid ownedData ULID {ref!r}")
        submodules = item.get("submodules") or []
        if not isinstance(submodules, list):
            raise ProjectError(f"modules: {ident!r} submodules must be an array")
        for j in range(len(submodules) - 1, -1, -1):
            stack.append((submodules[j], depth + 1, f"{path}.submodules[{j}]"))

    for source, target in deps:
        if target not in module_ids:
            raise ProjectError(f"modules: {source!r} depends on unknown module {target!r}")
    # Kahn cycle check on the module dependency graph.
    if module_ids:
        outgoing = {mid: set() for mid in module_ids}
        for source, target in deps:
            if source in module_ids and target in module_ids:
                outgoing[source].add(target)
        indegree = {mid: 0 for mid in module_ids}
        for targets in outgoing.values():
            for target in targets:
                indegree[target] += 1
        queue = [mid for mid, deg in indegree.items() if deg == 0]
        processed = 0
        while queue:
            mid = queue.pop()
            processed += 1
            for target in outgoing[mid]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if processed != len(module_ids):
            raise ProjectError("modules: dependency cycle detected")

    element_ids: set[str] = set()
    element_count = 0
    element_depth = 0
    element_refs: list[tuple[str, object]] = []
    elements = data.get("elements")
    if elements is not None and not isinstance(elements, list):
        raise ProjectError("elements: expected a JSON array")
    stack = [
        (e, 1, f"elements[{i}]")
        for i, e in reversed(list(enumerate(elements or [])))
    ]
    while stack:
        item, depth, path = stack.pop()
        if not isinstance(item, dict):
            continue
        element_count += 1
        element_depth = max(element_depth, depth)
        ident = _hierarchy_id(item.get("id"), f"{path}.id", "elements")
        if ident in element_ids:
            raise ProjectError(f"elements: duplicate element id {ident!r}")
        element_ids.add(ident)
        references = item.get("references") or []
        if not isinstance(references, list):
            raise ProjectError(f"elements: {ident!r} references must be an array")
        for ref in references:
            if not isinstance(ref, str) or not ref.strip():
                raise ProjectError(f"elements: {ident!r} has invalid reference {ref!r}")
            element_refs.append((ident, ref))
        children = item.get("children") or []
        if not isinstance(children, list):
            raise ProjectError(f"elements: {ident!r} children must be an array")
        for j in range(len(children) - 1, -1, -1):
            stack.append((children[j], depth + 1, f"{path}.children[{j}]"))

    known_ids = _collect_identifier_values(data)
    for source, ref in element_refs:
        if is_ulid(ref):
            if ref not in known_ids:
                raise ProjectError(f"elements: {source!r} has unknown reference {ref!r}")
        elif _looks_like_ulid(ref):
            raise ProjectError(f"elements: {source!r} has invalid reference ULID {ref!r}")
    return {
        "modules": module_count,
        "maxModuleDepth": module_depth,
        "elements": element_count,
        "maxElementDepth": element_depth,
        "moduleDependencies": len(deps),
    }

def _summary_value(value, limit: int = 120) -> str:
    if isinstance(value, str):
        text = " ".join(value.split())
        return text if len(text) <= limit else text[: limit - 3] + "..."
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def _item_summary(item, index: int, include_values: bool = False) -> dict:
    out: dict = {"index": index}
    if isinstance(item, dict):
        for key in ("id", "name", "title", "term", "question"):
            if key in item and item[key] is not None:
                out[key] = item[key]
        for key in ("title", "name", "description", "summary", "definition"):
            if key in item and item[key]:
                out["preview"] = _summary_value(item[key])
                break
        # Full resource values duplicate the summary fields; omit them unless asked.
        if include_values:
            out["value"] = item
    else:
        out["value"] = item
        out["preview"] = _summary_value(item)
    return out


def list_elements(
    schema: ProjectSchema,
    data: dict,
    path: str | None = None,
    offset: int = 0,
    limit: int | None = None,
    include_values: bool = False,
) -> dict:
    if offset < 0:
        raise ProjectError("--offset must be zero or greater")
    if limit is not None and limit < 1:
        raise ProjectError("--limit must be at least 1")
    loc = resolve(schema, data, path or "")
    where = (path or "").strip("/")
    if loc.is_root:
        children = []
        for child in schema.root.children:
            value = data.get(child.key, _MISSING) if child.key else _MISSING
            entry = {
                "key": child.key,
                "path": child.key,
                "label": child.label,
                "nodeKind": child.kind,
                "present": value is not _MISSING and value is not None,
            }
            if value is not _MISSING and value is not None:
                if child.kind == "array":
                    entry["count"] = len(value)
                elif child.kind == "dictionary":
                    entry["preview"] = _summary_value(
                        value.get("description") or value.get("summary") or value.get("name") or ""
                    )
                else:
                    entry["value"] = value
            children.append(entry)
        return {
            "path": "",
            "nodeKind": "dictionary",
            "label": loc.node.label,
            "children": children,
        }

    if loc.node.kind == "array":
        if loc.value is _MISSING or loc.value is None:
            arr = []
        else:
            arr = loc.value
        total = len(arr)
        start = max(0, offset)
        end = total if limit is None else min(total, start + max(0, limit))
        selected = arr[start:end] if start < total else []
        return {
            "path": where,
            "nodeKind": "array",
            "label": loc.node.label,
            "count": total,
            "offset": start,
            "limit": limit,
            "returned": len(selected),
            "items": [
                _item_summary(item, start + i, include_values=include_values)
                for i, item in enumerate(selected)
            ],
        }

    if loc.node.kind == "dictionary":
        value = loc.value if isinstance(loc.value, dict) else {}
        fields = []
        for child in loc.node.children:
            present = child.key in value and value.get(child.key) is not None
            entry = {
                "key": child.key,
                "path": f"{where}/{child.key}" if where else child.key,
                "label": child.label,
                "nodeKind": child.kind,
                "present": present,
            }
            if present:
                if child.kind == "array":
                    entry["count"] = len(value[child.key])
                else:
                    entry["value"] = value[child.key]
            fields.append(entry)
        return {
            "path": where,
            "nodeKind": "dictionary",
            "label": loc.node.label,
            "fields": fields,
        }

    return {
        "path": where,
        "nodeKind": "value",
        "label": loc.node.label,
        "value": None if loc.value is _MISSING else loc.value,
    }


def _read_config(project_dir: Path) -> dict:
    path = project_dir / PROJECT_FILE
    if not path.exists():
        raise ProjectError(f"{project_dir} is not a project directory: missing {PROJECT_FILE}")
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ProjectError(f"cannot read {path}: {exc}") from exc
    for key in ("name", "slug", "baseIri", "projectIri", "rdfFile", "designDir"):
        if key not in config:
            raise ProjectError(f"{path} is missing required key {key!r}")
    storage = config.get("storage", "single")
    if storage not in ("single", "sharded"):
        raise ProjectError(f"{path} has invalid storage mode {storage!r}")
    for key in ("rdfFile", "designDir", "shardDir", "template", "templateSet"):
        if key not in config:
            continue
        raw = config[key]
        if not isinstance(raw, str) or not raw.strip():
            raise ProjectError(f"{path}: {key} must be a non-empty relative path")
        rel = Path(raw)
        if rel.is_absolute() or not rel.parts or ".." in rel.parts:
            raise ProjectError(f"{path}: {key} must stay inside the project directory")
    for key in ("strictTemplates", "strict"):
        if key in config and not isinstance(config[key], bool):
            raise ProjectError(f"{path}: {key} must be a boolean")
    return config


def resolve_project_dir(project: str | None) -> Path:
    return Path(project or ".").resolve()


def load_project(project: str | None, schema: ProjectSchema | None = None) -> tuple[Path, dict, ProjectSchema, Graph, dict]:
    project_dir = resolve_project_dir(project)
    config = _read_config(project_dir)
    schema = schema or load_scheme()
    try:
        if config.get("storage", "single") == "sharded":
            graph = read_sharded_graph(project_dir, config)
        else:
            rdf_path = project_dir / config["rdfFile"]
            if not rdf_path.exists():
                raise ProjectError(f"missing RDF instance file {rdf_path}")
            graph = parse_turtle(rdf_path)
    except StorageError as exc:
        raise ProjectError(str(exc)) from exc
    data = graph_to_json(graph, schema.root, URIRef(config["projectIri"]))
    return project_dir, config, schema, graph, data


def _write_project_graph(project_dir: Path, config: dict, schema: ProjectSchema, graph: Graph) -> None:
    if config.get("storage", "single") == "sharded":
        try:
            write_sharded_graph(
                project_dir, config, graph, schema, URIRef(config["projectIri"])
            )
        except StorageError as exc:
            raise ProjectError(str(exc)) from exc
        return
    rdf_path = project_dir / config["rdfFile"]
    with project_lock(project_dir):
        atomic_write_text(rdf_path, serialize_turtle(graph))


_PRESERVED_PROVENANCE_PREDICATES = frozenset(
    {
        URIRef("http://www.w3.org/ns/prov#wasGeneratedBy"),
        URIRef("http://www.w3.org/ns/prov#wasDerivedFrom"),
        URIRef("https://schema.example.org/se/llm#extractedFrom"),
        URIRef("https://schema.example.org/se/llm#derivedFromAnalysis"),
        URIRef("https://schema.example.org/se/llm#derivedFromRequirementInput"),
        URIRef("https://schema.example.org/se/llm#hasDerivedRequirement"),
        URIRef("https://schema.example.org/se/llm#appliesToProject"),
        URIRef("https://schema.example.org/se/llm#appliesToPart"),
        URIRef("https://schema.example.org/se/llm#matchedTerm"),
        URIRef("https://schema.example.org/se/llm#associationScore"),
        URIRef("https://schema.example.org/se/llm#associationRank"),
        URIRef("https://schema.example.org/se/llm#matchStatus"),
        URIRef("https://schema.example.org/se/llm#associationMode"),
    }
)


def _existing_project_graph(project_dir: Path, config: dict):
    try:
        if config.get("storage", "single") == "sharded":
            return read_sharded_graph(project_dir, config)
        rdf_path = project_dir / config["rdfFile"]
        if rdf_path.exists():
            return parse_turtle(rdf_path)
    except (StorageError, Exception):
        return None
    return None


def save_project_data(project_dir: Path, config: dict, schema: ProjectSchema, data: dict) -> None:
    with project_lock(project_dir):
        _save_project_data_unlocked(project_dir, config, schema, data)


def _save_project_data_unlocked(project_dir: Path, config: dict, schema: ProjectSchema, data: dict) -> None:
    graph = json_to_graph(data, schema.root, URIRef(config["projectIri"]), config["baseIri"])
    # Keep stored candidate provenance links on resources that still exist.
    old_graph = _existing_project_graph(project_dir, config)
    if old_graph is not None:
        new_subjects = set(graph.subjects())
        old_subjects = set(old_graph.subjects())
        for subject, predicate, obj in old_graph:
            if predicate not in _PRESERVED_PROVENANCE_PREDICATES:
                continue
            if subject not in new_subjects:
                continue
            if isinstance(obj, URIRef) and obj in old_subjects and obj not in new_subjects:
                continue
            graph.add((subject, predicate, obj))
        # Keep search-mode association proposals attached to the project resource.
        project_iri = URIRef(config["projectIri"])
        has_candidate = URIRef("https://schema.example.org/se/llm#hasCandidate")
        for candidate in old_graph.objects(project_iri, has_candidate):
            if not isinstance(candidate, URIRef):
                continue
            graph.add((project_iri, has_candidate, candidate))
            queue = [candidate]
            seen_nodes: set = set()
            while queue:
                node = queue.pop()
                if node in seen_nodes:
                    continue
                seen_nodes.add(node)
                for triple in old_graph.triples((node, None, None)):
                    graph.add(triple)
                    obj = triple[2]
                    if isinstance(obj, (URIRef, BNode)) and obj in old_subjects and obj not in seen_nodes:
                        queue.append(obj)
    _write_project_graph(project_dir, config, schema, graph)


def init_project(directory: str, name: str | None = None, slug: str | None = None, label: str | None = None) -> dict:
    schema = load_scheme()
    project_dir = Path(directory).resolve()
    if project_dir.exists():
        existing = list(project_dir.iterdir())
        if existing:
            raise ProjectError(f"{project_dir} already exists and is not empty")
    else:
        project_dir.mkdir(parents=True)
    name = (name or project_dir.name or "Project").strip()
    slug = slugify(slug or name)
    base_iri = f"https://schema.example.org/projects/{slug}#"
    config = {
        "formatVersion": 1,
        "name": name,
        "slug": slug,
        "baseIri": base_iri,
        "projectIri": base_iri + "project",
        "rdfFile": RDF_FILE,
        "designDir": DESIGN_DIR,
        "storage": "single",
    }
    data = {
        "project": {
            "name": name,
            "label": label or name,
        }
    }
    validate_value(schema.root, data, "project", require_required=True)
    (project_dir / DESIGN_DIR).mkdir(exist_ok=True)
    atomic_write_text(project_dir / PROJECT_FILE, json.dumps(config, indent=2) + "\n")
    save_project_data(project_dir, config, schema, data)
    return {
        "action": "init",
        "projectDir": str(project_dir),
        "config": config,
        "rdfFile": config["rdfFile"],
        "designDir": config["designDir"],
        "data": data,
    }


def _write_config(project_dir: Path, config: dict) -> None:
    path = project_dir / PROJECT_FILE
    atomic_write_text(path, json.dumps(config, indent=2) + "\n")


def enable_sharding(project: str | None = None) -> dict:
    """Convert a single-file project to section-sharded RDF storage."""
    project_dir = resolve_project_dir(project)
    config = _read_config(project_dir)
    if config.get("storage", "single") == "sharded":
        raise ProjectError("project already uses sharded storage")
    schema = load_scheme()
    rdf_path = project_dir / config["rdfFile"]
    if not rdf_path.exists():
        raise ProjectError(f"missing RDF instance file {rdf_path}")
    graph = parse_turtle(rdf_path)
    project_iri = URIRef(config["projectIri"])
    data = graph_to_json(graph, schema.root, project_iri)
    validate_value(schema.root, data, "project", require_required=True)
    inspect_hierarchy(data)
    new_config = dict(config)
    new_config["storage"] = "sharded"
    new_config["shardDir"] = "shards"
    try:
        report = write_sharded_graph(project_dir, new_config, graph, schema, project_iri)
    except StorageError as exc:
        raise ProjectError(str(exc)) from exc
    _write_config(project_dir, new_config)
    rdf_path.unlink()
    return {
        "action": "shard",
        "ok": True,
        "projectDir": str(project_dir),
        "storage": "sharded",
        **report,
    }


def disable_sharding(project: str | None = None) -> dict:
    """Convert a section-sharded project back to one instances.ttl file."""
    project_dir = resolve_project_dir(project)
    config = _read_config(project_dir)
    if config.get("storage", "single") != "sharded":
        raise ProjectError("project does not use sharded storage")
    schema = load_scheme()
    try:
        graph = read_sharded_graph(project_dir, config)
        shard_dir = safe_shard_dir(project_dir, config)
    except StorageError as exc:
        raise ProjectError(str(exc)) from exc
    project_iri = URIRef(config["projectIri"])
    data = graph_to_json(graph, schema.root, project_iri)
    validate_value(schema.root, data, "project", require_required=True)
    inspect_hierarchy(data)
    rdf_path = project_dir / config["rdfFile"]
    with project_lock(project_dir):
        atomic_write_text(rdf_path, serialize_turtle(graph))
    new_config = dict(config)
    new_config["storage"] = "single"
    new_config.pop("shardDir", None)
    _write_config(project_dir, new_config)
    if shard_dir.exists() and shard_dir.resolve().is_relative_to(project_dir.resolve()):
        shutil.rmtree(shard_dir, ignore_errors=True)
    return {
        "action": "unshard",
        "ok": True,
        "projectDir": str(project_dir),
        "storage": "single",
        "rdfFile": str(rdf_path),
    }



def _walk_identified_items(schema: ProjectSchema, data: dict) -> list[tuple[SchemaNode, str, dict]]:
    items: list[tuple[SchemaNode, str, dict]] = []
    stack = [(schema.root, data, "project")]
    while stack:
        node, value, path = stack.pop()
        if node.kind == "dictionary" and isinstance(value, dict):
            if is_identified(node):
                items.append((node, path, value))
            for child in reversed(node.children):
                if child.key in value and value[child.key] is not None:
                    stack.append((child, value[child.key], f"{path}.{child.key}"))
        elif node.kind == "array" and isinstance(value, list) and node.item is not None:
            for i in range(len(value) - 1, -1, -1):
                stack.append((node.item, value[i], f"{path}[{i}]"))
    return items


def _graph_first(graph: Graph, subject, predicate):
    values = sorted(
        graph.objects(subject, predicate),
        key=lambda x: (not isinstance(x, URIRef), str(x)),
    )
    return values[0] if values else None


def _collect_list_iris(graph: Graph, schema: ProjectSchema, data: dict, project_iri) -> list[tuple[str, object]]:
    """Collect RDF list head IRIs in schema/data order so migration can preserve them."""
    result: list[tuple[str, object]] = []
    stack: list[tuple] = [(schema.root, data, project_iri, "project")]
    while stack:
        node, value, iri, path = stack.pop()
        if node.kind == "dictionary" and isinstance(value, dict):
            tasks = []
            for child in node.children:
                if child.key not in value or value[child.key] is None:
                    continue
                if child.kind == "value" or child.rdf_property is None:
                    continue
                if child.kind == "dictionary":
                    target = _graph_first(graph, iri, child.rdf_property)
                    if target is not None:
                        tasks.append(
                            (child, value[child.key], target, f"{path}.{child.key}")
                        )
                elif child.kind == "array":
                    head = _graph_first(graph, iri, child.rdf_property)
                    if head is None:
                        continue
                    result.append((f"{path}.{child.key}", head))
                    entries = value[child.key]
                    if child.item is None or child.item.kind == "value" or not isinstance(entries, list):
                        continue
                    nested_tasks = []
                    cur = head
                    idx = 0
                    while cur is not None and cur != RDF.nil and idx < len(entries):
                        first = _graph_first(graph, cur, RDF.first)
                        if first is None:
                            break
                        if isinstance(first, (URIRef, BNode)):
                            nested_tasks.append(
                                (
                                    child.item,
                                    entries[idx],
                                    first,
                                    f"{path}.{child.key}[{idx}]",
                                )
                            )
                        cur = _graph_first(graph, cur, RDF.rest)
                        idx += 1
                    tasks.extend(nested_tasks)
            for task in reversed(tasks):
                stack.append(task)
        elif node.kind == "array" and node.item is not None and isinstance(value, list) and node.item.kind != "value":
            icons = [(node.item, item, iri, f"{path}[{i}]") for i, item in enumerate(value)]
            for task in reversed(icons):
                stack.append(task)
    return result


def _preserve_list_iris(old_graph: Graph, new_graph: Graph, old_lists: list, new_lists: list) -> Graph:
    if len(old_lists) != len(new_lists):
        raise ProjectError("migration: cannot align RDF list helper nodes")
    mapping: dict[object, object] = {}
    for (old_path, old_head), (new_path, new_head) in zip(old_lists, new_lists):
        if old_path != new_path:
            raise ProjectError(
                f"migration: RDF list path mismatch at {old_path!r} and {new_path!r}"
            )
        old_node, new_node = old_head, new_head
        while old_node is not None and new_node is not None and old_node != RDF.nil and new_node != RDF.nil:
            mapping[new_node] = old_node
            old_node = _graph_first(old_graph, old_node, RDF.rest)
            new_node = _graph_first(new_graph, new_node, RDF.rest)
        if (old_node == RDF.nil) != (new_node == RDF.nil):
            raise ProjectError(f"migration: RDF list length mismatch at {old_path!r}")
    if not mapping:
        return new_graph
    renamed = Graph()
    for prefix, namespace in new_graph.namespaces():
        renamed.bind(prefix, namespace)
    for subject, predicate, obj in new_graph:
        renamed.add(
            (
                mapping.get(subject, subject),
                predicate,
                mapping.get(obj, obj),
            )
        )
    return renamed


def migrate_project(project: str | None = None) -> dict:
    """Replace old readable instance IDs with lowercase ULIDs and rewrite references."""
    project_dir = resolve_project_dir(project)
    config = _read_config(project_dir)
    schema = load_scheme()
    try:
        if config.get("storage", "single") == "sharded":
            graph = read_sharded_graph(project_dir, config)
        else:
            rdf_path = project_dir / config["rdfFile"]
            if not rdf_path.exists():
                raise ProjectError(f"missing RDF instance file {rdf_path}")
            graph = parse_turtle(rdf_path)
    except StorageError as exc:
        raise ProjectError(str(exc)) from exc
    project_iri = URIRef(config["projectIri"])
    data = graph_to_json(graph, schema.root, project_iri)
    old_data = copy.deepcopy(data)
    old_lists = _collect_list_iris(graph, schema, old_data, project_iri)
    items = _walk_identified_items(schema, data)

    mapping: dict[str, str] = {}
    lookup_all: dict[str, str] = {}
    lookup_modules: dict[str, str] = {}
    lookup_data: dict[str, str] = {}
    used = set()
    for _, _, obj in items:
        raw = obj.get("id")
        if isinstance(raw, str) and is_ulid(raw):
            used.add(raw)
    seen: dict[str, str] = {}
    generated = 0
    missing_locations: list[tuple[SchemaNode, str, dict]] = []
    for node, path, obj in items:
        raw = obj.get("id")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            missing_locations.append((node, path, obj))
            continue
        if not isinstance(raw, str):
            raise ProjectError(f"migration: {path}.id must be a string, got {raw!r}")
        if raw in seen:
            raise ProjectError(
                f"migration: duplicate id {raw!r} at {seen[raw]} and {path}; cannot map one old id twice"
            )
        seen[raw] = path
        if is_ulid(raw):
            new_id = raw
        else:
            new_id = new_ulid()
            while new_id in used:
                new_id = new_ulid()
            mapping[raw] = new_id
        used.add(new_id)
        lookup_all[raw] = new_id
        if node.local == "ModuleItem":
            lookup_modules[raw] = new_id
        if node.local in ("EntityItem", "StoreItem"):
            lookup_data[raw] = new_id
        obj["id"] = new_id

    for node, path, obj in missing_locations:
        new_id = new_ulid()
        while new_id in used:
            new_id = new_ulid()
        used.add(new_id)
        obj["id"] = new_id
        generated += 1

    references_updated = 0
    for node, path, obj in items:
        for field, lookup in (
            ("dependsOn", lookup_modules),
            ("ownedData", lookup_data),
            ("references", lookup_all),
        ):
            if field not in obj or obj[field] is None:
                continue
            values = obj[field]
            if not isinstance(values, list):
                raise ProjectError(f"migration: {path}.{field} must be an array")
            rewritten = []
            for value in values:
                if not isinstance(value, str) or not value.strip():
                    raise ProjectError(
                        f"migration: {path}.{field} has invalid reference {value!r}"
                    )
                if value not in lookup:
                    raise ProjectError(
                        f"migration: {path}.{field} reference target {value!r} has no mapping"
                    )
                target = lookup[value]
                if target != value:
                    references_updated += 1
                rewritten.append(target)
            obj[field] = rewritten

    if mapping or generated or references_updated:
        validate_value(schema.root, data, "project", require_required=True)
        inspect_hierarchy(data)
        new_graph = json_to_graph(data, schema.root, project_iri, config["baseIri"])
        new_lists = _collect_list_iris(new_graph, schema, data, project_iri)
        new_graph = _preserve_list_iris(graph, new_graph, old_lists, new_lists)
        _write_project_graph(project_dir, config, schema, new_graph)
    rdf_path = project_dir / config["rdfFile"]
    return {
        "action": "migrate",
        "ok": True,
        "projectDir": str(project_dir),
        "storage": config.get("storage", "single"),
        "rdfFile": str(rdf_path) if config.get("storage", "single") != "sharded" else None,
        "mappings": mapping,
        "mapped": len(mapping),
        "generatedIds": generated,
        "referencesUpdated": references_updated,
    }
