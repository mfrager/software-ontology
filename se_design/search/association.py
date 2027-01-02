"""Free-form text splitting, ontology association decisions, and provenance."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rdflib import Literal, Namespace, RDF, URIRef, XSD

from ..ids import new_ulid
from ..llm.provenance import (
    CORE,
    LLM,
    PROV,
    ProvenanceError,
    ProvenanceStore,
    _lit,
)
from ..schema import SchemaError, node_at_schema_path
from ..scope import ScopeError, resolve_scope_target
from . import engine
from .documents import EMBEDDING_DIMENSION, MODEL_NAME, collect_documents
from .errors import SearchError
from .index import ensure_index, manifest_summary
from .query import (
    DEFAULT_FUSION,
    DEFAULT_LIMIT,
    execute_search,
    hit_matches_filters,
    normalize_hit,
    public_result,
    sort_hits,
    validate_filter_fields,
)

SEARCH = Namespace("https://schema.example.org/se/search#")

ASSOCIATION_MODE = "ontology-search"
RELATIVE_MARGIN = 0.1
CANDIDATE_LIMIT = 5
CLASS_KINDS = ("class",)
PROPERTY_KINDS = ("objectProperty", "datatypeProperty")

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FIELD_BULLET_RE = re.compile(r"^\s*[-*+]\s+\*\*([^*]+?):\*\*\s*(.*)$")
BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^:?-{3,}:?$")

PLAN_FIELD_LABELS = (
    ("description", "Description"),
    ("purpose", "Purpose"),
    ("owner", "Owner"),
    ("status", "Status"),
    ("dependsOn", "Depends on"),
    ("addresses", "Addresses"),
    ("produces", "Produces"),
    ("entryCriteria", "Entry criteria"),
    ("exitCriteria", "Exit criteria"),
    ("mapsTo", "Maps to"),
    ("note", "Note"),
)
BASE_DOMAIN_VALUES = frozenset(
    {
        "https://schema.example.org/se/core#KnowledgeObject",
        "https://schema.example.org/se/plan#PlanNode",
        "http://www.w3.org/2000/01/rdf-schema#Resource",
        "http://www.w3.org/2000/01/rdf-schema#Literal",
        "http://www.w3.org/2002/07/owl#Thing",
    }
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def _local_name(iri: str) -> str:
    if "#" in iri:
        return iri.rsplit("#", 1)[-1]
    return iri.rstrip("/").rsplit("/", 1)[-1]


def _text_value(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value if str(item).strip())
    return "" if value is None else str(value)


def split_markdown_units(text: str, source_path: str = "<input>") -> list[dict]:
    """Split Markdown or text into headings, field bullets, list items, rows, and paragraphs."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    units: list[dict] = []
    headings: list[tuple[int, str]] = []
    paragraph: list[tuple[int, str]] = []
    in_fence = False
    fence_lines: list[tuple[int, str]] = []
    counter = 0

    def context() -> list[str]:
        return [text for _level, text in headings]

    def add(kind: str, label: str | None, value: str, start: int, end: int) -> None:
        nonlocal counter
        counter += 1
        units.append(
            {
                "unitId": f"unit-{counter}",
                "kind": kind,
                "label": label,
                "text": value,
                "sourcePath": source_path,
                "lineStart": start,
                "lineEnd": end,
                "sectionContext": context(),
                "query": label if label else value,
                "queryKind": "property" if kind == "field" else "class",
            }
        )

    def flush_paragraph(end_line: int) -> None:
        nonlocal paragraph
        if not paragraph:
            return
        value = "\n".join(line for _num, line in paragraph).strip()
        if value:
            add("paragraph", None, value, paragraph[0][0], end_line)
        paragraph = []

    for line_no, raw_line in enumerate(lines, 1):
        line = raw_line.rstrip()
        if in_fence:
            if line.strip().startswith("```"):
                value = "\n".join(part for _num, part in fence_lines)
                if value.strip():
                    add(
                        "paragraph",
                        None,
                        value,
                        fence_lines[0][0] if fence_lines else line_no,
                        line_no,
                    )
                fence_lines = []
                in_fence = False
            else:
                fence_lines.append((line_no, line))
            continue
        if line.strip().startswith("```"):
            flush_paragraph(line_no - 1)
            in_fence = True
            fence_lines = []
            continue
        if not line.strip():
            flush_paragraph(line_no - 1)
            continue
        heading = HEADING_RE.match(line)
        if heading:
            flush_paragraph(line_no - 1)
            level = len(heading.group(1))
            title = heading.group(2).strip()
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, title))
            add("heading", title, title, line_no, line_no)
            continue
        if line.strip().startswith("|") and line.strip().endswith("|"):
            flush_paragraph(line_no - 1)
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and all(TABLE_SEP_RE.match(cell) for cell in cells if cell):
                continue
            label = cells[0] if len(cells) > 1 and cells[0] else None
            add("tableRow", label, " | ".join(cells), line_no, line_no)
            continue
        bullet = FIELD_BULLET_RE.match(line)
        if bullet:
            flush_paragraph(line_no - 1)
            label = " ".join(bullet.group(1).strip().split())
            add("field", label, bullet.group(2).strip(), line_no, line_no)
            continue
        item = BULLET_RE.match(line) or NUMBERED_RE.match(line)
        if item:
            flush_paragraph(line_no - 1)
            value = item.group(1).strip()
            add("listItem", value, value, line_no, line_no)
            continue
        paragraph.append((line_no, line))
    if in_fence and fence_lines:
        value = "\n".join(part for _num, part in fence_lines)
        add(
            "paragraph",
            None,
            value,
            fence_lines[0][0] if fence_lines else len(lines),
            len(lines),
        )
    flush_paragraph(len(lines))
    return units


