"""Optional section-sharded RDF storage for large projects.

The default project store is one ``instances.ttl`` file. Sharded storage keeps a
small project shard plus one RDF file for each populated top-level section, with
a manifest that records the section files and their top-level predicates.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from rdflib import BNode, Graph, URIRef

from .rdfjson import bind_prefixes, parse_turtle, serialize_turtle
from .schema import ProjectSchema

MANIFEST_FILE = "manifest.json"
PROJECT_SHARD = "project"
_SHARD_KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")


class StorageError(ValueError):
    """Raised for shard layout, manifest, or shard file errors."""


def safe_shard_dir(project_dir: Path, config: dict) -> Path:
    raw = config.get("shardDir") or "shards"
    path = Path(raw)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise StorageError(f"shardDir must be a relative path inside the project: {raw!r}")
    return project_dir / path


def _shard_file_name(key: str) -> str:
    if not _SHARD_KEY_RE.fullmatch(key):
        raise StorageError(f"invalid shard key {key!r}")
    return "project.ttl" if key == PROJECT_SHARD else f"{key}.ttl"


def section_predicates(schema: ProjectSchema) -> list[tuple[str, URIRef]]:
    result = []
    for child in schema.root.children:
        if child.key and child.key != "project" and child.rdf_property is not None:
            result.append((child.key, child.rdf_property))
    return result


def split_graph_into_shards(graph: Graph, project_iri: URIRef, schema: ProjectSchema) -> dict[str, Graph]:
    """Split one project graph into a project shard and per-section shards."""
    assigned: set[tuple] = set()
    shards: dict[str, Graph] = {}
    for key, predicate in section_predicates(schema):
        links = list(graph.triples((project_iri, predicate, None)))
        if not links:
            continue
        shard = Graph()
        bind_prefixes(shard)
        queue = []
        for link in links:
            if link not in shard:
                shard.add(link)
            assigned.add(link)
            obj = link[2]
            if isinstance(obj, (URIRef, BNode)) and obj != project_iri:
                queue.append(obj)
        visited = set()
        while queue:
            node = queue.pop()
            if node in visited or node == project_iri:
                continue
            visited.add(node)
            for triple in graph.triples((node, None, None)):
                if triple not in shard:
                    shard.add(triple)
                assigned.add(triple)
                obj = triple[2]
                if isinstance(obj, (URIRef, BNode)) and obj != project_iri and obj not in visited:
                    queue.append(obj)
        shards[key] = shard

    project_shard = Graph()
    bind_prefixes(project_shard)
    for triple in graph:
        if triple not in assigned:
            project_shard.add(triple)
    shards[PROJECT_SHARD] = project_shard
    return shards


def merge_shards(shards: dict[str, Graph]) -> Graph:
    merged = Graph()
    bind_prefixes(merged)
    for graph in shards.values():
        for triple in graph:
            merged.add(triple)
    return merged


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def manifest_path(project_dir: Path, config: dict) -> Path:
    return safe_shard_dir(project_dir, config) / MANIFEST_FILE


def read_manifest(project_dir: Path, config: dict) -> dict:
    path = manifest_path(project_dir, config)
    if not path.is_file():
        raise StorageError(f"missing sharded storage manifest {path}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise StorageError(f"cannot read sharded storage manifest {path}: {exc}") from exc
    if not isinstance(manifest, dict) or not isinstance(manifest.get("sections"), dict):
        raise StorageError(f"invalid sharded storage manifest {path}")
    return manifest


def write_sharded_graph(
    project_dir: Path,
    config: dict,
    graph: Graph,
    schema: ProjectSchema,
    project_iri: URIRef,
) -> dict:
    """Write a project graph as section shards. Only changed files are replaced."""
    shard_dir = safe_shard_dir(project_dir, config)
    shard_dir.mkdir(parents=True, exist_ok=True)
    shards = split_graph_into_shards(graph, project_iri, schema)
    expected_files = {_shard_file_name(key) for key in shards}
    changed: list[str] = []
    files: list[str] = []
    for key in sorted(shards):
        name = _shard_file_name(key)
        files.append(name)
        path = shard_dir / name
        text = serialize_turtle(shards[key])
        try:
            unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        except OSError:
            unchanged = False
        if not unchanged:
            _atomic_write(path, text)
            changed.append(name)
    # Remove old section files that are no longer present.
    for old in shard_dir.glob("*.ttl"):
        if old.name not in expected_files and old.is_file():
            old.unlink()
    predicate_map = dict(section_predicates(schema))
    manifest = {
        "formatVersion": 1,
        "storage": "sharded",
        "baseIri": config.get("baseIri", ""),
        "projectIri": str(project_iri),
        "sections": {
            PROJECT_SHARD: {"file": "project.ttl"},
            **{
                key: {"file": _shard_file_name(key), "property": str(predicate_map[key])}
                for key in sorted(shards)
                if key != PROJECT_SHARD
            },
        },
    }
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    mpath = shard_dir / MANIFEST_FILE
    manifest_changed = False
    try:
        manifest_changed = not (mpath.is_file() and mpath.read_text(encoding="utf-8") == manifest_text)
    except OSError:
        manifest_changed = True
    if manifest_changed:
        _atomic_write(mpath, manifest_text)
    return {
        "shardDir": str(shard_dir),
        "manifest": str(mpath),
        "files": files,
        "changed": changed,
        "sections": sorted(k for k in shards if k != PROJECT_SHARD),
    }


def _resolve_manifest_file(shard_dir: Path, name) -> Path:
    if not isinstance(name, str) or not name or Path(name).name != name or name in (".", ".."):
        raise StorageError(f"invalid shard file name in manifest: {name!r}")
    path = (shard_dir / name).resolve()
    root = shard_dir.resolve()
    if root != path.parent and root not in path.parents:
        raise StorageError(f"shard file escapes shard directory: {name!r}")
    if not path.is_file():
        raise StorageError(f"missing shard file {path}")
    return path


def load_shard_graphs(project_dir: Path, config: dict) -> dict[str, Graph]:
    shard_dir = safe_shard_dir(project_dir, config)
    manifest = read_manifest(project_dir, config)
    graphs: dict[str, Graph] = {}
    for key, meta in manifest["sections"].items():
        if not _SHARD_KEY_RE.fullmatch(str(key)):
            raise StorageError(f"invalid shard key in manifest: {key!r}")
        if not isinstance(meta, dict):
            raise StorageError(f"invalid manifest entry for shard {key!r}")
        path = _resolve_manifest_file(shard_dir, meta.get("file"))
        graphs[key] = parse_turtle(path)
    if PROJECT_SHARD not in graphs:
        raise StorageError("sharded storage manifest has no project shard")
    return graphs


def read_sharded_graph(project_dir: Path, config: dict) -> Graph:
    return merge_shards(load_shard_graphs(project_dir, config))


def read_shard_graph(project_dir: Path, config: dict, key: str) -> Graph:
    if not _SHARD_KEY_RE.fullmatch(key):
        raise StorageError(f"invalid shard key {key!r}")
    shard_dir = safe_shard_dir(project_dir, config)
    manifest = read_manifest(project_dir, config)
    meta = manifest["sections"].get(key)
    if not isinstance(meta, dict):
        raise StorageError(f"unknown shard {key!r}")
    path = _resolve_manifest_file(shard_dir, meta.get("file"))
    return parse_turtle(path)


def shard_manifest_for(project_dir: Path, config: dict) -> dict:
    return read_manifest(project_dir, config)
