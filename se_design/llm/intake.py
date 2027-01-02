"""Requirement input intake command and its provenance activity."""
from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Literal, RDF, URIRef, XSD

from ..digest import sha256_hex
from ..ids import new_ulid
from ..project import ProjectError, load_project, save_project_data, slugify
from ..schema import validate_value
from ..scope import ScopeError, resolve_scope_target
from .provenance import (
    CORE,
    LLM,
    PROV,
    PROVENANCE,
    PROVENANCE_FILE,
    ProvenanceStore,
    ProvenanceError,
    _lit,
    _text_lit,
)

LANGUAGE_RE = re.compile(r"^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$")
BULLET_RE = re.compile(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def split_paragraphs(text: str) -> list[str]:
    """Split text into non-empty paragraphs or bullets, keeping inner text verbatim."""
    if not text.strip():
        return []
    blocks = re.split(r"(?:\r?\n[ \t]*){2,}", text)
    statements: list[str] = []
    for block in blocks:
        stripped_block = block.strip()
        if not stripped_block:
            continue
        lines = stripped_block.splitlines()
        non_empty = [line for line in lines if line.strip()]
        if non_empty and all(BULLET_RE.match(line) for line in non_empty):
            current: list[str] = []
            for line in lines:
                if BULLET_RE.match(line):
                    if current:
                        statement = "\n".join(current).strip()
                        if statement:
                            statements.append(statement)
                    current = [BULLET_RE.sub("", line, count=1).rstrip()]
                else:
                    if current:
                        current.append(line.rstrip())
            if current:
                statement = "\n".join(current).strip()
                if statement:
                    statements.append(statement)
        else:
            statements.append(stripped_block)
    return statements


def _require_input_iri(base_iri: str, ident: str) -> URIRef:
    return URIRef(base_iri + "requirementinputs-" + ident)


def _add_intake_provenance(
    store: ProvenanceStore,
    project_iri: URIRef,
    base_iri: str,
    items: list[dict],
    resolution,
    *,
    raw_text: str,
    source_file: str | None,
    author: str | None,
    started_at: str,
    ended_at: str,
) -> URIRef:
    activity_id = new_ulid()
    activity_iri = URIRef(base_iri + activity_id)
    runs = store.graph("runs")
    runs.add((activity_iri, RDF.type, PROVENANCE.EngineeringActivity))
    runs.add((activity_iri, RDF.type, PROV.Activity))
    runs.add((activity_iri, PROV.startedAtTime, Literal(started_at, datatype=XSD.dateTime)))
    runs.add((activity_iri, PROV.endedAtTime, Literal(ended_at, datatype=XSD.dateTime)))
    runs.add((activity_iri, LLM.contentDigest, _lit("sha256:" + sha256_hex(raw_text))))
    if resolution.kind == "project":
        runs.add((activity_iri, PROV.used, project_iri))
        for item in items:
            runs.add((activity_iri, LLM.appliesToProject, project_iri))
    else:
        runs.add((activity_iri, PROV.used, resolution.target_iri))
        runs.add((activity_iri, LLM.scopePath, _lit(resolution.path)))
        for item in items:
            runs.add((activity_iri, LLM.appliesToPart, resolution.target_iri))
    if source_file:
        source_iri = URIRef(base_iri + "source-" + activity_id)
        runs.add((source_iri, RDF.type, PROVENANCE.KnowledgeSource))
        runs.add((source_iri, RDF.type, PROV.Entity))
        runs.add((source_iri, CORE.name, _lit(Path(source_file).name)))
        runs.add((source_iri, LLM.contentDigest, _lit("sha256:" + sha256_hex(raw_text))))
        runs.add((activity_iri, PROVENANCE.hasSource, source_iri))
        runs.add((activity_iri, PROV.used, source_iri))
    if author:
        agent_iri = URIRef(base_iri + "author-" + slugify(author))
        runs.add((agent_iri, RDF.type, PROV.Agent))
        runs.add((agent_iri, CORE.name, _lit(author)))
        runs.add((activity_iri, PROV.wasAssociatedWith, agent_iri))
    for item in items:
        input_iri = _require_input_iri(base_iri, item["id"])
        runs.add((activity_iri, PROV.generated, input_iri))
        runs.add((input_iri, PROV.wasGeneratedBy, activity_iri))
        runs.add((input_iri, LLM.contentDigest, _lit("sha256:" + sha256_hex(item["text"]))))
        if resolution.kind == "project":
            runs.add((input_iri, LLM.appliesToProject, project_iri))
        else:
            runs.add((input_iri, LLM.appliesToPart, resolution.target_iri))
            runs.add((input_iri, LLM.scopePath, _lit(resolution.path)))
        if author:
            runs.add((input_iri, PROV.wasAttributedTo, agent_iri))
    return activity_iri


def add_requirement_inputs(
    project: str | None = None,
    *,
    text: str | None = None,
    file: str | None = None,
    scope: str = "project",
    title: str | None = None,
    language: str = "en",
    split: str | None = None,
    author: str | None = None,
) -> dict:
    if (text is None) == (file is None):
        raise ProjectError("require needs exactly one of --text or --file")
    if split not in (None, "paragraphs"):
        raise ProjectError("--split must be 'paragraphs'")
    language = language or "en"
    if not LANGUAGE_RE.fullmatch(language):
        raise ProjectError(f"invalid language tag {language!r}")
    if file is not None:
        if file == "-":
            raw_text = sys.stdin.read()
            source_file = None
        else:
            source_path = Path(file)
            try:
                raw_text = source_path.read_text(encoding="utf-8")
            except OSError as exc:
                raise ProjectError(f"cannot read --file {file}: {exc}") from exc
            except UnicodeDecodeError as exc:
                raise ProjectError(f"--file {file} is not UTF-8 text: {exc}") from exc
            source_file = str(file)
    else:
        raw_text = text or ""
        source_file = None
    if not raw_text.strip():
        raise ProjectError("requirement text is empty")
    statements = split_paragraphs(raw_text) if split == "paragraphs" else [raw_text]
    if not statements:
        raise ProjectError("requirement text has no non-empty paragraphs")

    project_dir, config, schema, graph, data = load_project(project)
    project_iri = URIRef(config["projectIri"])
    base_iri = config["baseIri"]
    try:
        if scope == "project":
            resolution = resolve_scope_target(
                schema,
                data,
                "project",
                base_iri=base_iri,
                project_iri=project_iri,
            )
        else:
            resolution = resolve_scope_target(
                schema,
                data,
                scope,
                base_iri=base_iri,
                project_iri=project_iri,
            )
    except ScopeError as exc:
        raise ProjectError(str(exc)) from exc
    scope_value = (
        {"kind": "project"}
        if resolution.kind == "project"
        else {"kind": "part", "target": resolution.path}
    )

    created: list[dict] = []
    for statement in statements:
        item: dict = {
            "id": new_ulid(),
            "text": statement,
            "language": language,
            "scope": dict(scope_value),
            "status": "received",
        }
        if title:
            item["title"] = title
        created.append(item)
    existing = data.get("requirementInputs")
    if existing is None:
        data["requirementInputs"] = created
    elif isinstance(existing, list):
        existing.extend(created)
    else:
        raise ProjectError("requirementInputs must be a JSON array")
    validate_value(schema.root, data, "project", require_required=True)

    provenance_path = project_dir / PROVENANCE_FILE
    try:
        store = ProvenanceStore.load(provenance_path)
    except ProvenanceError as exc:
        raise ProjectError(str(exc)) from exc
    started_at = _now_iso()
    _add_intake_provenance(
        store,
        project_iri,
        base_iri,
        created,
        resolution,
        raw_text=raw_text,
        source_file=source_file,
        author=author,
        started_at=started_at,
        ended_at=started_at,
    )
    # Validate provenance before any file is replaced.
    try:
        store.validate()
    except ProvenanceError as exc:
        raise ProjectError(str(exc)) from exc

    rdf_path = project_dir / config["rdfFile"]
    previous_rdf = rdf_path.read_bytes() if rdf_path.exists() else None
    save_project_data(project_dir, config, schema, data)
    try:
        store.save(provenance_path)
    except Exception as exc:
        if previous_rdf is not None and rdf_path.exists():
            rdf_path.write_bytes(previous_rdf)
        raise ProjectError(f"cannot save provenance: {exc}") from exc

    return {
        "action": "require",
        "ok": True,
        "count": len(created),
        "created": created,
        "scope": scope_value,
        "projectDir": str(project_dir),
        "rdfFile": str(project_dir / config["rdfFile"]),
        "provenanceFile": str(provenance_path),
    }