def _find_plan_lines(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for line_no, raw_line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        match = HEADING_RE.match(raw_line)
        if not match:
            continue
        title = match.group(2).strip()
        for prefix in ("Phase:", "Section:", "Step:", "Milestone:"):
            if title.casefold().startswith(prefix.casefold()):
                title = title[len(prefix) :].strip()
                break
        found.append((line_no, title))
    return found


def plan_units(plan: dict, *, text: str = "", source_path: str = "<plan>") -> list[dict]:
    """Create association units from the canonical plan tree grammar."""
    heading_lines = _find_plan_lines(text)
    line_cursor = 0
    units: list[dict] = []
    counter = 0
    stack = [(node, []) for node in reversed(plan.get("items") or [])]
    while stack:
        node, ancestors = stack.pop()
        title = str(node.get("title") or "")
        title_key = _normalize(title)
        line_no = 1
        for index in range(line_cursor, len(heading_lines)):
            candidate_line, candidate_title = heading_lines[index]
            if _normalize(candidate_title) == title_key:
                line_no = candidate_line
                line_cursor = index + 1
                break
        text_parts = [title]
        for key in ("description", "purpose", "note"):
            value = node.get(key)
            if value:
                text_parts.append(str(value))
        context = [str(parent.get("title") or "") for parent in ancestors if parent.get("title")]
        counter += 1
        units.append(
            {
                "unitId": f"unit-{counter}",
                "kind": "planNode",
                "label": title,
                "text": "\n".join(text_parts),
                "sourcePath": source_path,
                "lineStart": line_no,
                "lineEnd": line_no,
                "sectionContext": context,
                "nodeId": node.get("id"),
                "nodeKind": node.get("kind"),
                "query": title,
                "queryKind": "class",
            }
        )
        for key, label in PLAN_FIELD_LABELS:
            if key not in node or node.get(key) in (None, "", []):
                continue
            value = _text_value(node.get(key))
            if not value:
                continue
            counter += 1
            units.append(
                {
                    "unitId": f"unit-{counter}",
                    "kind": "field",
                    "label": label,
                    "text": value,
                    "sourcePath": source_path,
                    "lineStart": line_no,
                    "lineEnd": line_no,
                    "sectionContext": [title] + context,
                    "nodeId": node.get("id"),
                    "parentNodeId": node.get("id"),
                    "nodeKind": node.get("kind"),
                    "query": label,
                    "queryKind": "property",
                }
            )
        children = node.get("children") or []
        for child in reversed(children):
            stack.append((child, ancestors + [node]))
    return units


def _validate_scope_path(schema, scope: str):
    segments = [part for part in scope.strip("/").split("/") if part]
    if not segments:
        raise ScopeError("scope target is empty")
    top = segments[0]
    if schema.root.child_by_key(top) is None:
        raise ScopeError(f"unknown project section or path {scope!r}")
    dotted_parts: list[str] = []
    node = schema.root
    for index, segment in enumerate(segments):
        if node.kind == "array":
            node = node.item
            if node is None:
                break
        if segment in ("[]", "*") or segment.isdigit():
            continue
        if node.kind == "dictionary":
            child = node.child_by_key(segment)
            if child is None:
                if index == 0:
                    raise ScopeError(f"unknown project section or path {scope!r}")
                return top, None
            dotted_parts.append(segment)
            node = child
        else:
            break
    return top, ".".join(dotted_parts) if len(dotted_parts) > 1 else None


def resolve_scope_filters(
    schema,
    data: dict | None,
    config: dict,
    scope: str | None,
    sections: list[str] | None,
    section_paths: list[str] | None,
    *,
    plan_mode: bool = False,
) -> tuple[list[tuple[str, str]], dict]:
    filters: list[tuple[str, str]] = []
    scope_info: dict = {"kind": "project", "path": None, "targetIri": config.get("projectIri")}
    raw_scope = (scope or "").strip()
    if plan_mode and (not raw_scope or raw_scope == "project"):
        filters.append(("sectionPath", "plan.delivery"))
    elif raw_scope and raw_scope != "project":
        resolution = None
        if data is not None:
            try:
                resolution = resolve_scope_target(
                    schema,
                    data,
                    raw_scope,
                    base_iri=config["baseIri"],
                    project_iri=URIRef(config["projectIri"]),
                )
            except ScopeError:
                resolution = None
        if resolution is not None:
            top = (resolution.path or "").split("/")[0]
            if top:
                filters.append(("sectionKey", top))
            scope_info = {
                "kind": resolution.kind,
                "path": resolution.path,
                "targetIri": str(resolution.target_iri),
            }
        else:
            top, dotted = _validate_scope_path(schema, raw_scope)
            filters.append(("sectionKey", top))
            if dotted:
                filters.append(("sectionPath", dotted))
            scope_info = {"kind": "section", "path": raw_scope, "targetIri": None}
    for value in sections or []:
        if str(value).strip():
            filters.append(("sectionKey", str(value).strip()))
    for value in section_paths or []:
        if str(value).strip():
            filters.append(("sectionPath", str(value).strip()))
    # De-duplicate while keeping order.
    seen: set[tuple[str, str]] = set()
    unique: list[tuple[str, str]] = []
    for item in filters:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return validate_filter_fields(unique), scope_info


def _candidate_labels(hit: dict) -> list[str]:
    return [str(item) for item in hit.get("label") or [] if str(item).strip()]


def _is_exact(unit: dict, hit: dict) -> bool:
    target = _normalize(unit.get("label") or unit.get("query") or unit.get("text"))
    if not target:
        return False
    values = [hit.get("iri"), hit.get("term"), _local_name(str(hit.get("iri") or ""))]
    values.extend(_candidate_labels(hit))
    return any(_normalize(value) == target for value in values if value)


def _value_fits_range(hit: dict, value_text: str) -> bool:
    ranges = [_normalize(item) for item in hit.get("range") or []]
    if not ranges:
        return True
    text = str(value_text or "").strip()
    if any(item.endswith("#integer") or item == "xsd:integer" or item.endswith("integer") for item in ranges):
        if text and not re.fullmatch(r"[+-]?\d+", text):
            return False
    if any(item.endswith("#decimal") or item == "xsd:decimal" or item.endswith("decimal") for item in ranges):
        if text and not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)", text):
            return False
    if any(item.endswith("#boolean") or item == "xsd:boolean" or item.endswith("boolean") for item in ranges):
        if text.casefold() not in ("true", "false"):
            return False
    return True


