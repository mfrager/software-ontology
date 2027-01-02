"""Load and validate RDF template sets for deterministic Markdown rendering."""
from __future__ import annotations

import copy
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, SKOS, URIRef

from .expressions import (
    Expression,
    ExpressionError,
    parse_expression,
    parse_path,
    parse_path_only,
    parse_sort_spec,
)
from .filters import FILTERS, validate_filter_spec
from .jinja_engine import (
    JinjaEngine,
    JinjaError,
    file_digest,
    resolve_template_file,
)
from .schema import SchemaNode, VIRTUAL_PROVENANCE_KEY, virtual_provenance_node

TMPL = Namespace("https://schema.example.org/se/template#")


class TemplateError(ValueError):
    """Raised when a template graph, binding, or render rule is invalid."""


def parse_binding_path(value, where: str = "binding") -> tuple[str | int, ...]:
    try:
        return parse_path(value, where)
    except ExpressionError as exc:
        raise TemplateError(str(exc)) from exc


@dataclass
class TemplateNode:
    iri: URIRef
    kind: str
    label_override: str | None = None
    description_override: str | None = None
    title_override: str | None = None
    header: str | None = None
    index_title: str | None = None
    index_header: str | None = None
    footer: str | None = None
    applies_to: list[URIRef | str] = field(default_factory=list)
    binding: str | None = None
    binding_tokens: tuple[str | int, ...] | None = None
    order: int | None = None
    heading_level: int | None = None
    requires_data: bool = True
    missing_policy: str | None = None
    empty_policy: str | None = None
    engine: str = "markdown"
    template_file: str | None = None
    template_name: str | None = None
    template_path: Path | None = None
    template_digest: str | None = None
    output_name: str | None = None
    split_mode: str | None = None
    split_threshold: int | None = None
    chunk_size: int | None = None
    prefix: str = ""
    suffix: str = ""
    separator: str = "\n"
    fields: list[URIRef] = field(default_factory=list)
    explicit_fields: bool = False
    sections: list[URIRef] = field(default_factory=list)
    blocks: list[URIRef] = field(default_factory=list)
    includes: list[URIRef] = field(default_factory=list)
    uses_macros: list[URIRef] = field(default_factory=list)
    extends: URIRef | None = None
    slot_name: str | None = None
    condition_source: str | None = None
    condition: Expression | None = None
    sort_tokens: tuple[str | int, ...] | None = None
    sort_descending: bool = False
    group_tokens: tuple[str | int, ...] | None = None
    filters: list[str] = field(default_factory=list)
    iterate: bool = False
    filter_name: str | None = None
    specified: set[str] = field(default_factory=set)
    schema_node: SchemaNode | None = None


@dataclass
class TemplateSetDefinition:
    iri: URIRef
    label: str
    version: str
    path: Path | None
    document: TemplateNode
    templates: dict[URIRef, TemplateNode]
    root: SchemaNode
    missing_policy: str
    empty_policy: str
    template_digests: dict[str, str] = field(default_factory=dict)
    graph_digest: str = ""
    allowed_roots: list[Path] = field(default_factory=list)
    jinja_engine: JinjaEngine | None = None
    warnings: list[str] = field(default_factory=list)
    strict: bool = False

    def ordered_sections(self) -> list[TemplateNode]:
        return sorted(
            (self.templates[ref] for ref in self.document.sections),
            key=lambda t: (
                t.order if t.order is not None else (
                    t.schema_node.order if t.schema_node is not None else 0
                ),
                str(t.iri),
            ),
        )

    @staticmethod
    def matches_applies_to(template: TemplateNode, node: SchemaNode) -> bool:
        for raw in template.applies_to:
            if isinstance(raw, URIRef):
                if raw == node.iri:
                    return True
                if node.rdf_class is not None and raw == node.rdf_class:
                    return True
            elif raw == node.key:
                return True
        return False

    def match_node(self, node: SchemaNode) -> TemplateNode | None:
        """Find a reusable field/object/item template that applies to one schema node."""
        matches: list[TemplateNode] = []
        for template in self.templates.values():
            if template.kind not in ("field", "object", "item"):
                continue
            if template.applies_to:
                if self.matches_applies_to(template, node):
                    matches.append(template)
            elif (
                template.binding_tokens
                and len(template.binding_tokens) == 1
                and isinstance(template.binding_tokens[0], str)
                and template.binding_tokens[0] == node.key
            ):
                matches.append(template)
        if not matches:
            return None
        priority = {"object": 0, "item": 1, "field": 2}
        matches.sort(
            key=lambda t: (
                t.order if t.order is not None else 0,
                priority.get(t.kind, 9),
                str(t.iri),
            )
        )
        return matches[0]

    def resolve_field_child(
        self, parent: SchemaNode, template: TemplateNode
    ) -> SchemaNode | None:
        """Resolve the direct child schema field targeted by an explicit field template."""
        if template.binding_tokens == (VIRTUAL_PROVENANCE_KEY,):
            return virtual_provenance_node()
        if template.binding_tokens:
            if len(template.binding_tokens) != 1 or not isinstance(
                template.binding_tokens[0], str
            ):
                raise TemplateError(
                    f"{template.iri}: field template in a template field list must bind to one direct field"
                )
            child = parent.child_by_key(template.binding_tokens[0])
            if child is not None:
                return child
        if template.applies_to:
            matches = [
                child for child in parent.children
                if self.matches_applies_to(template, child)
            ]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise TemplateError(
                    f"{template.iri}: applies to multiple fields under {parent.iri}; use a key binding"
                )
        for raw in template.applies_to:
            if isinstance(raw, str):
                child = parent.child_by_key(raw)
                if child is not None:
                    return child
        return None


TEMPLATE_CLASSES: dict[URIRef, str] = {
    TMPL.DocumentTemplate: "document",
    TMPL.SectionTemplate: "section",
    TMPL.ObjectTemplate: "object",
    TMPL.FieldTemplate: "field",
    TMPL.ItemTemplate: "item",
    TMPL.BlockTemplate: "block",
    TMPL.PartialTemplate: "partial",
    TMPL.MacroTemplate: "macro",
    TMPL.Slot: "slot",
    TMPL.Filter: "filter",
    TMPL.Expression: "expression",
}

