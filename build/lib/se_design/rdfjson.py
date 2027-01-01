"""Conversion between the tree-shaped project JSON and RDF instance graphs."""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS, URIRef, XSD
from rdflib.namespace import OWL, SKOS

from .ids import validate_ulid
from .schema import SchemaError, SchemaNode, XSD_NS, _type_name, is_identified

PS = Namespace("https://schema.example.org/se/project-spec#")
MISSING = object()

PREFIXES = {
    "ps": str(PS),
    "skos": str(SKOS),
    "rdf": str(RDF),
    "rdfs": str(RDFS),
    "owl": str(OWL),
    "xsd": str(XSD),
    "core": "https://schema.example.org/se/core#",
    "requirement": "https://schema.example.org/se/requirement#",
    "architecture": "https://schema.example.org/se/architecture#",
    "domain": "https://schema.example.org/se/domain#",
    "data": "https://schema.example.org/se/data#",
    "api": "https://schema.example.org/se/api#",
    "event": "https://schema.example.org/se/event#",
    "ui": "https://schema.example.org/se/ui#",
    "security": "https://schema.example.org/se/security#",
    "quality": "https://schema.example.org/se/quality#",
    "test": "https://schema.example.org/se/test#",
    "deploy": "https://schema.example.org/se/deploy#",
    "delivery": "https://schema.example.org/se/delivery#",
    "devops": "https://schema.example.org/se/devops#",
    "knowledge": "https://schema.example.org/se/knowledge#",
}


def bind_prefixes(g: Graph) -> None:
    for prefix, iri in PREFIXES.items():
        g.bind(prefix, Namespace(iri))


def _slug(value) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return (text[:60] or "item")


def _require_identifier(value, node: SchemaNode) -> str:
    if not isinstance(value, dict) or "id" not in value or value.get("id") is None:
        raise SchemaError(f"{node.label}: missing id; assign a lowercase ULID before RDF conversion")
    return validate_ulid(value.get("id"), where=f"{node.label}.id")


def _item_selector(value, node: SchemaNode, index: int) -> str:
    if is_identified(node):
        return _require_identifier(value, node)
    if isinstance(value, dict):
        for key in ("name", "title"):
            if value.get(key):
                return f"{index + 1}-{_slug(value[key])}"
    return str(index + 1)


def _resource_iri(base: str, path: list[str]) -> URIRef:
    return URIRef(base + "-".join(_slug(part) for part in path))


def _list_iri(base: str, path: list[str], suffix: str) -> URIRef:
    return URIRef(base + "list-" + "-".join(_slug(part) for part in path) + suffix)


def literal_from_json(value, datatype: URIRef | None) -> Literal:
    dtype = _type_name(datatype)
    if dtype == "xsd:boolean":
        return Literal(bool(value), datatype=XSD.boolean)
    if dtype == "xsd:integer":
        return Literal(int(value), datatype=XSD.integer)
    if dtype == "xsd:decimal":
        return Literal(str(value), datatype=XSD.decimal)
    if dtype == "rdf:langString":
        return Literal(str(value), lang="en")
    if dtype.startswith("xsd:"):
        return Literal(str(value), datatype=URIRef(XSD_NS + dtype.split(":", 1)[1]))
    if dtype.startswith("http"):
        return Literal(str(value), datatype=URIRef(dtype))
    return Literal(str(value), datatype=XSD.string)


def json_from_literal(value):
    if not isinstance(value, Literal):
        return str(value)
    dtype = value.datatype
    if dtype == XSD.boolean:
        return bool(value.toPython())
    if dtype == XSD.integer:
        return int(value.toPython())
    if dtype == XSD.decimal:
        py = value.toPython()
        if isinstance(py, Decimal):
            return int(py) if py == py.to_integral_value() else float(py)
        return float(py)
    return str(value)


def _add_list(g: Graph, parent: URIRef, predicate: URIRef, items: list, base: str, path: list[str]) -> None:
    if not items:
        g.add((parent, predicate, RDF.nil))
        return
    prev = None
    for i, item in enumerate(items):
        node = _list_iri(base, path, f"-{i + 1}")
        if prev is None:
            g.add((parent, predicate, node))
        else:
            g.add((prev, RDF.rest, node))
        g.add((node, RDF.first, item))
        prev = node
    g.add((prev, RDF.rest, RDF.nil))


def _write_resource(g: Graph, node: SchemaNode, obj: dict, iri: URIRef, base: str, path: list[str]) -> None:
    if node.rdf_class is not None:
        g.add((iri, RDF.type, node.rdf_class))
    for child in node.children:
        if child.key not in obj or obj[child.key] is None:
            continue
        _write_field(g, child, obj[child.key], iri, base, path + [child.key])


