"""Canonical delivery plan Markdown parser and renderer."""
from __future__ import annotations

import re
from typing import Any

from ..ids import IdError, is_ulid, new_ulid, validate_ulid
from ..scope import ScopeError, resolve_scope_target


class PlanMarkdownError(ValueError):
    """Raised when plan Markdown is malformed, with line and column details."""

    def __init__(self, message: str, line: int = 1, column: int = 1):
        super().__init__(f"line {line}, column {column}: {message}")
        self.message = message
        self.line = line
        self.column = column


KIND_PREFIXES = {
    "phase": "Phase",
    "section": "Section",
    "step": "Step",
    "milestone": "Milestone",
}
KIND_DISPLAY = {key: value for key, value in KIND_PREFIXES.items()}
MIN_HEADING_LEVEL = {
    "phase": 2,
    "section": 3,
    "step": 4,
    "milestone": 4,
}
ALLOWED_CHILDREN = {
    "plan": {"phase", "section", "step", "milestone"},
    "phase": {"phase", "section", "step", "milestone"},
    "section": {"section", "step", "milestone"},
    "step": {"step", "milestone"},
    "milestone": set(),
}
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
NODE_HEADING_RE = re.compile(r"^(Phase|Section|Step|Milestone):\s*(.*)$", re.IGNORECASE)
NODE_COMMENT_RE = re.compile(r"^\s*<!--\s*plan-node:\s*([^\s>]+)\s*-->\s*$")
FIELD_BULLET_RE = re.compile(r"^-\s+\*\*([^*]+?):\*\*\s*(.*)$")
PLAN_FIELDS = {
    "summary": "summary",
    "goal": "goal",
    "status": "status",
    "realizes": "realizes",
    "result": "result",
    "note": "note",
}
NODE_FIELDS = {
    "description": "description",
    "purpose": "purpose",
    "owner": "owner",
    "status": "status",
    "depends on": "dependsOn",
    "addresses": "addresses",
    "produces": "produces",
    "entry criteria": "entryCriteria",
    "exit criteria": "exitCriteria",
    "acceptance": "exitCriteria",
    "acceptance criteria": "exitCriteria",
    "maps to": "mapsTo",
    "note": "note",
}
LIST_FIELDS = {"dependsOn", "addresses", "produces"}
CRITERIA_FIELDS = {"entryCriteria", "exitCriteria"}
MAX_MARKDOWN_CHARS = 2_000_000
MAX_PLAN_NODES = 10_000
MAX_PLAN_DEPTH = 32


def _position(line_no: int, text: str, needle: str | None = None) -> tuple[int, int]:
    if needle and needle in text:
        return line_no, text.index(needle) + 1
    return line_no, 1


def _append_text(target: dict, key: str, text: str, separator: str = "\n") -> None:
    if not text:
        return
    existing = target.get(key)
    if existing:
        target[key] = str(existing) + separator + text
    else:
        target[key] = text


def _split_list_value(value: str) -> list[str]:
    value = value.strip()
    if not value:
        return []
    if value.lower() in ("none", "n/a"):
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


def _looks_like_reference(value: str) -> bool:
    return is_ulid(value) or "/" in value


def _resolve_reference(
    token: str,
    *,
    schema,
    data,
    config,
    warnings: list[str],
    where: str,
    check_owner: bool = False,
) -> str:
    text = token.strip()
    if not text:
        return text
    if schema is not None and data is not None and config is not None:
        try:
            resolution = resolve_scope_target(
                schema,
                data,
                text,
                base_iri=config["baseIri"],
                project_iri=__import__("rdflib").URIRef(config["projectIri"]),
            )
        except ScopeError:
            if not check_owner or _looks_like_reference(text):
                warnings.append(f"{where}: unresolved reference {text!r} preserved as text")
            return text
        if resolution.kind == "part":
            return resolution.path or text
    return text


