"""High-level ontology index, search, and association operations."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from rdflib import Graph, RDF, URIRef

from ..llm.provenance import (
    CORE,
    LLM,
    PROV,
    PROVENANCE_FILE,
    ProvenanceError,
    ProvenanceStore,
    _lit,
)
from ..project import ProjectError, _write_project_graph, load_project
from . import engine
from .association import ASSOCIATION_MODE, run_association
from .documents import TERM_KINDS
from .errors import SearchError
from .index import build_index, manifest_summary
from .markdown_scope import detect_plan_markdown
from .query import (
    DEFAULT_FUSION,
    public_result,
    validate_filter_fields,
    validate_limit,
)
from .index import ensure_index
from .query import execute_search


def index_ontology(
    project: str | None = None,
    *,
    rebuild: bool = False,
    index: str | None = None,
    backend: Any = None,
) -> dict:
    project_dir, config, schema, _graph, _data = load_project(project)
    active_backend = backend or engine.get_backend()
    return build_index(
        project_dir,
        config,
        schema=schema,
        rebuild=rebuild,
        index_path=index,
        backend=active_backend,
    )


def search_ontology(
    project: str | None = None,
    *,
    query: str,
    sections: list[str] | None = None,
    section_paths: list[str] | None = None,
    modules: list[str] | None = None,
    kinds: list[str] | None = None,
    limit: int = 10,
    index: str | None = None,
    backend: Any = None,
) -> dict:
    if not isinstance(query, str) or not query.strip():
        raise SearchError("search query must not be empty")
    limit_value = validate_limit(limit)
    filters: list[tuple[str, str]] = []
    for value in sections or []:
        if str(value).strip():
            filters.append(("sectionKey", str(value).strip()))
    for value in section_paths or []:
        if str(value).strip():
            filters.append(("sectionPath", str(value).strip()))
    for value in modules or []:
        if str(value).strip():
            filters.append(("module", str(value).strip()))
    filters = validate_filter_fields(filters)
    term_kinds = [str(kind).strip() for kind in (kinds or []) if str(kind).strip()]
    for kind in term_kinds:
        if kind not in TERM_KINDS:
            raise SearchError(
                f"unknown termKind {kind!r}; allowed: {', '.join(TERM_KINDS)}"
            )
    project_dir, config, schema, _graph, _data = load_project(project)
    active_backend = backend or engine.get_backend()
    manifest, index_dir = ensure_index(
        project_dir,
        config,
        schema=schema,
        index_path=index,
        backend=active_backend,
    )
    hits = execute_search(
        index_dir,
        active_backend,
        query,
        filters=filters,
        term_kinds=term_kinds or None,
        limit=limit_value,
    )
    return {
        "action": "ontology search",
        "ok": True,
        "query": query,
        "limit": limit_value,
        "filters": [f"{field}={value}" for field, value in filters],
        "termKinds": term_kinds,
        "fusion": DEFAULT_FUSION,
        "index": manifest_summary(manifest),
        "results": [public_result(hit) for hit in hits],
    }


def _read_association_input(project_dir: Path, raw: str) -> tuple[Path, str]:
    path = Path(raw)
    if not path.is_absolute() and not path.exists():
        candidate = project_dir / path
        if candidate.exists():
            path = candidate
    if not path.exists():
        raise ProjectError(f"cannot read input file {raw}")
    if path.is_dir():
        raise ProjectError(f"input path is a directory: {raw}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectError(f"cannot read input file {raw}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ProjectError(f"input file is not UTF-8 text: {raw}: {exc}") from exc
    return path.resolve(), text


def associate_text(
    project: str | None = None,
    *,
    input: str,
    scope: str = "project",
    sections: list[str] | None = None,
    section_paths: list[str] | None = None,
    index: str | None = None,
    backend: Any = None,
    now: Any = None,
) -> dict:
    project_dir, config, schema, old_graph, data = load_project(project)
    input_path, text = _read_association_input(project_dir, input)
    if not text.strip():
        raise SearchError("association input text is empty")
    plan = detect_plan_markdown(text, schema=schema, data=data, config=config)
    run = run_association(
        project_dir=project_dir,
        config=config,
        schema=schema,
        data=data,
        text=text,
        input_path=input_path,
        source_path=input,
        scope=scope,
        sections=sections,
        section_paths=section_paths,
        plan=plan,
        plan_mode=plan is not None,
        store=None,
        backend=backend,
        now=now,
        index_path=index,
    )
    result = run["result"]
    store = run["store"]
    try:
        store.validate()
    except ProvenanceError as exc:
        raise SearchError(str(exc)) from exc
    new_graph = Graph()
    for triple in old_graph:
        new_graph.add(triple)
    project_iri = URIRef(config["projectIri"])
    source_iri = URIRef(str(result.get("sourceIri")))
    run_iri = URIRef(str(result.get("runIri")))
    for record in result.get("candidates") or []:
        candidate_iri = record.get("candidateIri")
        if not candidate_iri or (plan is not None and record.get("nodeId")):
            continue
        subject = URIRef(str(candidate_iri))
        new_graph.add((project_iri, LLM.hasCandidate, subject))
        new_graph.add((subject, RDF.type, PROV.Entity))
        new_graph.add((subject, PROV.wasGeneratedBy, run_iri))
        new_graph.add((subject, PROV.wasDerivedFrom, source_iri))
        new_graph.add((subject, CORE.label, _lit(str(record.get("label") or record.get("text") or ""))))
        new_graph.add((subject, CORE.description, _lit(str(record.get("text") or ""))))
        new_graph.add((subject, LLM.proposalStatus, _lit("proposed")))
        new_graph.add((subject, LLM.matchStatus, _lit(str(record.get("matchStatus")))))
        new_graph.add((subject, LLM.associationMode, _lit(ASSOCIATION_MODE)))
        matched = record.get("matchedTerm")
        if matched:
            matched_iri = URIRef(str(matched["iri"]))
            new_graph.add((subject, LLM.matchedTerm, matched_iri))
            new_graph.add(
                (subject, LLM.associationScore, _lit(float(matched.get("score", 0.0))))
            )
            new_graph.add(
                (subject, LLM.associationRank, _lit(int(matched.get("rank", 1))))
            )
            if matched.get("termKind") == "class":
                new_graph.add((subject, RDF.type, matched_iri))
    _write_project_graph(project_dir, config, schema, new_graph)
    try:
        store.save(project_dir / PROVENANCE_FILE)
    except Exception as exc:
        _write_project_graph(project_dir, config, schema, old_graph)
        raise SearchError(f"cannot save provenance: {exc}") from exc
    report = {
        "action": "llm associate",
        "ok": True,
        "mode": ASSOCIATION_MODE,
        "input": str(input_path),
        "relativeInput": _relative(input_path, project_dir),
        "provenanceFile": str(project_dir / PROVENANCE_FILE),
        **result,
    }
    return report


def _relative(path: Path, project_dir: Path) -> str | None:
    try:
        return path.resolve().relative_to(project_dir.resolve()).as_posix()
    except ValueError:
        return None
