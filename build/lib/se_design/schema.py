"""Load the project specification SKOS tree and validate project JSON against it."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, SKOS, URIRef, XSD

from .ids import validate_ulid

PS = Namespace("https://schema.example.org/se/project-spec#")
CORE = Namespace("https://schema.example.org/se/core#")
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


def is_identified(node: SchemaNode) -> bool:
    """Return True when a dictionary shape carries an id field mapped to core:id."""
    return node.kind == "dictionary" and node.child_by_key("id") is not None


def default_scheme_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[1] / "skos" / "project-spec-scheme.ttl",
        here.parent / "data" / "project-spec-scheme.ttl",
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
    # Every identified resource shape maps its 'id' field to core:id as a string.
    for node in nodes.values():
        if node.kind != "dictionary":
            continue
        id_node = node.child_by_key("id")
        if id_node is None:
            continue
        if (
            id_node.kind != "value"
            or id_node.rdf_property != CORE.id
            or id_node.datatype not in (None, XSD.string)
        ):
            raise SchemaError(
                f"{node.iri}: 'id' field must be a string value mapped to core:id"
            )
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
    """Validate a JSON value against one schema node. Unknown keys and wrong types fail.

    The traversal uses an explicit stack so deep recursive hierarchies do not
    depend on the Python call stack.
    """
    stack = [(node, value, path or node.local)]
    while stack:
        current, current_value, where = stack.pop()
        if current.kind == "dictionary":
            if not isinstance(current_value, dict):
                raise SchemaError(f"{where}: expected a JSON object for {current.label}")
            allowed = {c.key: c for c in current.children}
            for key in current_value:
                if key not in allowed:
                    raise SchemaError(
                        f"{where}: unknown field {key!r}; allowed: {', '.join(sorted(allowed))}"
                    )
            if require_required:
                for child in current.children:
                    if child.required and (
                        child.key not in current_value or current_value[child.key] is None
                    ):
                        raise SchemaError(f"{where}: missing required field {child.key!r}")
            pending = []
            for child in current.children:
                if child.key in current_value:
                    if current_value[child.key] is None:
                        raise SchemaError(
                            f"{where}.{child.key}: null is not a valid value for {child.label}"
                        )
                    pending.append((child, current_value[child.key], f"{where}.{child.key}"))
            for entry in reversed(pending):
                stack.append(entry)
            continue
        if current.kind == "array":
            if not isinstance(current_value, list):
                raise SchemaError(f"{where}: expected a JSON array for {current.label}")
            if current.item is not None:
                identities: dict[tuple[str, str], int] = {}
                pending = []
                for i, item in enumerate(current_value):
                    if current.item.kind == "dictionary" and isinstance(item, dict):
                        for key in ("id", "name"):
                            raw = item.get(key)
                            if raw is None or not str(raw).strip():
                                continue
                            marker = (key, str(raw).strip())
                            if marker in identities:
                                raise SchemaError(
                                    f"{where}: duplicate {key} {raw!r} at items "
                                    f"{identities[marker]} and {i}"
                                )
                            identities[marker] = i
                    pending.append((current.item, item, f"{where}[{i}]"))
                for entry in reversed(pending):
                    stack.append(entry)
            continue
        if current_value is None:
            raise SchemaError(f"{where}: null is not a valid value for {current.label}")
        dtype = _type_name(current.datatype)
        if dtype == "xsd:boolean":
            if not isinstance(current_value, bool):
                raise SchemaError(f"{where}: expected a boolean")
        elif dtype == "xsd:integer":
            if isinstance(current_value, bool) or not isinstance(current_value, int):
                raise SchemaError(f"{where}: expected an integer")
        elif dtype == "xsd:decimal":
            if isinstance(current_value, bool) or not isinstance(current_value, (int, float)):
                raise SchemaError(f"{where}: expected a number")
        else:
            if not isinstance(current_value, str):
                raise SchemaError(f"{where}: expected a string")
            if dtype == "xsd:duration" and current_value and not current_value.startswith("P"):
                raise SchemaError(f"{where}: expected an ISO 8601 duration that starts with 'P'")
        if current.key == "id" or current.rdf_property == CORE.id:
            validate_ulid(current_value, where=where)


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
