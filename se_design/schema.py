"""Load the project specification SKOS tree and validate project JSON against it."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, SKOS, URIRef, XSD

PS = Namespace("https://schema.example.org/se/project-spec#")
XSD_NS = str(XSD)


class SchemaError(ValueError):
    """Raised when the project specification scheme or a payload is not valid."""


@dataclass
class SchemaNode:
    iri: URIRef
    label: str
    definition: str
    kind: str
    key: str | None = None
    order: int = 0
    required: bool = False
    rdf_class: URIRef | None = None
    rdf_property: URIRef | None = None
    datatype: URIRef | None = None
    children: list["SchemaNode"] = field(default_factory=list)
    item: "SchemaNode | None" = None

    @property
    def local(self) -> str:
        return str(self.iri).rsplit("#", 1)[-1]

    def child_by_key(self, key: str) -> "SchemaNode | None":
        return next((c for c in self.children if c.key == key), None)


@dataclass
class ProjectSchema:
    root: SchemaNode
    scheme: URIRef
    version: str
    nodes: dict[URIRef, SchemaNode]

    def project_node(self) -> SchemaNode:
        node = self.root.child_by_key("project")
        if node is None:
            raise SchemaError("project specification tree has no 'project' root field")
        return node


def default_scheme_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[1] / "skos" / "project-spec-scheme.ttl",
        Path.cwd() / "skos" / "project-spec-scheme.ttl",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise SchemaError("cannot find skos/project-spec-scheme.ttl")


def _text(g: Graph, subject: URIRef, predicate, default: str = "") -> str:
    value = g.value(subject, predicate)
    return str(value) if value is not None else default


def _int(g: Graph, subject: URIRef, predicate, default: int = 0) -> int:
    value = g.value(subject, predicate)
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _bool(g: Graph, subject: URIRef, predicate, default: bool = False) -> bool:
    value = g.value(subject, predicate)
    if value is None:
        return default
    return str(value).lower() == "true"


def load_scheme(path: str | Path | None = None) -> ProjectSchema:
    path = Path(path) if path else default_scheme_path()
    g = Graph()
    g.parse(path, format="turtle")
    scheme = None
    top = None
    for s, o in g.subject_objects(SKOS.hasTopConcept):
        if isinstance(s, URIRef) and isinstance(o, URIRef):
            scheme, top = s, o
            break
    if scheme is None or top is None:
        raise SchemaError("project specification scheme has no skos:hasTopConcept")

    nodes: dict[URIRef, SchemaNode] = {}

    def build(iri: URIRef, seen: set[URIRef]) -> SchemaNode:
        # Recursive shapes are allowed: an array item can point back to its own concept.
        if iri in nodes:
            return nodes[iri]
        if iri in seen:
            raise SchemaError(f"cycle in project specification tree at {iri}")
        seen = seen | {iri}
        kind = _text(g, iri, PS.nodeKind)
        if kind not in {"dictionary", "array", "value"}:
            raise SchemaError(f"concept {iri} has invalid ps:nodeKind: {kind!r}")
        node = SchemaNode(
            iri=iri,
            label=_text(g, iri, SKOS.prefLabel) or _text(g, iri, RDF.value) or str(iri).rsplit("#", 1)[-1],
            definition=_text(g, iri, SKOS.definition),
            kind=kind,
            key=(str(g.value(iri, PS.key)) if g.value(iri, PS.key) is not None else None),
            order=_int(g, iri, PS.order),
            required=_bool(g, iri, PS.required),
            rdf_class=g.value(iri, PS.rdfClass) if isinstance(g.value(iri, PS.rdfClass), URIRef) else None,
            rdf_property=g.value(iri, PS.rdfProperty) if isinstance(g.value(iri, PS.rdfProperty), URIRef) else None,
            datatype=g.value(iri, PS.datatype) if isinstance(g.value(iri, PS.datatype), URIRef) else None,
        )
        nodes[iri] = node
        narrower = [c for c in g.objects(iri, SKOS.narrower) if isinstance(c, URIRef)]
        children = [build(c, seen) for c in narrower]
        children.sort(key=lambda n: (n.order, n.label, str(n.iri)))
        node.children = children
        item = g.value(iri, PS.item)
        if node.kind == "array":
            if not isinstance(item, URIRef):
                raise SchemaError(f"array concept {iri} has no ps:item")
            node.item = build(item, seen)
        elif item is not None:
            raise SchemaError(f"non-array concept {iri} has ps:item")
        # Fields of a dictionary must have JSON keys; item concepts and value nodes do not need one.
        if node.kind == "dictionary":
            for child in node.children:
                if not child.key:
                    raise SchemaError(f"child {child.iri} of dictionary {iri} has no ps:key")
        if node.kind == "array" and not node.key:
            raise SchemaError(f"array concept {iri} has no ps:key")
        if node.kind == "value" and node.datatype is None:
            raise SchemaError(f"value concept {iri} has no ps:datatype")
        return node

    root = build(top, set())
    version = _text(g, scheme, PS.schemeVersion) if scheme else ""
    return ProjectSchema(root=root, scheme=scheme or top, version=version, nodes=nodes)


def node_to_dict(node: SchemaNode, stack: frozenset[URIRef] = frozenset()) -> dict:
    out = {
        "id": node.local,
        "label": node.label,
        "definition": node.definition,
        "nodeKind": node.kind,
    }
    if node.iri in stack:
        out["recursiveRef"] = True
        return out
    if node.key:
        out["key"] = node.key
    if node.order:
        out["order"] = node.order
    if node.required:
        out["required"] = True
    if node.rdf_class:
        out["rdfClass"] = str(node.rdf_class)
    if node.rdf_property:
        out["rdfProperty"] = str(node.rdf_property)
    if node.datatype:
        out["datatype"] = str(node.datatype)
    next_stack = stack | {node.iri}
    if node.kind == "dictionary":
        out["children"] = [node_to_dict(c, next_stack) for c in node.children]
    if node.kind == "array" and node.item is not None:
        out["item"] = node_to_dict(node.item, next_stack)
    return out


def _type_name(datatype: URIRef | None) -> str:
    if datatype is None:
        return "xsd:string"
    text = str(datatype)
    if text == str(RDF.langString):
        return "rdf:langString"
    if text == str(XSD.string):
        return "xsd:string"
    for prefix in ("boolean", "integer", "decimal", "duration", "date", "dateTime", "anyURI"):
        if text == XSD_NS + prefix:
            return f"xsd:{prefix}"
    return text


def validate_value(node: SchemaNode, value, path: str = "", require_required: bool = False) -> None:
    """Validate a JSON value against one schema node. Unknown keys and wrong types fail."""
    where = path or node.local
    if node.kind == "dictionary":
        if not isinstance(value, dict):
            raise SchemaError(f"{where}: expected a JSON object for {node.label}")
        allowed = {c.key: c for c in node.children}
        for key in value:
            if key not in allowed:
                raise SchemaError(f"{where}: unknown field {key!r}; allowed: {', '.join(sorted(allowed))}")
        if require_required:
            for child in node.children:
                if child.required and (child.key not in value or value[child.key] is None):
                    raise SchemaError(f"{where}: missing required field {child.key!r}")
        for child in node.children:
            if child.key in value and value[child.key] is not None:
                validate_value(child, value[child.key], f"{where}.{child.key}", require_required)
        return
    if node.kind == "array":
        if not isinstance(value, list):
            raise SchemaError(f"{where}: expected a JSON array for {node.label}")
        if node.item is not None:
            identities: dict[tuple[str, str], int] = {}
            for i, item in enumerate(value):
                validate_value(node.item, item, f"{where}[{i}]", require_required)
                if node.item.kind == "dictionary" and isinstance(item, dict):
                    for key in ("id", "name"):
                        raw = item.get(key)
                        if raw is None or not str(raw).strip():
                            continue
                        marker = (key, str(raw).strip())
                        if marker in identities:
                            raise SchemaError(
                                f"{where}: duplicate {key} {raw!r} at items {identities[marker]} and {i}"
                            )
                        identities[marker] = i
        return
    # value node
    if value is None:
        raise SchemaError(f"{where}: null is not a valid value for {node.label}")
    dtype = _type_name(node.datatype)
    if dtype == "xsd:boolean":
        if not isinstance(value, bool):
            raise SchemaError(f"{where}: expected a boolean")
    elif dtype == "xsd:integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchemaError(f"{where}: expected an integer")
    elif dtype == "xsd:decimal":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SchemaError(f"{where}: expected a number")
    else:
        if not isinstance(value, str):
            raise SchemaError(f"{where}: expected a string")
        if dtype == "xsd:duration" and value and not value.startswith("P"):
            raise SchemaError(f"{where}: expected an ISO 8601 duration that starts with 'P'")


def validate_payload(root: SchemaNode, payload) -> None:
    validate_value(root, payload, "project", require_required=True)


def node_at_schema_path(schema: ProjectSchema, path: str):
    """Resolve a schema-only path such as 'requirements' or 'architecture/components'.
    Array nodes are entered through their item shape with an optional selector segment.
    Returns (node, parent_node, slot, segments_consumed_info) or raises SchemaError.
    """
    node = schema.root
    segments = [s for s in path.strip("/").split("/") if s]
    if not segments:
        return node
    i = 0
    while i < len(segments):
        seg = segments[i]
        if node.kind == "array":
            # Allow skipping a selector segment or using '[]' / an index to mean the item shape.
            if seg in ("[]", "*") or seg.isdigit():
                i += 1
                node = node.item
                continue
            node = node.item
            continue
        if node.kind != "dictionary":
            raise SchemaError(f"cannot descend into value node {node.label}")
        child = node.child_by_key(seg)
        if child is None:
            raise SchemaError(f"unknown tree key {seg!r} under {node.label}")
        node = child
        i += 1
    return node