UNSUPPORTED_FEATURES: dict[URIRef, str] = {}

SUPPORTED_TMPL_PREDICATES = {
    RDF.type,
    TMPL.version,
    TMPL.document,
    TMPL.template,
    TMPL.section,
    TMPL.field,
    TMPL.block,
    TMPL.slot,
    TMPL.appliesTo,
    TMPL.binding,
    TMPL.label,
    TMPL.description,
    TMPL.headingLevel,
    TMPL.order,
    TMPL.requiresData,
    TMPL.missingPolicy,
    TMPL.emptyPolicy,
    TMPL.separator,
    TMPL.prefix,
    TMPL.suffix,
    TMPL.engine,
    TMPL.templateFile,
    TMPL.outputName,
    TMPL.splitMode,
    TMPL.splitThreshold,
    TMPL.chunkSize,
    TMPL.condition,
    TMPL.filter,
    TMPL.argument,
    TMPL.arguments,
    TMPL.title,
    TMPL.header,
    TMPL.indexTitle,
    TMPL.indexHeader,
    TMPL.footer,
    TMPL.strict,
    TMPL.sortBy,
    TMPL.groupBy,
    TMPL.extends,
    TMPL.include,
    TMPL.usesMacro,
    TMPL.iterate,
}

ALLOWED_POLICIES = {"omit", "placeholder", "error"}
ALLOWED_SPLIT_MODES = {"auto", "single", "split"}
ALLOWED_ENGINES = {"markdown", "jinja2"}


def _collect_schema_nodes(root: SchemaNode) -> list[SchemaNode]:
    nodes: dict[URIRef, SchemaNode] = {}
    stack = [root]
    while stack:
        node = stack.pop()
        if node.iri in nodes:
            continue
        nodes[node.iri] = node
        stack.extend(node.children)
        if node.item is not None:
            stack.append(node.item)
    return list(nodes.values())


def _resolve_schema_path(
    root: SchemaNode, tokens: tuple[str | int, ...], where: str
) -> SchemaNode:
    node = root
    for token in tokens:
        if isinstance(token, int):
            if node.kind != "array" or node.item is None:
                raise TemplateError(f"{where}: array index used on non-array schema path")
            node = node.item
            continue
        if node.kind == "array":
            raise TemplateError(
                f"{where}: field {token!r} requires an array index in the schema path"
            )
        if node.kind != "dictionary":
            raise TemplateError(f"{where}: cannot descend into {node.label}")
        child = node.child_by_key(token)
        if child is None:
            raise TemplateError(f"{where}: unknown schema field {token!r}")
        node = child
    return node


def _one(g: Graph, subject: URIRef, predicate, where: str):
    values = list(g.objects(subject, predicate))
    if len(values) > 1:
        distinct = sorted({str(v) for v in values})
        if len(distinct) > 1:
            raise TemplateError(f"{where}: multiple values for {predicate}")
    return values[0] if values else None


def _literal(g: Graph, subject: URIRef, predicate, where: str) -> str | None:
    value = _one(g, subject, predicate, where)
    if value is None:
        return None
    if not isinstance(value, Literal):
        raise TemplateError(f"{where}: {predicate} must be a literal")
    return str(value)


def _expression_text(
    g: Graph, subject: URIRef, predicate, where: str
) -> str | None:
    value = _one(g, subject, predicate, where)
    if value is None:
        return None
    if isinstance(value, Literal):
        return str(value)
    if isinstance(value, URIRef):
        for prop in (TMPL.binding, TMPL.label, RDFS.label, SKOS.prefLabel, TMPL.description):
            raw = g.value(value, prop)
            if isinstance(raw, Literal) and str(raw).strip():
                return str(raw)
        raise TemplateError(
            f"{where}: expression reference {value} has no expression string"
        )
    raise TemplateError(f"{where}: {predicate} must be a literal or expression IRI")


def _bool_prop(g: Graph, subject: URIRef, predicate, where: str, default: bool) -> bool:
    value = _one(g, subject, predicate, where)
    if value is None:
        return default
    if isinstance(value, Literal):
        py = value.toPython()
        if isinstance(py, bool):
            return py
    text = str(value).strip().lower()
    if text in ("true", "1"):
        return True
    if text in ("false", "0"):
        return False
    raise TemplateError(f"{where}: {predicate} must be a boolean")


def _int_prop(
    g: Graph,
    subject: URIRef,
    predicate,
    where: str,
    *,
    default: int | None = None,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    value = _one(g, subject, predicate, where)
    if value is None:
        return default
    if isinstance(value, Literal):
        py = value.toPython()
        if isinstance(py, bool):
            raise TemplateError(f"{where}: {predicate} must be an integer")
        if isinstance(py, int):
            number = py
        else:
            try:
                number = int(str(value).strip())
            except (TypeError, ValueError) as exc:
                raise TemplateError(f"{where}: {predicate} must be an integer") from exc
    else:
        try:
            number = int(str(value).strip())
        except (TypeError, ValueError) as exc:
            raise TemplateError(f"{where}: {predicate} must be an integer") from exc
    if minimum is not None and number < minimum:
        raise TemplateError(f"{where}: {predicate} must be at least {minimum}")
    if maximum is not None and number > maximum:
        raise TemplateError(f"{where}: {predicate} must be at most {maximum}")
    return number


OUTPUT_NAME_PLACEHOLDERS = {
    "project": "sample",
    "title": "sample",
    "slug": "sample",
    "projectSlug": "sample",
    "name": "sample",
    "section": "sample",
    "document": "sample",
    "version": "1",
    "mode": "single",
    "role": "section",
    "order": 1,
    "index": 1,
    "key": "sample",
    "label": "sample",
    "part": 1,
    "start": 1,
    "end": 1,
    "total": 1,
}

_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::([^{}]*))?\}")


