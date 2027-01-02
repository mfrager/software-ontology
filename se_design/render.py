"""Deterministic Markdown rendering through RDF template sets."""
from __future__ import annotations

import posixpath
import re
from pathlib import Path

from .expressions import (
    Expression,
    ExpressionError,
    evaluate_condition,
    group_entries,
    resolve_path,
    sort_entries,
    value_present,
)
from .filters import apply_filter
from .jinja_engine import JinjaError
from .project import inspect_hierarchy
from .schema import SchemaNode, VIRTUAL_PROVENANCE_KEY, virtual_provenance_node
from .templates import (
    TemplateError,
    TemplateNode,
    TemplateSetDefinition,
    load_templates_for_render,
)


def _one_line(value) -> str:
    return " ".join(str(value).split())


def _heading(text) -> str:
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
        readable_identity = None
        for key in ("name", "term", "label"):
            value = item.get(key)
            if value is not None and str(value).strip():
                readable_identity = str(value)
                break
        headline = None
        for key in ("title", "question"):
            value = item.get(key)
            if value is not None and str(value).strip():
                headline = str(value)
                break
        if readable_identity and headline and readable_identity != headline:
            return _heading(f"{readable_identity} — {headline}")
        if headline:
            return _heading(headline)
        if readable_identity:
            return _heading(readable_identity)
        ident = item.get("id")
        if ident is not None and str(ident).strip():
            return _heading(str(ident))
    else:
        return _heading(f"{node.label} {index + 1}") + f": {_one_line(item)}"
    return _heading(f"{node.label} {index + 1}")


def _scalar_present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


class SortedDict(dict):
    """Plain dictionary view with deterministic sorted key iteration for Jinja."""

    def __iter__(self):
        return iter(sorted(super().keys(), key=str))

    def keys(self):
        return sorted(super().keys(), key=str)

    def items(self):
        return [(key, super().__getitem__(key)) for key in self.keys()]

    def values(self):
        return [super().__getitem__(key) for key in self.keys()]


def _deterministic_value(value):
    if not isinstance(value, (dict, list)):
        return value
    root = SortedDict() if isinstance(value, dict) else []
    stack = [(value, root)]
    while stack:
        source, target = stack.pop()
        if isinstance(source, dict):
            for key in sorted(source.keys(), key=lambda item: str(item)):
                child = source[key]
                if isinstance(child, dict):
                    created = SortedDict()
                    target[key] = created
                    stack.append((child, created))
                elif isinstance(child, list):
                    created = []
                    target[key] = created
                    stack.append((child, created))
                else:
                    target[key] = child
        else:
            for child in source:
                if isinstance(child, dict):
                    created = SortedDict()
                    target.append(created)
                    stack.append((child, created))
                elif isinstance(child, list):
                    created = []
                    target.append(created)
                    stack.append((child, created))
                else:
                    target.append(child)
    return root


class _Buffer:
    __slots__ = ("lines", "meaningful")

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.meaningful = False


def _append_field_lines(buf: _Buffer, lines: list[str], meaningful: bool) -> None:
    if not lines:
        return
    if (
        buf.lines
        and buf.lines[-1] != ""
        and not buf.lines[-1].startswith(("- ", "  "))
    ):
        buf.lines.append("")
    buf.lines.extend(lines)
    if meaningful:
        buf.meaningful = True


def _append_block(buf: _Buffer, lines: list[str], meaningful: bool = True) -> None:
    if not lines:
        return
    if buf.lines and buf.lines[-1] != "":
        buf.lines.append("")
    buf.lines.extend(lines)
    if meaningful:
        buf.meaningful = True


def _heading_line(level: int, text) -> str:
    return f"{'#' * max(1, min(level, 6))} {_heading(text)}"


def _group_label(value) -> str:
    if value is None:
        return "Unspecified"
    if isinstance(value, (dict, list)):
        return _one_line(str(value))
    return _one_line(_format_scalar(value))