def _validate_node_kind(
    kind: str, parent_kind: str, line: int, column: int, level: int | None = None
) -> None:
    if kind not in KIND_PREFIXES:
        raise PlanMarkdownError(f"unknown plan node kind {kind!r}", line, column)
    if level is not None and level < MIN_HEADING_LEVEL[kind]:
        raise PlanMarkdownError(
            f"a {kind} heading needs at least {MIN_HEADING_LEVEL[kind]} '#' characters",
            line,
            column,
        )
    allowed = ALLOWED_CHILDREN.get(parent_kind, set())
    if kind not in allowed:
        raise PlanMarkdownError(
            f"a {kind} cannot appear under a {parent_kind}", line, column
        )


def decode_plan_markdown(
    text: str,
    *,
    schema=None,
    data: dict | None = None,
    config: dict | None = None,
    plan_id: str | None = None,
) -> dict:
    """Decode canonical plan Markdown into a validated plan dictionary."""
    if not isinstance(text, str):
        raise PlanMarkdownError("plan Markdown must be text", 1, 1)
    if len(text) > MAX_MARKDOWN_CHARS:
        raise PlanMarkdownError(
            f"plan Markdown is too large ({len(text)} characters; "
            f"maximum {MAX_MARKDOWN_CHARS})",
            1,
            1,
        )
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    node_count = 0
    title: str | None = None
    plan: dict = {}
    items: list[dict] = []
    warnings: list[str] = []
    stack: list[tuple[int, dict]] = []
    current: dict | None = None
    in_fence = False
    fence_lines: list[str] = []
    paragraph: list[tuple[int, str]] = []
    pending: dict | None = None
    node_ids: dict[str, int] = {}
    node_lines: dict[int, int] = {}

    def flush_paragraph(end_line: int) -> None:
        nonlocal paragraph
        if not paragraph:
            return
        text_value = "\n".join(line for _num, line in paragraph).strip("\n")
        if text_value.strip():
            target = current if current is not None else plan
            _append_text(target, "note", text_value)
        paragraph = []

    def attach_pending(comment_id: str, line_no: int, column: int) -> None:
        nonlocal pending
        if pending is None:
            return
        try:
            ident = validate_ulid(comment_id, where="plan-node")
        except IdError as exc:
            raise PlanMarkdownError(str(exc), line_no, column) from exc
        if ident in node_ids:
            raise PlanMarkdownError(
                f"duplicate plan node id {ident!r} (first used on line {node_ids[ident]})",
                line_no,
                column,
            )
        pending["id"] = ident
        node_ids[ident] = line_no
        node_lines[id(pending)] = line_no
        pending = None

    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            flush_paragraph(line_no - 1)
            if in_fence:
                fence_lines.append(raw_line)
                text_value = "\n".join(fence_lines)
                target = current if current is not None else plan
                _append_text(target, "note", text_value)
                fence_lines = []
                in_fence = False
            else:
                in_fence = True
                fence_lines = [raw_line]
            continue
        if in_fence:
            fence_lines.append(raw_line)
            continue
        if not stripped:
            flush_paragraph(line_no - 1)
            # A node without an ID comment gets a fresh ULID when content starts.
            if current is not None and current.get("id") is None:
                current["id"] = new_ulid()
                node_lines[id(current)] = line_no
            continue

        comment_match = NODE_COMMENT_RE.match(raw_line)
        if comment_match:
            flush_paragraph(line_no - 1)
            if pending is None:
                # A comment after a blank line still belongs to the last heading.
                if stack and current is not None and current.get("id") is None:
                    pending = current
                else:
                    raise PlanMarkdownError(
                        "plan-node comment is not directly after a heading",
                        line_no,
                        _position(line_no, raw_line, "<!--")[1],
                    )
            attach_pending(comment_match.group(1), line_no, _position(line_no, raw_line, "<!--")[1])
            continue

        heading = HEADING_RE.match(raw_line)
        if heading:
            flush_paragraph(line_no - 1)
            hashes, content = heading.group(1), heading.group(2).strip()
            level = len(hashes)
            if level == 1:
                if title is not None:
                    raise PlanMarkdownError("plan Markdown must contain exactly one H1", line_no, 1)
                if not content:
                    raise PlanMarkdownError("plan title is empty", line_no, 1)
                if items or current is not None:
                    raise PlanMarkdownError("plan title must appear before plan nodes", line_no, 1)
                title = content
                continue
            if title is None:
                raise PlanMarkdownError("plan Markdown must start with one H1 title", line_no, 1)
            if current is not None and current.get("id") is None:
                current["id"] = new_ulid()
            inline_comment_id = None
            inline_match = re.search(
                r"\s*<!--\s*plan-node:\s*([^\s>]+)\s*-->\s*$", content
            )
            if inline_match:
                inline_comment_id = inline_match.group(1)
                content = content[: inline_match.start()].strip()
            node_match = NODE_HEADING_RE.match(content)
            if not node_match:
                raise PlanMarkdownError(
                    "plan node heading must use 'Phase:', 'Section:', 'Step:', or 'Milestone:'",
                    line_no,
                    level + 1,
                )
            label, node_title = node_match.group(1), node_match.group(2).strip()
            kind = label.lower()
            if not node_title:
                raise PlanMarkdownError("plan node title is empty", line_no, len(hashes) + 2)
            while stack and stack[-1][0] >= level:
                stack.pop()
            node_count += 1
            if node_count > MAX_PLAN_NODES:
                raise PlanMarkdownError(
                    f"plan has too many nodes (maximum {MAX_PLAN_NODES})",
                    line_no,
                    len(hashes) + 1,
                )
            if len(stack) + 1 > MAX_PLAN_DEPTH:
                raise PlanMarkdownError(
                    f"plan nesting is too deep (maximum {MAX_PLAN_DEPTH} levels)",
                    line_no,
                    len(hashes) + 1,
                )
            parent_kind = stack[-1][1]["kind"] if stack else "plan"
            parent = stack[-1][1] if stack else None
            _validate_node_kind(kind, parent_kind, line_no, len(hashes) + 1, level)
            node: dict = {"kind": kind, "title": node_title}
            if parent is None:
                items.append(node)
            else:
                parent.setdefault("children", []).append(node)
            stack.append((level, node))
            current = node
            pending = node
            paragraph = []
            if inline_comment_id is not None:
                attach_pending(inline_comment_id, line_no, len(hashes) + 2)
            continue

        if title is None:
            raise PlanMarkdownError("plan Markdown must start with one H1 title", line_no, 1)
        bullet = FIELD_BULLET_RE.match(raw_line)
        if bullet:
            flush_paragraph(line_no - 1)
            if pending is not None:
                pending["id"] = new_ulid()
                node_lines[id(pending)] = line_no
                pending = None
            label = " ".join(bullet.group(1).strip().lower().split())
            value = bullet.group(2).strip()
            target = current if current is not None else plan
            if current is None:
                key = PLAN_FIELDS.get(label)
                if key is None:
                    _append_text(plan, "note", raw_line.strip())
                elif key == "note":
                    _append_text(plan, "note", value)
                else:
                    plan[key] = value
                continue
            key = NODE_FIELDS.get(label)
            if key is None:
                _append_text(current, "note", raw_line.strip())
                continue
            if key in CRITERIA_FIELDS:
                current.setdefault(key, []).append(value)
            elif key in LIST_FIELDS:
                entries = current.setdefault(key, [])
                for part in _split_list_value(value):
                    entries.append(
                        _resolve_reference(
                            part,
                            schema=schema,
                            data=data,
                            config=config,
                            warnings=warnings,
                            where=f"line {line_no} {key}",
                        )
                    )
            elif key == "owner":
                current["owner"] = _resolve_reference(
                    value,
                    schema=schema,
                    data=data,
                    config=config,
                    warnings=warnings,
                    where=f"line {line_no} owner",
                    check_owner=True,
                )
            elif key == "mapsTo":
                current["mapsTo"] = value
            elif key == "note":
                _append_text(current, "note", value)
            else:
                current[key] = value
            continue

        # Plain paragraph text and unrecognized bullets become note text.
        paragraph.append((line_no, raw_line.rstrip()))

    if in_fence:
        text_value = "\n".join(fence_lines)
        target = current if current is not None else plan
        _append_text(target, "note", text_value)
    flush_paragraph(len(lines))
    if current is not None and current.get("id") is None:
        current["id"] = new_ulid()
    if title is None:
        raise PlanMarkdownError("plan Markdown must contain exactly one H1 title", 1, 1)
    if not items:
        raise PlanMarkdownError("plan Markdown must contain at least one plan node", 1, 1)
    plan_id_value = plan_id or new_ulid()
    if plan_id is not None:
        validate_ulid(plan_id, where="plan.id")
    result_plan: dict = {
        "id": plan_id_value,
        "title": title,
        "scope": {"kind": "project"},
        "items": items,
    }
    for key in ("summary", "goal", "status", "realizes", "result", "note"):
        if key in plan:
            result_plan[key] = plan[key]
    _validate_tree_ids(items, node_lines, warnings)
    _validate_dependencies(result_plan, warnings)
    return {"plan": result_plan, "warnings": warnings}