def validate_output_name_pattern(value: str, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TemplateError(f"{where}: outputName must be a non-empty relative path")
    text = value.strip()
    if "\\" in text or "\x00" in text or text.startswith("/"):
        raise TemplateError(f"{where}: outputName must stay inside the design directory")

    def replace(match):
        name = match.group(1)
        if name not in OUTPUT_NAME_PLACEHOLDERS:
            raise TemplateError(f"{where}: outputName has unknown placeholder {name!r}")
        spec = match.group(2)
        sample = OUTPUT_NAME_PLACEHOLDERS[name]
        try:
            if spec is None:
                formatted = str(sample)
            else:
                formatted = format(sample, spec)
        except (TypeError, ValueError) as exc:
            raise TemplateError(
                f"{where}: outputName has invalid format for placeholder {name!r}"
            ) from exc
        if not formatted or "/" in formatted or formatted in (".", ".."):
            raise TemplateError(f"{where}: outputName placeholder {name!r} made an unsafe path")
        return formatted

    rendered = _PLACEHOLDER_RE.sub(replace, text)
    if "{" in rendered or "}" in rendered:
        raise TemplateError(f"{where}: outputName has an invalid placeholder")
    path = Path(rendered)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise TemplateError(f"{where}: outputName must stay inside the design directory")
    if rendered in ("manifest.json", "./manifest.json") or any(
        part == "manifest.json" for part in path.parts
    ):
        raise TemplateError(f"{where}: outputName cannot overwrite design/manifest.json")
    return text


def _validate_output_name(value: str, where: str, kind: str | None = None) -> str:
    return validate_output_name_pattern(value, where)


def _parse_policy(g: Graph, iri: URIRef, predicate, where: str) -> str | None:
    value = _literal(g, iri, predicate, where)
    if value is None:
        return None
    if value not in ALLOWED_POLICIES:
        raise TemplateError(
            f"{where}: {predicate} must be one of {', '.join(sorted(ALLOWED_POLICIES))}"
        )
    return value


def _filter_spec_from_graph(g: Graph, ref) -> str:
    if isinstance(ref, Literal):
        text = str(ref).strip()
    else:
        text = _filter_name_from_graph(g, ref)
        args = []
        if isinstance(ref, URIRef):
            for prop in (TMPL.argument, TMPL.arguments):
                for obj in sorted(g.objects(ref, prop), key=str):
                    if isinstance(obj, Literal):
                        value = obj.toPython()
                        if value is None:
                            value = str(obj)
                        if not isinstance(value, (str, int, float, bool)):
                            value = str(obj)
                        args.append(value)
                    else:
                        args.append(str(obj))
        if args:
            text = f"{text}({', '.join(repr(arg) for arg in args)})"
    try:
        return validate_filter_spec(text)
    except ValueError:
        raise


def _filter_name_from_graph(g: Graph, ref) -> str:
    if isinstance(ref, Literal):
        return str(ref).strip()
    if isinstance(ref, URIRef):
        for prop in (TMPL.label, RDFS.label, SKOS.prefLabel, TMPL.slot, TMPL.description):
            raw = g.value(ref, prop)
            if isinstance(raw, Literal) and str(raw).strip():
                return str(raw).strip()
        text = str(ref)
        if "#" in text:
            return text.rsplit("#", 1)[-1]
        return text.rstrip("/").rsplit("/", 1)[-1]
    return ""


def _parse_template_node(
    g: Graph,
    iri: URIRef,
    kind: str,
    node_iris: set[URIRef],
    class_iris: set[URIRef],
    keys: set[str],
) -> TemplateNode:
    where = str(iri)
    node = TemplateNode(iri=iri, kind=kind)
    if kind == "expression":
        # Expression resources hold an expression string; the referencing
        # condition/sort/group property controls how it is parsed.
        node.label_override = _literal(g, iri, TMPL.label, where)
        node.description_override = _literal(g, iri, TMPL.description, where)
        return node

    engine = _literal(g, iri, TMPL.engine, where)
    if engine is not None:
        engine = engine.strip().lower()
        if engine not in ALLOWED_ENGINES:
            raise TemplateError(
                f"{where}: unsupported template engine {engine!r}; allowed: markdown, jinja2"
            )
        node.engine = engine
        node.specified.add("engine")
    template_file = _literal(g, iri, TMPL.templateFile, where)
    if template_file is not None:
        node.template_file = template_file.strip()
        node.specified.add("template_file")
        if "engine" not in node.specified:
            node.engine = "jinja2"
            node.specified.add("engine")
        elif node.engine != "jinja2":
            raise TemplateError(
                f"{where}: templateFile requires engine 'jinja2'"
            )
    if node.engine == "jinja2" and not node.template_file:
        if kind not in ("filter", "expression"):
            raise TemplateError(
                f"{where}: engine 'jinja2' requires tmpl:templateFile"
            )

    label = _literal(g, iri, TMPL.label, where)
    if label is not None:
        node.label_override = label
        node.specified.add("label")
    description = _literal(g, iri, TMPL.description, where)
    if description is not None:
        node.description_override = description
        node.specified.add("description")
    for predicate, attr, flag in (
        (TMPL.title, "title_override", "title"),
        (TMPL.header, "header", "header"),
        (TMPL.indexTitle, "index_title", "index_title"),
        (TMPL.indexHeader, "index_header", "index_header"),
        (TMPL.footer, "footer", "footer"),
    ):
        text_value = _literal(g, iri, predicate, where)
        if text_value is not None:
            setattr(node, attr, text_value)
            node.specified.add(flag)
    order = _int_prop(g, iri, TMPL.order, where, minimum=0)
    if order is not None:
        node.order = order
        node.specified.add("order")
    heading = _int_prop(g, iri, TMPL.headingLevel, where, minimum=1, maximum=6)
    if heading is not None:
        node.heading_level = heading
        node.specified.add("heading_level")
    if _one(g, iri, TMPL.requiresData, where) is not None:
        node.requires_data = _bool_prop(g, iri, TMPL.requiresData, where, True)
        node.specified.add("requires_data")
    missing = _parse_policy(g, iri, TMPL.missingPolicy, where)
    if missing is not None:
        node.missing_policy = missing
        node.specified.add("missing_policy")
    empty = _parse_policy(g, iri, TMPL.emptyPolicy, where)
    if empty is not None:
        node.empty_policy = empty
        node.specified.add("empty_policy")

    prefix = _literal(g, iri, TMPL.prefix, where)
    if prefix is not None:
        node.prefix = prefix
        node.specified.add("prefix")
    suffix = _literal(g, iri, TMPL.suffix, where)
    if suffix is not None:
        node.suffix = suffix
        node.specified.add("suffix")
    separator = _literal(g, iri, TMPL.separator, where)
    if separator is not None:
        node.separator = separator
        node.specified.add("separator")

    binding = _literal(g, iri, TMPL.binding, where)
    if binding is not None:
        node.binding = binding
        node.binding_tokens = parse_binding_path(binding, f"{where} binding")
        node.specified.add("binding")

    out = _literal(g, iri, TMPL.outputName, where)
    if out is not None:
        node.output_name = _validate_output_name(out, where, kind)
        node.specified.add("output_name")

    split_mode = _literal(g, iri, TMPL.splitMode, where)
    if split_mode is not None:
        if split_mode not in ALLOWED_SPLIT_MODES:
            raise TemplateError(
                f"{where}: splitMode must be one of {', '.join(sorted(ALLOWED_SPLIT_MODES))}"
            )
        node.split_mode = split_mode
        node.specified.add("split_mode")
    split_threshold = _int_prop(g, iri, TMPL.splitThreshold, where, minimum=1)
    if split_threshold is not None:
        node.split_threshold = split_threshold
        node.specified.add("split_threshold")
    chunk_size = _int_prop(g, iri, TMPL.chunkSize, where, minimum=1)
    if chunk_size is not None:
        node.chunk_size = chunk_size
        node.specified.add("chunk_size")

    slot = _literal(g, iri, TMPL.slot, where)
    if slot is not None:
        slot = slot.strip()
        if not slot or "\n" in slot or "\r" in slot:
            raise TemplateError(f"{where}: tmpl:slot must be a non-empty single-line name")
        node.slot_name = slot
        node.specified.add("slot")
    if kind in {"slot", "filter", "macro"} and node.slot_name is None:
        slot_prop = g.value(iri, TMPL.slot)
        if isinstance(slot_prop, Literal) and str(slot_prop).strip():
            node.slot_name = str(slot_prop).strip()

    if kind == "filter":
        node.filter_name = _filter_name_from_graph(g, iri)
        try:
            key = validate_filter_spec(node.filter_name)
        except ValueError as exc:
            raise TemplateError(f"{where}: {exc}") from exc
        node.filter_name = key.split("(", 1)[0]

    extends = _one(g, iri, TMPL.extends, where)
    if extends is not None:
        if not isinstance(extends, URIRef):
            raise TemplateError(f"{where}: tmpl:extends must reference a template IRI")
        node.extends = extends
        node.specified.add("extends")

    for prop, attr, label_name in (
        (TMPL.block, "blocks", "block"),
        (TMPL.include, "includes", "include"),
        (TMPL.usesMacro, "uses_macros", "usesMacro"),
    ):
        refs = []
        for raw in g.objects(iri, prop):
            if not isinstance(raw, URIRef):
                raise TemplateError(f"{where}: tmpl:{label_name} must reference a template IRI")
            refs.append(raw)
        setattr(node, attr, sorted(set(refs), key=str))
        if refs:
            node.specified.add(attr)

    condition_text = _expression_text(g, iri, TMPL.condition, where)
    if condition_text is not None:
        try:
            node.condition = parse_expression(condition_text, f"{where} condition")
        except ExpressionError as exc:
            raise TemplateError(str(exc)) from exc
        node.condition_source = condition_text
        node.specified.add("condition")

    sort_text = _expression_text(g, iri, TMPL.sortBy, where)
    if sort_text is not None:
        try:
            node.sort_tokens, node.sort_descending = parse_sort_spec(
                sort_text, f"{where} sortBy"
            )
        except ExpressionError as exc:
            raise TemplateError(str(exc)) from exc
        node.specified.add("sort_by")

    group_text = _expression_text(g, iri, TMPL.groupBy, where)
    if group_text is not None:
        try:
            node.group_tokens = parse_path_only(group_text, f"{where} groupBy")
        except ExpressionError as exc:
            raise TemplateError(str(exc)) from exc
        node.specified.add("group_by")

    if _one(g, iri, TMPL.iterate, where) is not None:
        node.iterate = _bool_prop(g, iri, TMPL.iterate, where, False)
        node.specified.add("iterate")

    filter_objects = list(g.objects(iri, TMPL.filter))
    if filter_objects:
        for raw in filter_objects:
            try:
                spec = _filter_spec_from_graph(g, raw)
            except ValueError as exc:
                raise TemplateError(f"{where}: {exc}") from exc
            if spec not in node.filters:
                node.filters.append(spec)
        node.filters.sort()
        node.specified.add("filters")

    if kind not in ("filter", "expression", "slot"):
        applies_values = []
        for raw in g.objects(iri, TMPL.appliesTo):
            if isinstance(raw, URIRef):
                if raw not in node_iris and raw not in class_iris:
                    raise TemplateError(
                        f"{where}: tmpl:appliesTo {raw} does not resolve to a schema node or ontology class"
                    )
                applies_values.append(raw)
            elif isinstance(raw, Literal):
                text = str(raw)
                if text not in keys:
                    raise TemplateError(
                        f"{where}: tmpl:appliesTo {text!r} does not resolve to a schema key"
                    )
                applies_values.append(text)
            else:
                raise TemplateError(f"{where}: tmpl:appliesTo must be an IRI or string key")
        node.applies_to = applies_values
        if applies_values:
            node.specified.add("applies_to")

        field_refs = []
        for raw in g.objects(iri, TMPL.field):
            if not isinstance(raw, URIRef):
                raise TemplateError(f"{where}: tmpl:field must reference a template IRI")
            field_refs.append(raw)
        node.fields = sorted(set(field_refs), key=str)
        if field_refs:
            node.specified.add("fields")
            node.explicit_fields = True

        section_refs = []
        for raw in g.objects(iri, TMPL.section):
            if not isinstance(raw, URIRef):
                raise TemplateError(f"{where}: tmpl:section must reference a template IRI")
            section_refs.append(raw)
        node.sections = sorted(set(section_refs), key=str)
        if section_refs:
            node.specified.add("sections")
    return node


def _resolve_section_target(node: TemplateNode, root: SchemaNode) -> None:
    where = str(node.iri)
    if node.kind != "section":
        return
    root_matches = [
        child for child in root.children
        if any(
            (isinstance(raw, URIRef) and (raw == child.iri or (child.rdf_class is not None and raw == child.rdf_class)))
            or (isinstance(raw, str) and raw == child.key)
            for raw in node.applies_to
        )
    ]
    if node.binding_tokens is not None:
        target = _resolve_schema_path(root, node.binding_tokens, f"{where} binding")
        if node.applies_to and root_matches:
            first = node.binding_tokens[0]
            if isinstance(first, str) and not any(m.key == first for m in root_matches):
                raise TemplateError(
                    f"{where}: binding {node.binding!r} contradicts tmpl:appliesTo"
                )
        node.schema_node = target
        if root_matches and node.schema_node not in root_matches:
            if not any(
                node.binding_tokens and node.binding_tokens[0] == match.key
                for match in root_matches
            ):
                raise TemplateError(
                    f"{where}: binding {node.binding!r} contradicts tmpl:appliesTo"
                )
        return
    if not root_matches:
        if not node.requires_data and node.binding_tokens is None:
            node.schema_node = None
            return
        raise TemplateError(
            f"{where}: section template must bind to a root section or resolve tmpl:appliesTo"
        )
    if len(root_matches) != 1:
        raise TemplateError(
            f"{where}: tmpl:appliesTo matches multiple root sections; add tmpl:binding"
        )
    node.schema_node = root_matches[0]
    node.binding_tokens = (root_matches[0].key,)


def _context_nodes(template: TemplateNode, schema_nodes: list[SchemaNode]) -> list[SchemaNode]:
    if template.kind == "section" and template.schema_node is not None:
        node = template.schema_node
        if node.kind == "array" and node.item is not None and node.item.kind == "dictionary":
            return [node.item]
        if node.kind == "dictionary":
            return [node]
        return []
    matches: list[SchemaNode] = []
    for node in schema_nodes:
        if template.applies_to:
            if TemplateSetDefinition.matches_applies_to(template, node):
                matches.append(node)
        elif (
            template.binding_tokens
            and len(template.binding_tokens) == 1
            and isinstance(template.binding_tokens[0], str)
            and template.binding_tokens[0] == node.key
        ):
            matches.append(node)
    contexts: list[SchemaNode] = []
    for node in matches:
        if node.kind == "array" and node.item is not None and node.item.kind == "dictionary":
            contexts.append(node.item)
        elif node.kind == "dictionary":
            contexts.append(node)
    return contexts


def _check_cycles(nodes: dict[URIRef, TemplateNode], deps: dict[URIRef, list[URIRef]]) -> None:
    color: dict[URIRef, int] = {}
    for start in sorted(nodes, key=str):
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[URIRef, int]] = [(start, 0)]
        while stack:
            current, index = stack.pop()
            if index == 0:
                if color.get(current, 0) == 1:
                    raise TemplateError(f"{current}: template composition cycle detected")
                if color.get(current, 0) == 2:
                    continue
                color[current] = 1
            edges = deps.get(current, [])
            if index < len(edges):
                stack.append((current, index + 1))
                nxt = edges[index]
                if color.get(nxt, 0) == 1:
                    raise TemplateError(f"{current}: template composition cycle detected")
                if color.get(nxt, 0) != 2:
                    stack.append((nxt, 0))
            else:
                color[current] = 2