class _Renderer:
    def __init__(
        self,
        templates: TemplateSetDefinition,
        root: SchemaNode,
        data: dict,
        config: dict,
        title: str,
        provenance: dict | None = None,
    ) -> None:
        self.templates = templates
        self.root = root
        self.data = data
        self.config = config
        self.title = title
        self.provenance = provenance or {}
        self.mode: str | None = None
        self.output_name: str | None = None

    def _decorate(self, entry):
        if not isinstance(entry, dict) or not self.provenance:
            return entry
        ident = entry.get("id")
        if not isinstance(ident, str):
            return entry
        text = self.provenance.get(ident)
        if not text or VIRTUAL_PROVENANCE_KEY in entry:
            return entry
        decorated = dict(entry)
        decorated[VIRTUAL_PROVENANCE_KEY] = text
        return decorated

    def _resolve_path(self, base, tokens: tuple[str | int, ...] | None):
        return resolve_path(base, tokens)

    def _condition_ok(self, template: TemplateNode | None, base) -> bool:
        if template is None or template.condition is None:
            return True
        try:
            return evaluate_condition(template.condition, base)
        except ExpressionError as exc:
            raise TemplateError(f"{template.iri}: invalid condition: {exc}") from exc

    def _selected_fields(
        self, node: SchemaNode, template: TemplateNode | None
    ) -> list[tuple[SchemaNode, TemplateNode | None]]:
        if template is not None and (template.fields or template.explicit_fields):
            entries: list[tuple[SchemaNode, TemplateNode | None]] = []
            seen: set[str] = set()
            for ref in template.fields:
                field_tmpl = self.templates.templates[ref]
                child = self.templates.resolve_field_child(node, field_tmpl)
                if child is None:
                    raise TemplateError(
                        f"{field_tmpl.iri}: does not resolve to a direct field of {node.iri}"
                    )
                if child.key in seen:
                    raise TemplateError(
                        f"{template.iri}: duplicate field template for key {child.key!r}"
                    )
                seen.add(child.key)
                entries.append((child, field_tmpl))
            return entries
        entries = []
        for child in node.children:
            global_tmpl = self.templates.match_node(child)
            entries.append((child, global_tmpl))
        provenance_node = virtual_provenance_node()
        entries.append((provenance_node, self.templates.match_node(provenance_node)))
        return entries

    def _item_template(
        self, item_node: SchemaNode, array_template: TemplateNode | None
    ) -> TemplateNode | None:
        if array_template is not None and (
            array_template.fields or array_template.explicit_fields
        ):
            return array_template
        match = self.templates.match_node(item_node)
        if match is not None:
            return match
        if array_template is not None and array_template.kind in ("item", "object"):
            return array_template
        return None

    def _schema_meta(self, node: SchemaNode) -> dict:
        return {
            "id": node.local,
            "label": node.label,
            "definition": node.definition,
            "nodeKind": node.kind,
            "key": node.key,
        }

    def _template_meta(self, template: TemplateNode | None) -> dict:
        if template is None:
            return {}
        return {
            "id": str(template.iri),
            "label": template.label_override,
            "description": template.description_override,
            "headingLevel": template.heading_level,
            "engine": template.engine,
            "slot": template.slot_name,
            "title": template.title_override,
            "header": template.header,
            "footer": template.footer,
            "outputName": template.output_name,
            "splitMode": template.split_mode,
            "splitThreshold": template.split_threshold,
            "chunkSize": template.chunk_size,
            "missingPolicy": template.missing_policy,
            "emptyPolicy": template.empty_policy,
            "requiresData": template.requires_data,
        }

    def _field_views(
        self,
        node: SchemaNode,
        value,
        template: TemplateNode | None,
    ) -> list[dict]:
        if node.kind != "dictionary" or not isinstance(value, dict):
            return []
        views: list[dict] = []
        for child, field_tmpl in self._selected_fields(node, template):
            present = child.key in value and value_present(value.get(child.key))
            if not present:
                continue
            raw = value.get(child.key)
            views.append(
                {
                    "key": child.key,
                    "label": (
                        field_tmpl.label_override
                        if field_tmpl is not None and field_tmpl.label_override is not None
                        else child.label
                    ),
                    "definition": (
                        field_tmpl.description_override
                        if field_tmpl is not None and field_tmpl.description_override is not None
                        else child.definition
                    ),
                    "nodeKind": child.kind,
                    "present": True,
                    "value": _deterministic_value(raw),
                }
            )
        return views

    def _item_views(
        self,
        node: SchemaNode,
        value,
        template: TemplateNode | None,
    ) -> list[dict]:
        if node.kind != "array" or not isinstance(value, list) or node.item is None:
            return []
        item_node = node.item
        item_tmpl = self._item_template(item_node, template)
        views: list[dict] = []
        for idx, entry in enumerate(value):
            if item_node.kind == "value":
                if not value_present(entry):
                    continue
                views.append(_deterministic_value(entry))
                continue
            if not isinstance(entry, dict):
                continue
            entry = self._decorate(entry)
            if item_tmpl is not None and not self._condition_ok(item_tmpl, entry):
                continue
            non_id = any(
                child.key != "id" and child.key in entry and value_present(entry.get(child.key))
                for child in item_node.children
            )
            if not non_id:
                continue
            views.append(_deterministic_value(entry))
        return views

    def _output_meta(self, role: str, part, parts) -> dict:
        return {
            "role": role,
            "part": part,
            "parts": parts,
            "mode": getattr(self, "mode", None),
            "outputName": getattr(self, "output_name", None),
        }

    def _macro_context(self, template: TemplateNode | None) -> dict:
        if template is None or not template.uses_macros or self.templates.jinja_engine is None:
            return {}
        macros: dict = {}
        for ref in template.uses_macros:
            macro = self.templates.templates.get(ref)
            if macro is None or macro.template_name is None:
                continue
            try:
                module = self.templates.jinja_engine.module(macro.template_name, str(template.iri))
            except JinjaError as exc:
                raise TemplateError(str(exc)) from exc
            local = str(ref).rsplit("#", 1)[-1]
            macros[local] = module
            if macro.slot_name:
                macros[macro.slot_name] = module
        return macros

    def _jinja_context(
        self,
        scope_value,
        schema_node: SchemaNode | None,
        template: TemplateNode | None,
        *,
        role: str,
        part=None,
        parts=None,
        item_value=None,
    ) -> dict:
        if isinstance(scope_value, list):
            scope_value = [self._decorate(entry) for entry in scope_value]
        elif isinstance(scope_value, dict):
            scope_value = self._decorate(scope_value)
        deterministic_scope = _deterministic_value(scope_value)
        if schema_node is not None:
            fields = self._field_views(schema_node, scope_value, template)
            items = self._item_views(schema_node, scope_value, template)
        else:
            fields = []
            items = []
        if item_value is not None:
            item = _deterministic_value(item_value)
        elif isinstance(scope_value, dict):
            item = deterministic_scope
        else:
            item = None
        children = fields if fields else items
        context = {
            "project": _deterministic_value(
                self.data.get("project") if isinstance(self.data.get("project"), dict) else {}
            ),
            "scope": deterministic_scope,
            "item": item,
            "schema": self._schema_meta(schema_node) if schema_node is not None else {},
            "template": self._template_meta(template),
            "fields": fields,
            "items": items,
            "children": children,
            "present": value_present,
            "output": self._output_meta(role, part, parts),
        }
        macros = self._macro_context(template)
        if macros:
            context["macros"] = macros
        return context

    def _render_jinja(
        self,
        template: TemplateNode,
        scope_value,
        schema_node: SchemaNode | None,
        *,
        role: str,
        part=None,
        parts=None,
        item_value=None,
        condition_base=None,
    ) -> list[str] | None:
        if template.template_name is None:
            raise TemplateError(f"{template.iri}: Jinja2 template has no template file")
        if isinstance(scope_value, list) and template.sort_tokens is not None:
            try:
                scope_value = [
                    entry
                    for _, entry in sort_entries(
                        scope_value,
                        template.sort_tokens,
                        template.sort_descending,
                    )
                ]
            except ExpressionError as exc:
                raise TemplateError(f"{template.iri}: invalid sortBy: {exc}") from exc
        if self.templates.jinja_engine is None:
            raise TemplateError(
                "Jinja2 is required for tmpl:engine \"jinja2\"; install se-design[templates]"
            )
        base = condition_base if condition_base is not None else scope_value
        if not self._condition_ok(template, base if base is not None else {}):
            return None
        context = self._jinja_context(
            scope_value,
            schema_node,
            template,
            role=role,
            part=part,
            parts=parts,
            item_value=item_value,
        )
        try:
            output = self.templates.jinja_engine.render(
                template.template_name, context, str(template.iri)
            )
        except JinjaError as exc:
            if template.missing_policy == "placeholder" and "undefined" in str(exc).lower():
                return ["_Not specified._"]
            raise TemplateError(str(exc)) from exc
        if not output.strip():
            return None
        return output.replace("\r\n", "\n").replace("\r", "\n").splitlines()

    def _include_jinja_lines(
        self,
        template: TemplateNode,
        scope_value,
        schema_node: SchemaNode | None,
        *,
        role: str = "partial",
        part=None,
        parts=None,
    ) -> list[str]:
        lines: list[str] = []
        if self.templates.jinja_engine is None:
            return lines
        seen: set = set()
        refs = list(template.includes) + list(template.blocks)
        stack = list(reversed(refs))
        while stack:
            ref = stack.pop()
            if ref in seen:
                continue
            seen.add(ref)
            partial = self.templates.templates.get(ref)
            if partial is None:
                continue
            if partial.engine == "jinja2" and partial.template_name is not None:
                rendered = self._render_jinja(
                    partial,
                    scope_value,
                    schema_node,
                    role=role,
                    part=part,
                    parts=parts,
                )
                if rendered:
                    if lines and lines[-1] != "":
                        lines.append("")
                    lines.extend(rendered)
            # Nested partials included by a partial are folded into effective includes? Add explicit.
            for nested in reversed(list(partial.includes)):
                stack.append(nested)
        return lines

    def _render_body(
        self,
        node: SchemaNode,
        value,
        level: int,
        template: TemplateNode | None,
        path: str,
        *,
        start_index: int = 0,
    ) -> _Buffer:
        result = _Buffer()
        stack: list[tuple] = [
            ("object_or_array", node, value, level, template, result, path, start_index)
        ]
        while stack:
            task = stack.pop()
            kind = task[0]
            if kind == "object_or_array":
                _, cur_node, cur_val, cur_level, cur_tmpl, buf, cur_path, chunk_start = task
                if cur_tmpl is not None and not self._condition_ok(cur_tmpl, cur_val):
                    continue
                if cur_node.kind == "dictionary":
                    if not isinstance(cur_val, dict):
                        continue
                    if (
                        cur_tmpl is not None
                        and cur_tmpl.engine == "jinja2"
                        and cur_tmpl.template_name is not None
                    ):
                        rendered = self._render_jinja(
                            cur_tmpl,
                            cur_val,
                            cur_node,
                            role="block",
                            item_value=cur_val,
                            condition_base=cur_val,
                        )
                        if rendered:
                            _append_block(buf, rendered, True)
                        extra = self._include_jinja_lines(
                            cur_tmpl, cur_val, cur_node, role="partial"
                        )
                        if extra:
                            _append_block(buf, extra, True)
                        continue
                    fields = self._selected_fields(cur_node, cur_tmpl)
                    for child, field_tmpl in reversed(fields):
                        present = child.key in cur_val and cur_val.get(child.key) is not None
                        child_value = cur_val.get(child.key)
                        if (
                            cur_node.key == "project"
                            and child.key == "label"
                            and present
                            and str(child_value) == self.title
                        ):
                            continue
                        stack.append(
                            (
                                "field",
                                child,
                                present,
                                child_value,
                                cur_level,
                                field_tmpl,
                                buf,
                                f"{cur_path}.{child.key}",
                                cur_val,
                            )
                        )
                elif cur_node.kind == "array":
                    if not isinstance(cur_val, list) or cur_node.item is None:
                        continue
                    if (
                        cur_tmpl is not None
                        and cur_tmpl.engine == "jinja2"
                        and cur_tmpl.template_name is not None
                    ):
                        rendered = self._render_jinja(
                            cur_tmpl,
                            cur_val,
                            cur_node,
                            role="block",
                            condition_base=cur_val,
                        )
                        if rendered:
                            _append_block(buf, rendered, True)
                        extra = self._include_jinja_lines(
                            cur_tmpl, cur_val, cur_node, role="partial"
                        )
                        if extra:
                            _append_block(buf, extra, True)
                        continue
                    item_node = cur_node.item
                    if item_node.kind == "value":
                        for entry in cur_val:
                            if not value_present(entry):
                                continue
                            text = _format_scalar(entry)
                            if cur_tmpl is not None:
                                text = cur_tmpl.prefix + text + cur_tmpl.suffix
                            _append_field_lines(buf, [f"- {_one_line(text)}"], True)
                        continue
                    item_level = min(cur_level + 1, 6)
                    item_tmpl = self._item_template(item_node, cur_tmpl)
                    raw_items = [
                        (chunk_start + offset, self._decorate(entry))
                        for offset, entry in enumerate(cur_val)
                        if isinstance(entry, dict)
                    ]
                    # Conditions filter items before sorting and grouping.
                    raw_items = [
                        (idx, entry)
                        for idx, entry in raw_items
                        if self._condition_ok(item_tmpl, entry)
                    ]
                    sort_tokens = None
                    sort_descending = False
                    if cur_tmpl is not None and cur_tmpl.sort_tokens is not None:
                        sort_tokens = cur_tmpl.sort_tokens
                        sort_descending = cur_tmpl.sort_descending
                    elif item_tmpl is not None and item_tmpl.sort_tokens is not None:
                        sort_tokens = item_tmpl.sort_tokens
                        sort_descending = item_tmpl.sort_descending
                    group_tokens = None
                    if cur_tmpl is not None and cur_tmpl.group_tokens is not None:
                        group_tokens = cur_tmpl.group_tokens
                    elif item_tmpl is not None and item_tmpl.group_tokens is not None:
                        group_tokens = item_tmpl.group_tokens

                    if sort_tokens is not None and raw_items:
                        ordered_pairs = sort_entries(
                            [entry for _, entry in raw_items],
                            sort_tokens,
                            descending=sort_descending,
                        )
                        raw_items = [
                            (raw_items[original_idx][0], entry)
                            for original_idx, entry in ordered_pairs
                        ]

                    def push_item(
                        idx: int,
                        entry: dict,
                        target: _Buffer,
                        heading_level: int,
                    ) -> None:
                        item_buf = _Buffer()
                        stack.append(
                            (
                                "finalize_item",
                                item_node,
                                item_buf,
                                target,
                                heading_level,
                                item_tmpl,
                                entry,
                                idx,
                                f"{cur_path}[{idx}]",
                            )
                        )
                        stack.append(
                            (
                                "object_or_array",
                                item_node,
                                entry,
                                heading_level,
                                item_tmpl,
                                item_buf,
                                f"{cur_path}[{idx}]",
                                0,
                            )
                        )

                    if group_tokens is not None and raw_items:
                        grouped = group_entries(
                            [entry for _, entry in raw_items], group_tokens
                        )
                        # Map group-local indexes back to global indexes.
                        grouped_global = []
                        for group_value, members in grouped:
                            entries = [
                                (raw_items[local_idx][0], entry)
                                for local_idx, entry in members
                            ]
                            grouped_global.append((group_value, entries))
                        group_item_level = min(item_level + 1, 6)
                        for group_value, entries in reversed(grouped_global):
                            group_buf = _Buffer()
                            stack.append(
                                (
                                    "finalize_group",
                                    group_value,
                                    group_buf,
                                    buf,
                                    item_level,
                                    f"{cur_path}[group:{group_value}]",
                                )
                            )
                            for idx, entry in reversed(entries):
                                push_item(idx, entry, group_buf, group_item_level)
                    else:
                        for idx, entry in reversed(raw_items):
                            push_item(idx, entry, buf, item_level)
                elif cur_node.kind == "value":
                    if value_present(cur_val):
                        text = _format_scalar(cur_val)
                        if cur_tmpl is not None:
                            text = cur_tmpl.prefix + text + cur_tmpl.suffix
                        _append_field_lines(buf, [_one_line(text)], True)
                continue

            if kind == "field":
                (
                    _,
                    child,
                    present,
                    child_value,
                    parent_level,
                    field_tmpl,
                    parent_buf,
                    child_path,
                    condition_base,
                ) = task
                if not self._condition_ok(field_tmpl, condition_base):
                    continue
                label = (
                    field_tmpl.label_override
                    if field_tmpl is not None and field_tmpl.label_override is not None
                    else child.label
                )
                policy = field_tmpl.missing_policy if field_tmpl is not None else "omit"
                empty_policy = field_tmpl.empty_policy if field_tmpl is not None else "omit"
                requires_data = field_tmpl.requires_data if field_tmpl is not None else True
                is_jinja = (
                    field_tmpl is not None
                    and field_tmpl.engine == "jinja2"
                    and field_tmpl.template_name is not None
                )
                if child.kind == "value":
                    if present and _scalar_present(child_value):
                        if is_jinja:
                            rendered = self._render_jinja(
                                field_tmpl,
                                child_value,
                                child,
                                role="field",
                                item_value=child_value,
                                condition_base=condition_base,
                            )
                            if rendered:
                                _append_block(parent_buf, rendered, child.key != "id")
                            continue
                        text = _format_scalar(child_value)
                        if field_tmpl is not None:
                            for filter_name in field_tmpl.filters:
                                try:
                                    text = str(apply_filter(filter_name, text))
                                except ValueError as exc:
                                    raise TemplateError(
                                        f"{child_path}: {exc}"
                                    ) from exc
                            text = field_tmpl.prefix + text + field_tmpl.suffix
                        lines = _format_label_value(label, text)
                        _append_field_lines(parent_buf, lines, child.key != "id")
                    elif not requires_data and is_jinja:
                        rendered = self._render_jinja(
                            field_tmpl,
                            None,
                            child,
                            role="field",
                            condition_base=condition_base,
                        )
                        if rendered:
                            _append_block(parent_buf, rendered, True)
                    elif policy == "placeholder":
                        _append_field_lines(
                            parent_buf,
                            _format_label_value(label, "_Not specified._"),
                            True,
                        )
                    elif policy == "error":
                        raise TemplateError(f"{child_path}: missing value for {label}")
                    continue

                block_buf = _Buffer()
                default_block_level = min(parent_level + 1, 6)
                block_level = (
                    field_tmpl.heading_level
                    if field_tmpl is not None and field_tmpl.heading_level is not None
                    else default_block_level
                )
                description = (
                    field_tmpl.description_override
                    if field_tmpl is not None and field_tmpl.description_override is not None
                    else child.definition
                )
                stack.append(
                    (
                        "finalize_block",
                        block_buf,
                        parent_buf,
                        block_level,
                        label,
                        description,
                        policy,
                        empty_policy,
                        requires_data,
                        child_path,
                    )
                )
                if is_jinja:
                    has_body = present and (
                        (child.kind == "dictionary" and isinstance(child_value, dict) and child_value)
                        or (child.kind == "array" and isinstance(child_value, list) and child_value)
                        or child.kind == "value"
                    )
                    if has_body or not requires_data:
                        rendered = self._render_jinja(
                            field_tmpl,
                            child_value if has_body else None,
                            child,
                            role="field",
                            condition_base=condition_base,
                        )
                        if rendered:
                            block_buf.lines = rendered
                            block_buf.meaningful = True
                    continue
                if present and child.kind == "dictionary" and isinstance(child_value, dict) and child_value:
                    body_tmpl = field_tmpl if field_tmpl is not None else self.templates.match_node(child)
                    stack.append(
                        (
                            "object_or_array",
                            child,
                            child_value,
                            block_level,
                            body_tmpl,
                            block_buf,
                            child_path,
                            0,
                        )
                    )
                elif present and child.kind == "array" and isinstance(child_value, list) and child_value:
                    stack.append(
                        (
                            "object_or_array",
                            child,
                            child_value,
                            block_level,
                            field_tmpl,
                            block_buf,
                            child_path,
                            0,
                        )
                    )
                continue

            if kind == "finalize_block":
                (
                    _,
                    block_buf,
                    parent_buf,
                    block_level,
                    label,
                    description,
                    policy,
                    empty_policy,
                    requires_data,
                    child_path,
                ) = task
                header = [_heading_line(block_level, label)]
                if description:
                    header.extend(["", f"_{_one_line(description)}_"])
                if block_buf.meaningful:
                    lines = header + ([""] + block_buf.lines if block_buf.lines else [])
                    _append_block(parent_buf, lines, True)
                elif not requires_data:
                    _append_block(parent_buf, header, True)
                elif policy == "placeholder" or empty_policy == "placeholder":
                    _append_block(parent_buf, header + ["", "_Not specified._"], True)
                elif policy == "error" or empty_policy == "error":
                    raise TemplateError(
                        f"{child_path}: missing or empty value for {label}"
                    )
                continue

            if kind == "finalize_group":
                _, group_value, group_buf, parent_buf, group_level, group_path = task
                if group_buf.meaningful:
                    lines = [_heading_line(group_level, _group_label(group_value))]
                    if group_buf.lines:
                        lines.extend(["", *group_buf.lines])
                    _append_block(parent_buf, lines, True)
                continue

            if kind == "finalize_item":
                (
                    _,
                    item_node,
                    item_buf,
                    parent_buf,
                    item_level,
                    item_tmpl,
                    entry,
                    idx,
                    item_path,
                ) = task
                heading_level = (
                    item_tmpl.heading_level
                    if item_tmpl is not None
                    and item_tmpl.kind == "item"
                    and item_tmpl.heading_level is not None
                    else item_level
                )
                if item_buf.meaningful:
                    heading = _heading_line(
                        heading_level, _item_title(entry, idx, item_node)
                    )
                    lines = [heading]
                    if item_buf.lines:
                        lines.extend(["", *item_buf.lines])
                    _append_block(parent_buf, lines, True)
                elif item_tmpl is not None and not item_tmpl.requires_data:
                    heading = _heading_line(
                        heading_level, _item_title(entry, idx, item_node)
                    )
                    _append_block(parent_buf, [heading], True)
                elif item_tmpl is not None and item_tmpl.missing_policy == "placeholder":
                    heading = _heading_line(
                        heading_level, _item_title(entry, idx, item_node)
                    )
                    _append_block(
                        parent_buf, [heading, "", "_Not specified._"], True
                    )
                elif item_tmpl is not None and item_tmpl.missing_policy == "error":
                    raise TemplateError(f"{item_path}: item has no present content")
                continue

        return result

    def render_section(
        self,
        section: TemplateNode,
        section_level: int = 2,
        *,
        part: int | None = None,
        parts: int = 1,
        start_index: int = 0,
        total: int = 0,
        chunk_values=None,
        has_chunk: bool = False,
    ) -> list[str] | None:
        node = section.schema_node
        path = (
            (node.key or node.local)
            if node is not None
            else str(section.iri).rsplit("#", 1)[-1]
        )
        if not self._condition_ok(section, self.data):
            return None
        if has_chunk:
            found, value = True, chunk_values
        elif node is None:
            found, value = False, None
        else:
            found, value = self._resolve_path(self.data, section.binding_tokens)
        present = found and value is not None
        if present and isinstance(value, str) and not value.strip():
            present = False

        heading_level = (
            section.heading_level
            if section.heading_level is not None
            else section_level
        )
        description = (
            section.description_override
            if section.description_override is not None
            else (node.definition if node is not None else "")
        )
        label = (
            section.label_override
            if section.label_override is not None
            else (node.label if node is not None else path)
        )
        body = _Buffer()
        if section.engine == "jinja2" and section.template_name is not None:
            has_data = present and not (
                isinstance(value, (dict, list)) and len(value) == 0
            )
            if has_data or not section.requires_data:
                rendered = self._render_jinja(
                    section,
                    value if present else None,
                    node,
                    role="section",
                    part=part,
                    parts=parts,
                    condition_base=self.data,
                )
                if rendered:
                    body.lines = rendered
                    body.meaningful = True
                extra = self._include_jinja_lines(
                    section,
                    value if present else None,
                    node,
                    role="partial",
                    part=part,
                    parts=parts,
                )
                if extra:
                    _append_block(body, extra, True)
        elif present and node is not None:
            if node.kind == "dictionary" and isinstance(value, dict) and value:
                body = self._render_body(node, value, heading_level, section, path)
            elif node.kind == "array" and isinstance(value, list):
                body = self._render_body(
                    node,
                    value,
                    heading_level,
                    section,
                    path,
                    start_index=start_index,
                )
            elif node.kind == "value" and _scalar_present(value):
                text = _format_scalar(value)
                text = section.prefix + text + section.suffix
                _append_field_lines(body, [_one_line(text)], True)
        # Included Jinja partials/blocks render as additional body content.
        if section.engine != "jinja2" and (present or not section.requires_data):
            extra = self._include_jinja_lines(
                section,
                value if present else None,
                node,
                role="partial",
                part=part,
                parts=parts,
            )
            if extra:
                _append_block(body, extra, True)

        header = [_heading_line(heading_level, label)]
        if description:
            header.extend(["", f"_{_one_line(description)}_"])
        if part is not None and total:
            header.extend(
                ["", f"_Items {start_index + 1}–{start_index + len(value)} of {total}._"]
            )

        policy = section.missing_policy or "omit"
        empty_policy = section.empty_policy or "omit"
        if body.meaningful:
            lines = header + ([""] + body.lines if body.lines else [])
            return _normalize(lines).rstrip("\n").splitlines()
        if not section.requires_data:
            return _normalize(header).rstrip("\n").splitlines()
        if policy == "placeholder" or empty_policy == "placeholder":
            return _normalize(header + ["", "_Not specified._"]).rstrip("\n").splitlines()
        if policy == "error" or empty_policy == "error":
            raise TemplateError(f"{path}: section has no present data for {label}")
        return None