def _candidate_valid(
    hit: dict,
    *,
    allowed_kinds: tuple[str, ...],
    filters: list[tuple[str, str]],
    term_kinds: tuple[str, ...],
    parent_class: str | None,
    value_text: str,
) -> bool:
    if hit.get("termKind") not in allowed_kinds:
        return False
    if not hit_matches_filters(hit, filters, list(term_kinds)):
        return False
    if hit.get("termKind") in PROPERTY_KINDS and parent_class:
        domain_values = {_normalize(value) for value in hit.get("domain") or []}
        parent_values = {
            _normalize(parent_class),
            _normalize(_local_name(parent_class)),
        }
        allowed_base = {_normalize(item) for item in BASE_DOMAIN_VALUES}
        if domain_values and not (domain_values & parent_values) and not (domain_values & allowed_base):
            return False
    if hit.get("termKind") == "datatypeProperty" and value_text:
        if not _value_fits_range(hit, value_text):
            return False
    return True


def _decide(unit: dict, hits: list[dict], valid: list[dict]) -> dict:
    if not valid:
        return {"matchStatus": "unmatched", "matched": None, "reason": "no acceptable candidate"}
    exact = [hit for hit in valid if _is_exact(unit, hit)]
    if len(exact) == 1:
        return {"matchStatus": "matched", "matched": exact[0], "reason": "exact"}
    if len(exact) > 1:
        return {
            "matchStatus": "ambiguous",
            "matched": None,
            "reason": "multiple exact candidates",
        }
    ordered = sort_hits(valid)
    top = ordered[0]
    second = ordered[1] if len(ordered) > 1 else None
    top_score = float(top.get("score", 0.0))
    if top_score <= 0:
        return {"matchStatus": "unmatched", "matched": None, "reason": "zero score"}
    second_score = float(second.get("score", 0.0)) if second is not None else 0.0
    if second is None or second_score <= 0:
        return {"matchStatus": "matched", "matched": top, "reason": "relative-margin"}
    margin = (top_score - second_score) / top_score
    if margin >= RELATIVE_MARGIN:
        return {"matchStatus": "matched", "matched": top, "reason": "relative-margin"}
    return {
        "matchStatus": "ambiguous",
        "matched": None,
        "reason": "relative-margin not met",
    }