def _slot_for(nodes: dict[URIRef, TemplateNode], ref: URIRef) -> str | None:
    target = nodes.get(ref)
    return target.slot_name if target is not None else None


def _merge_slot_list(
    base: list[URIRef],
    addition: list[URIRef],
    nodes: dict[URIRef, TemplateNode],
    where: str,
) -> list[URIRef]:
    result = list(base)
    # Replace by slot name in place; unkeyed entries append.
    for ref in addition:
        slot = _slot_for(nodes, ref)
        if slot is None:
            result.append(ref)
            continue
        found = None
        for idx, existing in enumerate(result):
            if _slot_for(nodes, existing) == slot:
                found = idx
                break
        if found is None:
            result.append(ref)
        else:
            result[found] = ref
    return result


def _scalar_attrs() -> tuple[str, ...]:
    return (
        "label_override",
        "description_override",
        "applies_to",
        "binding",
        "binding_tokens",
        "order",
        "heading_level",
        "title_override",
        "header",
        "index_title",
        "index_header",
        "footer",
        "requires_data",
        "missing_policy",
        "empty_policy",
        "engine",
        "template_file",
        "template_name",
        "template_path",
        "template_digest",
        "output_name",
        "split_mode",
        "split_threshold",
        "chunk_size",
        "prefix",
        "suffix",
        "separator",
        "extends",
        "slot_name",
        "condition_source",
        "condition",
        "sort_tokens",
        "sort_descending",
        "group_tokens",
        "filters",
        "iterate",
        "filter_name",
    )