def _normalize(lines: list[str]) -> str:
    text = "\n".join(lines).rstrip() + "\n"
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text


def _project_title(data: dict, config: dict) -> str:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    return (
        project.get("label")
        or project.get("name")
        or config.get("name")
        or "Design Specification"
    )


DEFAULT_SINGLE_OUTPUT = "design-spec.md"
DEFAULT_INDEX_OUTPUT = "index.md"
DEFAULT_BYTE_THRESHOLD = 400_000

_TEXT_PLACEHOLDER_RE = re.compile(r"\{(project|title|slug|version|mode|role)\}")
_OUTPUT_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::([^{}]*))?\}")


def _project_slug(data: dict, config: dict) -> str:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    raw = (
        project.get("slug")
        or project.get("name")
        or config.get("slug")
        or config.get("name")
        or "project"
    )
    return _file_slug(str(raw))


def _text_context(
    data: dict,
    config: dict,
    project_title: str,
    *,
    mode: str,
    role: str,
) -> dict:
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    slug = _file_slug(
        str(
            project.get("slug")
            or project.get("name")
            or config.get("slug")
            or config.get("name")
            or "project"
        )
    )
    return {
        "project": project_title,
        "title": project_title,
        "slug": slug,
        "projectSlug": slug,
        "name": project_title,
        "document": project_title,
        "version": str(project.get("version") or config.get("version") or ""),
        "mode": mode,
        "role": role,
    }


