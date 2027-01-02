"""Deterministic design analysis packets, LLM analysis, and RDF extraction."""
from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any

from rdflib import Literal, RDF, URIRef

from ..digest import DigestError, content_iri, digest_hex, normalize_text, sha256_hex
from ..ids import is_ulid, new_ulid
from ..project import (
    ProjectError,
    _write_project_graph,
    inspect_hierarchy,
    load_project,
)
from ..rdfjson import json_to_graph
from ..schema import SchemaError, SchemaNode, ProjectSchema, validate_value
from ..scope import ScopeError, ScopeResolution, resolve_scope_target
from . import agno_adapter
from .errors import LLMError, LLMUnavailableError, LLMValidationError
from .provenance import (
    CORE,
    LLM,
    PROV,
    PROVENANCE_FILE,
    ProvenanceError,
    ProvenanceStore,
    SOURCE,
)

REQUIREMENT_CLASS = URIRef("https://schema.example.org/se/requirement#Requirement")
DESIGN_ELEMENT_KINDS = {
    "component",
    "interface",
    "rule",
    "data concept",
    "other",
}
LAYOUT_TYPES = {
    "grid",
    "flex",
    "stack",
    "split",
    "sidebar",
    "master-detail",
    "responsive",
}
TECHNOLOGY_TYPES = {
    "runtime",
    "framework",
    "library",
    "operating system",
    "database",
    "protocol",
    "platform",
    "toolchain",
}
HARDWARE_TYPES = {"system", "cpu", "memory", "storage", "gpu", "network", "other"}

SLUG_RE = re.compile(r"[^a-z0-9]+")

GROUP_ORDER = (
    ("requirements", "requirements"),
    ("designElements", "elements"),
    ("layouts", "layouts"),
    ("themes", "themes"),
    ("softwarePlatforms", "software"),
    ("hardwarePlatforms", "hardware"),
)

ANALYST_SYSTEM = (
    "You are a senior software design analyst. Analyze the design packet and "
    "enumerate potential design content for the selected scope. Return Markdown "
    "prose grouped by categories. Never write Turtle or RDF."
)

EXTRACT_SYSTEM = (
    "You extract structured design candidates from a Markdown design analysis. "
    "Return only data matching the output schema. Never write Turtle, never invent "
    "project identifiers, and never accept data outside the selected scope."
)


def _slug(value: Any) -> str:
    text = SLUG_RE.sub("-", str(value).lower()).strip("-")
    return (text[:60] or "item")


def _iri_for_parts(base_iri: str, path_parts: list[str]) -> URIRef:
    return URIRef(base_iri + "-".join(_slug(part) for part in path_parts))


def _contained(scope: ScopeResolution, target: ScopeResolution) -> bool:
    if scope.kind == "project":
        return True
    if target.kind == "project":
        return False
    if scope.path is None or target.path is None:
        return scope.target_iri == target.target_iri
    return target.path == scope.path or target.path.startswith(scope.path + "/")


def _resolve_scope_for_target(
    schema: ProjectSchema,
    data: dict,
    target: str,
    *,
    base_iri: str,
    project_iri: URIRef,
    selected: ScopeResolution,
) -> ScopeResolution:
    raw = target.strip()
    try:
        return resolve_scope_target(
            schema, data, raw, base_iri=base_iri, project_iri=project_iri
        )
    except ScopeError:
        if (
            selected.kind == "part"
            and selected.path
            and not raw.startswith("/")
            and not is_ulid(raw)
        ):
            try:
                return resolve_scope_target(
                    schema,
                    data,
                    f"{selected.path}/{raw}",
                    base_iri=base_iri,
                    project_iri=project_iri,
                )
            except ScopeError:
                pass
        raise


# -- Analysis packet ---------------------------------------------------------


def _schema_node_lines(node: SchemaNode, indent: int = 0, stack: frozenset = frozenset()) -> list[str]:
    pad = "  " * indent
    kind = node.kind
    key = f" key={node.key}" if node.key else ""
    cls = f" rdfClass={node.rdf_class}" if node.rdf_class else ""
    prop = f" rdfProperty={node.rdf_property}" if node.rdf_property else ""
    dtype = f" datatype={node.datatype}" if node.datatype else ""
    if node.iri in stack:
        return [f"{pad}- {node.label} ({kind}{key}) (recursive reference)"]
    text = f"{pad}- {node.label} ({kind}{key}{cls}{prop}{dtype})"
    if node.definition:
        text += f": {node.definition}"
    lines = [text]
    next_stack = stack | {node.iri}
    for child in node.children:
        lines.extend(_schema_node_lines(child, indent + 1, next_stack))
    if node.item is not None:
        lines.append(f"{pad}  item:")
        lines.extend(_schema_node_lines(node.item, indent + 2, next_stack))
    return lines


def _schema_lines_for_resolution(schema: ProjectSchema, resolution: ScopeResolution) -> list[str]:
    if resolution.kind == "project" or resolution.schema_node is None:
        lines: list[str] = []
        for child in schema.root.children:
            lines.extend(_schema_node_lines(child, 0))
        return lines
    node = resolution.schema_node
    lines = _schema_node_lines(node, 0)
    return lines


def _value_title(node: SchemaNode, value: dict) -> str:
    for key in ("title", "name", "term", "question"):
        raw = value.get(key)
        if raw is not None and str(raw).strip():
            return str(raw)
    ident = value.get("id")
    if ident is not None:
        return str(ident)
    return node.label


def _format_bullet(label: str, value: Any) -> list[str]:
    if isinstance(value, bool):
        text = "Yes" if value else "No"
    else:
        text = str(value)
    if "\n" not in text:
        return [f"- **{label}:** {text}"]
    lines = [f"- **{label}:**"]
    lines.extend("  " + line if line else "" for line in text.splitlines())
    return lines