def _find_text_output(store: ProvenanceStore, text: str) -> URIRef | None:
    target = text.replace("\r\n", "\n").replace("\r", "\n")
    graph = store.graph("outputs")
    for subject in graph.subjects(RDF.type, LLM.TextOutput):
        if not isinstance(subject, URIRef):
            continue
        for value in graph.objects(subject, LLM.text):
            if str(value).replace("\r\n", "\n").replace("\r", "\n") == target:
                return subject
    return None


def _source_iri(store: ProvenanceStore, text: str, input_path: Path | None) -> URIRef:
    found = _find_text_output(store, text)
    if found is not None:
        return found
    if input_path is not None:
        try:
            return URIRef(input_path.resolve().as_uri())
        except ValueError:
            pass
    return URIRef("urn:se-design:association:input:" + new_ulid())


def _candidate_triples(
    subject: URIRef,
    *,
    unit: dict,
    decision: dict,
    run_iri: URIRef,
    source_iri: URIRef,
    new_candidate: bool,
) -> list[tuple]:
    triples: list[tuple] = [
        (subject, RDF.type, PROV.Entity),
        (subject, PROV.wasGeneratedBy, run_iri),
        (subject, PROV.wasDerivedFrom, source_iri),
        (subject, LLM.proposalStatus, _lit("proposed")),
        (subject, LLM.matchStatus, _lit(decision["matchStatus"])),
    ]
    if new_candidate:
        triples.extend(
            [
                (subject, CORE.label, _lit(str(unit.get("label") or unit.get("text") or ""))),
                (subject, CORE.description, _lit(str(unit.get("text") or ""))),
                (subject, LLM.associationMode, _lit(ASSOCIATION_MODE)),
            ]
        )
    matched = decision.get("matched")
    if matched is not None:
        term_iri = URIRef(str(matched["iri"]))
        triples.extend(
            [
                (subject, LLM.matchedTerm, term_iri),
                (subject, LLM.associationScore, _lit(float(matched.get("score", 0.0)))),
                (subject, LLM.associationRank, _lit(int(matched.get("rank", 1)))),
            ]
        )
        if matched.get("termKind") == "class":
            triples.append((subject, RDF.type, term_iri))
    return triples