def _expand_document_text(text: str | None, context: dict) -> str | None:
    if text is None:
        return None

    def replace(match):
        key = match.group(1)
        return str(context.get(key, match.group(0)))

    return _TEXT_PLACEHOLDER_RE.sub(replace, text)


def _sanitize_output_value(name: str, raw, where: str) -> str:
    text = str(raw)
    if not text or "/" in text or "\\" in text or "\x00" in text or text in (".", ".."):
        raise TemplateError(
            f"{where}: outputName placeholder {name!r} generated an unsafe path component"
        )
    return text


def _render_output_name(pattern: str, context: dict, where: str) -> str:
    def replace(match):
        name = match.group(1)
        spec = match.group(2)
        if name not in context:
            raise TemplateError(f"{where}: unknown outputName placeholder {name!r}")
        value = _sanitize_output_value(name, context[name], where)
        if name in ("order", "index", "part", "start", "end", "total"):
            try:
                number = int(value)
            except ValueError as exc:
                raise TemplateError(f"{where}: outputName placeholder {name!r} must be numeric") from exc
            try:
                return format(number, spec) if spec else str(number)
            except (TypeError, ValueError) as exc:
                raise TemplateError(
                    f"{where}: invalid outputName format for placeholder {name!r}"
                ) from exc
        if spec:
            try:
                return format(value, spec)
            except (TypeError, ValueError) as exc:
                raise TemplateError(
                    f"{where}: invalid outputName format for placeholder {name!r}"
                ) from exc
        return value

    rendered = _OUTPUT_PLACEHOLDER_RE.sub(replace, pattern)
    if "{" in rendered or "}" in rendered:
        raise TemplateError(f"{where}: outputName has an invalid placeholder")
    return _safe_output_rel(rendered, where)