def _value_lines(node: SchemaNode, value: Any, level: int, path: str) -> list[str]:
    lines: list[str] = []
    if node.kind == "dictionary":
        if not isinstance(value, dict):
            return lines
        for child in node.children:
            if child.key is None or child.key not in value or value[child.key] is None:
                continue
            raw = value[child.key]
            child_path = f"{path}.{child.key}" if path else str(child.key)
            if child.kind == "value":
                if isinstance(raw, str) and not raw.strip():
                    continue
                lines.extend(_format_bullet(child.label, raw))
            elif child.kind == "dictionary" and isinstance(raw, dict):
                heading = "#" * max(1, min(level, 6))
                lines.append(f"{heading} {_value_title(child, raw)}")
                lines.append("")
                lines.extend(_value_lines(child, raw, level + 1, child_path))
                lines.append("")
            elif child.kind == "array" and isinstance(raw, list):
                if not raw:
                    continue
                heading = "#" * max(1, min(level, 6))
                lines.append(f"{heading} {child.label}")
                lines.append("")
                if child.item is not None:
                    for idx, entry in enumerate(raw):
                        selector = (
                            str(entry.get("id"))
                            if isinstance(entry, dict) and entry.get("id") is not None
                            else str(idx)
                        )
                        entry_path = f"{child_path}/{selector}"
                        if child.item.kind == "value":
                            lines.extend(_format_bullet(str(idx + 1), entry))
                        elif child.item.kind == "dictionary" and isinstance(entry, dict):
                            sub_heading = "#" * max(1, min(level + 1, 6))
                            lines.append(f"{sub_heading} {_value_title(child.item, entry)}")
                            lines.append("")
                            lines.append(f"- **Path:** {entry_path}")
                            lines.extend(_value_lines(child.item, entry, level + 2, entry_path))
                            lines.append("")
        return lines
    if node.kind == "array":
        if not isinstance(value, list):
            return lines
        if node.item is not None:
            for idx, entry in enumerate(value):
                selector = (
                    str(entry.get("id"))
                    if isinstance(entry, dict) and entry.get("id") is not None
                    else str(idx)
                )
                entry_path = f"{path}/{selector}"
                if node.item.kind == "value":
                    lines.extend(_format_bullet(str(idx + 1), entry))
                    continue
                if not isinstance(entry, dict):
                    continue
                heading = "#" * max(1, min(level, 6))
                lines.append(f"{heading} {_value_title(node.item, entry)}")
                lines.append("")
                lines.append(f"- **Path:** {entry_path}")
                lines.extend(_value_lines(node.item, entry, level + 1, entry_path))
                lines.append("")
        return lines
    if value is not None:
        lines.extend(_format_bullet(node.label, value))
    return lines


def _value_at_scope_path(data: Any, path: str | None) -> Any:
    if path is None:
        return data
    current = data
    for segment in [part for part in path.split("/") if part]:
        if isinstance(current, dict):
            if segment in current:
                current = current[segment]
            else:
                return None
        elif isinstance(current, list):
            found = False
            if segment.isdigit():
                idx = int(segment)
                if 0 <= idx < len(current):
                    current = current[idx]
                    found = True
            if not found:
                for entry in current:
                    if isinstance(entry, dict):
                        for key in ("id", "name", "title", "term", "question"):
                            if key in entry and str(entry[key]) == segment:
                                current = entry
                                found = True
                                break
                    if found:
                        break
            if not found:
                return None
        else:
            return None
    return current


def _requirement_input_lines(
    schema: ProjectSchema,
    data: dict,
    resolution: ScopeResolution,
    *,
    base_iri: str,
    project_iri: URIRef,
) -> list[str]:
    entries = data.get("requirementInputs")
    if not isinstance(entries, list):
        return []
    lines: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        scope = entry.get("scope") if isinstance(entry.get("scope"), dict) else {}
        if resolution.kind == "part" and scope.get("kind") == "part":
            target = scope.get("target")
            try:
                target_res = resolve_scope_target(
                    schema,
                    data,
                    str(target),
                    base_iri=base_iri,
                    project_iri=project_iri,
                )
            except ScopeError:
                continue
            if not _contained(resolution, target_res):
                continue
        title = entry.get("title") or entry.get("id") or "Requirement input"
        lines.append(f"### {title}")
        lines.append("")
        lines.append(f"- **Identifier:** {entry.get('id')}")
        if entry.get("status"):
            lines.append(f"- **Status:** {entry.get('status')}")
        if entry.get("language"):
            lines.append(f"- **Language:** {entry.get('language')}")
        if scope:
            if scope.get("kind") == "part" and scope.get("target"):
                lines.append(f"- **Scope:** part {scope.get('target')}")
            elif scope.get("kind"):
                lines.append(f"- **Scope:** {scope.get('kind')}")
        lines.append("- **Text:**")
        text = entry.get("text")
        if isinstance(text, str):
            lines.extend(f"  > {line}" if line else "  >" for line in text.splitlines())
        lines.append("")
    return lines


def _open_question_lines(data: dict) -> list[str]:
    entries = data.get("openQuestions")
    if not isinstance(entries, list):
        return []
    lines: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        title = entry.get("question") or entry.get("title") or entry.get("id") or "Open question"
        lines.append(f"### {title}")
        lines.append("")
        for key in sorted(entry):
            if key in ("question", "title", "id"):
                continue
            value = entry.get(key)
            if value is None or (isinstance(value, str) and not value.strip()):
                continue
            label = key.replace("_", " ").strip()
            label = label[:1].upper() + label[1:]
            if isinstance(value, list):
                for item in value:
                    lines.extend(_format_bullet(label, item))
            else:
                lines.extend(_format_bullet(label, value))
        lines.append("")
    return lines


