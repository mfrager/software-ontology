"""Content-addressed PROV-O provenance store for LLM exchanges and runs."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Iterable, Sequence

from rdflib import Dataset, Graph, Literal, Namespace, RDF, URIRef, XSD
from rdflib.namespace import RDFS, SKOS
from rdflib.term import Node

from ..digest import DigestError, canonical_json, content_digest, content_iri, digest_hex, normalize_text, sha256_hex
from ..rdflist import RdfListError, add_ordered_list, read_ordered_list

LLM = Namespace("https://schema.example.org/se/llm#")
CORE = Namespace("https://schema.example.org/se/core#")
PROV = Namespace("http://www.w3.org/ns/prov#")
PROVENANCE = Namespace("https://schema.example.org/se/provenance#")
AI = Namespace("https://schema.example.org/se/ai#")
CONTEXT = Namespace("https://schema.example.org/se/context#")
SOURCE = Namespace("https://schema.example.org/se/source#")
RDFS_NS = RDFS

GRAPH_NAMES = ("prompts", "runs", "outputs", "candidates", "planning", "search")
GRAPH_IRIS = {name: URIRef(f"urn:se-design:graph:{name}") for name in GRAPH_NAMES}

PROVENANCE_FILE = "provenance.ttl"

ROLE_IRIS = {
    "system": LLM.SystemRole,
    "user": LLM.UserRole,
    "assistant": LLM.AssistantRole,
    "tool": LLM.ToolRole,
}
ROLE_NAMES = {iri: name for name, iri in ROLE_IRIS.items()}


class ProvenanceError(ValueError):
    """Raised when provenance data is invalid or cannot be read or written."""


def _lit(value) -> Literal:
    if isinstance(value, bool):
        return Literal(value, datatype=XSD.boolean)
    if isinstance(value, int):
        return Literal(value, datatype=XSD.integer)
    if isinstance(value, float):
        return Literal(str(value), datatype=XSD.decimal)
    if isinstance(value, Literal):
        return value
    return Literal(str(value), datatype=XSD.string)


def _text_lit(value: str) -> Literal:
    return Literal(str(value), lang="en")


def _role_iri(role) -> URIRef:
    if isinstance(role, URIRef):
        return role
    key = str(role or "user").strip().lower()
    if key not in ROLE_IRIS:
        raise ProvenanceError(f"unknown message role {role!r}")
    return ROLE_IRIS[key]


def _role_name(role) -> str:
    if isinstance(role, URIRef):
        return ROLE_NAMES.get(role, str(role).rsplit("#", 1)[-1].lower())
    key = str(role or "user").strip().lower()
    if key not in ROLE_IRIS:
        raise ProvenanceError(f"unknown message role {role!r}")
    return key


def _first(graph: Graph, subject: Node, predicate: URIRef):
    values = sorted(graph.objects(subject, predicate), key=lambda value: str(value))
    return values[0] if values else None


def _first_uri(graph: Graph, subject: Node, predicate: URIRef) -> URIRef | None:
    value = _first(graph, subject, predicate)
    return value if isinstance(value, URIRef) else None


def _single_list(graph: Graph, subject: Node, predicate: URIRef) -> list[Node]:
    values = list(graph.objects(subject, predicate))
    if not values:
        raise ProvenanceError(f"{subject}: missing {predicate}")
    if len(values) > 1:
        raise ProvenanceError(f"{subject}: multiple {predicate} values")
    head = values[0]
    if head == RDF.nil:
        return []
    try:
        return read_ordered_list(graph, head)
    except RdfListError as exc:
        raise ProvenanceError(f"{subject}: {exc}") from exc


def _part_payload(part: Any) -> Any:
    if isinstance(part, dict):
        payload = {}
        for key in sorted(part):
            payload[str(key)] = part[key]
        return payload
    if isinstance(part, (list, tuple)):
        return [_part_payload(item) for item in part]
    return part


def _message_payload(
    role: str,
    text: str | None = None,
    content_parts: Sequence[Any] | None = None,
    tool_call_iris: Sequence[str] | None = None,
    tool_result_iri: str | None = None,
    tool_name: str | None = None,
) -> dict:
    payload: dict[str, Any] = {"role": _role_name(role)}
    if text is not None:
        payload["text"] = normalize_text(text)
    if content_parts:
        payload["contentParts"] = [
            {
                "type": str(part.get("type", "")) if isinstance(part, dict) else "",
                "digest": content_digest(_part_payload(part)),
            }
            for part in content_parts
        ]
    if tool_call_iris:
        payload["toolCalls"] = sorted(str(iri) for iri in tool_call_iris)
    if tool_result_iri is not None:
        payload["toolResult"] = str(tool_result_iri)
    if tool_name is not None:
        payload["toolName"] = str(tool_name)
    return payload


def message_content_digest(
    role: str,
    text: str | None = None,
    content_parts: Sequence[Any] | None = None,
    tool_call_iris: Sequence[str] | None = None,
    tool_result_iri: str | None = None,
    tool_name: str | None = None,
) -> str:
    payload = _message_payload(
        role, text, content_parts, tool_call_iris, tool_result_iri, tool_name
    )
    return digest_hex(canonical_json(payload))


def message_iri(
    role: str,
    text: str | None = None,
    content_parts: Sequence[Any] | None = None,
    tool_call_iris: Sequence[str] | None = None,
    tool_result_iri: str | None = None,
    tool_name: str | None = None,
) -> str:
    return content_iri(
        "message",
        _message_payload(
            role, text, content_parts, tool_call_iris, tool_result_iri, tool_name
        ),
    )


def message_array_iri(
    parent_iri: str | None, messages: Sequence[str]
) -> tuple[str, dict, list[str]]:
    if parent_iri is None:
        payload = {"baseMessages": [str(iri) for iri in messages]}
    else:
        payload = {
            "parentArray": str(parent_iri),
            "appendedMessages": [str(iri) for iri in messages],
        }
    return content_iri("array", payload), payload, [str(iri) for iri in messages]


class ProvenanceStore:
    """A Dataset with fixed named graphs for LLM provenance."""

    def __init__(self, dataset: Dataset | None = None):
        self.dataset = dataset if dataset is not None else Dataset()
        self.graphs: dict[str, Graph] = {}
        for name in GRAPH_NAMES:
            self.graphs[name] = self.dataset.graph(GRAPH_IRIS[name])
        self._bind_prefixes()

    def _bind_prefixes(self) -> None:
        for prefix, namespace in (
            ("llm", LLM),
            ("core", CORE),
            ("prov", PROV),
            ("provenance", PROVENANCE),
            ("ai", AI),
            ("context", CONTEXT),
            ("source", SOURCE),
            ("xsd", XSD),
            ("rdf", RDF),
            ("rdfs", RDFS),
            ("skos", SKOS),
        ):
            self.dataset.bind(prefix, namespace)

    @classmethod
    def load(cls, path: str | Path) -> "ProvenanceStore":
        p = Path(path)
        if not p.exists():
            return cls()
        dataset = Dataset()
        try:
            dataset.parse(p, format="trig")
        except Exception as exc:
            raise ProvenanceError(f"cannot parse provenance from {p}: {exc}") from exc
        return cls(dataset)

    def graph(self, name: str) -> Graph:
        if name not in self.graphs:
            raise ProvenanceError(f"unknown provenance graph {name!r}")
        return self.graphs[name]

    def add(self, graph_name: str, triple: tuple) -> None:
        self.graph(graph_name).add(triple)

    def add_triples(self, graph_name: str, triples: Iterable[tuple]) -> None:
        graph = self.graph(graph_name)
        for triple in triples:
            graph.add(triple)

    def serialize(self) -> str:
        lines: list[str] = []
        for name in GRAPH_NAMES:
            graph = self.graphs[name]
            triples = sorted(
                graph,
                key=lambda t: (t[0].n3(), t[1].n3(), t[2].n3()),
            )
            if not triples:
                lines.append(f"<{GRAPH_IRIS[name]}> {{}}")
                continue
            lines.append(f"<{GRAPH_IRIS[name]}> {{")
            for subject, predicate, obj in triples:
                lines.append(f"  {subject.n3()} {predicate.n3()} {obj.n3()} .")
            lines.append("}")
        return "\n".join(lines) + "\n"

    def save(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(self.serialize(), encoding="utf-8")
        os.replace(tmp, p)
        return p

    # -- immutable content nodes -------------------------------------------------

    def ensure_json_schema(self, schema: Any) -> URIRef:
        schema_obj = schema if isinstance(schema, (dict, list)) else schema
        iri = URIRef(content_iri("schema", schema_obj))
        g = self.graph("prompts")
        digits = digest_hex(canonical_json(schema_obj))
        g.add((iri, RDF.type, LLM.JSONSchema))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.schemaJson, _lit(canonical_json(schema_obj))))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digits)))
        return iri

    def ensure_structured_schema(
        self,
        schema_name: str,
        schema_version: str,
        json_schema: dict,
    ) -> URIRef:
        payload = {
            "schemaName": schema_name,
            "schemaVersion": schema_version,
            "jsonSchema": json_schema,
        }
        iri = URIRef(content_iri("schema", payload))
        json_iri = self.ensure_json_schema(json_schema)
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.StructuredOutputSchema))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.schemaName, _lit(schema_name)))
        g.add((iri, LLM.schemaVersion, _lit(schema_version)))
        g.add((iri, LLM.jsonSchema, json_iri))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_tool_spec(
        self,
        name: str,
        description: str = "",
        input_schema: dict | None = None,
        output_schema: dict | None = None,
    ) -> URIRef:
        payload: dict[str, Any] = {
            "toolName": name,
            "toolDescription": description or "",
        }
        if input_schema is not None:
            payload["inputSchema"] = input_schema
        if output_schema is not None:
            payload["outputSchema"] = output_schema
        iri = URIRef(content_iri("tool", payload))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.ToolSpec))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.toolName, _lit(name)))
        if description:
            g.add((iri, LLM.toolDescription, _text_lit(description)))
        if input_schema is not None:
            g.add((iri, LLM.inputSchema, self.ensure_json_schema(input_schema)))
        if output_schema is not None:
            g.add((iri, LLM.outputSchema, self.ensure_json_schema(output_schema)))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_tool_call(
        self,
        tool_name: str,
        arguments: Any,
        tool_spec_iri: URIRef | str | None = None,
    ) -> URIRef:
        if isinstance(arguments, str):
            try:
                import json

                args_obj = json.loads(arguments)
            except Exception:
                args_obj = arguments
        else:
            args_obj = arguments if arguments is not None else {}
        arguments_json = canonical_json(args_obj)
        payload: dict[str, Any] = {
            "toolName": tool_name,
            "argumentsJson": arguments_json,
        }
        if tool_spec_iri is not None:
            payload["callsTool"] = str(tool_spec_iri)
        iri = URIRef(content_iri("toolcall", payload))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.ToolCall))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.toolName, _lit(tool_name)))
        g.add((iri, LLM.argumentsJson, _lit(arguments_json)))
        if tool_spec_iri is not None:
            g.add((iri, LLM.callsTool, URIRef(str(tool_spec_iri))))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_tool_result(
        self,
        call_iri: URIRef | str,
        result: Any,
        is_error: bool = False,
    ) -> URIRef:
        result_json = canonical_json(result)
        payload = {
            "resultOfCall": str(call_iri),
            "resultJson": result_json,
            "isError": bool(is_error),
        }
        iri = URIRef(content_iri("toolresult", payload))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.ToolResult))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.resultOfCall, URIRef(str(call_iri))))
        g.add((iri, LLM.resultJson, _lit(result_json)))
        g.add((iri, LLM.isError, _lit(bool(is_error))))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_message(
        self,
        role: str,
        text: str | None = None,
        content_parts: Sequence[Any] | None = None,
        tool_calls: Sequence[URIRef | str] = (),
        tool_result: URIRef | str | None = None,
        tool_name: str | None = None,
        redacted: bool = False,
        generated_by: URIRef | str | None = None,
    ) -> URIRef:
        role_value = _role_iri(role)
        call_values = [URIRef(str(value)) for value in tool_calls]
        result_value = URIRef(str(tool_result)) if tool_result is not None else None
        payload = _message_payload(
            str(role),
            text,
            content_parts,
            [str(v) for v in call_values],
            str(result_value) if result_value is not None else None,
            tool_name,
        )
        iri = URIRef(content_iri("message", payload))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.Message))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.role, role_value))
        if text is not None:
            g.add((iri, LLM.text, _text_lit(text)))
        if content_parts:
            part_nodes: list[URIRef] = []
            for part in content_parts:
                part_payload = _part_payload(part)
                part_digest = digest_hex(canonical_json(part_payload))
                part_iri = URIRef(f"urn:se-design:llm:part:{part_digest}")
                part_type = part.get("type", "") if isinstance(part, dict) else ""
                g.add((part_iri, RDF.type, CORE.KnowledgeObject))
                g.add((part_iri, LLM.contentPartType, _lit(part_type)))
                g.add((part_iri, LLM.contentDigest, _lit("sha256:" + part_digest)))
                if isinstance(part, dict):
                    if isinstance(part.get("text"), str):
                        g.add((part_iri, LLM.text, _text_lit(part["text"])))
                    elif "json" in part:
                        g.add((part_iri, LLM.resultJson, _lit(canonical_json(part["json"]))))
                    else:
                        g.add((part_iri, LLM.resultJson, _lit(canonical_json(part_payload))))
                else:
                    g.add((part_iri, LLM.resultJson, _lit(canonical_json(part_payload))))
                part_nodes.append(part_iri)
            add_ordered_list(
                g,
                iri,
                LLM.contentPart,
                part_nodes,
                node_factory=lambda i: URIRef(f"{iri}-part-{i + 1}"),
            )
        for call_value in call_values:
            g.add((iri, LLM.toolCall, call_value))
        if result_value is not None:
            g.add((iri, LLM.toolResult, result_value))
        if tool_name is not None:
            g.add((iri, LLM.toolName, _lit(tool_name)))
        digest = digest_hex(canonical_json(payload))
        g.add((iri, LLM.messageDigest, _lit("sha256:" + digest)))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest)))
        if redacted:
            g.add((iri, LLM.redacted, _lit(True)))
        if generated_by is not None:
            g.add((iri, PROV.wasGeneratedBy, URIRef(str(generated_by))))
        return iri

    def _array_flat(self, array_iri: URIRef, seen: set[URIRef] | None = None) -> list[URIRef]:
        seen = seen or set()
        if array_iri in seen:
            raise ProvenanceError(f"cycle in message array parent chain at {array_iri}")
        seen.add(array_iri)
        g = self.graph("prompts")
        parents = list(g.objects(array_iri, LLM.parentArray))
        bases = list(g.objects(array_iri, LLM.baseMessages))
        appended = list(g.objects(array_iri, LLM.appendedMessages))
        if len(parents) > 1 or len(bases) > 1 or len(appended) > 1:
            raise ProvenanceError(f"{array_iri}: duplicate message array links")
        if parents and bases:
            raise ProvenanceError(f"{array_iri}: array has both parentArray and baseMessages")
        if not parents and not bases:
            raise ProvenanceError(f"{array_iri}: array has neither parentArray nor baseMessages")
        if parents:
            if not appended:
                raise ProvenanceError(f"{array_iri}: child array has no appendedMessages")
            parent = parents[0]
            if not isinstance(parent, URIRef):
                raise ProvenanceError(f"{array_iri}: parentArray is not an IRI")
            parent_flat = self._array_flat(parent, set(seen))
            added = _single_list(g, array_iri, LLM.appendedMessages)
            return parent_flat + [m for m in added if isinstance(m, URIRef)]
        if appended:
            raise ProvenanceError(f"{array_iri}: root array has appendedMessages")
        base = _single_list(g, array_iri, LLM.baseMessages)
        return [m for m in base if isinstance(m, URIRef)]

    def flatten_message_array(self, array_iri: URIRef | str) -> list[URIRef]:
        return self._array_flat(URIRef(str(array_iri)))

    def ensure_message_array(self, message_iris: Sequence[URIRef | str]) -> URIRef:
        target = [URIRef(str(iri)) for iri in message_iris]
        g = self.graph("prompts")
        existing: list[tuple[URIRef, list[URIRef]]] = []
        for array_iri in sorted(g.subjects(RDF.type, LLM.MessageArray), key=str):
            if not isinstance(array_iri, URIRef):
                continue
            flat = self._array_flat(array_iri)
            if flat == target:
                return array_iri
            existing.append((array_iri, flat))
        best_parent: URIRef | None = None
        best_len = -1
        for array_iri, flat in sorted(existing, key=lambda pair: str(pair[0])):
            if len(flat) < len(target) and target[: len(flat)] == flat and len(flat) > best_len:
                best_parent = array_iri
                best_len = len(flat)
        if best_parent is not None and best_len >= 0:
            appended = target[best_len:]
            iri_str, payload, _ = message_array_iri(str(best_parent), appended)
            iri = URIRef(iri_str)
            g.add((iri, RDF.type, LLM.MessageArray))
            g.add((iri, RDF.type, PROV.Entity))
            g.add((iri, LLM.parentArray, best_parent))
            add_ordered_list(
                g,
                iri,
                LLM.appendedMessages,
                appended,
                node_factory=lambda i: URIRef(f"{iri}-append-{i + 1}"),
            )
            g.add((iri, LLM.messageCount, _lit(len(target))))
            g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
            return iri
        iri_str, payload, _ = message_array_iri(None, target)
        iri = URIRef(iri_str)
        g.add((iri, RDF.type, LLM.MessageArray))
        g.add((iri, RDF.type, PROV.Entity))
        add_ordered_list(
            g,
            iri,
            LLM.baseMessages,
            target,
            node_factory=lambda i: URIRef(f"{iri}-base-{i + 1}"),
        )
        g.add((iri, LLM.messageCount, _lit(len(target))))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_prompt_input(
        self,
        array_iri: URIRef | str,
        tool_spec_iris: Sequence[URIRef | str] = (),
        schema_iri: URIRef | str | None = None,
    ) -> URIRef:
        tools = sorted(str(iri) for iri in tool_spec_iris)
        payload: dict[str, Any] = {
            "messageArray": str(array_iri),
            "usedToolSpec": tools,
        }
        if schema_iri is not None:
            payload["usedOutputSchema"] = str(schema_iri)
        iri = URIRef(content_iri("prompt", payload))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.PromptInput))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.usedMessageArray, URIRef(str(array_iri))))
        for tool in tools:
            g.add((iri, LLM.usedToolSpec, URIRef(tool)))
        if schema_iri is not None:
            g.add((iri, LLM.usedOutputSchema, URIRef(str(schema_iri))))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        return iri

    def ensure_design_analysis_packet(
        self,
        text: str,
        *,
        scope_kind: str,
        scope_path: str | None,
        scope_iri: URIRef | str,
        project_iri: URIRef | str,
    ) -> URIRef:
        normalized = normalize_text(text)
        iri = URIRef(content_iri("packet", normalized))
        g = self.graph("prompts")
        g.add((iri, RDF.type, LLM.DesignAnalysisPacket))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, RDF.type, SOURCE.SourceSnapshot))
        g.add((iri, LLM.text, _text_lit(text)))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(normalized))))
        if scope_kind == "project":
            g.add((iri, LLM.appliesToProject, URIRef(str(project_iri))))
        else:
            g.add((iri, LLM.appliesToPart, URIRef(str(scope_iri))))
            if scope_path:
                g.add((iri, LLM.scopePath, _lit(scope_path)))
        return iri

    def ensure_text_output(
        self,
        text: str,
        media_type: str,
        run_iri: URIRef | str,
        prompt_input_iri: URIRef | str,
        agent_iri: URIRef | str | None = None,
        redacted: bool = False,
    ) -> URIRef:
        payload = {"mediaType": media_type, "text": normalize_text(text)}
        iri = URIRef(content_iri("output", payload))
        g = self.graph("outputs")
        g.add((iri, RDF.type, LLM.TextOutput))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.text, _text_lit(text)))
        g.add((iri, LLM.mediaType, _lit(media_type)))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        if redacted:
            g.add((iri, LLM.redacted, _lit(True)))
        g.add((iri, PROV.wasGeneratedBy, URIRef(str(run_iri))))
        g.add((iri, PROV.wasDerivedFrom, URIRef(str(prompt_input_iri))))
        if agent_iri is not None:
            g.add((iri, PROV.wasAttributedTo, URIRef(str(agent_iri))))
        return iri

    def ensure_structured_output(
        self,
        result_value: Any,
        schema_iri: URIRef | str,
        run_iri: URIRef | str,
        prompt_input_iri: URIRef | str,
        agent_iri: URIRef | str | None = None,
        validation_status: str = "valid",
        redacted: bool = False,
    ) -> URIRef:
        result_json = canonical_json(result_value)
        payload = {
            "schema": str(schema_iri),
            "resultJson": result_json,
            "validationStatus": validation_status,
        }
        iri = URIRef(content_iri("output", payload))
        g = self.graph("outputs")
        g.add((iri, RDF.type, LLM.StructuredOutputResult))
        g.add((iri, RDF.type, PROV.Entity))
        g.add((iri, LLM.resultJson, _lit(result_json)))
        g.add((iri, LLM.validationStatus, _lit(validation_status)))
        g.add((iri, LLM.usedSchema, URIRef(str(schema_iri))))
        g.add((iri, LLM.mediaType, _lit("application/json")))
        g.add((iri, LLM.contentDigest, _lit("sha256:" + digest_hex(canonical_json(payload)))))
        if redacted:
            g.add((iri, LLM.redacted, _lit(True)))
        g.add((iri, PROV.wasGeneratedBy, URIRef(str(run_iri))))
        g.add((iri, PROV.wasDerivedFrom, URIRef(str(prompt_input_iri))))
        if agent_iri is not None:
            g.add((iri, PROV.wasAttributedTo, URIRef(str(agent_iri))))
        return iri

    # -- validation ---------------------------------------------------------------

    def validate(self) -> None:
        validate_provenance(self)


def _all_graphs(store: ProvenanceStore) -> Graph:
    merged = Graph()
    for name in GRAPH_NAMES:
        for triple in store.graph(name):
            merged.add(triple)
    return merged


def validate_provenance(store: ProvenanceStore | Dataset | Graph) -> None:
    """Validate message array sharing, content digests, counts, and lists."""
    if isinstance(store, ProvenanceStore):
        graphs = store.graphs
    elif isinstance(store, Dataset):
        graphs = {name: store.graph(GRAPH_IRIS[name]) for name in GRAPH_NAMES}
    elif isinstance(store, Graph):
        graphs = {name: store for name in GRAPH_NAMES}
    else:
        raise ProvenanceError("validate_provenance expects a ProvenanceStore, Dataset, or Graph")
    merged = Graph()
    for graph in graphs.values():
        for triple in graph:
            merged.add(triple)

    def array_flat(iri: URIRef, seen: set[URIRef] | None = None) -> list[URIRef]:
        seen = seen or set()
        if iri in seen:
            raise ProvenanceError(f"cycle in message array parent chain at {iri}")
        seen.add(iri)
        parents = list(merged.objects(iri, LLM.parentArray))
        bases = list(merged.objects(iri, LLM.baseMessages))
        appended = list(merged.objects(iri, LLM.appendedMessages))
        if len(parents) > 1 or len(bases) > 1 or len(appended) > 1:
            raise ProvenanceError(f"{iri}: duplicate message array links")
        if parents and bases:
            raise ProvenanceError(f"{iri}: array has both parentArray and baseMessages")
        if not parents and not bases:
            raise ProvenanceError(f"{iri}: array has neither parentArray nor baseMessages")
        if parents:
            if not appended:
                raise ProvenanceError(f"{iri}: child array has no appendedMessages")
            parent = parents[0]
            if not isinstance(parent, URIRef):
                raise ProvenanceError(f"{iri}: parentArray is not an IRI")
            parent_flat = array_flat(parent, set(seen))
            added_uri = _single_list(merged, iri, LLM.appendedMessages)
            added = [m for m in added_uri if isinstance(m, URIRef)]
            if len(added) != len(added_uri):
                raise ProvenanceError(f"{iri}: non-IRI message in appended list")
            payload = {
                "parentArray": str(parent),
                "appendedMessages": [str(m) for m in added],
            }
            expected = content_iri("array", payload)
            if str(iri) != expected:
                raise ProvenanceError(f"{iri}: message array digest mismatch")
            return parent_flat + added
        if appended:
            raise ProvenanceError(f"{iri}: root array has appendedMessages")
        base_uri = _single_list(merged, iri, LLM.baseMessages)
        base = [m for m in base_uri if isinstance(m, URIRef)]
        if len(base) != len(base_uri):
            raise ProvenanceError(f"{iri}: non-IRI message in base list")
        payload = {"baseMessages": [str(m) for m in base]}
        expected = content_iri("array", payload)
        if str(iri) != expected:
            raise ProvenanceError(f"{iri}: message array digest mismatch")
        return base

    arrays = set(merged.subjects(RDF.type, LLM.MessageArray))
    for iri in arrays:
        if not isinstance(iri, URIRef):
            continue
        flat = array_flat(iri)
        counts = sorted(merged.objects(iri, LLM.messageCount), key=str)
        if len(counts) != 1:
            raise ProvenanceError(f"{iri}: message array needs one messageCount")
        try:
            count = int(counts[0].toPython())
        except Exception as exc:
            raise ProvenanceError(f"{iri}: invalid messageCount") from exc
        if count != len(flat):
            raise ProvenanceError(f"{iri}: messageCount {count} does not match {len(flat)} messages")
        for message in flat:
            if (message, RDF.type, LLM.Message) not in merged:
                raise ProvenanceError(f"{iri}: list references non-message {message}")
            digest_values = list(merged.objects(message, LLM.messageDigest))
            if digest_values:
                digest_text = str(digest_values[0])
                expected_iri = str(message)
                prefix = "urn:se-design:llm:message:"
                if expected_iri.startswith(prefix):
                    expected_hex = expected_iri[len(prefix):]
                    if digest_text.startswith("sha256:"):
                        if digest_text[len("sha256:"):] != expected_hex:
                            raise ProvenanceError(f"{message}: message digest does not match IRI")
                    elif digest_text != expected_hex:
                        raise ProvenanceError(f"{message}: message digest does not match IRI")

    # Validate simple immutable content node digests when present.
    for cls, kind in (
        (LLM.Message, "message"),
        (LLM.ToolSpec, "tool"),
        (LLM.ToolCall, "toolcall"),
        (LLM.ToolResult, "toolresult"),
        (LLM.JSONSchema, "schema"),
        (LLM.StructuredOutputSchema, "schema"),
        (LLM.PromptInput, "prompt"),
        (LLM.TextOutput, "output"),
        (LLM.StructuredOutputResult, "output"),
        (LLM.MessageArray, "array"),
        (LLM.DesignAnalysisPacket, "packet"),
    ):
        for iri in merged.subjects(RDF.type, cls):
            if not isinstance(iri, URIRef):
                continue
            if not str(iri).startswith(f"urn:se-design:llm:{kind}:"):
                continue
            digest_values = list(merged.objects(iri, LLM.contentDigest))
            if not digest_values:
                continue
            digest_text = str(digest_values[0])
            expected_hex = str(iri).rsplit(":", 1)[-1]
            if digest_text.startswith("sha256:"):
                if digest_text[len("sha256:"):] != expected_hex:
                    raise ProvenanceError(f"{iri}: content digest does not match IRI")
            elif digest_text != expected_hex:
                raise ProvenanceError(f"{iri}: content digest does not match IRI")


def _short_iri(value: Any) -> str:
    text = str(value)
    prefix = "urn:se-design:llm:"
    if text.startswith(prefix):
        rest = text[len(prefix):]
        kind, _, digest = rest.partition(":")
        if digest:
            return f"{kind}:{digest[:12]}"
        return rest
    if "#" in text:
        return text.rsplit("#", 1)[-1]
    if "/" in text:
        return text.rsplit("/", 1)[-1]
    return text


def generated_by_map(graph: Graph) -> dict[str, str]:
    """Return compact provenance text keyed by project instance ULID."""
    runs: dict[Any, set] = {}
    outputs: dict[Any, set] = {}
    for subject, run in graph.subject_objects(PROV.wasGeneratedBy):
        runs.setdefault(subject, set()).add(run)
    for subject, result in graph.subject_objects(LLM.extractedFrom):
        outputs.setdefault(subject, set()).add(result)
    for subject, source in graph.subject_objects(PROV.wasDerivedFrom):
        if str(source).startswith("urn:se-design:llm:output:"):
            outputs.setdefault(subject, set()).add(source)
    result: dict[str, str] = {}
    for subject in sorted(runs, key=str):
        ident = graph.value(subject, CORE.id)
        if ident is None or not str(ident).strip():
            continue
        run_labels = sorted({_short_iri(value) for value in runs[subject]})
        output_labels = sorted({_short_iri(value) for value in outputs.get(subject, set())})
        parts = []
        if run_labels:
            parts.append("Generated by run " + ", ".join(run_labels))
        if output_labels:
            parts.append("from " + ", ".join(output_labels))
        if parts:
            result[str(ident)] = " ".join(parts)
    return result


def new_provenance_path(project_dir: str | Path) -> Path:
    return Path(project_dir) / PROVENANCE_FILE
