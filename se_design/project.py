"""Project directory management and schema-aware JSON tree operations."""
from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from rdflib import Graph, URIRef

from .rdfjson import graph_to_json, json_to_graph, parse_turtle, serialize_turtle
from .schema import ProjectSchema, SchemaError, SchemaNode, load_scheme, validate_value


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
            loc.parent[loc.slot] = arr  # type: ignore[index]
        elif isinstance(loc.value, list):
            arr = loc.value
        else:
            raise ProjectError(f"{where}: existing value is not an array")
        item_node = loc.node.item
        if item_node is None:
            raise ProjectError(f"{where}: array has no item shape")
        validate_value(item_node, payload, where)
        arr.append(copy.deepcopy(payload))
        try:
            _ensure_unique(arr, item_node, where)
        except ProjectError:
            arr.pop()
            raise
        return {"action": "add", "path": where, "nodeKind": "array", "value": payload}

    if loc.node.kind == "dictionary":
        if loc.value is not _MISSING and not replace:
            raise ProjectError(f"{where}: element already exists; use update")
        validate_value(loc.node, payload, where)
        loc.parent[loc.slot] = copy.deepcopy(payload)  # type: ignore[index]
        return {"action": "add", "path": where, "nodeKind": "dictionary", "value": payload}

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
        new_value = payload if replace else _deep_merge(loc.value, payload)  # type: ignore[arg-type]
        validate_value(loc.node, new_value, where)
        loc.parent[loc.slot] = new_value  # type: ignore[index]
    elif loc.node.kind == "array":
        if not isinstance(payload, list):
            raise ProjectError(f"{where}: update payload for an array must be a JSON array")
        validate_value(loc.node, payload, where)
        new_value = copy.deepcopy(payload)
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


def inspect_hierarchy(data: dict) -> dict:
    """Validate module and element hierarchies and return scale statistics.

    Traverses iteratively so very deep trees do not hit the Python call stack limit.
    """
    module_ids: dict[str, int] = {}
    deps: list[tuple[str, str]] = []
    module_count = 0
    module_depth = 0
    stack = [(m, 1, "modules") for m in reversed(data.get("modules") or [])]
    while stack:
        item, depth, path = stack.pop()
        if not isinstance(item, dict):
            continue
        module_count += 1
        module_depth = max(module_depth, depth)
        ident = str(item.get("id") or item.get("name") or "").strip()
        label = ident or f"{path}"
        if ident:
            if ident in module_ids:
                raise ProjectError(f"modules: duplicate module id {ident!r}")
            module_ids[ident] = depth
        for dep in item.get("dependsOn") or []:
            deps.append((label, str(dep)))
        submodules = item.get("submodules") or []
        for j in range(len(submodules) - 1, -1, -1):
            stack.append((submodules[j], depth + 1, f"{label}/submodules"))
    for source, target in deps:
        if target not in module_ids:
            raise ProjectError(f"modules: {source!r} depends on unknown module {target!r}")
    # Kahn cycle check on the module dependency graph.
    if module_ids:
        outgoing = {mid: set() for mid in module_ids}
        for source, target in deps:
            source_id = source if source in module_ids else None
            if source_id is not None and target in module_ids:
                outgoing[source_id].add(target)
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
    stack = [(e, 1) for e in reversed(data.get("elements") or [])]
    while stack:
        item, depth = stack.pop()
        if not isinstance(item, dict):
            continue
        element_count += 1
        element_depth = max(element_depth, depth)
        ident = str(item.get("id") or "").strip()
        if ident:
            if ident in element_ids:
                raise ProjectError(f"elements: duplicate element id {ident!r}")
            element_ids.add(ident)
        children = item.get("children") or []
        for j in range(len(children) - 1, -1, -1):
            stack.append((children[j], depth + 1))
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


def _item_summary(item, index: int) -> dict:
    out: dict = {"index": index}
    if isinstance(item, dict):
        for key in ("id", "name", "title", "term", "question"):
            if key in item and item[key] is not None:
                out[key] = item[key]
        for key in ("title", "name", "description", "summary", "definition"):
            if key in item and item[key]:
                out["preview"] = _summary_value(item[key])
                break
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
) -> dict:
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
            "items": [_item_summary(item, start + i) for i, item in enumerate(selected)],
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
    return config


def resolve_project_dir(project: str | None) -> Path:
    return Path(project or ".").resolve()


def load_project(project: str | None, schema: ProjectSchema | None = None) -> tuple[Path, dict, ProjectSchema, Graph, dict]:
    project_dir = resolve_project_dir(project)
    config = _read_config(project_dir)
    schema = schema or load_scheme()
    rdf_path = project_dir / config["rdfFile"]
    if not rdf_path.exists():
        raise ProjectError(f"missing RDF instance file {rdf_path}")
    graph = parse_turtle(rdf_path)
    data = graph_to_json(graph, schema.root, URIRef(config["projectIri"]))
    return project_dir, config, schema, graph, data


def save_project_data(project_dir: Path, config: dict, schema: ProjectSchema, data: dict) -> None:
    graph = json_to_graph(data, schema.root, URIRef(config["projectIri"]), config["baseIri"])
    rdf_path = project_dir / config["rdfFile"]
    tmp = rdf_path.with_suffix(rdf_path.suffix + ".tmp")
    tmp.write_text(serialize_turtle(graph), encoding="utf-8")
    os.replace(tmp, rdf_path)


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
    }
    data = {
        "project": {
            "name": name,
            "label": label or name,
        }
    }
    validate_value(schema.root, data, "project", require_required=True)
    (project_dir / DESIGN_DIR).mkdir(exist_ok=True)
    (project_dir / PROJECT_FILE).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    save_project_data(project_dir, config, schema, data)
    return {
        "action": "init",
        "projectDir": str(project_dir),
        "config": config,
        "rdfFile": config["rdfFile"],
        "designDir": config["designDir"],
        "data": data,
    }