def _has_explicit_field_content(
    node: TemplateNode, nodes: dict[URIRef, TemplateNode], seen: set | None = None
) -> bool:
    if node.explicit_fields or node.fields:
        return True
    seen = set() if seen is None else seen
    if node.iri in seen:
        return False
    seen.add(node.iri)
    for ref in list(node.blocks) + list(node.includes):
        target = nodes.get(ref)
        if target is not None and _has_explicit_field_content(target, nodes, seen):
            return True
    return False


def _merge_extends(
    child: TemplateNode,
    base: TemplateNode,
    nodes: dict[URIRef, TemplateNode],
) -> TemplateNode:
    merged = copy.copy(child)
    merged.specified = set(child.specified)
    for attr in _scalar_attrs():
        if attr in ("applies_to", "filters"):
            if attr not in child.specified:
                setattr(merged, attr, copy.deepcopy(getattr(base, attr)))
        elif attr in ("binding", "binding_tokens", "condition", "condition_source", "sort_tokens", "sort_descending", "group_tokens", "template_file", "template_name", "template_path", "template_digest", "slot_name", "label_override", "description_override", "title_override", "header", "index_title", "index_header", "footer", "missing_policy", "empty_policy", "order", "heading_level", "requires_data", "engine", "output_name", "split_mode", "split_threshold", "chunk_size", "prefix", "suffix", "separator", "extends"):
            key_map = {
                "label_override": "label",
                "description_override": "description",
                "binding": "binding",
                "binding_tokens": "binding",
                "order": "order",
                "heading_level": "heading_level",
                "title_override": "title",
                "header": "header",
                "index_title": "index_title",
                "index_header": "index_header",
                "footer": "footer",
                "requires_data": "requires_data",
                "missing_policy": "missing_policy",
                "empty_policy": "empty_policy",
                "engine": "engine",
                "template_file": "template_file",
                "template_name": "template_file",
                "template_path": "template_file",
                "template_digest": "template_file",
                "output_name": "output_name",
                "split_mode": "split_mode",
                "split_threshold": "split_threshold",
                "chunk_size": "chunk_size",
                "prefix": "prefix",
                "suffix": "suffix",
                "separator": "separator",
                "extends": "extends",
                "condition": "condition",
                "condition_source": "condition",
                "sort_tokens": "sort_by",
                "sort_descending": "sort_by",
                "group_tokens": "group_by",
                "slot_name": "slot",
            }
            flag = key_map.get(attr, attr)
            if flag not in child.specified:
                setattr(merged, attr, copy.deepcopy(getattr(base, attr)))
    if (
        "engine" in child.specified
        and child.engine != "jinja2"
        and "template_file" not in child.specified
    ):
        merged.template_file = None
        merged.template_name = None
        merged.template_path = None
        merged.template_digest = None
    for attr in ("fields", "sections", "blocks", "includes", "uses_macros"):
        setattr(
            merged,
            attr,
            _merge_slot_list(
                getattr(base, attr), getattr(child, attr), nodes, str(child.iri)
            ),
        )
    merged.explicit_fields = (
        _has_explicit_field_content(base, nodes)
        or _has_explicit_field_content(child, nodes)
    )
    merged.specified.update(base.specified)
    return merged