def _query_triples(
    *,
    run_iri: URIRef,
    index_iri: URIRef,
    index_dir: Path,
    query_text: str,
    filters: list[tuple[str, str]],
    term_kinds: tuple[str, ...],
    hits: list[dict],
    fusion: str,
) -> list[tuple]:
    query_iri = URIRef(run_iri.rsplit("-", 1)[0] + "-query-" + new_ulid())
    triples: list[tuple] = [
        (query_iri, RDF.type, SEARCH.SearchQuery),
        (query_iri, RDF.type, PROV.Entity),
        (query_iri, CORE.label, _lit(query_text)),
        (query_iri, LLM.ontologyIndex, index_iri),
        (query_iri, LLM.fusionMethod, _lit(fusion)),
        (run_iri, PROV.used, query_iri),
    ]
    for field, value in filters:
        triples.append((query_iri, LLM.sectionFilter, _lit(f"{field}={value}")))
    for kind in term_kinds:
        triples.append((query_iri, LLM.sectionFilter, _lit(f"termKind={kind}")))
    for index, hit in enumerate(sort_hits(hits)[:CANDIDATE_LIMIT], 1):
        result_iri = URIRef(
            run_iri.rsplit("-", 1)[0] + "-result-" + new_ulid()
        )
        labels = _candidate_labels(hit)
        triples.extend(
            [
                (result_iri, RDF.type, SEARCH.QueryResult),
                (result_iri, RDF.type, PROV.Entity),
                (result_iri, PROV.wasDerivedFrom, query_iri),
                (result_iri, LLM.matchedTerm, URIRef(str(hit["iri"]))),
                (result_iri, LLM.associationScore, _lit(float(hit.get("score", 0.0)))),
                (result_iri, LLM.associationRank, _lit(index)),
                (result_iri, CORE.label, _lit(labels[0] if labels else str(hit.get("term") or ""))),
            ]
        )
    return triples