def build_analysis_packet(
    schema: ProjectSchema,
    data: dict,
    config: dict,
    scope: str = "project",
) -> tuple[str, dict]:
    """Build the deterministic Markdown analysis packet for a project or part."""
    base_iri = config["baseIri"]
    project_iri = URIRef(config["projectIri"])
    resolution = resolve_scope_target(
        schema, data, scope, base_iri=base_iri, project_iri=project_iri
    )
    scope_label = (
        "project (whole program)"
        if resolution.kind == "project"
        else f"{resolution.path} ({resolution.target_iri})"
    )
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    project_name = project.get("label") or project.get("name") or config.get("name") or "Project"

    body: list[str] = []
    body.append("## Allowed schema")
    body.append("")
    body.extend(_schema_lines_for_resolution(schema, resolution))
    body.append("")

    body.append("## Current values")
    body.append("")
    scope_value = _value_at_scope_path(data, resolution.path)
    if resolution.schema_node is not None and scope_value is not None:
        body.extend(
            _value_lines(
                resolution.schema_node,
                scope_value,
                3,
                resolution.path or "project",
            )
        )
    else:
        body.append("_No stored values in this scope._")
    body.append("")

    body.append("## Requirement inputs")
    body.append("")
    input_lines = _requirement_input_lines(
        schema,
        data,
        resolution,
        base_iri=base_iri,
        project_iri=project_iri,
    )
    body.extend(input_lines or ["_No requirement inputs in this scope._"])
    body.append("")

    body.append("## Open questions")
    body.append("")
    question_lines = _open_question_lines(data)
    body.extend(question_lines or ["_No open questions._"])

    header_base = [
        "# Design Analysis Packet",
        "",
        f"- **Project:** {project_name}",
        f"- **Project ID:** {config['projectIri']}",
        f"- **Scope:** {scope_label}",
        f"- **Schema version:** {schema.version}",
    ]
    pre_digest = "\n".join(header_base + [""] + body).rstrip() + "\n"
    digest = "sha256:" + sha256_hex(pre_digest)
    header = header_base + [f"- **Packet digest:** {digest}"]
    packet = "\n".join(header + [""] + body).rstrip() + "\n"
    info = {
        "resolution": resolution,
        "digest": digest,
        "iri": str(content_iri("packet", normalize_text(packet))),
        "scopeLabel": scope_label,
        "schemaLines": _schema_lines_for_resolution(schema, resolution),
    }
    return packet, info


# -- Prompts -----------------------------------------------------------------


def _analysis_messages(packet: str) -> list[dict]:
    user = (
        "Analyze this design packet for the selected scope.\n\n"
        + packet
        + "\n\nEnumerate potential content in these six categories:\n"
        "- requirements\n- design elements\n- layouts\n- themes\n"
        "- software platform elements\n- hardware platform elements\n\n"
        "For each item give a short name, description, rationale, affected scope or "
        "path, confidence from 0 to 1, assumptions, open questions, and evidence. "
        "Return Markdown prose grouped by category. Do not write Turtle and do not "
        "invent project identifiers."
    )
    return [
        {"role": "system", "content": ANALYST_SYSTEM},
        {"role": "user", "content": user},
    ]


def _allowed_mapping_lines(schema: ProjectSchema) -> list[str]:
    requirement_item = schema.root.child_by_key("requirements").item
    element_item = schema.root.child_by_key("elements").item
    design = schema.root.child_by_key("design")
    platform = schema.root.child_by_key("platform")
    layout_item = design.child_by_key("layouts").item
    theme_item = design.child_by_key("themes").item
    software_item = platform.child_by_key("software").item
    hardware_item = platform.child_by_key("hardware").item
    entries = (
        ("requirements", "requirements", requirement_item),
        ("designElements", "elements", element_item),
        ("layouts", "design.layouts", layout_item),
        ("themes", "design.themes", theme_item),
        ("softwarePlatforms", "platform.software", software_item),
        ("hardwarePlatforms", "platform.hardware", hardware_item),
    )
    lines: list[str] = []
    for group, section, node in entries:
        cls = node.rdf_class.split("#")[-1] if node and node.rdf_class else "?"
        fields = ", ".join(child.key for child in node.children if child.key)
        lines.append(f"- {group} -> {section} ({cls}): {fields}")
    return lines


def _extraction_messages(
    analysis_text: str,
    schema: ProjectSchema,
    resolution: ScopeResolution,
) -> list[dict]:
    scope_label = (
        "project (whole program)"
        if resolution.kind == "project"
        else f"{resolution.path} ({resolution.target_iri})"
    )
    user = (
        f"Selected scope: {scope_label}.\n\n"
        "## Analysis Markdown\n\n"
        + analysis_text
        + "\n\n## Allowed target classes and fields\n\n"
        + "\n".join(_allowed_mapping_lines(schema))
        + "\n\n## Validation rules\n\n"
        "- Use only the six candidate groups and the listed fields.\n"
        "- Every candidate needs a unique ref. Duplicate refs and duplicate candidates "
        "in the same result are rejected.\n"
        "- scopePath must name an existing project part inside the selected scope.\n"
        "- references must name candidate refs from this result or known project "
        "ULIDs or project paths.\n"
        "- derivedFromInputId must name a known requirement input ULID.\n"
        "- Hardware quantity must be a non-negative integer. Hardware specifications "
        "must be text, a list of strings, or a string map.\n"
        "- Do not invent project ULIDs; the converter assigns lowercase ULIDs.\n"
        "- Never write Turtle or RDF."
    )
    return [
        {"role": "system", "content": EXTRACT_SYSTEM},
        {"role": "user", "content": user},
    ]


# -- File helpers ------------------------------------------------------------


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _analysis_output_path(project_dir: Path, output: str | None) -> Path:
    analysis_dir = (project_dir / "llm" / "analysis").resolve()
    raw = output or "llm/analysis/analysis.md"
    path = Path(raw)
    if not path.is_absolute():
        path = project_dir / path
    resolved = path.resolve()
    if resolved != analysis_dir and analysis_dir not in resolved.parents:
        raise ProjectError(
            f"--output must stay inside {analysis_dir}: {raw}"
        )
    return resolved


# -- Analyze -----------------------------------------------------------------