def _duplicate_slot_check(template: TemplateNode, nodes: dict[URIRef, TemplateNode]) -> None:
    refs = list(template.fields) + list(template.sections) + list(template.blocks)
    seen: dict[str, URIRef] = {}
    for ref in refs:
        slot = _slot_for(nodes, ref)
        if slot is None:
            continue
        if slot in seen and seen[slot] != ref:
            raise TemplateError(
                f"{template.iri}: duplicate fill for slot {slot!r}"
            )
        seen[slot] = ref


def _effective_composition(
    raw: dict[URIRef, TemplateNode], deps: dict[URIRef, list[URIRef]]
) -> dict[URIRef, TemplateNode]:
    inherit_memo: dict[URIRef, TemplateNode] = {}

    def inherit(iri: URIRef) -> TemplateNode:
        if iri in inherit_memo:
            return inherit_memo[iri]
        node = raw[iri]
        if node.extends is not None:
            base = inherit(node.extends)
            result = _merge_extends(node, base, raw)
        else:
            result = copy.copy(node)
            result.specified = set(node.specified)
            for attr in ("applies_to", "filters", "fields", "sections", "blocks", "includes", "uses_macros"):
                setattr(result, attr, copy.deepcopy(getattr(node, attr)))
        inherit_memo[iri] = result
        return result

    for iri in raw:
        inherit(iri)

    for template in inherit_memo.values():
        _duplicate_slot_check(template, raw)

    folded_memo: dict[URIRef, TemplateNode] = {}

    def fold(iri: URIRef) -> TemplateNode:
        if iri in folded_memo:
            return folded_memo[iri]
        inherited = inherit(iri)
        result = copy.copy(inherited)
        result.specified = set(inherited.specified)
        for attr in ("applies_to", "filters", "fields", "sections", "blocks", "includes", "uses_macros"):
            setattr(result, attr, copy.deepcopy(getattr(inherited, attr)))
        # Fold include partials into this template's child lists.
        for include_iri in inherited.includes:
            partial = fold(include_iri)
            result.fields = _merge_slot_list(result.fields, partial.fields, raw, str(iri))
            result.explicit_fields = result.explicit_fields or partial.explicit_fields
            result.sections = _merge_slot_list(result.sections, partial.sections, raw, str(iri))
            result.blocks = _merge_slot_list(result.blocks, partial.blocks, raw, str(iri))
            result.uses_macros = _merge_slot_list(
                result.uses_macros, partial.uses_macros, raw, str(iri)
            )
        # Fold blocks into parent field/section content.
        for block_iri in inherited.blocks:
            block = fold(block_iri)
            result.fields = _merge_slot_list(result.fields, block.fields, raw, str(iri))
            result.explicit_fields = result.explicit_fields or block.explicit_fields
            result.sections = _merge_slot_list(result.sections, block.sections, raw, str(iri))
        folded_memo[iri] = result
        return result

    for iri in raw:
        fold(iri)

    # Sort explicit field/section/block lists after all folded templates exist.
    folded = folded_memo
    for template in folded.values():
        if template.fields:
            template.fields = sorted(
                template.fields,
                key=lambda ref: (
                    folded[ref].order if folded[ref].order is not None else 0,
                    str(ref),
                ),
            )
        if template.blocks:
            template.blocks = sorted(
                template.blocks,
                key=lambda ref: (
                    folded[ref].order if folded[ref].order is not None else 0,
                    str(ref),
                ),
            )
        if template.sections and template.kind != "document":
            template.sections = sorted(
                template.sections,
                key=lambda ref: (
                    folded[ref].order if folded[ref].order is not None else 0,
                    str(ref),
                ),
            )
    return folded


