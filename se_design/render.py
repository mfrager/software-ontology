"""Deterministic Markdown rendering from project JSON using the SKOS section order."""
from __future__ import annotations

import re

from .project import inspect_hierarchy
from .schema import SchemaNode


def _one_line(value) -> str:
    return " ".join(str(value).split())


def _heading(text: str) -> str:
    return _one_line(text).replace("#", "\\#")


def _file_slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return text or "section"


def _format_scalar(value) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value)


def _format_label_value(label: str, value) -> list[str]:
    text = _format_scalar(value)
    if "\n" not in text:
        return [f"- **{label}:** {text}"]
    lines = [f"- **{label}:**"]
    lines.extend("  " + line if line else "" for line in text.splitlines())
    return lines


def _item_title(item, index: int, node: SchemaNode) -> str:
    if isinstance(item, dict):
        ident = item.get("id") or item.get("name") or item.get("term")
        title = item.get("title") or item.get("question")
        if ident and title and str(ident) != str(title):
            return _heading(f"{ident} — {title}")
        if title:
            return _heading(title)
        if ident:
            return _heading(ident)
        if item.get("question"):
            return _heading(item["question"])
    else:
        return _heading(f"{node.label} {index + 1}") + f": {_one_line(item)}"
    return _heading(f"{node.label} {index + 1}")


def _render_scalar_array(node: SchemaNode, values: list, indent: str = "") -> list[str]:
    if not values:
        return [f"{indent}- _None._"]
    return [f"{indent}- {_one_line(_format_scalar(v))}" for v in values]


def _render_fields(node: SchemaNode, obj: dict, heading_level: int) -> list[str]:
    lines: list[str] = []
    # Keep simple fields together at the top of each resource, then render nested blocks.
    ordered = [c for c in node.children if c.kind == "value"] + [c for c in node.children if c.kind != "value"]
    for child in ordered:
        if child.key not in obj or obj[child.key] is None:
            continue
        value = obj[child.key]
        if child.kind == "value":
            lines.extend(_format_label_value(child.label, value))
        elif child.kind == "dictionary":
            lines.append("")
            lines.append(f"{'#' * min(heading_level + 1, 6)} {_heading(child.label)}")
            if child.definition:
                lines.append("")
                lines.append(f"_{_one_line(child.definition)}_")
            lines.append("")
            if isinstance(value, dict):
                nested = _render_fields(child, value, min(heading_level + 1, 6))
                lines.extend(nested or ["_Not specified._"])
            else:
                lines.append("_Not specified._")
        elif child.kind == "array":
            lines.append("")
            lines.append(f"{'#' * min(heading_level + 1, 6)} {_heading(child.label)}")
            if child.definition:
                lines.append("")
                lines.append(f"_{_one_line(child.definition)}_")
            lines.append("")
            if not isinstance(value, list) or not value:
                lines.append("_Not specified._")
                continue
            item = child.item
            if item is None:
                lines.append("_Not specified._")
                continue
            if item.kind == "value":
                lines.extend(_render_scalar_array(child, value))
            else:
                for idx, entry in enumerate(value):
                    if idx:
                        lines.append("")
                    lines.append(f"{'#' * min(heading_level + 2, 6)} {_item_title(entry, idx, item)}")
                    lines.append("")
                    if isinstance(entry, dict):
                        nested = _render_fields(item, entry, min(heading_level + 2, 6))
                        lines.extend(nested or ["_Not specified._"])
                    else:
                        lines.append(f"- {_one_line(entry)}")
    return lines


def _render_top_array(
    node: SchemaNode,
    values: list,
    item_heading_level: int = 3,
    start_index: int = 0,
) -> list[str]:
    if node.item is None:
        return ["_Not specified._"]
    item = node.item
    if item.kind == "value":
        return _render_scalar_array(node, values)
    lines: list[str] = []
    for offset, entry in enumerate(values):
        idx = start_index + offset
        if offset:
            lines.append("")
        lines.append(f"{'#' * min(item_heading_level, 6)} {_item_title(entry, idx, item)}")
        lines.append("")
        if isinstance(entry, dict):
            lines.extend(_render_fields(item, entry, min(item_heading_level, 6)) or ["_Not specified._"])
        else:
            lines.append(f"- {_one_line(entry)}")
    return lines


def _normalize(lines: list[str]) -> str:
    text = "\n".join(lines).rstrip() + "\n"
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def _project_title(data: dict, config: dict) -> str:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    return project.get("label") or project.get("name") or config.get("name") or "Design Specification"


def _project_metadata_lines(data: dict, project_node: SchemaNode | None, title: str) -> list[str]:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    if project_node is None or not project:
        return ["_Not specified._"]
    lines: list[str] = []
    for child in project_node.children:
        if child.key not in project or project[child.key] is None:
            continue
        if child.key == "label" and project[child.key] == title:
            continue
        if child.kind == "value":
            lines.extend(_format_label_value(child.label, project[child.key]))
    return lines or ["_Not specified._"]


def _render_section_document(
    node: SchemaNode,
    value,
    part: int | None = None,
    parts: int = 1,
    start_index: int = 0,
    total: int = 0,
) -> str:
    suffix = f" — Part {part} of {parts}" if part is not None else ""
    lines: list[str] = [f"# {_heading(node.label)}{suffix}", ""]
    if node.definition:
        lines.append(f"_{_one_line(node.definition)}_")
        lines.append("")
    if part is not None and total:
        lines.append(f"_Items {start_index + 1}–{start_index + len(value)} of {total}._")
        lines.append("")
    if not value and value not in ({}, []):
        lines.append("_Not specified._")
    elif node.kind == "dictionary":
        if isinstance(value, dict):
            lines.extend(_render_fields(node, value, 1) or ["_Not specified._"])
        else:
            lines.append("_Not specified._")
    elif node.kind == "array":
        if isinstance(value, list) and value:
            lines.extend(
                _render_top_array(node, value, item_heading_level=2, start_index=start_index)
            )
        else:
            lines.append("_Not specified._")
    else:
        lines.append(_one_line(_format_scalar(value)))
    return _normalize(lines)


