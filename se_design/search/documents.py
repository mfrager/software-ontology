"""Collect deterministic ontology and project-schema documents for Laurus."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef
from rdflib.namespace import OWL, SKOS

from ..digest import sha256_hex
from ..schema import ProjectSchema, load_scheme

BASE = "https://schema.example.org/se/"
SHACL_BASE = BASE + "shacl/"
SCHEME_NS = "https://schema.example.org/se/scheme#"

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = None
EMBEDDING_DIMENSION = 384
SCHEMA_VERSION = "1.0"

FIELDS = (
    "iri",
    "term",
    "termKind",
    "label",
    "altLabels",
    "description",
    "sectionKey",
    "sectionPath",
    "sectionLabel",
    "module",
    "schemaScope",
    "domain",
    "range",
    "ontologyDigest",
    "description_vec",
)
FILTER_FIELDS = (
    "sectionKey",
    "sectionPath",
    "sectionLabel",
    "module",
    "schemaScope",
    "termKind",
)
TERM_KINDS = (
    "class",
    "objectProperty",
    "datatypeProperty",
    "individual",
    "shape",
    "section",
)
INDEXED_TERM_KINDS = frozenset(TERM_KINDS)

TERM_TYPE_KINDS = (
    (OWL.Class, "class"),
    (OWL.ObjectProperty, "objectProperty"),
    (OWL.DatatypeProperty, "datatypeProperty"),
    (OWL.NamedIndividual, "individual"),
)

_MODULE_RE = re.compile(r"^https://schema\.example\.org/se/([^/#]+)#")
_SHAPE_MODULE_RE = re.compile(r"^https://schema\.example\.org/se/shacl/([^/#]+)#")


def source_root() -> Path:
    """Return the repository or package root that contains ontology sources."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "rdf").is_dir() and (parent / "skos").is_dir():
            return parent
    return here.parents[2]


def _ontology_files() -> list[Path]:
    root = source_root()
    files: list[Path] = []
    rdf_dir = root / "rdf"
    if rdf_dir.is_dir():
        files.extend(sorted(path for path in rdf_dir.rglob("*.ttl") if path.is_file()))
    for relative in ("skos/ontology-scheme.ttl", "skos/project-spec-scheme.ttl"):
        path = root / relative
        if path.is_file():
            files.append(path)
    return files


def source_fingerprint() -> str:
    """Return a deterministic digest of the source files used by the index."""
    entries: list[str] = []
    root = source_root()
    for path in _ontology_files():
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            rel = path.name
        try:
            raw = path.read_bytes()
        except OSError:
            raw = b""
        entries.append(f"{rel}:{sha256_hex(raw)}")
    return "sha256:" + sha256_hex("\n".join(sorted(entries)))


def _text_values(values: Iterable) -> list[str]:
    out: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in out:
            out.append(text)
    return out


def _clean(values: Iterable) -> list[str]:
    return sorted({str(value).strip() for value in values if str(value).strip()})


def _module_from_iri(iri: str) -> str:
    match = _MODULE_RE.match(iri)
    if match:
        return match.group(1)
    match = _SHAPE_MODULE_RE.match(iri)
    if match:
        return match.group(1)
    if "#" in iri:
        tail = iri.rsplit("#", 1)[0].rsplit("/", 1)[-1]
        return tail or "ontology"
    return "ontology"


def _local_from_iri(iri: str) -> str:
    if "#" in iri:
        return iri.rsplit("#", 1)[-1]
    return iri.rstrip("/").rsplit("/", 1)[-1]


def _schema_scope(module: str) -> str:
    if module == "llm":
        return "llm"
    if module == "plan":
        return "plan"
    return "ontology"


def _term_iri_from_notation(notation: str) -> str | None:
    if ":" not in notation:
        return None
    prefix, local = notation.split(":", 1)
    if not local:
        return None
    return f"{BASE}{prefix}#{local}"


def _add_paths_for_top(top_key: str, path: str) -> list[str]:
    parts = [part for part in path.split(".") if part]
    if not parts:
        return []
    paths = [".".join(parts[: index + 1]) for index in range(len(parts))]
    aliases = {"plans": "plan.delivery", "planning": "plan.planning"}
    if top_key in aliases:
        alias = aliases[top_key]
        for index in range(len(parts)):
            suffix = parts[1 : index + 1]
            paths.append(".".join([alias] + suffix))
    return sorted(set(paths))


def _walk_schema_nodes(schema: ProjectSchema):
    """Yield (path, top_key, node, ancestor_labels) for each schema section."""
    stack: list[tuple] = []
    for child in reversed(schema.root.children):
        if child.key is None:
            continue
        stack.append((child, child.key, child.key, [child.label], frozenset()))
    while stack:
        node, path, top_key, labels, seen = stack.pop()
        yield path, top_key, node, labels
        if node.iri in seen:
            continue
        next_seen = seen | {node.iri}
        pending: list[tuple] = []
        if node.kind == "array" and node.item is not None:
            item = node.item
            item_path = f"{path}.items"
            if item.iri not in next_seen:
                pending.append(
                    (item, item_path, top_key, labels + [item.label], next_seen)
                )
        if node.kind in ("dictionary", "array"):
            for child in reversed(node.children):
                if child.key is None:
                    continue
                pending.append(
                    (
                        child,
                        f"{path}.{child.key}",
                        top_key,
                        labels + [child.label],
                        next_seen,
                    )
                )
        stack.extend(pending)