def _validate_template_graph(
    g: Graph,
    path: Path,
    root: SchemaNode,
    project_dir: Path | None = None,
) -> TemplateSetDefinition:
    schema_nodes = _collect_schema_nodes(root)
    node_by_iri = {node.iri: node for node in schema_nodes}
    node_iris = set(node_by_iri)
    class_iris = {node.rdf_class for node in schema_nodes if node.rdf_class is not None}
    keys = {node.key for node in schema_nodes if node.key}

    typed_templates: dict[URIRef, str] = {}
    for cls, kind in TEMPLATE_CLASSES.items():
        for subject in g.subjects(RDF.type, cls):
            if not isinstance(subject, URIRef):
                continue
            if subject in typed_templates and typed_templates[subject] != kind:
                raise TemplateError(f"{subject}: resource has multiple template classes")
            typed_templates[subject] = kind

    for subject in typed_templates:
        for predicate, feature in UNSUPPORTED_FEATURES.items():
            if any(True for _ in g.triples((subject, predicate, None))):
                raise TemplateError(
                    f"{subject}: {feature} via {predicate} are not supported"
                )
        for predicate in g.predicates(subject=subject):
            if str(predicate).startswith(str(TMPL)) and predicate not in SUPPORTED_TMPL_PREDICATES:
                raise TemplateError(f"{subject}: unknown template property {predicate}")

    sets = [s for s in g.subjects(RDF.type, TMPL.TemplateSet) if isinstance(s, URIRef)]
    if len(sets) != 1:
        raise TemplateError(
            f"{path}: template file must declare exactly one tmpl:TemplateSet"
        )
    set_iri = sets[0]
    set_where = str(set_iri)

    set_missing = _parse_policy(g, set_iri, TMPL.missingPolicy, set_where) or "omit"
    set_empty = _parse_policy(g, set_iri, TMPL.emptyPolicy, set_where) or "omit"
    set_strict = False
    if _one(g, set_iri, TMPL.strict, set_where) is not None:
        set_strict = _bool_prop(g, set_iri, TMPL.strict, set_where, False)
    version = _literal(g, set_iri, TMPL.version, set_where) or ""
    set_label = (
        _literal(g, set_iri, RDFS.label, set_where)
        or _literal(g, set_iri, SKOS.prefLabel, set_where)
        or "Template set"
    )

    doc_refs = []
    for predicate in (TMPL.document, TMPL.template):
        for value in g.objects(set_iri, predicate):
            if not isinstance(value, URIRef):
                raise TemplateError(f"{set_where}: document reference must be an IRI")
            doc_refs.append(value)
    if len(set(doc_refs)) != 1:
        raise TemplateError(
            f"{set_where}: template set must link exactly one document template"
        )
    doc_iri = doc_refs[0]
    if typed_templates.get(doc_iri) != "document":
        raise TemplateError(
            f"{set_where}: document reference {doc_iri} is not a tmpl:DocumentTemplate"
        )
    raw_templates: dict[URIRef, TemplateNode] = {}
    for template_iri, kind in sorted(typed_templates.items(), key=lambda x: str(x[0])):
        node = _parse_template_node(
            g, template_iri, kind, node_iris, class_iris, keys
        )
        node.missing_policy = node.missing_policy or set_missing
        node.empty_policy = node.empty_policy or set_empty
        raw_templates[template_iri] = node

    document = raw_templates[doc_iri]
    document.schema_node = root
    # Validate composition references and build dependency graph.
    deps: dict[URIRef, list[URIRef]] = {iri: [] for iri in raw_templates}
    for iri, template in raw_templates.items():
        if template.extends is not None:
            base = raw_templates.get(template.extends)
            if base is None:
                raise TemplateError(
                    f"{iri}: tmpl:extends target {template.extends} is not a template in this graph"
                )
            same_group = (
                template.kind == base.kind
                or {template.kind, base.kind} <= {"field", "object", "item"}
            )
            if not same_group:
                raise TemplateError(
                    f"{iri}: template kind {template.kind!r} cannot extend {base.kind!r}"
                )
            deps[iri].append(template.extends)
        for kind_name, refs, expected, attr in (
            ("block", template.blocks, ("block", "slot"), "blocks"),
            ("include", template.includes, ("partial",), "includes"),
            ("usesMacro", template.uses_macros, ("macro",), "uses_macros"),
        ):
            for ref in refs:
                target = raw_templates.get(ref)
                if target is None:
                    raise TemplateError(
                        f"{iri}: tmpl:{kind_name} target {ref} is not a template in this graph"
                    )
                if target.kind not in expected:
                    expected_text = " or ".join(sorted(expected))
                    raise TemplateError(
                        f"{iri}: tmpl:{kind_name} target {ref} must be a {expected_text} template"
                    )
                deps[iri].append(ref)
        if template.condition is not None and template.kind == "document":
            pass  # document conditions are evaluated against the full data root

    _check_cycles(raw_templates, deps)
    effective = _effective_composition(raw_templates, deps)

    # Mandatory binding/appliesTo checks after inheritance and composition.
    for template in effective.values():
        if template.kind in ("document", "section", "filter", "expression", "slot", "block", "partial", "macro"):
            continue
        if not template.applies_to and template.binding_tokens is None:
            raise TemplateError(
                f"{template.iri}: template must declare tmpl:appliesTo or tmpl:binding"
            )

    for template in effective.values():
        if template.kind == "section":
            _resolve_section_target(template, root)

    document = effective[doc_iri]
    document.schema_node = root
    if document.output_name is None:
        document.output_name = "design-spec.md"
    if document.split_mode is None:
        document.split_mode = "auto"
    if document.split_threshold is None:
        document.split_threshold = 200
    if document.chunk_size is None:
        document.chunk_size = 100
    for section_ref in document.sections:
        template = effective.get(section_ref)
        if template is None or template.kind != "section":
            raise TemplateError(
                f"{doc_iri}: tmpl:section {section_ref} is not a section template in this graph"
            )

    seen_root_targets: dict[URIRef, URIRef] = {}
    for section_ref in document.sections:
        section = effective[section_ref]
        target = section.schema_node
        if target is None:
            continue
        if target.iri in seen_root_targets:
            raise TemplateError(
                f"{doc_iri}: section templates {seen_root_targets[target.iri]} and {section_ref} target the same root section"
            )
        seen_root_targets[target.iri] = section_ref

    try:
        if path is not None and Path(path).is_file():
            graph_digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        else:
            graph_digest = hashlib.sha256(
                g.serialize(format="turtle").encode("utf-8")
            ).hexdigest()
    except Exception:
        graph_digest = ""
    used_iris: set[URIRef] = set()
    stack = [doc_iri]
    while stack:
        current = stack.pop()
        if current in used_iris or current not in raw_templates:
            continue
        used_iris.add(current)
        raw_node = raw_templates[current]
        for ref in (
            list(raw_node.fields)
            + list(raw_node.sections)
            + list(raw_node.blocks)
            + list(raw_node.includes)
            + list(raw_node.uses_macros)
            + ([raw_node.extends] if raw_node.extends is not None else [])
        ):
            if ref is not None:
                stack.append(ref)
        for _, obj in g.predicate_objects(current):
            if isinstance(obj, URIRef) and obj in raw_templates:
                stack.append(obj)
    unused_warnings = [
        f"{iri}: unused template"
        for iri in sorted(raw_templates, key=str)
        if iri not in used_iris
    ]
    definition = TemplateSetDefinition(
        iri=set_iri,
        label=set_label,
        version=version,
        path=path,
        document=document,
        templates=effective,
        root=root,
        missing_policy=set_missing,
        empty_policy=set_empty,
        graph_digest=graph_digest,
        warnings=unused_warnings,
        strict=set_strict,
    )

    # Validate explicit field lists and their references.
    for template in effective.values():
        if template.kind in ("document", "block", "partial", "macro", "filter", "expression", "slot"):
            continue
        for field_ref in template.fields:
            target = effective.get(field_ref)
            if target is None:
                raise TemplateError(
                    f"{template.iri}: tmpl:field {field_ref} is not a template in this graph"
                )
            if target.kind not in ("field", "object", "item"):
                raise TemplateError(
                    f"{template.iri}: tmpl:field {field_ref} must be a field, object, or item template"
                )
        if not template.fields:
            continue
        contexts = _context_nodes(template, schema_nodes)
        if not contexts:
            # Fragments may be context-free until included; non-fragments need a context.
            if template.kind in ("field", "object", "item", "section"):
                raise TemplateError(
                    f"{template.iri}: field list has no dictionary or array context to apply to"
                )
            continue
        for context in contexts:
            seen_keys: dict[str, URIRef] = {}
            for field_ref in template.fields:
                field_tmpl = effective[field_ref]
                child = None
                try:
                    child = definition.resolve_field_child(context, field_tmpl)
                except TemplateError:
                    child = None
                if child is None:
                    raise TemplateError(
                        f"{template.iri}: field template {field_ref} does not resolve to a direct field of {context.iri}"
                    )
                if child.key in seen_keys:
                    raise TemplateError(
                        f"{template.iri}: duplicate field template for key {child.key!r}"
                    )
                seen_keys[child.key] = field_ref

    # Sort document sections using resolved schema order fallback.
    document.sections = [
        section.iri
        for section in sorted(
            (effective[ref] for ref in document.sections),
            key=lambda t: (
                t.order if t.order is not None else (
                    t.schema_node.order if t.schema_node is not None else 0
                ),
                str(t.iri),
            ),
        )
    ]

    # Resolve and validate external template files and build digests.
    roots: list[Path] = []
    for candidate in (
        path.parent,
        (project_dir / "templates") if project_dir is not None else None,
        Path(__file__).resolve().parent / "data",
        Path(__file__).resolve().parents[1] / "skos",
    ):
        if candidate is None:
            continue
        resolved = candidate.resolve()
        if resolved.is_dir() and resolved not in roots:
            roots.append(resolved)
    definition.allowed_roots = roots
    digests: dict[str, str] = {}
    needs_jinja = any(t.engine == "jinja2" for t in effective.values())
    jinja_engine = None
    if needs_jinja:
        try:
            jinja_engine = JinjaEngine(roots)
        except JinjaError as exc:
            raise TemplateError(str(exc)) from exc
    for template in effective.values():
        if template.kind in ("filter", "expression", "slot"):
            continue
        if template.template_file is not None:
            if template.engine != "jinja2":
                raise TemplateError(
                    f"{template.iri}: templateFile requires engine 'jinja2'"
                )
            try:
                name, resolved = resolve_template_file(
                    template.template_file, roots, str(template.iri)
                )
                digest = file_digest(resolved)
                if jinja_engine is None:
                    jinja_engine = JinjaEngine(roots)
                references = jinja_engine.validate_template(name, str(template.iri))
            except JinjaError as exc:
                raise TemplateError(str(exc)) from exc
            template.template_name = name
            template.template_path = resolved
            template.template_digest = digest
            digests[name] = digest
            for reference in sorted(references):
                if reference == name or reference in digests:
                    continue
                try:
                    dep_name, dep_resolved = resolve_template_file(
                        reference, roots, str(template.iri)
                    )
                    digests[dep_name] = file_digest(dep_resolved)
                except JinjaError as exc:
                    raise TemplateError(str(exc)) from exc
        elif template.engine == "jinja2":
            raise TemplateError(
                f"{template.iri}: engine 'jinja2' requires tmpl:templateFile"
            )
    definition.template_digests = digests
    definition.jinja_engine = jinja_engine
    return definition