def _walk_nodes(items: list[dict]):
    stack = [(item, None) for item in reversed(items or [])]
    while stack:
        node, parent = stack.pop()
        yield node, parent
        children = node.get("children") or []
        for child in reversed(children):
            stack.append((child, node))


def _node_line(node: dict, node_lines: dict[int, int]) -> int:
    return node_lines.get(id(node), 1)


def _validate_tree_ids(items: list[dict], node_lines: dict[int, int], warnings: list[str]) -> None:
    seen: dict[str, dict] = {}
    stack: list[tuple[dict, str]] = [
        (node, "plan") for node in reversed(items or [])
    ]
    while stack:
        node, parent_kind = stack.pop()
        ident = node.get("id")
        if ident in seen:
            raise PlanMarkdownError(
                f"duplicate plan node id {ident!r}",
                _node_line(node, node_lines),
                1,
            )
        seen[ident] = node
        kind = node.get("kind")
        if kind is not None and kind not in KIND_PREFIXES:
            raise PlanMarkdownError(
                f"unknown plan node kind {kind!r}", _node_line(node, node_lines), 1
            )
        if kind is not None:
            _validate_node_kind(
                kind,
                parent_kind,
                _node_line(node, node_lines),
                1,
            )
        children = node.get("children") or []
        for child in reversed(children):
            stack.append((child, kind or "plan"))