def _write_field(g: Graph, node: SchemaNode, value, parent: URIRef, base: str, path: list[str]) -> None:
    if node.rdf_property is None:
        raise SchemaError(f"tree node {node.local} has no ps:rdfProperty")
    if node.kind == "value":
        g.add((parent, node.rdf_property, literal_from_json(value, node.datatype)))
        return
    if node.kind == "dictionary":
        resource_path = path
        if is_identified(node):
            ident = _require_identifier(value, node)
            resource_path = (path[:-1] if path else []) + [ident]
        target = _resource_iri(base, resource_path)
        g.add((parent, node.rdf_property, target))
        _write_resource(g, node, value, target, base, resource_path)
        return
    if node.kind == "array":
        items = []
        for i, entry in enumerate(value):
            if node.item is None:
                raise SchemaError(f"array node {node.local} has no ps:item")
            if node.item.kind == "value":
                items.append(literal_from_json(entry, node.item.datatype))
            else:
                selector = _item_selector(entry, node.item, i)
                item_path = path + [selector]
                target = _resource_iri(base, item_path)
                _write_resource(g, node.item, entry, target, base, item_path)
                items.append(target)
        _add_list(g, parent, node.rdf_property, items, base, path)
        return
    raise SchemaError(f"unsupported node kind {node.kind}")


def json_to_graph(data: dict, root: SchemaNode, project_iri: URIRef, base_iri: str) -> Graph:
    """Convert a project JSON tree to an RDF graph using the SKOS tree mappings."""
    g = Graph()
    bind_prefixes(g)
    if not isinstance(data, dict):
        raise SchemaError("project data must be a JSON object")
    project_node = root.child_by_key("project")
    if project_node is None:
        raise SchemaError("project tree has no 'project' field")
    project = data.get("project") or {}
    _write_resource(g, project_node, project, project_iri, base_iri, ["project"])
    for child in root.children:
        if child.key == "project":
            continue
        if child.key in data and data[child.key] is not None:
            _write_field(g, child, data[child.key], project_iri, base_iri, [child.key])
    return g


def _first_object(g: Graph, parent: URIRef, predicate: URIRef, cls: URIRef | None = None):
    values = sorted(g.objects(parent, predicate), key=lambda x: (not isinstance(x, URIRef), str(x)))
    if cls is not None:
        typed = [v for v in values if (v, RDF.type, cls) in g]
        if typed:
            return typed[0]
    return values[0] if values else None


def _read_resource(g: Graph, node: SchemaNode, iri) -> dict:
    out = {}
    for child in node.children:
        value = _read_field(g, child, iri)
        if value is not MISSING:
            out[child.key] = value
    return out


def _first_value(g: Graph, subject, predicate):
    values = sorted(g.objects(subject, predicate), key=lambda x: (not isinstance(x, URIRef), str(x)))
    return values[0] if values else None


def _read_list(g: Graph, head, item_node: SchemaNode) -> list:
    out = []
    cur = head
    seen = set()
    while cur is not None and cur != RDF.nil:
        if cur in seen:
            raise SchemaError("cycle in RDF list for an array field")
        seen.add(cur)
        first = _first_value(g, cur, RDF.first)
        if first is None:
            raise SchemaError("RDF list is missing rdf:first")
        if item_node.kind == "value":
            out.append(json_from_literal(first))
        else:
            out.append(_read_resource(g, item_node, first))
        cur = _first_value(g, cur, RDF.rest)
        if cur is None:
            raise SchemaError("RDF list is missing rdf:rest")
        if len(out) > 100000:
            raise SchemaError("RDF list is too long")
    return out


def _read_field(g: Graph, node: SchemaNode, parent: URIRef):
    if node.rdf_property is None:
        raise SchemaError(f"tree node {node.local} has no ps:rdfProperty")
    if node.kind == "value":
        value = _first_value(g, parent, node.rdf_property)
        return MISSING if value is None else json_from_literal(value)
    if node.kind == "dictionary":
        target = _first_object(g, parent, node.rdf_property, node.rdf_class)
        if target is None:
            return MISSING
        return _read_resource(g, node, target)
    if node.kind == "array":
        head = _first_value(g, parent, node.rdf_property)
        if head is None:
            return MISSING
        if node.item is None:
            raise SchemaError(f"array node {node.local} has no ps:item")
        return _read_list(g, head, node.item)
    raise SchemaError(f"unsupported node kind {node.kind}")


DELIVERY_PROJECT = URIRef("https://schema.example.org/se/delivery#Project")


def graph_to_json(g: Graph, root: SchemaNode, project_iri: URIRef) -> dict:
    """Project an RDF graph back to a deterministic JSON tree using schema order."""
    out = {}
    project_node = root.child_by_key("project")
    if project_node is None:
        raise SchemaError("project tree has no 'project' field")
    # A standalone RDF file can still be projected when its project IRI differs from the default.
    if (project_iri, RDF.type, DELIVERY_PROJECT) not in g:
        candidates = sorted(g.subjects(RDF.type, DELIVERY_PROJECT), key=str)
        if candidates:
            project_iri = candidates[0] if isinstance(candidates[0], URIRef) else project_iri
    out["project"] = _read_resource(g, project_node, project_iri)
    for child in root.children:
        if child.key == "project":
            continue
        value = _read_field(g, child, project_iri)
        if value is not MISSING:
            out[child.key] = value
    return out


def parse_turtle(path: str | Path) -> Graph:
    g = Graph()
    try:
        g.parse(path, format="turtle")
    except Exception as exc:
        raise SchemaError(f"cannot parse RDF from {path}: {exc}") from exc
    return g


def serialize_turtle(g: Graph) -> str:
    bind_prefixes(g)
    return g.serialize(format="turtle")