def load_template_set(
    path: str | Path,
    schema_or_root,
    project_dir: str | Path | None = None,
) -> TemplateSetDefinition:
    """Load and validate one RDF template graph against the project tree."""
    root = schema_or_root.root if hasattr(schema_or_root, "root") else schema_or_root
    template_path = Path(path).resolve()
    graph = Graph()
    try:
        graph.parse(template_path, format="turtle")
    except Exception as exc:
        raise TemplateError(f"cannot read template file {template_path}: {exc}") from exc
    project_root = Path(project_dir).resolve() if project_dir is not None else None
    return _validate_template_graph(graph, template_path, root, project_root)


def default_template_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[1] / "skos" / "default-templates.ttl",
        here.parent / "data" / "default-templates.ttl",
        Path.cwd() / "skos" / "default-templates.ttl",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise TemplateError("cannot find default templates file")


def load_default_template_set(schema_or_root) -> TemplateSetDefinition:
    return load_template_set(default_template_path(), schema_or_root)


def load_templates_for_render(
    root: SchemaNode,
    templates: TemplateSetDefinition | None = None,
    template_path: str | Path | None = None,
    config: dict | None = None,
    project_dir: Path | None = None,
) -> TemplateSetDefinition:
    """Resolve the active template set using CLI, project config, then default order."""
    if templates is not None:
        return templates
    raw_path = template_path
    if raw_path is None and isinstance(config, dict):
        raw_path = config.get("template") or config.get("templateSet")
    if raw_path is None:
        return load_default_template_set(root)
    path = Path(raw_path)
    if not path.is_absolute() and project_dir is not None:
        path = project_dir / path
    return load_template_set(path, root, project_dir=project_dir)