def _validate_dependencies(plan: dict, warnings: list[str]) -> None:
    nodes = list(_walk_nodes(plan.get("items") or []))
    by_ref: dict[str, dict] = {}
    for node, _parent in nodes:
        if node.get("id"):
            by_ref[node["id"]] = node
        if node.get("title"):
            by_ref.setdefault(node["title"], node)
    resolved_edges: dict[str, list[str]] = {}
    for node, _parent in nodes:
        ident = node.get("id")
        for ref in node.get("dependsOn") or []:
            target = by_ref.get(ref)
            if target is None and is_ulid(ref):
                # Unknown external ULID target is preserved with a warning.
                warnings.append(f"plan node {ident!r}: dependency {ref!r} is not in this plan")
                continue
            if target is None:
                warnings.append(f"plan node {ident!r}: unresolved dependency {ref!r} preserved as text")
                continue
            if target is node or target.get("id") == ident:
                line = 1
                raise PlanMarkdownError(
                    f"plan node {ident!r} cannot depend on itself", line, 1
                )
            resolved_edges.setdefault(ident, []).append(target.get("id"))
    # Cycle check over resolved dependency edges (iterative to survive deep chains).
    state: dict[str, int] = {}
    for start in list(resolved_edges):
        if state.get(start):
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        while stack:
            node_id, index = stack[-1]
            if index == 0:
                if state.get(node_id) == 2:
                    stack.pop()
                    continue
                if state.get(node_id) == 1:
                    raise PlanMarkdownError(
                        f"dependency cycle detected at plan node {node_id!r}", 1, 1
                    )
                state[node_id] = 1
            targets = resolved_edges.get(node_id, [])
            if index < len(targets):
                stack[-1] = (node_id, index + 1)
                target = targets[index]
                if state.get(target) == 1:
                    raise PlanMarkdownError(
                        f"dependency cycle detected at plan node {target!r}", 1, 1
                    )
                if state.get(target, 0) == 0:
                    stack.append((target, 0))
            else:
                state[node_id] = 2
                stack.pop()