def _ontology_maps(ontology: Graph, shapes: Graph, skos: Graph):
    """Index terms, shapes, SKOS labels, and subclass information."""
    terms: dict[str, dict] = {}
    for subject in sorted(
        {
            subject
            for subject in ontology.subjects(RDF.type, None)
            if isinstance(subject, URIRef)
        },
        key=str,
    ):
        iri = str(subject)
        if not iri.startswith(BASE):
            continue
        kind = None
        for rdf_type, name in TERM_TYPE_KINDS:
            if (subject, RDF.type, rdf_type) in ontology:
                kind = name
                break
        if kind is None:
            continue
        terms.setdefault(
            iri,
            {
                "iri": iri,
                "term": _local_from_iri(iri),
                "termKind": kind,
                "labels": [],
                "altLabels": [],
                "descriptions": [],
                "domain": set(),
                "range": set(),
            },
        )

    # Add shape documents as ontology terms.
    for shape in sorted(
        {s for s in shapes.subjects(RDF.type, Namespace("http://www.w3.org/ns/shacl#").NodeShape) if isinstance(s, URIRef)},
        key=str,
    ):
        iri = str(shape)
        terms.setdefault(
            iri,
            {
                "iri": iri,
                "term": _local_from_iri(iri),
                "termKind": "shape",
                "labels": [],
                "altLabels": [],
                "descriptions": [],
                "domain": set(),
                "range": set(),
            },
        )

    # Merge SKOS labels and definitions by seeAlso or notation.
    skos_by_iri: dict[str, list] = {}
    for concept in skos.subjects(RDF.type, SKOS.Concept):
        target = None
        for value in skos.objects(concept, RDFS.seeAlso):
            if isinstance(value, URIRef) and str(value).startswith(BASE):
                target = str(value)
                break
        if target is None:
            notation = skos.value(concept, SKOS.notation)
            if notation is not None:
                target = _term_iri_from_notation(str(notation))
        if target:
            skos_by_iri.setdefault(target, []).append(concept)

    for iri, info in terms.items():
        subject = URIRef(iri)
        graph = shapes if info["termKind"] == "shape" else ontology
        for pred in (RDFS.label, SKOS.prefLabel):
            info["labels"].extend(_text_values(graph.objects(subject, pred)))
        for pred in (SKOS.altLabel, SKOS.hiddenLabel):
            info["altLabels"].extend(_text_values(graph.objects(subject, pred)))
        for pred in (RDFS.comment, SKOS.definition, Namespace("http://purl.org/dc/terms/").description):
            info["descriptions"].extend(_text_values(graph.objects(subject, pred)))
        for concept in skos_by_iri.get(iri, []):
            info["labels"].extend(_text_values(skos.objects(concept, SKOS.prefLabel)))
            info["altLabels"].extend(_text_values(skos.objects(concept, SKOS.altLabel)))
            info["descriptions"].extend(_text_values(skos.objects(concept, SKOS.definition)))
        for pred, key in ((RDFS.domain, "domain"), (RDFS.range, "range")):
            for value in graph.objects(subject, pred):
                if isinstance(value, URIRef):
                    info[key].add(str(value))
                    info[key].add(_local_from_iri(str(value)))
                    label = graph.value(value, RDFS.label) or graph.value(value, SKOS.prefLabel)
                    if label is not None:
                        info[key].add(str(label))
                elif isinstance(value, Literal):
                    info[key].add(str(value))
        # A SKOS concept that itself lacks an ontology declaration can still be indexed.
    for target, concepts in skos_by_iri.items():
        if target not in terms:
            info = terms.setdefault(
                target,
                {
                    "iri": target,
                    "term": _local_from_iri(target),
                    "termKind": "individual",
                    "labels": [],
                    "altLabels": [],
                    "descriptions": [],
                    "domain": set(),
                    "range": set(),
                },
            )
            for concept in concepts:
                info["labels"].extend(_text_values(skos.objects(concept, SKOS.prefLabel)))
                info["altLabels"].extend(_text_values(skos.objects(concept, SKOS.altLabel)))
                info["descriptions"].extend(_text_values(skos.objects(concept, SKOS.definition)))
        # Record labels for terms that only appear in SKOS scheme metadata.
    return terms


