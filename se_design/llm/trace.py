"""Read and summarize stored PROV-O provenance records."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from rdflib import Dataset, Graph, Literal, RDF, URIRef

from ..project import ProjectError, resolve_project_dir
from .provenance import (
    AI,
    CONTEXT,
    GRAPH_IRIS,
    GRAPH_NAMES,
    LLM,
    PROV,
    PROVENANCE,
    PROVENANCE_FILE,
    ProvenanceError,
    ProvenanceStore,
    ROLE_NAMES,
)


def _str(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, Literal):
        return str(value)
    return str(value)


def _local(iri) -> str:
    text = str(iri)
    for sep in ("#", "/"):
        if sep in text:
            return text.rsplit(sep, 1)[-1]
    if ":" in text:
        return text.rsplit(":", 1)[-1]
    return text


def _one(graph: Graph, subject, predicate):
    values = sorted(graph.objects(subject, predicate), key=str)
    return values[0] if values else None


def _all(graph: Graph, subject, predicate) -> list:
    return sorted(graph.objects(subject, predicate), key=str)


def _types(graph: Graph, subject) -> list[str]:
    return sorted(str(value) for value in graph.objects(subject, RDF.type))


class TraceReader:
    def __init__(self, store: ProvenanceStore, provenance_path: Path | None = None):
        self.store = store
        self.provenance_path = provenance_path
        self.prompts = store.graph("prompts")
        self.runs = store.graph("runs")
        self.outputs = store.graph("outputs")
        self.candidates = store.graph("candidates")
        self.planning = store.graph("planning")
        self.search = store.graph("search")
        self.merged = Graph()
        for name in GRAPH_NAMES:
            for triple in store.graph(name):
                self.merged.add(triple)

    def _candidate_links(self, resource: URIRef) -> list[dict]:
        items: list[dict] = []
        for graph in (self.candidates, self.outputs, self.merged):
            for subject, predicate, _obj in graph.triples((None, PROV.wasDerivedFrom, resource)):
                if subject == resource:
                    continue
                if not any(item["iri"] == str(subject) for item in items):
                    items.append(
                        {
                            "iri": str(subject),
                            "types": _types(self.merged, subject),
                            "extractedFrom": [
                                str(v) for v in _all(self.merged, subject, LLM.extractedFrom)
                            ],
                        }
                    )
            for subject in graph.subjects(LLM.derivedFromAnalysis, resource):
                if not any(item["iri"] == str(subject) for item in items):
                    items.append(
                        {
                            "iri": str(subject),
                            "types": _types(self.merged, subject),
                            "extractedFrom": [
                                str(v) for v in _all(self.merged, subject, LLM.extractedFrom)
                            ],
                        }
                    )
        return items

    def _tool_call_info(self, iri: URIRef) -> dict:
        return {
            "iri": str(iri),
            "toolName": _str(_one(self.merged, iri, LLM.toolName)),
            "argumentsJson": _str(_one(self.merged, iri, LLM.argumentsJson)),
            "callsTool": _str(_one(self.merged, iri, LLM.callsTool)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
        }

    def _tool_result_info(self, iri: URIRef) -> dict:
        return {
            "iri": str(iri),
            "resultOfCall": _str(_one(self.merged, iri, LLM.resultOfCall)),
            "resultJson": _str(_one(self.merged, iri, LLM.resultJson)),
            "isError": _str(_one(self.merged, iri, LLM.isError)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
        }

    def _tool_spec_info(self, iri: URIRef) -> dict:
        input_schema = _one(self.merged, iri, LLM.inputSchema)
        output_schema = _one(self.merged, iri, LLM.outputSchema)
        info = {
            "iri": str(iri),
            "toolName": _str(_one(self.merged, iri, LLM.toolName)),
            "toolDescription": _str(_one(self.merged, iri, LLM.toolDescription)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
        }
        if isinstance(input_schema, URIRef):
            info["inputSchema"] = _str(_one(self.merged, input_schema, LLM.schemaJson))
        if isinstance(output_schema, URIRef):
            info["outputSchema"] = _str(_one(self.merged, output_schema, LLM.schemaJson))
        return info

    def _message_info(self, iri: URIRef) -> dict:
        role = _one(self.merged, iri, LLM.role)
        if role in ROLE_NAMES:
            role_name = ROLE_NAMES[role]
        elif role is not None:
            role_name = _local(role)
        else:
            role_name = None
        calls = _all(self.merged, iri, LLM.toolCall)
        results = _all(self.merged, iri, LLM.toolResult)
        info: dict[str, Any] = {
            "iri": str(iri),
            "role": role_name,
            "text": _str(_one(self.merged, iri, LLM.text)),
            "messageDigest": _str(_one(self.merged, iri, LLM.messageDigest)),
            "redacted": _str(_one(self.merged, iri, LLM.redacted)),
        }
        if calls:
            info["toolCalls"] = [self._tool_call_info(call) for call in calls if isinstance(call, URIRef)]
        if results:
            info["toolResults"] = [
                self._tool_result_info(result) for result in results if isinstance(result, URIRef)
            ]
        tool_name = _str(_one(self.merged, iri, LLM.toolName))
        if tool_name:
            info["toolName"] = tool_name
        return info

    def _array_info(self, iri: URIRef) -> dict:
        try:
            flat = list(self.store.flatten_message_array(iri))
        except ProvenanceError as exc:
            raise ProjectError(str(exc)) from exc
        return {
            "iri": str(iri),
            "messageCount": _str(_one(self.merged, iri, LLM.messageCount)),
            "parentArray": _str(_one(self.merged, iri, LLM.parentArray)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
            "messages": [self._message_info(message) for message in flat],
        }

    def _schema_info(self, iri: URIRef) -> dict:
        json_schema_iri = _one(self.merged, iri, LLM.jsonSchema)
        info = {
            "iri": str(iri),
            "schemaName": _str(_one(self.merged, iri, LLM.schemaName)),
            "schemaVersion": _str(_one(self.merged, iri, LLM.schemaVersion)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
        }
        if isinstance(json_schema_iri, URIRef):
            info["schemaJson"] = _str(_one(self.merged, json_schema_iri, LLM.schemaJson))
        else:
            schema_json = _str(_one(self.merged, iri, LLM.schemaJson))
            if schema_json is not None:
                info["schemaJson"] = schema_json
        return info

    def _prompt_info(self, iri: URIRef) -> dict:
        array_iri = _one(self.merged, iri, LLM.usedMessageArray)
        tools = _all(self.merged, iri, LLM.usedToolSpec)
        schema_iri = _one(self.merged, iri, LLM.usedOutputSchema)
        info: dict[str, Any] = {
            "iri": str(iri),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
            "messageArrayIri": _str(array_iri),
            "tools": [self._tool_spec_info(t) for t in tools if isinstance(t, URIRef)],
        }
        if isinstance(array_iri, URIRef):
            info["messageArray"] = self._array_info(array_iri)
        if isinstance(schema_iri, URIRef):
            info["outputSchema"] = self._schema_info(schema_iri)
        runs = sorted(
            {
                run
                for run in self.runs.subjects(LLM.usedPrompt, iri)
                if isinstance(run, URIRef)
            }
            | {
                run
                for run in self.runs.subjects(PROV.used, iri)
                if isinstance(run, URIRef)
            },
            key=str,
        )
        info["runs"] = [str(run) for run in runs]
        return info

    def _output_info(self, iri: URIRef) -> dict:
        info: dict[str, Any] = {
            "iri": str(iri),
            "types": _types(self.merged, iri),
            "run": _str(_one(self.merged, iri, PROV.wasGeneratedBy)),
            "derivedFrom": [str(v) for v in _all(self.merged, iri, PROV.wasDerivedFrom)],
            "attributedTo": _str(_one(self.merged, iri, PROV.wasAttributedTo)),
            "mediaType": _str(_one(self.merged, iri, LLM.mediaType)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
            "text": _str(_one(self.merged, iri, LLM.text)),
            "resultJson": _str(_one(self.merged, iri, LLM.resultJson)),
            "validationStatus": _str(_one(self.merged, iri, LLM.validationStatus)),
            "usedSchema": _str(_one(self.merged, iri, LLM.usedSchema)),
            "redacted": _str(_one(self.merged, iri, LLM.redacted)),
            "candidates": self._candidate_links(iri),
        }
        run = _one(self.merged, iri, PROV.wasGeneratedBy)
        if isinstance(run, URIRef):
            info["generationRun"] = self._run_summary(run)
        return info

    def _run_summary(self, iri: URIRef) -> dict:
        model_iri = _one(self.merged, iri, LLM.usedModel)
        model_name = None
        provider_name = None
        if isinstance(model_iri, URIRef):
            model_name = _str(_one(self.merged, model_iri, CORE_NAME_IRI))
            provider_iri = _one(self.merged, model_iri, AI.providedBy)
            if isinstance(provider_iri, URIRef):
                provider_name = _str(_one(self.merged, provider_iri, CORE_NAME_IRI))
        usage_iri = _one(self.merged, iri, AI.hasTokenUsage)
        usage = None
        if isinstance(usage_iri, URIRef):
            usage = {
                "iri": str(usage_iri),
                "inputTokens": _str(_one(self.merged, usage_iri, CONTEXT.inputTokenCount)),
                "outputTokens": _str(_one(self.merged, usage_iri, CONTEXT.outputTokenCount)),
                "totalTokens": _str(_one(self.merged, usage_iri, CONTEXT.tokenCount)),
            }
        return {
            "iri": str(iri),
            "types": _types(self.merged, iri),
            "runId": _local(iri),
            "startedAt": _str(_one(self.merged, iri, PROV.startedAtTime)),
            "endedAt": _str(_one(self.merged, iri, PROV.endedAtTime)),
            "finishReason": _str(_one(self.merged, iri, LLM.finishReason)),
            "providerRequestId": _str(_one(self.merged, iri, LLM.providerRequestId)),
            "modelVersion": _str(_one(self.merged, iri, LLM.modelVersion)),
            "model": model_name,
            "modelProvider": provider_name,
            "usedModel": _str(model_iri),
            "promptInput": _str(
                _one(self.merged, iri, LLM.usedPrompt) or _one(self.merged, iri, PROV.used)
            ),
            "messageArray": _str(_one(self.merged, iri, LLM.usedMessageArray)),
            "outputSchema": _str(_one(self.merged, iri, LLM.usedOutputSchema)),
            "outputs": [str(v) for v in sorted(set(self.merged.objects(iri, PROV.generated)) | set(self.merged.objects(iri, LLM.producedOutput)), key=str)],
            "agent": _str(_one(self.merged, iri, PROV.wasAssociatedWith)),
            "usage": usage,
            "description": _str(_one(self.merged, iri, CORE_DESCRIPTION_IRI)),
        }

    def _run_info(self, iri: URIRef) -> dict:
        info = self._run_summary(iri)
        prompt_iri = _one(self.merged, iri, LLM.usedPrompt) or _one(self.merged, iri, PROV.used)
        if isinstance(prompt_iri, URIRef):
            info["prompt"] = self._prompt_info(prompt_iri)
        outputs = sorted(
            set(self.merged.objects(iri, PROV.generated))
            | set(self.merged.objects(iri, LLM.producedOutput)),
            key=str,
        )
        info["outputDetails"] = [
            self._output_info(output) for output in outputs if isinstance(output, URIRef)
        ]
        invocations = sorted(
            {
                inv
                for inv in self.runs.subjects(PROV.wasInformedBy, iri)
                if isinstance(inv, URIRef)
            },
            key=str,
        )
        info["toolInvocations"] = [self._invocation_info(inv) for inv in invocations]
        return info

    def _invocation_info(self, iri: URIRef) -> dict:
        call = _one(self.merged, iri, LLM.invokesCall)
        result = _one(self.merged, iri, LLM.producedToolResult)
        info = {
            "iri": str(iri),
            "invokesCall": str(call) if isinstance(call, URIRef) else _str(call),
            "producedToolResult": str(result) if isinstance(result, URIRef) else _str(result),
            "providerCallId": _str(_one(self.merged, iri, LLM.providerCallId)),
            "run": _str(_one(self.merged, iri, PROV.wasInformedBy)),
        }
        if isinstance(call, URIRef):
            info["toolCall"] = self._tool_call_info(call)
        if isinstance(result, URIRef):
            info["toolResult"] = self._tool_result_info(result)
        return info

    def _structured_result_info(self, iri: URIRef) -> dict:
        return {
            "iri": str(iri),
            "run": _str(_one(self.merged, iri, PROV.wasGeneratedBy)),
            "derivedFrom": [str(v) for v in _all(self.merged, iri, PROV.wasDerivedFrom)],
            "resultJson": _str(_one(self.merged, iri, LLM.resultJson)),
            "validationStatus": _str(_one(self.merged, iri, LLM.validationStatus)),
            "usedSchema": _str(_one(self.merged, iri, LLM.usedSchema)),
            "redacted": _str(_one(self.merged, iri, LLM.redacted)),
            "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
            "candidates": self._candidate_links(iri),
        }

    def summary(self) -> dict:
        run_iris = sorted(
            {
                iri
                for iri in self.merged.subjects(RDF.type, LLM.GenerationRun)
                if isinstance(iri, URIRef)
            }
            | {
                iri
                for iri in self.merged.subjects(RDF.type, PROVENANCE.EngineeringActivity)
                if isinstance(iri, URIRef)
            },
            key=str,
        )
        prompt_iris = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.PromptInput) if isinstance(iri, URIRef)},
            key=str,
        )
        output_iris = sorted(
            {
                iri
                for cls in (LLM.TextOutput, LLM.StructuredOutputResult)
                for iri in self.merged.subjects(RDF.type, cls)
                if isinstance(iri, URIRef)
            },
            key=str,
        )
        text_outputs = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.TextOutput) if isinstance(iri, URIRef)},
            key=str,
        )
        structured_results = sorted(
            {
                iri
                for iri in self.merged.subjects(RDF.type, LLM.StructuredOutputResult)
                if isinstance(iri, URIRef)
            },
            key=str,
        )
        invocations = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.ToolInvocation) if isinstance(iri, URIRef)},
            key=str,
        )
        associations = sorted(
            {
                iri
                for iri in self.merged.subjects(RDF.type, LLM.SchemaAssociationRun)
                if isinstance(iri, URIRef)
            },
            key=str,
        )
        message_arrays = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.MessageArray) if isinstance(iri, URIRef)},
            key=str,
        )
        messages = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.Message) if isinstance(iri, URIRef)},
            key=str,
        )
        tool_specs = sorted(
            {iri for iri in self.merged.subjects(RDF.type, LLM.ToolSpec) if isinstance(iri, URIRef)},
            key=str,
        )
        return {
            "ok": True,
            "provenanceFile": str(self.provenance_path) if self.provenance_path else None,
            "counts": {
                "runs": len(run_iris),
                "promptInputs": len(prompt_iris),
                "messageArrays": len(message_arrays),
                "messages": len(messages),
                "toolSpecs": len(tool_specs),
                "toolInvocations": len(invocations),
                "outputs": len(output_iris),
                "textOutputs": len(text_outputs),
                "structuredResults": len(structured_results),
                "associations": len(associations),
            },
            "runs": [self._run_summary(iri) for iri in run_iris],
            "promptInputs": [self._prompt_info(iri) for iri in prompt_iris],
            "outputs": [self._output_info(iri) for iri in output_iris],
            "toolInvocations": [self._invocation_info(iri) for iri in invocations],
            "structuredResults": [self._structured_result_info(iri) for iri in structured_results],
            "associations": [self._association_info(iri) for iri in associations],
        }

    def _association_info(self, iri: URIRef) -> dict:
        return {
            "iri": str(iri),
            "startedAt": _str(_one(self.merged, iri, PROV.startedAtTime)),
            "endedAt": _str(_one(self.merged, iri, PROV.endedAtTime)),
            "mode": _str(_one(self.merged, iri, LLM.associationMode)),
            "ontologyIndex": _str(_one(self.merged, iri, LLM.ontologyIndex)),
            "ontologyDigest": _str(_one(self.merged, iri, LLM.ontologyDigest)),
            "sectionFilter": [
                str(v) for v in _all(self.merged, iri, LLM.sectionFilter)
            ],
            "fusionMethod": _str(_one(self.merged, iri, LLM.fusionMethod)),
            "embeddingModel": _str(_one(self.merged, iri, LLM.embeddingModel)),
            "embeddingModelRevision": _str(
                _one(self.merged, iri, LLM.embeddingModelRevision)
            ),
            "embeddingDimension": _str(
                _one(self.merged, iri, LLM.embeddingDimension)
            ),
            "used": [str(v) for v in _all(self.merged, iri, PROV.used)],
            "generated": [str(v) for v in _all(self.merged, iri, PROV.generated)],
        }

    def resource(self, resource_iri: str) -> dict:
        try:
            iri = URIRef(resource_iri)
        except Exception as exc:
            raise ProjectError(f"invalid resource IRI {resource_iri!r}") from exc
        triples = list(self.merged.triples((iri, None, None))) + list(
            self.merged.triples((None, None, iri))
        )
        if not triples:
            raise ProjectError(f"resource not found in provenance: {resource_iri}")
        info: dict[str, Any] = {
            "ok": True,
            "resource": str(iri),
            "types": _types(self.merged, iri),
        }
        if (iri, RDF.type, LLM.GenerationRun) in self.merged or (
            iri,
            RDF.type,
            PROVENANCE.EngineeringActivity,
        ) in self.merged:
            info["run"] = self._run_info(iri)
            if (iri, RDF.type, PROVENANCE.EngineeringActivity) in self.merged:
                info["intake"] = {
                    "startedAt": _str(_one(self.merged, iri, PROV.startedAtTime)),
                    "endedAt": _str(_one(self.merged, iri, PROV.endedAtTime)),
                    "contentDigest": _str(_one(self.merged, iri, LLM.contentDigest)),
                    "scopePath": _str(_one(self.merged, iri, LLM.scopePath)),
                    "used": [str(v) for v in _all(self.merged, iri, PROV.used)],
                    "generated": [str(v) for v in _all(self.merged, iri, PROV.generated)],
                    "source": [
                        {
                            "iri": str(source),
                            "name": _str(_one(self.merged, source, CORE_NAME_IRI)),
                            "contentDigest": _str(_one(self.merged, source, LLM.contentDigest)),
                        }
                        for source in _all(self.merged, iri, PROVENANCE.hasSource)
                        if isinstance(source, URIRef)
                    ],
                }
        if (iri, RDF.type, LLM.PromptInput) in self.merged:
            info["prompt"] = self._prompt_info(iri)
        if any(
            (iri, RDF.type, cls) in self.merged
            for cls in (LLM.TextOutput, LLM.StructuredOutputResult)
        ):
            info["output"] = self._output_info(iri)
        if (iri, RDF.type, LLM.MessageArray) in self.merged:
            info["messageArray"] = self._array_info(iri)
        if (iri, RDF.type, LLM.Message) in self.merged:
            info["message"] = self._message_info(iri)
        if (iri, RDF.type, LLM.ToolSpec) in self.merged:
            info["toolSpec"] = self._tool_spec_info(iri)
        if (iri, RDF.type, LLM.ToolCall) in self.merged:
            info["toolCall"] = self._tool_call_info(iri)
        if (iri, RDF.type, LLM.ToolResult) in self.merged:
            info["toolResult"] = self._tool_result_info(iri)
        if (iri, RDF.type, LLM.ToolInvocation) in self.merged:
            info["toolInvocation"] = self._invocation_info(iri)
        if (iri, RDF.type, LLM.StructuredOutputResult) in self.merged:
            info["structuredResult"] = self._structured_result_info(iri)
        if (iri, RDF.type, LLM.SchemaAssociationRun) in self.merged:
            info["association"] = self._association_info(iri)
        if not any(
            key in info
            for key in (
                "run",
                "prompt",
                "output",
                "messageArray",
                "message",
                "toolSpec",
                "toolCall",
                "toolResult",
                "toolInvocation",
                "structuredResult",
                "association",
                "intake",
            )
        ):
            info["triples"] = [
                {
                    "subject": str(s),
                    "predicate": str(p),
                    "object": str(o),
                }
                for s, p, o in sorted(self.merged.triples((iri, None, None)), key=lambda t: (str(t[1]), str(t[2])))
            ]
        # Requirement input or candidate links stored in project/provenance.
        info["generatedBy"] = [
            str(v) for v in _all(self.merged, iri, PROV.wasGeneratedBy)
        ]
        info["derivedFrom"] = [
            str(v) for v in _all(self.merged, iri, PROV.wasDerivedFrom)
        ]
        info["contentDigest"] = _str(_one(self.merged, iri, LLM.contentDigest))
        info["scopePath"] = _str(_one(self.merged, iri, LLM.scopePath))
        info["appliesToProject"] = [
            str(v) for v in _all(self.merged, iri, LLM.appliesToProject)
        ]
        info["appliesToPart"] = [
            str(v) for v in _all(self.merged, iri, LLM.appliesToPart)
        ]
        info["candidates"] = self._candidate_links(iri)
        return info


CORE_NAME_IRI = URIRef("https://schema.example.org/se/core#name")
CORE_DESCRIPTION_IRI = URIRef("https://schema.example.org/se/core#description")


def trace_project(project: str | None = None, *, resource: str | None = None) -> dict:
    project_dir = resolve_project_dir(project)
    provenance_path = project_dir / PROVENANCE_FILE
    if not (project_dir / "project.json").exists():
        raise ProjectError(f"{project_dir} is not a project directory: missing project.json")
    try:
        store = ProvenanceStore.load(provenance_path)
    except ProvenanceError as exc:
        raise ProjectError(str(exc)) from exc
    reader = TraceReader(store, provenance_path if provenance_path.exists() else None)
    if resource:
        return reader.resource(resource)
    return reader.summary()


def format_trace_text(report: dict) -> str:
    lines: list[str] = []
    if "resource" in report and "counts" not in report:
        lines.append(f"Resource: {report['resource']}")
        if report.get("types"):
            lines.append("Types: " + ", ".join(_local(t) for t in report["types"]))
        if report.get("contentDigest"):
            lines.append(f"Content digest: {report['contentDigest']}")
        if report.get("generatedBy"):
            lines.append("Generated by: " + ", ".join(report["generatedBy"]))
        if report.get("derivedFrom"):
            lines.append("Derived from: " + ", ".join(report["derivedFrom"]))
        if "run" in report:
            run = report["run"]
            lines.append(f"Run: {run['iri']}")
            lines.append(f"  Model: {run.get('model') or '(unknown)'}")
            lines.append(f"  Prompt input: {run.get('promptInput')}")
            lines.append(f"  Outputs: {', '.join(run.get('outputs') or []) or '(none)'}")
            if run.get("finishReason"):
                lines.append(f"  Finish reason: {run['finishReason']}")
        if "prompt" in report:
            prompt = report["prompt"]
            lines.append(f"Prompt input: {prompt['iri']}")
            lines.append(f"  Message array: {prompt.get('messageArrayIri')}")
            for message in (prompt.get("messageArray") or {}).get("messages") or []:
                text = message.get("text") or ""
                preview = text.strip().replace("\n", " ")[:100]
                lines.append(f"    [{message.get('role')}] {preview}")
            for tool in prompt.get("tools") or []:
                lines.append(f"  Tool: {tool.get('toolName')} ({tool['iri']})")
        if "output" in report:
            output = report["output"]
            lines.append(f"Output: {output['iri']}")
            lines.append(f"  Run: {output.get('run')}")
            if output.get("text") is not None:
                lines.append(f"  Text: {output['text'][:200]}")
            if output.get("resultJson") is not None:
                lines.append(f"  Result: {output['resultJson'][:200]}")
        if "intake" in report:
            intake = report["intake"]
            lines.append(f"Intake activity content digest: {intake.get('contentDigest')}")
            for source in intake.get("source") or []:
                lines.append(f"  Source: {source.get('name')} ({source.get('contentDigest')})")
        if "messageArray" in report:
            array = report["messageArray"]
            lines.append(
                f"Message array: {array['iri']} ({array.get('messageCount')} messages)"
            )
            for message in array.get("messages") or []:
                text = message.get("text") or ""
                lines.append(f"  [{message.get('role')}] {text[:100]}")
        if "message" in report:
            message = report["message"]
            lines.append(f"Message: {message['iri']}")
            lines.append(f"  Role: {message.get('role')}")
            if message.get("text") is not None:
                lines.append(f"  Text: {message['text'][:200]}")
            for call in message.get("toolCalls") or []:
                lines.append(f"  Tool call: {call.get('toolName')} {call.get('argumentsJson')}")
            for result in message.get("toolResults") or []:
                lines.append(f"  Tool result: {result.get('resultJson')}")
        if "toolCall" in report:
            call = report["toolCall"]
            lines.append(f"Tool call: {call.get('toolName')} {call.get('argumentsJson')}")
        if "toolResult" in report:
            result = report["toolResult"]
            lines.append(f"Tool result: {result.get('resultJson')} error={result.get('isError')}")
        if "toolInvocation" in report:
            inv = report["toolInvocation"]
            lines.append(f"Tool invocation: {inv['iri']} -> {inv.get('producedToolResult')}")
        if "structuredResult" in report:
            structured = report["structuredResult"]
            lines.append(f"Structured result: {structured['iri']}")
            lines.append(f"  Validation: {structured.get('validationStatus')}")
        if "association" in report:
            assoc = report["association"]
            lines.append(f"Association run: {assoc['iri']} ({assoc.get('mode')})")
        if report.get("candidates"):
            lines.append("Candidates: " + ", ".join(c["iri"] for c in report["candidates"]))
        return "\n".join(lines) + "\n"

    counts = report.get("counts") or {}
    lines.append(f"Provenance file: {report.get('provenanceFile') or '(none)'}")
    lines.append(
        "Counts: "
        + ", ".join(f"{key}={counts.get(key, 0)}" for key in sorted(counts))
    )
    if report.get("runs"):
        lines.append("Runs:")
        for run in report["runs"]:
            lines.append(
                f"  {run['iri']} model={run.get('model')} finish={run.get('finishReason')}"
            )
    if report.get("promptInputs"):
        lines.append("Prompt inputs:")
        for prompt in report["promptInputs"]:
            lines.append(f"  {prompt['iri']} messages={prompt.get('messageArrayIri')}")
    if report.get("outputs"):
        lines.append("Outputs:")
        for output in report["outputs"]:
            lines.append(f"  {output['iri']} run={output.get('run')}")
    if report.get("toolInvocations"):
        lines.append("Tool invocations:")
        for inv in report["toolInvocations"]:
            lines.append(f"  {inv['iri']}")
    if report.get("structuredResults"):
        lines.append("Structured results:")
        for structured in report["structuredResults"]:
            lines.append(
                f"  {structured['iri']} validation={structured.get('validationStatus')}"
            )
    if report.get("associations"):
        lines.append("Associations:")
        for assoc in report["associations"]:
            lines.append(f"  {assoc['iri']} mode={assoc.get('mode')}")
    return "\n".join(lines) + "\n"