def _render_list_field(label: str, values: list[str]) -> list[str]:
    clean = [str(value).strip() for value in values if str(value).strip()]
    if not clean:
        return []
    return [f"- **{label}:** " + ", ".join(clean)]


def _render_note_lines(note: str) -> list[str]:
    return str(note).splitlines() if note else []


def render_plan_markdown(plan: dict) -> str:
    """Render a stored delivery plan dictionary as canonical plan Markdown."""
    if not isinstance(plan, dict):
        raise ValueError("plan must be a dictionary")
    title = str(plan.get("title") or "").strip()
    if not title:
        raise ValueError("plan needs a title")
    lines: list[str] = [f"# {title}", ""]
    for label, key in (
        ("Summary", "summary"),
        ("Goal", "goal"),
        ("Status", "status"),
        ("Realizes", "realizes"),
        ("Result", "result"),
    ):
        value = plan.get(key)
        if value is not None and str(value).strip():
            lines.append(f"- **{label}:** {' '.join(str(value).split())}")
    note = plan.get("note")
    if note:
        if lines[-1] != "":
            lines.append("")
        lines.extend(_render_note_lines(str(note)))
    if lines[-1] != "":
        lines.append("")

    def render_node(node: dict, level: int) -> None:
        kind = str(node.get("kind") or "").lower()
        if kind not in KIND_DISPLAY:
            raise ValueError(f"unknown plan node kind {kind!r}")
        level = max(level, MIN_HEADING_LEVEL.get(kind, 2))
        if level > 6:
            level = 6
        node_title = str(node.get("title") or "").strip()
        if not node_title:
            raise ValueError("plan node needs a title")
        lines.append(f"{'#' * level} {KIND_DISPLAY[kind]}: {node_title}")
        ident = node.get("id")
        if ident:
            validate_ulid(ident, where="plan-node")
            lines.append(f"<!-- plan-node: {ident} -->")
        lines.append("")
        simple_fields = (
            ("Description", "description"),
            ("Purpose", "purpose"),
            ("Owner", "owner"),
            ("Status", "status"),
        )
        wrote = False
        for label, key in simple_fields:
            value = node.get(key)
            if value is not None and str(value).strip():
                lines.append(f"- **{label}:** {' '.join(str(value).splitlines())}")
                wrote = True
        for label, key in (
            ("Entry criteria", "entryCriteria"),
            ("Exit criteria", "exitCriteria"),
        ):
            for value in node.get(key) or []:
                if str(value).strip():
                    lines.append(f"- **{label}:** {str(value).strip()}")
                    wrote = True
        for label, key in (
            ("Depends on", "dependsOn"),
            ("Addresses", "addresses"),
            ("Produces", "produces"),
        ):
            rendered = _render_list_field(label, node.get(key) or [])
            if rendered:
                lines.extend(rendered)
                wrote = True
        maps_to = node.get("mapsTo")
        if maps_to:
            lines.append(f"- **Maps to:** {str(maps_to).strip()}")
            wrote = True
        note_text = node.get("note")
        if note_text:
            if wrote or lines[-1] != "":
                lines.append("")
            lines.extend(_render_note_lines(str(note_text)))
            wrote = True
        if wrote and lines[-1] != "":
            lines.append("")
        for child in node.get("children") or []:
            render_node(child, level + 1)

    for item in plan.get("items") or []:
        render_node(item, 2)
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"