def _safe_output_rel(rendered: str, where: str) -> str:
    text = rendered.replace("\\", "/")
    if not text or "\x00" in text or text.startswith("/"):
        raise TemplateError(f"{where}: output path must stay inside the design directory")
    parts = text.split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise TemplateError(f"{where}: output path must stay inside the design directory")
    if any(part in ("manifest.json",) for part in parts):
        raise TemplateError(f"{where}: output path cannot overwrite design/manifest.json")
    return "/".join(parts)


def _template_metadata(template_set: TemplateSetDefinition) -> dict:
    files = [
        {"path": name, "digest": digest}
        for name, digest in sorted(template_set.template_digests.items())
    ]
    return {
        "iri": str(template_set.iri),
        "label": template_set.label,
        "version": template_set.version,
        "graphDigest": template_set.graph_digest,
        "files": files,
        "digests": dict(sorted(template_set.template_digests.items())),
    }


def _prepare_renderer(
    data: dict,
    root: SchemaNode,
    config: dict,
    templates: TemplateSetDefinition | None,
    template_path: str | Path | None,
    project_dir: Path | None,
    strict: bool | None = None,
    provenance: dict | None = None,
):
    template_set = load_templates_for_render(
        root,
        templates=templates,
        template_path=template_path,
        config=config,
        project_dir=project_dir,
    )
    force_strict = strict if strict is not None else bool(
        isinstance(config, dict)
        and (config.get("strictTemplates") or config.get("strict"))
    )
    if (template_set.strict or force_strict) and template_set.warnings:
        details = "; ".join(template_set.warnings)
        raise TemplateError(f"template strict validation failed: {details}")
    title = _project_title(data, config)
    renderer = _Renderer(template_set, root, data, config, title, provenance=provenance)
    return renderer, template_set, title