def run_association(
    *,
    project_dir: Path,
    config: dict,
    schema,
    data: dict | None,
    text: str,
    input_path: Path | None,
    source_path: str,
    scope: str = "project",
    sections: list[str] | None = None,
    section_paths: list[str] | None = None,
    plan: dict | None = None,
    plan_mode: bool = False,
    node_iri_map: dict[str, URIRef] | None = None,
    store: ProvenanceStore | None = None,
    backend: Any = None,
    now: Any = None,
    index_path: str | Path | None = None,
    margin: float = RELATIVE_MARGIN,
) -> dict:
    """Run ontology-search association, add provenance to store, and return a report."""
    filters, scope_info = resolve_scope_filters(
        schema,
        data,
        config,
        scope,
        sections,
        section_paths,
        plan_mode=plan_mode,
    )
    active_backend = backend or engine.get_backend()
    manifest, index_dir = ensure_index(
        project_dir, config, schema=schema, index_path=index_path, backend=active_backend
    )
    if store is None:
        try:
            store = ProvenanceStore.load(project_dir / "provenance.ttl")
        except ProvenanceError as exc:
            raise SearchError(str(exc)) from exc
    search_graph = store.graph("search")
    run_iri = URIRef(config["baseIri"] + "llm-association-run-" + new_ulid())
    started = _utc_now()
    now_text = now if isinstance(now, str) else started if now is None else _utc_now()
    source_iri = _source_iri(store, text, input_path)
    index_iri = URIRef(config["baseIri"] + "search-index")

    units = (
        plan_units(plan, text=text, source_path=source_path)
        if plan is not None
        else split_markdown_units(text, source_path=source_path)
    )

    run_triples: list[tuple] = [
        (run_iri, RDF.type, LLM.SchemaAssociationRun),
        (run_iri, RDF.type, PROV.Activity),
        (run_iri, PROV.startedAtTime, _lit(str(now_text))),
        (run_iri, PROV.used, source_iri),
        (run_iri, LLM.ontologyIndex, index_iri),
        (run_iri, LLM.associationMode, _lit(ASSOCIATION_MODE)),
        (run_iri, LLM.fusionMethod, _lit(DEFAULT_FUSION)),
        (run_iri, LLM.embeddingModel, _lit(MODEL_NAME)),
        (run_iri, LLM.embeddingDimension, _lit(int(EMBEDDING_DIMENSION))),
        (run_iri, LLM.ontologyDigest, _lit(str(manifest["ontologyDigest"]))),
    ]
    for field, value in filters:
        run_triples.append((run_iri, LLM.sectionFilter, _lit(f"{field}={value}")))

    review: list[dict] = []
    review_items: list[dict] = []
    node_matches: dict[str, dict] = {}
    node_classes: dict[str, str] = {}
    counts = {"matched": 0, "ambiguous": 0, "unmatched": 0}
    for unit in units:
        query_text = str(unit.get("query") or unit.get("label") or unit.get("text") or "").strip()
        if not query_text:
            continue
        is_property = unit.get("queryKind") == "property"
        term_kinds = PROPERTY_KINDS if is_property else CLASS_KINDS
        allowed_kinds = term_kinds
        hits = execute_search(
            index_dir,
            active_backend,
            query_text,
            filters=filters,
            term_kinds=list(term_kinds),
            limit=CANDIDATE_LIMIT,
        )
        parent_class = None
        if unit.get("parentNodeId"):
            parent_class = node_classes.get(str(unit.get("parentNodeId")))
        valid = [
            hit
            for hit in hits
            if _candidate_valid(
                hit,
                allowed_kinds=allowed_kinds,
                filters=filters,
                term_kinds=term_kinds,
                parent_class=parent_class,
                value_text=str(unit.get("text") or ""),
            )
        ]
        decision = _decide(unit, hits, valid)
        matched = decision.get("matched")
        rank_by_iri = {
            str(hit["iri"]): index
            for index, hit in enumerate(sort_hits(hits), 1)
        }
        if matched is not None:
            matched = dict(matched)
            matched["rank"] = rank_by_iri.get(str(matched["iri"]), 1)
            decision = dict(decision)
            decision["matched"] = matched
        counts[decision["matchStatus"]] = counts.get(decision["matchStatus"], 0) + 1

        node_id = unit.get("nodeId")
        subject_iri = None
        new_candidate = True
        if plan_mode and node_id and node_iri_map and str(node_id) in node_iri_map:
            subject_iri = node_iri_map[str(node_id)]
            new_candidate = False
        else:
            subject_iri = URIRef(config["baseIri"] + "llm-association-candidate-" + new_ulid())
        if unit.get("kind") == "planNode" and matched is not None:
            node_classes[str(node_id)] = str(matched["iri"])
            node_matches[str(node_id)] = {
                "termIri": str(matched["iri"]),
                "termKind": matched.get("termKind"),
                "score": matched.get("score"),
                "rank": matched.get("rank"),
                "matchStatus": "matched",
            }

        run_triples.extend(
            _candidate_triples(
                subject_iri,
                unit=unit,
                decision=decision,
                run_iri=run_iri,
                source_iri=source_iri,
                new_candidate=new_candidate,
            )
        )
        run_triples.append((run_iri, PROV.generated, subject_iri))
        run_triples.extend(
            _query_triples(
                run_iri=run_iri,
                index_iri=index_iri,
                index_dir=index_dir,
                query_text=query_text,
                filters=filters,
                term_kinds=term_kinds,
                hits=hits,
                fusion=DEFAULT_FUSION,
            )
        )
        top_candidates = []
        for index, hit in enumerate(sort_hits(hits), 1):
            entry = public_result(hit)
            entry["rank"] = index
            entry["valid"] = hit in valid
            top_candidates.append(entry)
        matched_public = None
        if matched is not None:
            matched_public = public_result(matched)
            matched_public["rank"] = matched.get("rank", 1)
        record = {
            "unitId": unit.get("unitId"),
            "kind": unit.get("kind"),
            "label": unit.get("label"),
            "text": unit.get("text"),
            "sourcePath": unit.get("sourcePath"),
            "lineStart": unit.get("lineStart"),
            "lineEnd": unit.get("lineEnd"),
            "sectionContext": list(unit.get("sectionContext") or []),
            "nodeId": node_id,
            "nodeKind": unit.get("nodeKind"),
            "candidateIri": str(subject_iri),
            "matchStatus": decision["matchStatus"],
            "reason": decision.get("reason"),
            "matchedTerm": matched_public,
            "candidates": top_candidates,
        }
        review.append(record)
        if decision["matchStatus"] != "matched":
            review_items.append(record)

    _finished = _utc_now()
    run_triples.extend(
        [
            (run_iri, PROV.endedAtTime, _lit(str(now_text) if isinstance(now, str) else _finished)),
        ]
    )
    for triple in run_triples:
        search_graph.add(triple)

    result = {
        "mode": ASSOCIATION_MODE,
        "sourceIri": str(source_iri),
        "runId": str(run_iri),
        "runIri": str(run_iri),
        "startedAt": str(now_text),
        "endedAt": str(now_text) if isinstance(now, str) else _finished,
        "scope": scope_info,
        "filters": [f"{field}={value}" for field, value in filters],
        "fusion": DEFAULT_FUSION,
        "model": MODEL_NAME,
        "index": manifest_summary(manifest),
        "units": len(units),
        "matched": counts.get("matched", 0),
        "ambiguous": counts.get("ambiguous", 0),
        "unmatched": counts.get("unmatched", 0),
        "candidates": review,
        "review": review_items,
        "nodeMatches": node_matches,
    }
    return {"result": result, "store": store, "run_iri": run_iri, "index_dir": index_dir}
