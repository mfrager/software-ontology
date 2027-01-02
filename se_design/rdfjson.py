"""Conversion between the tree-shaped project JSON and RDF instance graphs."""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, RDF, RDFS, URIRef, XSD
from rdflib.namespace import OWL, SKOS

from .digest import sha256_hex
from .ids import validate_ulid
from .rdflist import RdfListError, add_ordered_list, read_ordered_list
from .schema import SchemaError, SchemaNode, XSD_NS, _type_name, is_identified
from .scope import ScopeError, resolve_scope

PS = Namespace("https://schema.example.org/se/project-spec#")
LLM = Namespace("https://schema.example.org/se/llm#")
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
    "llm": str(LLM),
    "prov": "http://www.w3.org/ns/prov#",
    "provenance": "https://schema.example.org/se/provenance#",
    "plan": "https://schema.example.org/se/plan#",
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
    add_ordered_list(
        g,
        parent,
        predicate,
        items,
        node_factory=lambda i: _list_iri(base, path, f"-{i + 1}"),
    )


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


def _add_requirement_input_links(
    g: Graph,
    data: dict,
    root: SchemaNode,
    project_iri: URIRef,
    base_iri: str,
) -> None:
    """Add canonical scope links and text digests to requirement input resources."""
    section = root.child_by_key("requirementInputs")
    entries = data.get("requirementInputs")
    if section is None or not isinstance(entries, list):
        return
    item_node = section.item
    if item_node is None or item_node.kind != "dictionary":
        return
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        ident = entry.get("id")
        if not isinstance(ident, str) or not ident:
            continue
        item_iri = _resource_iri(base_iri, ["requirementInputs", ident])
        _replace_scope_descriptor(g, item_iri, entry.get("scope"), data, root, project_iri, base_iri, f"requirementInputs[{idx}].scope")
        text = entry.get("text")
        if isinstance(text, str):
            g.add(
                (
                    item_iri,
                    LLM.contentDigest,
                    Literal("sha256:" + sha256_hex(text), datatype=XSD.string),
                )
            )
    plan_section = root.child_by_key("plans")
    plan_entries = data.get("plans")
    if plan_section is None or not isinstance(plan_entries, list):
        return
    for idx, entry in enumerate(plan_entries):
        if not isinstance(entry, dict):
            continue
        ident = entry.get("id")
        if not isinstance(ident, str) or not ident:
            continue
        item_iri = _resource_iri(base_iri, ["plans", ident])
        if entry.get("scope") is not None:
            _replace_scope_descriptor(
                g, item_iri, entry.get("scope"), data, root, project_iri, base_iri, f"plans[{idx}].scope"
            )
        # Link plan-level references to stored planning resources when present.
        for key, predicate, target_section, target_list in (
            ("realizes", "https://schema.example.org/se/plan#realizes", "planning", "problems"),
            ("result", "https://schema.example.org/se/plan#result", "planning", "results"),
        ):
            ref = entry.get(key)
            if isinstance(ref, str) and ref.strip():
                planning = data.get("planning")
                ids = {
                    item.get("id")
                    for item in (planning.get(target_list) if isinstance(planning, dict) else []) or []
                    if isinstance(item, dict)
                }
                if ref in ids:
                    g.add((item_iri, URIRef(predicate), URIRef(base_iri + f"planning-{target_list}-{ref}")))


def _replace_scope_descriptor(
    g: Graph,
    item_iri: URIRef,
    scope,
    data: dict,
    root: SchemaNode,
    project_iri: URIRef,
    base_iri: str,
    where: str,
) -> None:
    # Remove the generic scope descriptor and write the design scope links.
    for scope_iri in list(g.objects(item_iri, LLM.scope)):
        for triple in list(g.triples((scope_iri, None, None))):
            g.remove(triple)
        g.remove((item_iri, LLM.scope, scope_iri))
    if scope is None:
        return
    try:
        resolution = resolve_scope(
            _root_schema(root), data, scope, base_iri=base_iri, project_iri=project_iri
        )
    except ScopeError as exc:
        raise SchemaError(f"{where}: {exc}") from exc
    if resolution.kind == "project":
        g.add((item_iri, LLM.appliesToProject, project_iri))
    else:
        g.add((item_iri, LLM.appliesToPart, resolution.target_iri))
        if resolution.path:
            g.add((item_iri, LLM.scopePath, Literal(resolution.path, datatype=XSD.string)))


def _root_schema(root: SchemaNode):
    from .schema import ProjectSchema

    return ProjectSchema(root=root, scheme=URIRef(""), version="", nodes={root.iri: root})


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
    _add_requirement_input_links(g, data, root, project_iri, base_iri)
    if data.get("planning") is not None:
        try:
            from .planning.model import PlanningError, enrich_planning_graph, validate_portable_model
        except ImportError:
            PlanningError = ValueError  # type: ignore[assignment]
        else:
            try:
                report = validate_portable_model(data)
            except PlanningError as exc:
                raise SchemaError(f"planning: {exc}") from exc
            enrich_planning_graph(g, data, base_iri, report)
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
    def read_item(first):
        if item_node.kind == "value":
            return json_from_literal(first)
        return _read_resource(g, item_node, first)

    try:
        return read_ordered_list(g, head, read_item)
    except RdfListError as exc:
        message = str(exc)
        if message == "cycle in RDF list":
            message = "cycle in RDF list for an array field"
        raise SchemaError(message) from exc


def _read_field(g: Graph, node: SchemaNode, parent: URIRef):
    if node.rdf_property is None:
        raise SchemaError(f"tree node {node.local} has no ps:rdfProperty")
    is_requirement_input = (parent, RDF.type, LLM.RequirementInput) in g
    is_plan = (parent, RDF.type, URIRef("https://schema.example.org/se/plan#Plan")) in g
    if (is_requirement_input or is_plan) and node.key == "scope":
        descriptor = _first_object(g, parent, LLM.scope, LLM.Scope)
        if descriptor is not None:
            return _read_resource(g, node, descriptor)
        if _first_value(g, parent, LLM.appliesToProject) is not None:
            return {"kind": "project"}
        target = _first_value(g, parent, LLM.appliesToPart)
        if target is not None:
            path = _first_value(g, parent, LLM.scopePath)
            return {"kind": "part", "target": json_from_literal(path) if path is not None else str(target)}
        return MISSING
    if node.kind == "value":
        if is_plan and node.key in ("realizes", "result"):
            values = list(g.objects(parent, node.rdf_property))
            literals = sorted((v for v in values if isinstance(v, Literal)), key=str)
            if literals:
                return json_from_literal(literals[0])
            for candidate in sorted((v for v in values if isinstance(v, URIRef)), key=str):
                text = str(candidate)
                for marker in ("planning-problems-", "planning-results-"):
                    if marker in text:
                        return text.rsplit(marker, 1)[-1]
            if values:
                return json_from_literal(values[0])
            return MISSING
        value = _first_value(g, parent, node.rdf_property)
        if value is None and is_requirement_input and node.key == "text":
            value = _first_value(g, parent, URIRef("https://schema.example.org/se/core#description"))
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