def _default_single_header() -> str:
    return (
        "This specification is generated deterministically from the project RDF instances. "
        "Implement the application to satisfy every stated requirement, constraint, and acceptance criterion."
    )


def _default_index_header() -> str:
    return (
        "This project uses a multi-document specification. Read this index first, then read each linked section. "
        "The documents are generated deterministically from the project RDF instances."
    )


def _document_title_and_header(
    renderer: _Renderer,
    template_set: TemplateSetDefinition,
    data: dict,
    config: dict,
    project_title: str,
    *,
    mode: str,
    role: str,
) -> tuple[str, str, str | None]:
    document = template_set.document
    context = _text_context(
        data, config, project_title, mode=mode, role=role
    )
    if role == "index":
        if document.index_title is not None:
            raw_title = document.index_title
        elif document.title_override is not None:
            raw_title = document.title_override
        elif document.label_override is not None:
            raw_title = document.label_override
        else:
            raw_title = "{project} — Design Specification Index"
        if document.index_header is not None:
            raw_header = document.index_header
        elif document.header is not None:
            raw_header = document.header
        elif document.description_override is not None:
            raw_header = document.description_override
        else:
            raw_header = _default_index_header()
    else:
        if document.title_override is not None:
            raw_title = document.title_override
        elif document.label_override is not None:
            raw_title = document.label_override
        else:
            raw_title = "{project} — Design Specification"
        if document.header is not None:
            raw_header = document.header
        elif document.description_override is not None:
            raw_header = document.description_override
        else:
            raw_header = _default_single_header()
    title_text = _expand_document_text(raw_title, context) or project_title
    header_text = _expand_document_text(raw_header, context) or ""
    footer_text = _expand_document_text(document.footer, context)
    return title_text, header_text, footer_text


def _format_header_lines(header_text: str) -> list[str]:
    if not header_text:
        return []
    if "\n" in header_text:
        return header_text.splitlines()
    return [f"_{_one_line(header_text)}_"]


def _apply_footer(lines: list[str], footer_text: str | None) -> list[str]:
    if footer_text and footer_text.strip():
        if lines and lines[-1] != "":
            lines.append("")
        lines.extend(footer_text.splitlines())
    return lines


def _section_label(section: TemplateNode) -> str:
    if section.label_override is not None:
        return section.label_override
    if section.schema_node is not None:
        return section.schema_node.label
    return str(section.iri).rsplit("#", 1)[-1]


def _section_key(section: TemplateNode) -> str:
    if section.schema_node is not None and section.schema_node.key:
        return section.schema_node.key
    return str(section.iri).rsplit("#", 1)[-1]


def _output_path_context(
    section: TemplateNode,
    order: int,
    project_title: str,
    data: dict,
    config: dict,
    *,
    part: int | None = None,
    parts: int = 1,
    start: int = 0,
    end: int = 0,
    total: int = 0,
) -> dict:
    key = _section_key(section)
    label = _section_label(section)
    context = _text_context(
        data, config, project_title, mode="split", role="section"
    )
    context.update(
        {
            "order": order,
            "index": order,
            "key": key,
            "slug": _file_slug(key),
            "label": label,
            "name": key,
            "section": key,
            "document": key,
            "part": part if part is not None else 1,
            "start": start + 1 if total else 1,
            "end": end if end else total,
            "total": total,
        }
    )
    return context


def _build_single_markdown(
    renderer: _Renderer,
    template_set: TemplateSetDefinition,
    data: dict,
    root: SchemaNode,
    config: dict,
    project_title: str,
    output_name: str,
) -> str:
    document_template = template_set.document
    renderer.mode = "single"
    renderer.output_name = output_name
    rendered_sections: list[dict] = []
    for section in template_set.ordered_sections():
        rendered = renderer.render_section(section, section_level=2)
        if rendered is None:
            continue
        rendered_sections.append(
            {
                "key": _section_key(section),
                "label": _section_label(section),
                "markdown": "\n".join(rendered),
                "lines": rendered,
                "path": None,
                "link": None,
                "documents": [],
            }
        )
    if document_template.engine == "jinja2" and document_template.template_name is not None:
        if not renderer._condition_ok(document_template, data):
            return ""
        context = renderer._jinja_context(
            data,
            root,
            document_template,
            role="document",
        )
        context["sections"] = _deterministic_value(rendered_sections)
        context["documents"] = _deterministic_value(
            [{"path": output_name, "kind": "document", "role": "document"}]
        )
        try:
            output = template_set.jinja_engine.render(
                document_template.template_name, context, str(document_template.iri)
            )
        except JinjaError as exc:
            raise TemplateError(str(exc)) from exc
        return _normalize(
            output.replace("\r\n", "\n").replace("\r", "\n").splitlines()
        )

    title_text, header_text, footer_text = _document_title_and_header(
        renderer, template_set, data, config, project_title,
        mode="single", role="document",
    )
    lines: list[str] = [f"# {_heading(title_text)}"]
    header_lines = _format_header_lines(header_text)
    if header_lines:
        lines.extend(["", *header_lines])
    for section in rendered_sections:
        if lines and lines[-1] != "":
            lines.append("")
        lines.extend(["---", ""])
        lines.extend(section["lines"])
    _apply_footer(lines, footer_text)
    return _normalize(lines)