def render_markdown(data: dict, root: SchemaNode, config: dict) -> str:
    """Render the complete design specification as one deterministic Markdown document."""
    project_node = root.child_by_key("project")
    title = _project_title(data, config)
    lines: list[str] = [
        f"# {_heading(title)} — Design Specification",
        "",
        "_This specification is generated deterministically from the project RDF instances. "
        "Implement the application to satisfy every stated requirement, constraint, and acceptance criterion._",
        "",
        "## Project Metadata",
        "",
    ]
    lines.extend(_project_metadata_lines(data, project_node, title))
    lines.append("")

    for child in root.children:
        if child.key == "project":
            continue
        lines.append("---")
        lines.append("")
        lines.append(f"## {_heading(child.label)}")
        lines.append("")
        if child.definition:
            lines.append(f"_{_one_line(child.definition)}_")
            lines.append("")
        value = data.get(child.key)
        if value is None:
            lines.append("_Not specified._")
            lines.append("")
            continue
        if child.kind == "dictionary":
            if isinstance(value, dict):
                rendered = _render_fields(child, value, 2)
                lines.extend(rendered or ["_Not specified._"])
            else:
                lines.append("_Not specified._")
        elif child.kind == "array":
            if isinstance(value, list) and value:
                lines.extend(_render_top_array(child, value, item_heading_level=3))
            else:
                lines.append("_Not specified._")
        else:
            lines.append(_one_line(_format_scalar(value)))
        lines.append("")

    return _normalize(lines)


def render_documents(
    data: dict,
    root: SchemaNode,
    config: dict,
    split: bool | None = None,
    chunk_size: int = 100,
    top_array_threshold: int = 200,
    byte_threshold: int = 400_000,
) -> tuple[str, dict[str, str], dict]:
    """Return (mode, files, stats).

    files maps a path relative to the project design directory to Markdown text.
    mode is "single" or "split". split=None selects split mode automatically for large projects.
    """
    if chunk_size < 1:
        raise ValueError("chunk_size must be at least 1")
    stats = inspect_hierarchy(data)
    full = render_markdown(data, root, config)
    max_top_array = 0
    for child in root.children:
        if child.kind == "array" and child.key:
            value = data.get(child.key)
            if isinstance(value, list):
                max_top_array = max(max_top_array, len(value))
    auto_split = (
        max_top_array > top_array_threshold
        or len(full.encode("utf-8")) > byte_threshold
    )
    use_split = auto_split if split is None else split
    stats.update(
        {
            "sections": sum(
                1 for c in root.children
                if c.key != "project" and data.get(c.key) not in (None, {}, [])
            ),
            "maxTopLevelArray": max_top_array,
            "singleDocumentBytes": len(full.encode("utf-8")),
        }
    )
    if not use_split:
        return "single", {"design-spec.md": full}, stats

    project_node = root.child_by_key("project")
    title = _project_title(data, config)
    index_lines: list[str] = [
        f"# {_heading(title)} — Design Specification Index",
        "",
        "_This project uses a multi-document specification. Read this index first, then read each linked section. "
        "The documents are generated deterministically from the project RDF instances._",
        "",
        "## Project Metadata",
        "",
    ]
    index_lines.extend(_project_metadata_lines(data, project_node, title))
    index_lines.extend(
        [
            "",
            "## Project Scale",
            "",
            f"- Modules: {stats['modules']} (maximum nesting depth {stats['maxModuleDepth']})",
            f"- Design elements: {stats['elements']} (maximum nesting depth {stats['maxElementDepth']})",
            f"- Module dependencies: {stats['moduleDependencies']}",
            "",
            "## Document Map",
            "",
        ]
    )

    docs: dict[str, str] = {}
    link_lines: list[str] = []
    for order, child in enumerate(root.children, 1):
        if child.key == "project":
            continue
        value = data.get(child.key)
        if value in (None, {}, []):
            continue
        base = f"sections/{order:02d}-{_file_slug(child.key or child.local)}"
        if child.kind == "array" and isinstance(value, list) and len(value) > chunk_size:
            parts = (len(value) + chunk_size - 1) // chunk_size
            link_lines.append(f"- [{_one_line(child.label)}]({base}-part-001.md) ({len(value)} items in {parts} parts)")
            for part_no, start in enumerate(range(0, len(value), chunk_size), 1):
                chunk = value[start:start + chunk_size]
                rel = f"{base}-part-{part_no:03d}.md"
                docs[rel] = _render_section_document(
                    child,
                    chunk,
                    part=part_no,
                    parts=parts,
                    start_index=start,
                    total=len(value),
                )
                link_lines.append(f"  - [Part {part_no}]({rel})")
        else:
            rel = f"{base}.md"
            docs[rel] = _render_section_document(child, value)
            link_lines.append(f"- [{_one_line(child.label)}]({rel})")
    index_lines.extend(link_lines or ["_No specification sections are populated._"])
    index_lines.append("")
    index = _normalize(index_lines)
    ordered_docs = {"index.md": index}
    ordered_docs.update(docs)
    return "split", ordered_docs, stats