def analyze_project(
    project: str | None = None,
    *,
    scope: str = "project",
    output: str | None = None,
    model: Any = None,
    agent_factory: Any = None,
    now: Any = None,
) -> dict:
    project_dir, config, schema, _graph, data = load_project(project)
    base_iri = config["baseIri"]
    project_iri = URIRef(config["projectIri"])
    resolution = resolve_scope_target(
        schema, data, scope, base_iri=base_iri, project_iri=project_iri
    )
    packet, info = build_analysis_packet(schema, data, config, scope)
    packet_iri = URIRef(info["iri"])
    output_path = _analysis_output_path(project_dir, output)
    messages = _analysis_messages(packet)
    result = agno_adapter.generate_text(
        messages,
        project=str(project_dir),
        model=model,
        media_type="text/markdown",
        output_for=str(resolution.target_iri),
        derived_from=[str(packet_iri)],
        agent_factory=agent_factory,
        now=now,
    )
    analysis_text = result.output if isinstance(result.output, str) else str(result.output)
    store = result.store if isinstance(result.store, ProvenanceStore) else ProvenanceStore.load(
        project_dir / PROVENANCE_FILE
    )
    store.ensure_design_analysis_packet(
        packet,
        scope_kind=resolution.kind,
        scope_path=resolution.path,
        scope_iri=resolution.target_iri,
        project_iri=project_iri,
    )
    runs = store.graph("runs")
    runs.add((URIRef(result.run_iri), PROV.used, packet_iri))
    try:
        store.validate()
        store.save(project_dir / PROVENANCE_FILE)
    except (ProvenanceError, OSError) as exc:
        raise LLMError(str(exc)) from exc
    packet_slug = "project" if resolution.kind == "project" else _slug(resolution.path or "part")
    packet_digest = info["digest"].split(":", 1)[1]
    packet_path = project_dir / "llm" / "analysis" / "packets" / f"{packet_slug}-{packet_digest[:12]}.md"
    _atomic_write(packet_path, packet)
    _atomic_write(output_path, analysis_text)
    return {
        "action": "llm analyze",
        "ok": True,
        "scope": {
            "kind": resolution.kind,
            "path": resolution.path,
            "targetIri": str(resolution.target_iri),
        },
        "packet": {
            "iri": str(packet_iri),
            "digest": info["digest"],
            "file": str(packet_path),
        },
        "output": {
            "iri": result.output_iri,
            "file": str(output_path),
            "runId": result.run_id,
            "runIri": result.run_iri,
        },
        "model": result.model,
        "modelProvider": result.model_provider,
        "usage": result.usage,
        "provenanceFile": str(project_dir / PROVENANCE_FILE),
    }


# -- Extraction conversion ---------------------------------------------------


def _find_text_output(store: ProvenanceStore, analysis_text: str) -> URIRef | None:
    outputs = store.graph("outputs")
    wanted = normalize_text(analysis_text)
    matches: list[URIRef] = []
    for iri in outputs.subjects(RDF.type, LLM.TextOutput):
        if not isinstance(iri, URIRef):
            continue
        text_value = next(outputs.objects(iri, LLM.text), None)
        if text_value is not None and normalize_text(str(text_value)) == wanted:
            matches.append(iri)
    return sorted(matches, key=str)[0] if matches else None


def _find_packet_for(
    store: ProvenanceStore,
    analysis_output: URIRef | None,
    resolution: ScopeResolution,
) -> URIRef | None:
    prompts = store.graph("prompts")
    runs = store.graph("runs")
    outputs = store.graph("outputs")
    if analysis_output is not None:
        for run in sorted(outputs.subjects(PROV.wasGeneratedBy, analysis_output), key=str):
            for used in sorted(runs.objects(run, PROV.used), key=str):
                if isinstance(used, URIRef) and (used, RDF.type, LLM.DesignAnalysisPacket) in prompts:
                    return used
    predicate = LLM.appliesToProject if resolution.kind == "project" else LLM.appliesToPart
    candidates = sorted(
        {
            iri
            for iri in prompts.subjects(RDF.type, LLM.DesignAnalysisPacket)
            if isinstance(iri, URIRef) and (iri, predicate, resolution.target_iri) in prompts
        },
        key=str,
    )
    return candidates[0] if candidates else None


def _normalize_specifications(value: Any, group: str, ref: str) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        if not all(isinstance(item, str) for item in value):
            raise ProjectError(f"{group} candidate {ref!r}: specifications list must contain strings")
        return "; ".join(item for item in value if item.strip())
    if isinstance(value, dict):
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
            raise ProjectError(f"{group} candidate {ref!r}: specifications map must contain strings")
        return "; ".join(f"{key}: {value[key]}" for key in sorted(value))
    raise ProjectError(
        f"{group} candidate {ref!r}: specifications must be text, a string list, or a string map"
    )