def render_markdown(
    data: dict,
    root: SchemaNode,
    config: dict,
    templates: TemplateSetDefinition | None = None,
    template_path: str | Path | None = None,
    project_dir: Path | None = None,
    strict: bool | None = None,
    provenance: dict | None = None,
) -> str:
    """Render the complete design specification as one deterministic Markdown document."""
    renderer, template_set, title = _prepare_renderer(
        data, root, config, templates, template_path, project_dir, strict=strict,
        provenance=provenance,
    )
    output_name = _render_output_name(
        template_set.document.output_name or DEFAULT_SINGLE_OUTPUT,
        _text_context(data, config, title, mode="single", role="document"),
        str(template_set.document.iri),
    )
    return _build_single_markdown(
        renderer, template_set, data, root, config, title, output_name
    )


def _relative_link(target: str, index_rel: str) -> str:
    base_dir = posixpath.dirname(index_rel)
    if not base_dir:
        return target
    return posixpath.relpath(target, base_dir)


def render_build(
    data: dict,
    root: SchemaNode,
    config: dict,
    split: bool | None = None,
    chunk_size: int | None = None,
    top_array_threshold: int = 200,
    byte_threshold: int = DEFAULT_BYTE_THRESHOLD,
    templates: TemplateSetDefinition | None = None,
    template_path: str | Path | None = None,
    project_dir: Path | None = None,
    strict: bool | None = None,
    provenance: dict | None = None,
) -> dict:
    """Render a document set and return files, assembly metadata, and template identity."""
    stats = inspect_hierarchy(data)
    renderer, template_set, title = _prepare_renderer(
        data, root, config, templates, template_path, project_dir, strict=strict,
        provenance=provenance,
    )
    document = template_set.document

    effective_chunk_size = (
        int(chunk_size)
        if chunk_size is not None
        else int(document.chunk_size or 100)
    )
    if effective_chunk_size < 1:
        raise ValueError("chunk_size must be at least 1")
    single_output = _render_output_name(
        document.output_name or DEFAULT_SINGLE_OUTPUT,
        _text_context(data, config, title, mode="single", role="document"),
        str(document.iri),
    )
    forced_split = split is True or (
        split is None and document.split_mode == "split"
    )
    full = None
    if not forced_split:
        full = _build_single_markdown(
            renderer, template_set, data, root, config, title, single_output
        )
    max_top_array = 0
    for child in root.children:
        if child.kind == "array" and child.key:
            value = data.get(child.key)
            if isinstance(value, list):
                max_top_array = max(max_top_array, len(value))
    template_threshold = (
        document.split_threshold if document.split_threshold is not None else top_array_threshold
    )
    auto_split = (
        max_top_array > template_threshold
        or (full is not None and len(full.encode("utf-8")) > byte_threshold)
    )
    if split is None:
        if document.split_mode == "single":
            use_split = False
        elif document.split_mode == "split":
            use_split = True
        else:
            use_split = auto_split
    else:
        use_split = bool(split)

    template_meta = _template_metadata(template_set)
    outputs: list[dict] = []
    if use_split is False:
        if full is None:
            full = _build_single_markdown(
                renderer, template_set, data, root, config, title, single_output
            )
        rendered_sections = 0
        for section in template_set.ordered_sections():
            if _section_key(section) == "project":
                continue
            if renderer.render_section(section, section_level=2) is not None:
                rendered_sections += 1
        stats.update(
            {
                "sections": rendered_sections,
                "maxTopLevelArray": max_top_array,
                "singleDocumentBytes": len(full.encode("utf-8")) if full is not None else 0,
            }
        )
        outputs.append(
            {
                "path": single_output,
                "kind": "document",
                "role": "document",
            }
        )
        return {
            "mode": "single",
            "files": {single_output: full},
            "main": single_output,
            "stats": stats,
            "template": template_meta,
            "warnings": list(template_set.warnings),
            "outputs": outputs,
        }

    # Split output: index and section/part files.
    renderer.mode = "split"
    if document.output_name and document.output_name != DEFAULT_SINGLE_OUTPUT:
        index_rel = _render_output_name(
            document.output_name,
            _text_context(data, config, title, mode="split", role="index"),
            str(document.iri),
        )
    else:
        index_rel = DEFAULT_INDEX_OUTPUT
    renderer.output_name = index_rel

    # Render and collect section documents first so custom index templates can link them.
    docs: dict[str, str] = {}
    outputs_by_path: dict[str, str] = {}
    section_entries: list[dict] = []
    link_lines: list[str] = []
    metadata_sections: list[list[str]] = []
    sections_rendered = 0

    def register_output(rel: str, kind: str, where: str, meta: dict | None = None) -> None:
        if rel in outputs_by_path:
            raise TemplateError(
                f"{where}: output path {rel!r} collides with {outputs_by_path[rel]}"
            )
        if rel == index_rel:
            raise TemplateError(f"{where}: output path {rel!r} collides with the index document")
        outputs_by_path[rel] = where
        entry = {"path": rel, "kind": kind, "role": "section"}
        if meta:
            entry.update(meta)
        outputs.append(entry)

    ordered_sections = template_set.ordered_sections()
    for order, section in enumerate(ordered_sections, 1):
        key = _section_key(section)
        label = _section_label(section)
        if key == "project":
            rendered = renderer.render_section(section, section_level=2)
            if rendered is not None:
                metadata_sections.append(rendered)
            continue
        node = section.schema_node
        if node is not None:
            found, value = renderer._resolve_path(data, section.binding_tokens)
        else:
            found, value = False, None
        if (
            node is not None
            and node.kind == "array"
            and found
            and isinstance(value, list)
            and len(value) > effective_chunk_size
        ):
            total = len(value)
            parts = (total + effective_chunk_size - 1) // effective_chunk_size
            rendered_parts: list[tuple[int, str, list[str], int, int]] = []
            for part_no, start in enumerate(range(0, total, effective_chunk_size), 1):
                chunk = value[start : start + effective_chunk_size]
                end = start + len(chunk)
                rendered = renderer.render_section(
                    section,
                    section_level=1,
                    part=part_no,
                    parts=parts,
                    start_index=start,
                    total=total,
                    chunk_values=chunk,
                    has_chunk=True,
                )
                if rendered is None:
                    continue
                context = _output_path_context(
                    section, order, title, data, config,
                    part=part_no, parts=parts, start=start, end=end, total=total,
                )
                if section.output_name:
                    if re.search(r"\{part(?::[^}]*)?\}", section.output_name):
                        rel = _render_output_name(
                            section.output_name, context, str(section.iri)
                        )
                    else:
                        base = _render_output_name(
                            section.output_name, context, str(section.iri)
                        )
                        stem, ext = posixpath.splitext(base)
                        rel = _safe_output_rel(
                            f"{stem}-part-{part_no:03d}{ext}", str(section.iri)
                        )
                else:
                    slug = _file_slug(key)
                    rel = f"sections/{order:02d}-{slug}-part-{part_no:03d}.md"
                register_output(
                    rel,
                    "part",
                    str(section.iri),
                    {
                        "section": key,
                        "label": label,
                        "part": part_no,
                        "parts": parts,
                        "startIndex": start + 1,
                        "endIndex": end,
                        "total": total,
                    },
                )
                docs[rel] = _normalize(rendered)
                rendered_parts.append((part_no, rel, rendered, start + 1, end))
            if rendered_parts:
                sections_rendered += 1
                first_rel = rendered_parts[0][1]
                first_link = _relative_link(first_rel, index_rel)
                link_lines.append(
                    f"- [{_one_line(label)}]({first_link}) "
                    f"({total} items in {parts} parts)"
                )
                for part_no, rel, _, _, _ in rendered_parts:
                    link_lines.append(
                        f"  - [Part {part_no}]({_relative_link(rel, index_rel)})"
                    )
                section_entries.append(
                    {
                        "key": key,
                        "label": label,
                        "markdown": "\n".join(
                            line for _, _, lines, _, _ in rendered_parts for line in lines
                        ),
                        "lines": [line for _, _, lines, _, _ in rendered_parts for line in lines],
                        "path": first_rel,
                        "link": first_link,
                        "documents": [
                            {
                                "path": rel,
                                "link": _relative_link(rel, index_rel),
                                "part": part_no,
                                "startIndex": s_idx,
                                "endIndex": e_idx,
                                "total": total,
                            }
                            for part_no, rel, _, s_idx, e_idx in rendered_parts
                        ],
                    }
                )
            continue
        rendered = renderer.render_section(section, section_level=1)
        if rendered is None:
            continue
        sections_rendered += 1
        context = _output_path_context(
            section, order, title, data, config,
            total=len(value) if isinstance(value, list) else 0,
            end=len(value) if isinstance(value, list) else 0,
        )
        if section.output_name:
            rel = _render_output_name(section.output_name, context, str(section.iri))
        else:
            slug = _file_slug(key)
            rel = f"sections/{order:02d}-{slug}.md"
        meta = {
            "section": key,
            "label": label,
        }
        if isinstance(value, list):
            meta.update({"startIndex": 1, "endIndex": len(value), "total": len(value)})
        register_output(rel, "section", str(section.iri), meta)
        docs[rel] = _normalize(rendered)
        link = _relative_link(rel, index_rel)
        link_lines.append(f"- [{_one_line(label)}]({link})")
        section_entries.append(
            {
                "key": key,
                "label": label,
                "markdown": "\n".join(rendered),
                "lines": rendered,
                "path": rel,
                "link": link,
                "documents": [
                    {
                        "path": rel,
                        "link": link,
                        "part": None,
                        "startIndex": meta.get("startIndex"),
                        "endIndex": meta.get("endIndex"),
                        "total": meta.get("total"),
                    }
                ],
            }
        )

    if index_rel in outputs_by_path:
        raise TemplateError(f"{index_rel}: output path collides with the index document")
    index_entry = {"path": index_rel, "kind": "index", "role": "index"}
    outputs.insert(0, index_entry)

    if document.engine == "jinja2" and document.template_name is not None:
        if not renderer._condition_ok(document, data):
            index = ""
        else:
            context = renderer._jinja_context(
                data,
                root,
                document,
                role="index",
            )
            context["sections"] = _deterministic_value(section_entries)
            context["documents"] = _deterministic_value(
                [dict(entry) for entry in outputs]
            )
            try:
                raw_index = template_set.jinja_engine.render(
                    document.template_name, context, str(document.iri)
                )
            except JinjaError as exc:
                raise TemplateError(str(exc)) from exc
            index = _normalize(
                raw_index.replace("\r\n", "\n").replace("\r", "\n").splitlines()
            )
    else:
        title_text, header_text, footer_text = _document_title_and_header(
            renderer, template_set, data, config, title,
            mode="split", role="index",
        )
        index_lines: list[str] = [f"# {_heading(title_text)}"]
        header_lines = _format_header_lines(header_text)
        if header_lines:
            index_lines.extend(["", *header_lines])
        for rendered in metadata_sections:
            if index_lines and index_lines[-1] != "":
                index_lines.append("")
            index_lines.extend(rendered)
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
        index_lines.extend(link_lines or ["_No specification sections are populated._"])
        _apply_footer(index_lines, footer_text)
        index = _normalize(index_lines)

    stats.update(
        {
            "sections": sections_rendered,
            "maxTopLevelArray": max_top_array,
            "singleDocumentBytes": len(full.encode("utf-8")) if full is not None else 0,
        }
    )
    ordered_docs = {index_rel: index}
    ordered_docs.update(docs)
    return {
        "mode": "split",
        "files": ordered_docs,
        "main": index_rel,
        "stats": stats,
        "template": template_meta,
        "warnings": list(template_set.warnings),
        "outputs": outputs,
    }


def render_documents(
    data: dict,
    root: SchemaNode,
    config: dict,
    split: bool | None = None,
    chunk_size: int | None = None,
    top_array_threshold: int = 200,
    byte_threshold: int = DEFAULT_BYTE_THRESHOLD,
    templates: TemplateSetDefinition | None = None,
    template_path: str | Path | None = None,
    project_dir: Path | None = None,
    strict: bool | None = None,
    provenance: dict | None = None,
) -> tuple[str, dict[str, str], dict]:
    """Return (mode, files, stats). files maps design-relative paths to Markdown."""
    build = render_build(
        data,
        root,
        config,
        split=split,
        chunk_size=chunk_size,
        top_array_threshold=top_array_threshold,
        byte_threshold=byte_threshold,
        templates=templates,
        template_path=template_path,
        project_dir=project_dir,
        strict=strict,
        provenance=provenance,
    )
    return build["mode"], build["files"], build["stats"]