def _collect_schema_references(schema: ProjectSchema):
    """Return section metadata and term -> section attributes."""
    section_docs: list[dict] = []
    term_sections: dict[str, dict[str, set]] = {}
    for path, top_key, node, labels in _walk_schema_nodes(schema):
        paths = _add_paths_for_top(top_key, path)
        section_keys = [top_key]
        for term in (node.rdf_class, node.rdf_property):
            if term is None:
                continue
            key = str(term)
            bucket = term_sections.setdefault(
                key,
                {
                    "sectionKey": set(),
                    "sectionPath": set(),
                    "sectionLabel": set(),
                    "module": set(),
                },
            )
            bucket["sectionKey"].update(section_keys)
            bucket["sectionPath"].update(paths)
            bucket["sectionLabel"].update(labels)
            bucket["module"].update({top_key})
        section_docs.append(
            {
                "id": f"section:{path}",
                "iri": str(node.iri),
                "term": node.local,
                "termKind": "section",
                "label": [node.label],
                "altLabels": [node.key]
                if node.key and node.key.casefold() != node.label.casefold()
                else [],
                "description": node.definition
                or f"{node.label} project schema section.",
                "sectionKey": [top_key],
                "sectionPath": paths,
                "sectionLabel": sorted(set(labels)),
                "module": [top_key],
                "schemaScope": ["project"],
                "domain": [],
                "range": [],
            }
        )
    return section_docs, term_sections


def collect_documents(schema: ProjectSchema | None = None):
    """Return (documents, ontology_digest) for the full ontology and project schema."""
    fingerprint = source_fingerprint()
    cached = _DOCUMENT_CACHE.get(fingerprint)
    if cached is not None:
        return cached

    root = source_root()
    ontology = Graph()
    shapes = Graph()
    skos = Graph()
    scheme_graph = Graph()
    all_graph = Graph()
    rdf_dir = root / "rdf"
    if rdf_dir.is_dir():
        for path in sorted(rdf_dir.rglob("*.ttl")):
            if not path.is_file():
                continue
            target = shapes if ".shapes." in path.name else ontology
            target.parse(path, format="turtle")
            all_graph.parse(path, format="turtle")
    skos_path = root / "skos" / "ontology-scheme.ttl"
    if skos_path.is_file():
        skos.parse(skos_path, format="turtle")
        all_graph.parse(skos_path, format="turtle")
    scheme_path = root / "skos" / "project-spec-scheme.ttl"
    if scheme_path.is_file():
        scheme_graph.parse(scheme_path, format="turtle")
        all_graph.parse(scheme_path, format="turtle")

    digest_lines = sorted(all_graph.serialize(format="nt").splitlines())
    ontology_digest = "sha256:" + sha256_hex("\n".join(digest_lines))

    if schema is None:
        try:
            schema = load_scheme()
        except Exception:
            schema = None
    section_docs, term_sections = (
        _collect_schema_references(schema) if schema is not None else ([], {})
    )
    terms = _ontology_maps(ontology, shapes, skos)

    documents: list[dict] = []
    for iri, info in terms.items():
        module = _module_from_iri(iri)
        scope = _schema_scope(module)
        refs = term_sections.get(iri, {})
        section_keys = set(refs.get("sectionKey", set()))
        section_paths = set(refs.get("sectionPath", set()))
        section_labels = set(refs.get("sectionLabel", set()))
        section_modules = set(refs.get("module", set()))
        if scope == "plan":
            section_keys.update({"plan", "plans", "planning"})
            section_paths.update({"plan.delivery", "plan.planning"})
            section_modules.update({"planning", "plans"})
        elif scope == "llm":
            section_keys.add("llm")
            if not section_paths:
                section_paths.add("llm")
            section_modules.add("llm")
        else:
            section_keys.add(module)
            if not section_paths:
                section_paths.add(module)
            section_modules.add(module)
        if not section_labels:
            section_labels.add(module)
        labels = _clean(info["labels"]) or [info["term"]]
        alt_labels = _clean(info["altLabels"])
        if not alt_labels and info["term"] not in labels:
            alt_labels = [info["term"]]
        descriptions = _clean(info["descriptions"])
        description = " ".join(descriptions) if descriptions else " ".join(labels + alt_labels)
        documents.append(
            {
                "id": iri,
                "iri": iri,
                "term": info["term"],
                "termKind": info["termKind"],
                "label": labels,
                "altLabels": alt_labels,
                "description": description,
                "sectionKey": sorted(section_keys),
                "sectionPath": sorted(section_paths),
                "sectionLabel": sorted(section_labels),
                "module": [module],
                "schemaScope": [scope],
                "domain": sorted(info["domain"]),
                "range": sorted(info["range"]),
                "ontologyDigest": ontology_digest,
            }
        )
    documents.extend(section_docs)
    for doc in documents:
        doc.setdefault("ontologyDigest", ontology_digest)
    documents.sort(key=lambda item: item["id"])
    result = (documents, ontology_digest)
    _DOCUMENT_CACHE[fingerprint] = result
    return result


_DOCUMENT_CACHE: dict[str, tuple[list[dict], str]] = {}