def _normalize_enum(value: Any, allowed: set[str], field: str, group: str, ref: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ProjectError(f"{group} candidate {ref!r}: {field} must be a string")
    text = " ".join(value.strip().lower().replace("-", " ").split())
    aliases = {
        "master detail": "master-detail",
        "dataconcept": "data concept",
        "data concept": "data concept",
        "operation system": "operating system",
        "os": "operating system",
    }
    text = aliases.get(text, text)
    if text not in allowed:
        raise ProjectError(
            f"{group} candidate {ref!r}: {field} {value!r} is not one of {sorted(allowed)}"
        )
    return text


def _join_text_list(value: Any, field: str, group: str, ref: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ProjectError(f"{group} candidate {ref!r}: {field} must be a list of strings")
    text = "\n".join(item for item in value if item.strip())
    return text or None


def _string_list(value: Any, field: str, group: str, ref: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ProjectError(f"{group} candidate {ref!r}: {field} must be a list of strings")
    return [item for item in value if item.strip()]


def _candidate_scope(
    schema: ProjectSchema,
    data: dict,
    selected: ScopeResolution,
    raw_scope: str | None,
    *,
    base_iri: str,
    project_iri: URIRef,
) -> ScopeResolution:
    if raw_scope is None or not str(raw_scope).strip():
        return selected
    if not isinstance(raw_scope, str):
        raise ProjectError("scopePath must be a string")
    try:
        target = _resolve_scope_for_target(
            schema,
            data,
            raw_scope,
            base_iri=base_iri,
            project_iri=project_iri,
            selected=selected,
        )
    except ScopeError as exc:
        raise ProjectError(f"scopePath {raw_scope!r} does not resolve: {exc}") from exc
    if not _contained(selected, target):
        raise ProjectError(
            f"scopePath {raw_scope!r} is outside selected scope {selected.path or 'project'}"
        )
    return target


def _collect_existing_keys(data: dict) -> dict[str, set[str]]:
    keys: dict[str, set[str]] = {
        "requirements": set(),
        "elements": set(),
        "layouts": set(),
        "themes": set(),
        "software": set(),
        "hardware": set(),
    }

    def add(group: str, entry: Any) -> None:
        if not isinstance(entry, dict):
            return
        name = entry.get("name") or entry.get("title")
        if name is not None and str(name).strip():
            keys[group].add(_slug(name))

    requirements = data.get("requirements")
    if isinstance(requirements, list):
        for entry in requirements:
            add("requirements", entry)
    design = data.get("design") if isinstance(data.get("design"), dict) else {}
    for key in ("layouts", "themes"):
        values = design.get(key)
        if isinstance(values, list):
            for entry in values:
                add(key, entry)
    platform = data.get("platform") if isinstance(data.get("platform"), dict) else {}
    for key in ("software", "hardware"):
        values = platform.get(key)
        if isinstance(values, list):
            for entry in values:
                add(key, entry)

    elements = data.get("elements")
    if isinstance(elements, list):
        stack = list(elements)
        while stack:
            entry = stack.pop()
            if not isinstance(entry, dict):
                continue
            add("elements", entry)
            children = entry.get("children")
            if isinstance(children, list):
                stack.extend(children)
    return keys


def _strip_proposed(items: list, recursive: bool = False) -> list:
    kept: list = []
    for entry in items:
        if not isinstance(entry, dict):
            kept.append(entry)
            continue
        if entry.get("origin") == "llm" and entry.get("status") == "proposed":
            continue
        if recursive:
            entry = dict(entry)
            children = entry.get("children")
            if isinstance(children, list):
                entry["children"] = _strip_proposed(children, recursive=True)
        kept.append(entry)
    return kept


def _validate_reference(
    schema: ProjectSchema,
    data: dict,
    selected: ScopeResolution,
    ref: str,
    *,
    base_iri: str,
    project_iri: URIRef,
    group: str,
    candidate_ref: str,
) -> tuple[str, URIRef | None]:
    try:
        target = resolve_scope_target(
            schema, data, ref, base_iri=base_iri, project_iri=project_iri
        )
    except ScopeError as exc:
        raise ProjectError(
            f"{group} candidate {candidate_ref!r}: unknown reference {ref!r}"
        ) from exc
    if not _contained(selected, target):
        raise ProjectError(
            f"{group} candidate {candidate_ref!r}: reference {ref!r} is outside selected scope"
        )
    if is_ulid(ref):
        return ref, target.target_iri
    return target.path or ref, target.target_iri


def convert_candidates(
    schema: ProjectSchema,
    data: dict,
    config: dict,
    extraction: dict,
    selected: ScopeResolution,
    *,
    replace_proposals: bool = False,
) -> dict:
    """Validate extracted candidates and return updated project data plus records."""
    base_iri = config["baseIri"]
    project_iri = URIRef(config["projectIri"])
    updated = copy.deepcopy(data)
    if replace_proposals:
        if isinstance(updated.get("requirements"), list):
            updated["requirements"] = _strip_proposed(updated["requirements"])
        if isinstance(updated.get("elements"), list):
            updated["elements"] = _strip_proposed(updated["elements"], recursive=True)
        design = updated.get("design")
        if isinstance(design, dict):
            for key in ("layouts", "themes"):
                if isinstance(design.get(key), list):
                    design[key] = _strip_proposed(design[key])
        platform = updated.get("platform")
        if isinstance(platform, dict):
            for key in ("software", "hardware"):
                if isinstance(platform.get(key), list):
                    platform[key] = _strip_proposed(platform[key])

    existing_keys = _collect_existing_keys(updated)
    warnings: list[str] = []
    records: list[dict] = []
    ref_map: dict[str, dict] = {}
    match_keys: dict[str, str] = {}

    section_nodes = {
        "requirements": schema.root.child_by_key("requirements").item,
        "elements": schema.root.child_by_key("elements").item,
        "layouts": schema.root.child_by_key("design").child_by_key("layouts").item,
        "themes": schema.root.child_by_key("design").child_by_key("themes").item,
        "software": schema.root.child_by_key("platform").child_by_key("software").item,
        "hardware": schema.root.child_by_key("platform").child_by_key("hardware").item,
    }

    raw_groups = (
        ("requirements", "requirements", "requirements", extraction.get("requirements") or []),
        ("designElements", "elements", "elements", extraction.get("designElements") or []),
        ("layouts", "layouts", "layouts", extraction.get("layouts") or []),
        ("themes", "themes", "themes", extraction.get("themes") or []),
        ("softwarePlatforms", "software", "software", extraction.get("softwarePlatforms") or []),
        ("hardwarePlatforms", "hardware", "hardware", extraction.get("hardwarePlatforms") or []),
    )

    for group, section_key, key_group, entries in raw_groups:
        if not isinstance(entries, list):
            raise ProjectError(f"{group} must be a list of candidates")
        for raw in entries:
            if not isinstance(raw, dict):
                raise ProjectError(f"{group} candidate must be an object")
            rec = dict(raw)
            ref = rec.get("ref")
            if not isinstance(ref, str) or not ref.strip():
                raise ProjectError(f"{group} candidate needs a non-empty ref")
            ref = ref.strip()
            if ref in ref_map:
                raise ProjectError(f"duplicate candidate ref {ref!r} in extraction")
            name = rec.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ProjectError(f"{group} candidate {ref!r} needs a non-empty name")
            description = rec.get("description")
            if description is None:
                description = ""
            if not isinstance(description, str):
                raise ProjectError(f"{group} candidate {ref!r}: description must be a string")
            confidence = rec.get("confidence")
            if confidence is not None:
                if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                    raise ProjectError(f"{group} candidate {ref!r}: confidence must be a number")
                if confidence < 0 or confidence > 1:
                    raise ProjectError(f"{group} candidate {ref!r}: confidence must be from 0 to 1")
            key = _slug(name)
            match_key = f"{section_key}:{key}"
            if match_key in match_keys:
                raise ProjectError(
                    f"duplicate candidate {match_key} at refs {match_keys[match_key]!r} and {ref!r}"
                )
            match_keys[match_key] = ref
            if key in existing_keys.get(section_key, set()):
                warnings.append(f"duplicate candidate match for {match_key}")
            rec["id"] = new_ulid()
            rec["ref"] = ref
            rec["group"] = group
            rec["section_key"] = section_key
            rec["rdf_class"] = section_nodes[section_key].rdf_class
            rec["_entry_path"] = [section_key, rec["id"]]
            rec["scope_resolution"] = _candidate_scope(
                schema,
                data,
                selected,
                rec.get("scopePath"),
                base_iri=base_iri,
                project_iri=project_iri,
            )
            ref_map[ref] = rec
            records.append(rec)

    # Resolve references after all IDs exist.
    for rec in records:
        group = rec["group"]
        ref = rec["ref"]
        references = rec.get("references") or []
        if not isinstance(references, list) or not all(isinstance(item, str) for item in references):
            raise ProjectError(f"{group} candidate {ref!r}: references must be a list of strings")
        resolved_refs: list[str] = []
        for target_ref in references:
            target_ref = target_ref.strip()
            if not target_ref:
                raise ProjectError(f"{group} candidate {ref!r}: empty reference")
            if target_ref in ref_map:
                resolved_refs.append(ref_map[target_ref]["id"])
                continue
            value, _iri = _validate_reference(
                schema,
                data,
                selected,
                target_ref,
                base_iri=base_iri,
                project_iri=project_iri,
                group=group,
                candidate_ref=ref,
            )
            resolved_refs.append(value)
        rec["resolved_references"] = resolved_refs
        derived_id = rec.get("derivedFromInputId")
        rec["derived_from_input"] = None
        if derived_id is not None:
            if not isinstance(derived_id, str) or not derived_id.strip():
                raise ProjectError(f"{group} candidate {ref!r}: derivedFromInputId must be a ULID")
            derived_id = derived_id.strip()
            inputs = data.get("requirementInputs") if isinstance(data.get("requirementInputs"), list) else []
            match = next(
                (
                    item
                    for item in inputs
                    if isinstance(item, dict) and item.get("id") == derived_id
                ),
                None,
            )
            if match is None:
                raise ProjectError(
                    f"{group} candidate {ref!r}: unknown derivedFromInputId {derived_id!r}"
                )
            if selected.kind == "part":
                scope = match.get("scope") if isinstance(match.get("scope"), dict) else {}
                if scope.get("kind") == "part" and scope.get("target"):
                    try:
                        input_res = resolve_scope_target(
                            schema,
                            data,
                            str(scope.get("target")),
                            base_iri=base_iri,
                            project_iri=project_iri,
                        )
                    except ScopeError as exc:
                        raise ProjectError(
                            f"{group} candidate {ref!r}: derived input scope is invalid"
                        ) from exc
                    if not _contained(selected, input_res):
                        raise ProjectError(
                            f"{group} candidate {ref!r}: derived input {derived_id!r} is outside selected scope"
                        )
            rec["derived_from_input"] = {
                "id": derived_id,
                "iri": _iri_for_parts(base_iri, ["requirementInputs", derived_id]),
            }

    def metadata(rec: dict) -> dict:
        entry: dict[str, Any] = {
            "id": rec["id"],
            "status": "proposed",
            "origin": "llm",
        }
        description = rec.get("description")
        if isinstance(description, str) and description.strip():
            entry["description"] = description
        rationale = rec.get("rationale")
        if isinstance(rationale, str) and rationale.strip():
            entry["rationale"] = rationale
        evidence = _join_text_list(
            rec.get("evidence"), "evidence", rec["group"], rec["ref"]
        )
        if evidence:
            entry["evidence"] = evidence
        if rec.get("confidence") is not None:
            entry["confidence"] = rec["confidence"]
        return entry

    def build_requirement(rec: dict) -> dict:
        entry = metadata(rec)
        entry["title"] = rec["name"]
        if rec.get("priority") is not None:
            if not isinstance(rec["priority"], str):
                raise ProjectError(f"requirements candidate {rec['ref']!r}: priority must be a string")
            entry["priority"] = rec["priority"]
        if rec.get("mandatory") is not None:
            if not isinstance(rec["mandatory"], bool):
                raise ProjectError(f"requirements candidate {rec['ref']!r}: mandatory must be a boolean")
            entry["mandatory"] = rec["mandatory"]
        criteria = _string_list(
            rec.get("acceptanceCriteria"), "acceptanceCriteria", "requirements", rec["ref"]
        )
        if criteria:
            entry["acceptanceCriteria"] = [{"description": text} for text in criteria]
        scope = rec["scope_resolution"]
        if scope.kind == "part" and scope.path:
            entry["scope"] = scope.path
        return entry

    elements_by_ref = {
        rec["ref"]: rec for rec in records if rec["section_key"] == "elements"
    }
    child_refs: set[str] = set()
    for rec in elements_by_ref.values():
        children = rec.get("children") or []
        if not isinstance(children, list) or not all(isinstance(item, str) for item in children):
            raise ProjectError(
                f"designElements candidate {rec['ref']!r}: children must be a list of refs"
            )
        for child in children:
            if child not in elements_by_ref:
                raise ProjectError(
                    f"designElements candidate {rec['ref']!r}: unknown child ref {child!r}"
                )
            child_refs.add(child)

    def build_element(rec: dict, parent_parts: list[str], stack: tuple[str, ...]) -> dict:
        if rec["ref"] in stack:
            raise ProjectError(f"designElements cycle at ref {rec['ref']!r}")
        entry = metadata(rec)
        entry["name"] = rec["name"]
        kind = _normalize_enum(
            rec.get("kind"), DESIGN_ELEMENT_KINDS, "kind", "designElements", rec["ref"]
        )
        if kind:
            entry["kind"] = kind
        if rec.get("owner") is not None:
            if not isinstance(rec["owner"], str):
                raise ProjectError(
                    f"designElements candidate {rec['ref']!r}: owner must be a string"
                )
            entry["owner"] = rec["owner"]
        if rec["resolved_references"]:
            entry["references"] = rec["resolved_references"]
        rec["_entry_path"] = parent_parts + [rec["id"]]
        rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
        children = rec.get("children") or []
        if children:
            entry["children"] = [
                build_element(
                    elements_by_ref[child],
                    rec["_entry_path"] + ["children"],
                    stack + (rec["ref"],),
                )
                for child in children
            ]
        return entry

    def build_layout(rec: dict) -> dict:
        entry = metadata(rec)
        entry["name"] = rec["name"]
        layout_type = _normalize_enum(
            rec.get("layoutType"), LAYOUT_TYPES, "layoutType", "layouts", rec["ref"]
        )
        if layout_type:
            entry["layoutType"] = layout_type
        for field, key in (("regions", "regions"), ("breakpoints", "breakpoints"), ("constraints", "constraints")):
            values = _string_list(rec.get(field), field, "layouts", rec["ref"])
            if values:
                entry[key] = values
        return entry

    def build_theme(rec: dict) -> dict:
        entry = metadata(rec)
        entry["name"] = rec["name"]
        for key in ("palette", "typography", "spacing", "density", "motion"):
            value = rec.get(key)
            if value is not None:
                if not isinstance(value, str):
                    raise ProjectError(f"themes candidate {rec['ref']!r}: {key} must be a string")
                entry[key] = value
        token_values = _string_list(rec.get("tokenValues"), "tokenValues", "themes", rec["ref"])
        if token_values:
            entry["tokenValues"] = token_values
        return entry

    def build_software(rec: dict) -> dict:
        entry = metadata(rec)
        entry["name"] = rec["name"]
        technology_type = _normalize_enum(
            rec.get("technologyType"),
            TECHNOLOGY_TYPES,
            "technologyType",
            "softwarePlatforms",
            rec["ref"],
        )
        if technology_type:
            entry["technologyType"] = technology_type
        for key in ("version", "role"):
            value = rec.get(key)
            if value is not None:
                if not isinstance(value, str):
                    raise ProjectError(
                        f"softwarePlatforms candidate {rec['ref']!r}: {key} must be a string"
                    )
                entry[key] = value
        constraints = _string_list(
            rec.get("constraints"), "constraints", "softwarePlatforms", rec["ref"]
        )
        if constraints:
            entry["constraints"] = constraints
        return entry

    def build_hardware(rec: dict) -> dict:
        entry = metadata(rec)
        entry["name"] = rec["name"]
        hardware_type = _normalize_enum(
            rec.get("hardwareType"),
            HARDWARE_TYPES,
            "hardwareType",
            "hardwarePlatforms",
            rec["ref"],
        )
        if hardware_type:
            entry["hardwareType"] = hardware_type
        quantity = rec.get("quantity")
        if quantity is not None:
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
                raise ProjectError(
                    f"hardwarePlatforms candidate {rec['ref']!r}: quantity must be a non-negative integer"
                )
            entry["quantity"] = quantity
        specifications = _normalize_specifications(
            rec.get("specifications"), "hardwarePlatforms", rec["ref"]
        )
        if specifications:
            entry["specifications"] = specifications
        constraints = _string_list(
            rec.get("constraints"), "constraints", "hardwarePlatforms", rec["ref"]
        )
        if constraints:
            entry["constraints"] = constraints
        return entry

    new_entries: dict[str, list[dict]] = {
        "requirements": [],
        "elements": [],
        "layouts": [],
        "themes": [],
        "software": [],
        "hardware": [],
    }
    for rec in records:
        if rec["section_key"] == "requirements":
            rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
            new_entries["requirements"].append(build_requirement(rec))
        elif rec["section_key"] == "layouts":
            rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
            new_entries["layouts"].append(build_layout(rec))
        elif rec["section_key"] == "themes":
            rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
            new_entries["themes"].append(build_theme(rec))
        elif rec["section_key"] == "software":
            rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
            new_entries["software"].append(build_software(rec))
        elif rec["section_key"] == "hardware":
            rec["iri"] = _iri_for_parts(base_iri, rec["_entry_path"])
            new_entries["hardware"].append(build_hardware(rec))
    for rec in records:
        if rec["section_key"] == "elements" and rec["ref"] not in child_refs:
            new_entries["elements"].append(build_element(rec, ["elements"], ()))

    def append(section: str, entries: list[dict]) -> None:
        if not entries:
            return
        current = updated.get(section)
        if current is None:
            updated[section] = list(entries)
        elif isinstance(current, list):
            current.extend(entries)
        else:
            raise ProjectError(f"{section} must be a JSON array")

    append("requirements", new_entries["requirements"])
    append("elements", new_entries["elements"])
    if new_entries["layouts"] or new_entries["themes"]:
        design = updated.get("design")
        if design is None:
            design = {}
            updated["design"] = design
        if not isinstance(design, dict):
            raise ProjectError("design must be a JSON object")
        if new_entries["layouts"]:
            design.setdefault("layouts", [])
            if not isinstance(design["layouts"], list):
                raise ProjectError("design.layouts must be a JSON array")
            design["layouts"].extend(new_entries["layouts"])
        if new_entries["themes"]:
            design.setdefault("themes", [])
            if not isinstance(design["themes"], list):
                raise ProjectError("design.themes must be a JSON array")
            design["themes"].extend(new_entries["themes"])
    if new_entries["software"] or new_entries["hardware"]:
        platform = updated.get("platform")
        if platform is None:
            platform = {}
            updated["platform"] = platform
        if not isinstance(platform, dict):
            raise ProjectError("platform must be a JSON object")
        if new_entries["software"]:
            platform.setdefault("software", [])
            if not isinstance(platform["software"], list):
                raise ProjectError("platform.software must be a JSON array")
            platform["software"].extend(new_entries["software"])
        if new_entries["hardware"]:
            platform.setdefault("hardware", [])
            if not isinstance(platform["hardware"], list):
                raise ProjectError("platform.hardware must be a JSON array")
            platform["hardware"].extend(new_entries["hardware"])

    try:
        validate_value(schema.root, updated, "project", require_required=True)
        inspect_hierarchy(updated)
    except (SchemaError, ProjectError) as exc:
        raise ProjectError(f"extracted candidates failed project validation: {exc}") from exc
    return {"data": updated, "records": records, "warnings": warnings}


# -- Extract -----------------------------------------------------------------


def _candidate_provenance_triples(
    rec: dict,
    *,
    run_iri: URIRef,
    structured_output_iri: URIRef,
    analysis_output_iri: URIRef | None,
    packet_iri: URIRef | None,
    project_iri: URIRef,
) -> list[tuple]:
    subject = rec["iri"]
    triples: list[tuple] = [
        (subject, RDF.type, rec["rdf_class"]),
        (subject, CORE.id, Literal(rec["id"])),
        (subject, PROV.wasGeneratedBy, run_iri),
        (subject, PROV.wasDerivedFrom, structured_output_iri),
        (subject, LLM.extractedFrom, structured_output_iri),
        (subject, LLM.proposalStatus, Literal("proposed")),
    ]
    if analysis_output_iri is not None:
        triples.append((subject, PROV.wasDerivedFrom, analysis_output_iri))
        triples.append((subject, LLM.derivedFromAnalysis, analysis_output_iri))
    if packet_iri is not None:
        triples.append((subject, PROV.wasDerivedFrom, packet_iri))
    scope = rec["scope_resolution"]
    if scope.kind == "project":
        triples.append((subject, LLM.appliesToProject, project_iri))
    else:
        triples.append((subject, LLM.appliesToPart, scope.target_iri))
        if scope.path:
            triples.append((subject, LLM.scopePath, Literal(scope.path)))
    derived = rec.get("derived_from_input")
    if derived:
        triples.append((subject, PROV.wasDerivedFrom, derived["iri"]))
        if rec["section_key"] == "requirements":
            triples.append((subject, LLM.derivedFromRequirementInput, derived["iri"]))
            triples.append((derived["iri"], LLM.hasDerivedRequirement, subject))
    return triples


def extract_project(
    project: str | None = None,
    *,
    analysis: str,
    scope: str = "project",
    replace_proposals: bool = False,
    model: Any = None,
    agent_factory: Any = None,
    now: Any = None,
) -> dict:
    project_dir, config, schema, graph, data = load_project(project)
    base_iri = config["baseIri"]
    project_iri = URIRef(config["projectIri"])
    selected = resolve_scope_target(
        schema, data, scope, base_iri=base_iri, project_iri=project_iri
    )
    analysis_path = Path(analysis)
    if not analysis_path.is_absolute() and not analysis_path.exists():
        candidate_path = project_dir / analysis_path
        if candidate_path.exists():
            analysis_path = candidate_path
    try:
        analysis_text = analysis_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectError(f"cannot read --analysis {analysis}: {exc}") from exc
    if not analysis_text.strip():
        raise ProjectError("analysis Markdown is empty")

    provenance_path = project_dir / PROVENANCE_FILE
    try:
        store = ProvenanceStore.load(provenance_path)
    except ProvenanceError as exc:
        raise ProjectError(str(exc)) from exc
    analysis_output_iri = _find_text_output(store, analysis_text)
    packet_iri = _find_packet_for(store, analysis_output_iri, selected)

    try:
        from .dto import DesignAnalysisExtraction
    except Exception as exc:
        raise LLMUnavailableError(
            "Pydantic is not available; install the optional 'llm' extra"
        ) from exc

    messages = _extraction_messages(analysis_text, schema, selected)
    derived = [str(analysis_output_iri)] if analysis_output_iri is not None else None
    result = agno_adapter.extract_structured(
        messages,
        DesignAnalysisExtraction,
        project=str(project_dir),
        model=model,
        schema_version="1",
        derived_from=derived,
        agent_factory=agent_factory,
        now=now,
    )
    extraction_value = result.output
    if hasattr(extraction_value, "model_dump"):
        extraction = extraction_value.model_dump(mode="json")
    elif isinstance(extraction_value, dict):
        extraction = extraction_value
    else:
        extraction = DesignAnalysisExtraction.model_validate(extraction_value).model_dump(
            mode="json"
        )

    converted = convert_candidates(
        schema,
        data,
        config,
        extraction,
        selected,
        replace_proposals=replace_proposals,
    )
    updated = converted["data"]
    records = converted["records"]
    warnings = converted["warnings"]

    new_graph = json_to_graph(
        updated, schema.root, project_iri, base_iri
    )
    run_iri = URIRef(result.run_iri)
    structured_output_iri = URIRef(result.structured_output_iri or result.output_iri)
    for rec in records:
        for triple in _candidate_provenance_triples(
            rec,
            run_iri=run_iri,
            structured_output_iri=structured_output_iri,
            analysis_output_iri=analysis_output_iri,
            packet_iri=packet_iri,
            project_iri=project_iri,
        ):
            new_graph.add(triple)

    store = result.store if isinstance(result.store, ProvenanceStore) else store
    candidates_graph = store.graph("candidates")
    runs_graph = store.graph("runs")
    for rec in records:
        for triple in _candidate_provenance_triples(
            rec,
            run_iri=run_iri,
            structured_output_iri=structured_output_iri,
            analysis_output_iri=analysis_output_iri,
            packet_iri=packet_iri,
            project_iri=project_iri,
        ):
            candidates_graph.add(triple)
        candidates_graph.add((rec["iri"], CORE.name, Literal(rec["name"])))
    if analysis_output_iri is not None:
        runs_graph.add((run_iri, PROV.used, analysis_output_iri))
    if packet_iri is not None:
        runs_graph.add((run_iri, PROV.used, packet_iri))
    graph_node = URIRef(base_iri + "graph-instances")
    store.graph("outputs").add((structured_output_iri, LLM.representsRdfGraph, graph_node))
    store.graph("outputs").add((graph_node, RDF.type, PROV.NamedGraph))

    try:
        store.validate()
    except ProvenanceError as exc:
        raise ProjectError(str(exc)) from exc

    _write_project_graph(project_dir, config, schema, new_graph)
    try:
        store.save(provenance_path)
    except Exception as exc:
        # Restore the prior project graph if provenance cannot be saved.
        _write_project_graph(project_dir, config, schema, graph)
        raise ProjectError(f"cannot save provenance: {exc}") from exc

    counts = {
        "requirements": 0,
        "designElements": 0,
        "layouts": 0,
        "themes": 0,
        "softwarePlatforms": 0,
        "hardwarePlatforms": 0,
    }
    for rec in records:
        counts[rec["group"]] += 1
    return {
        "action": "llm extract",
        "ok": True,
        "scope": {
            "kind": selected.kind,
            "path": selected.path,
            "targetIri": str(selected.target_iri),
        },
        "counts": counts,
        "created": [
            {
                "id": rec["id"],
                "group": rec["group"],
                "name": rec["name"],
                "iri": str(rec["iri"]),
            }
            for rec in records
        ],
        "warnings": warnings,
        "runId": result.run_id,
        "runIri": result.run_iri,
        "structuredOutputIri": str(structured_output_iri),
        "analysisOutputIri": str(analysis_output_iri) if analysis_output_iri else None,
        "analysisPacketIri": str(packet_iri) if packet_iri else None,
        "model": result.model,
        "modelProvider": result.model_provider,
        "usage": result.usage,
        "provenanceFile": str(provenance_path),
        "rdfFile": str(project_dir / config["rdfFile"]),
    }
