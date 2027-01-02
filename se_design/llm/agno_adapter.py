"""Agno adapter with redaction and PROV-O provenance capture.

All Python calls to a model go through this module. Text generation never passes
``output_schema=``. Structured extraction passes ``output_schema=`` for RDF DTOs.
"""
from __future__ import annotations

import inspect
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from rdflib import Literal, RDF, URIRef, XSD

from ..digest import canonical_json
from ..ids import new_ulid
from ..project import ProjectError, load_project, slugify
from .errors import LLMError, LLMUnavailableError, LLMValidationError
from .provenance import (
    AI,
    CORE,
    CONTEXT,
    LLM,
    PROV,
    PROVENANCE_FILE,
    ProvenanceError,
    ProvenanceStore,
    _lit,
    _text_lit,
    _role_iri,
    _message_payload,
    message_array_iri,
)

AGENT = "https://schema.example.org/se/agent#"

DEFAULT_SECRET_PATTERNS = (
    r"sk-ant-[A-Za-z0-9_\-]{16,}",
    r"sk-[A-Za-z0-9_\-]{16,}",
    r"AIza[0-9A-Za-z_\-]{20,}",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"xox[baprs]-[A-Za-z0-9\-]{10,}",
    r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}",
    r"(?i)(?:api[_-]?key|secret|token|password)\s*[=:]\s*['\"]?[A-Za-z0-9._\-]{8,}",
)
ENV_KEY_NAMES = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "MISTRAL_API_KEY",
    "COHERE_API_KEY",
    "DEEPSEEK_API_KEY",
    "SE_DESIGN_API_KEY",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run_status_error(run_result: Any) -> str | None:
    """Return an error message when Agno reports a failed run."""
    status = getattr(run_result, "status", None)
    value = getattr(status, "value", status)
    text = str(value or "").strip().lower()
    if text in {"error", "failed", "cancelled", "canceled"}:
        content = getattr(run_result, "content", None)
        if isinstance(content, str) and content.strip():
            return content.strip()
        return f"model run failed with status {text}"
    return None


def _to_utc(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _compile_patterns(patterns: Sequence[str | re.Pattern] | None) -> list[re.Pattern]:
    compiled: list[re.Pattern] = []
    seen: set[str] = set()
    for source in list(DEFAULT_SECRET_PATTERNS) + list(patterns or ()):
        text = source.pattern if isinstance(source, re.Pattern) else str(source)
        if text in seen:
            continue
        seen.add(text)
        try:
            compiled.append(re.compile(text))
        except re.error as exc:
            raise LLMError(f"invalid redaction pattern {text!r}: {exc}") from exc
    for name in ENV_KEY_NAMES:
        value = os.environ.get(name)
        if isinstance(value, str) and len(value) >= 8:
            pattern = re.compile(re.escape(value))
            if pattern.pattern not in seen:
                seen.add(pattern.pattern)
                compiled.append(pattern)
    return compiled


def build_redactor(patterns: Sequence[str | re.Pattern] | None = None) -> Callable[[str], tuple[str, bool]]:
    compiled = _compile_patterns(patterns)

    def redact(text: str) -> tuple[str, bool]:
        if not isinstance(text, str):
            text = str(text)
        result = text
        changed = False
        for pattern in compiled:
            new_text, count = pattern.subn("[REDACTED]", result)
            if count:
                changed = True
                result = new_text
        return result, changed

    return redact


def redact_text(text: str, patterns: Sequence[str | re.Pattern] | None = None) -> str:
    return build_redactor(patterns)(text)[0]


def _redact_value(value: Any, redactor: Callable[[str], tuple[str, bool]]) -> tuple[Any, bool]:
    if isinstance(value, str):
        return redactor(value)
    if isinstance(value, dict):
        changed = False
        out = {}
        for key, item in value.items():
            new_item, item_changed = _redact_value(item, redactor)
            out[key] = new_item
            changed = changed or item_changed
        return out, changed
    if isinstance(value, list):
        changed = False
        out_list = []
        for item in value:
            new_item, item_changed = _redact_value(item, redactor)
            out_list.append(new_item)
            changed = changed or item_changed
        return out_list, changed
    if isinstance(value, tuple):
        items, changed = _redact_value(list(value), redactor)
        return tuple(items), changed
    return value, False


def _json_type(annotation: Any) -> str:
    if annotation is inspect._empty:
        return "string"
    if annotation is int:
        return "integer"
    if annotation is float:
        return "number"
    if annotation is bool:
        return "boolean"
    if annotation in (list, tuple):
        return "array"
    if annotation is dict:
        return "object"
    return "string"


def _function_schema(fn: Callable) -> dict:
    properties: dict[str, Any] = {}
    required: list[str] = []
    try:
        signature = inspect.signature(fn)
    except (TypeError, ValueError):
        signature = None
    if signature is not None:
        for name, parameter in signature.parameters.items():
            if name in ("self", "cls") or parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            properties[name] = {"type": _json_type(parameter.annotation)}
            if parameter.default is inspect._empty:
                required.append(name)
    schema: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _normalize_tools(tools: Sequence[Any] | None) -> list[dict]:
    normalized: list[dict] = []
    seen: set[str] = set()
    for tool in tools or ():
        callable_for_agent = None
        if isinstance(tool, Mapping):
            name = tool.get("name") or tool.get("toolName")
            description = tool.get("description") or tool.get("toolDescription") or ""
            input_schema = (
                tool.get("inputSchema")
                if "inputSchema" in tool
                else tool.get("input_schema", tool.get("parameters"))
            )
            output_schema = tool.get("outputSchema", tool.get("output_schema"))
            callable_for_agent = tool.get("callable") or tool.get("function") or tool.get("tool")
        elif callable(tool):
            callable_for_agent = tool
            name = getattr(tool, "__name__", None) or getattr(tool, "name", None)
            description = inspect.getdoc(tool) or ""
            input_schema = _function_schema(tool)
            output_schema = None
        else:
            callable_for_agent = tool if callable(tool) else None
            name = getattr(tool, "__name__", None) or getattr(tool, "name", None)
            description = inspect.getdoc(tool) or ""
            input_schema = None
            output_schema = None
            if callable(tool):
                input_schema = _function_schema(tool)
        if not isinstance(name, str) or not name.strip():
            raise LLMError("each tool needs a name")
        if name in seen:
            raise LLMError(f"duplicate tool name {name!r}")
        seen.add(name)
        if input_schema is None:
            input_schema = {"type": "object", "properties": {}}
        normalized.append(
            {
                "name": name,
                "description": description or "",
                "inputSchema": input_schema,
                "outputSchema": output_schema,
                "callable": callable_for_agent if callable(callable_for_agent) else None,
            }
        )
    return normalized


def _normalize_messages(messages: Any) -> list[dict]:
    if isinstance(messages, str):
        return [{"role": "user", "content": messages}]
    if isinstance(messages, Mapping):
        return [dict(messages)]
    if messages is None:
        return []
    result: list[dict] = []
    for item in messages:
        if isinstance(item, str):
            result.append({"role": "user", "content": item})
        elif isinstance(item, Mapping):
            result.append(dict(item))
        else:
            role = getattr(item, "role", "user")
            content = getattr(item, "content", None)
            if content is None:
                content = getattr(item, "text", None)
            entry: dict[str, Any] = {"role": role, "content": content}
            tool_calls = getattr(item, "tool_calls", None)
            if tool_calls:
                entry["tool_calls"] = tool_calls
            for attr, key in (
                ("tool_call_id", "tool_call_id"),
                ("tool_name", "name"),
                ("name", "name"),
            ):
                value = getattr(item, attr, None)
                if value is not None and key not in entry:
                    entry[key] = value
            result.append(entry)
    return result


@dataclass
class GenerationResult:
    run_id: str
    run_iri: str
    prompt_input_iri: str
    message_array_iri: str
    output_iri: str
    output: Any
    raw_text: str
    parsed: Any = None
    structured_output_iri: str | None = None
    status: str = "succeeded"
    usage: dict = field(default_factory=dict)
    model: str | None = None
    model_provider: str | None = None
    model_version: str | None = None
    finish_reason: str | None = None
    provider_request_id: str | None = None
    redacted: bool = False
    provenance_file: str | None = None
    store: Any = None

    def __getitem__(self, key: str) -> Any:
        aliases = {
            "text": "output",
            "content": "output",
            "prompt": "prompt_input_iri",
            "promptInput": "prompt_input_iri",
            "array": "message_array_iri",
            "messageArray": "message_array_iri",
            "outputIri": "output_iri",
            "result": "output_iri",
            "resultIri": "structured_output_iri",
            "run": "run_id",
            "runIri": "run_iri",
        }
        attr = aliases.get(key, key)
        if hasattr(self, attr):
            return getattr(self, attr)
        raise KeyError(key)

    def get(self, key: str, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def to_dict(self) -> dict:
        return {
            "runId": self.run_id,
            "runIri": self.run_iri,
            "promptInputIri": self.prompt_input_iri,
            "messageArrayIri": self.message_array_iri,
            "outputIri": self.output_iri,
            "structuredOutputIri": self.structured_output_iri,
            "output": self.output,
            "status": self.status,
            "usage": self.usage,
            "model": self.model,
            "modelProvider": self.model_provider,
            "modelVersion": self.model_version,
            "finishReason": self.finish_reason,
            "providerRequestId": self.provider_request_id,
            "redacted": self.redacted,
            "provenanceFile": self.provenance_file,
        }


class AgnoAdapter:
    def __init__(
        self,
        project: str | Path | None = None,
        *,
        project_dir: str | Path | None = None,
        model: Any = None,
        model_version: str | None = None,
        provider: str | None = None,
        redaction_patterns: Sequence[str | re.Pattern] | None = None,
        sampling_parameters: Mapping[str, Any] | None = None,
        agent_factory: Callable[..., Any] | None = None,
        base_iri: str | None = None,
        project_iri: URIRef | None = None,
        telemetry: bool = False,
    ):
        if project is None and project_dir is not None:
            project = project_dir
        self.project = str(project) if project is not None else None
        self.model = model
        self.model_version = model_version
        self.provider = provider
        self.redactor = build_redactor(redaction_patterns)
        self.sampling_parameters = dict(sampling_parameters) if sampling_parameters else None
        self.agent_factory = agent_factory
        self.base_iri = base_iri
        self.project_iri = project_iri
        self.telemetry = telemetry
        self.project_dir: Path | None = None
        if self.project is not None:
            try:
                project_dir, config, _schema, _graph, _data = load_project(self.project)
            except Exception as exc:
                raise LLMError(str(exc)) from exc
            self.project_dir = project_dir
            self.base_iri = config["baseIri"]
            self.project_iri = URIRef(config["projectIri"])
        if self.base_iri is None:
            self.base_iri = "https://schema.example.org/projects/project#"
        if self.project_iri is None:
            self.project_iri = URIRef(self.base_iri + "project")

    def _import_agno(self):
        try:
            from agno.agent import Agent  # type: ignore

            return Agent
        except Exception as exc:
            raise LLMUnavailableError(
                "Agno is not available; install the optional 'llm' extra"
            ) from exc

    def _resolve_model(self):
        model = self.model
        if model is None:
            env_model = os.environ.get("SE_DESIGN_LLM_MODEL")
            if env_model and env_model.strip():
                model = env_model.strip()
            else:
                raise LLMUnavailableError(
                    "no LLM model configured; pass model=... or set SE_DESIGN_LLM_MODEL"
                )
        if isinstance(model, str) and not model.strip():
            raise LLMUnavailableError("no LLM model configured")
        return model

    def _model_identity(self, model_value: Any, run_result: Any = None) -> tuple[str, str | None, str | None]:
        provider = self.provider
        model_id = None
        version = self.model_version
        if isinstance(model_value, str):
            model_id = model_value
            for sep in (":", "/"):
                if sep in model_value:
                    left, right = model_value.split(sep, 1)
                    if left and right:
                        provider = provider or left
                        model_id = right
                    break
        else:
            model_id = (
                getattr(model_value, "id", None)
                or getattr(model_value, "model_id", None)
                or getattr(model_value, "name", None)
                or type(model_value).__name__
            )
            provider = provider or getattr(model_value, "provider", None)
            version = version or getattr(model_value, "version", None) or getattr(
                model_value, "model_version", None
            )
        if run_result is not None:
            run_model = getattr(run_result, "model", None)
            run_provider = getattr(run_result, "model_provider", None)
            if isinstance(run_model, str) and run_model:
                model_id = run_model
            if isinstance(run_provider, str) and run_provider:
                provider = run_provider
        return str(model_id or "unknown"), (str(provider) if provider else None), (
            str(version) if version else None
        )

    def _project_store(self) -> tuple[ProvenanceStore, Path | None]:
        path = self.project_dir / PROVENANCE_FILE if self.project_dir is not None else None
        try:
            store = ProvenanceStore.load(path) if path is not None else ProvenanceStore()
        except ProvenanceError as exc:
            raise LLMError(str(exc)) from exc
        return store, path

    def _make_agent(self, Agent, model_value, tools: list[dict]):
        callables = [tool["callable"] for tool in tools if tool["callable"] is not None]
        kwargs = {"model": model_value, "telemetry": self.telemetry}
        if callables:
            kwargs["tools"] = callables
        if self.agent_factory is not None:
            try:
                return self.agent_factory(
                    model=model_value,
                    tools=callables or None,
                    telemetry=self.telemetry,
                )
            except TypeError:
                return self.agent_factory(**kwargs)
        try:
            return Agent(**kwargs)
        except Exception as exc:
            raise LLMUnavailableError(f"cannot create Agno agent: {exc}") from exc

    def _prepare_prompt_internal(self, store, messages, tools):
        normalized_messages = _normalize_messages(messages)
        if not normalized_messages:
            raise LLMError("messages must contain at least one message")
        normalized_tools = _normalize_tools(tools)
        tool_spec_iris: dict[str, URIRef] = {}
        tool_spec_list: list[URIRef] = []
        for spec in normalized_tools:
            spec_iri = store.ensure_tool_spec(
                spec["name"],
                spec["description"],
                spec["inputSchema"],
                spec["outputSchema"],
            )
            tool_spec_iris[spec["name"]] = spec_iri
            tool_spec_list.append(spec_iri)
        agent_messages: list[dict] = []
        message_iris: list[URIRef] = []
        call_by_id: dict[str, URIRef] = {}
        for index, raw_message in enumerate(normalized_messages):
            role = str(raw_message.get("role", "user")).strip().lower()
            if role not in ("system", "user", "assistant", "tool"):
                raise LLMError(f"message {index}: unknown role {role!r}")
            content = raw_message.get("content")
            if content is None:
                content = raw_message.get("text")
            redacted_content, content_changed = _redact_value(content, self.redactor)
            text_content = None
            content_parts = None
            if isinstance(redacted_content, str):
                text_content = redacted_content
            elif redacted_content is not None:
                content_parts = redacted_content
            call_iris: list[URIRef] = []
            raw_calls = raw_message.get("tool_calls") or raw_message.get("toolCalls") or []
            for raw_call in raw_calls:
                if isinstance(raw_call, Mapping):
                    function = raw_call.get("function") if isinstance(raw_call.get("function"), Mapping) else {}
                    name = raw_call.get("name") or function.get("name") or raw_call.get("toolName")
                    arguments = raw_call.get("arguments", function.get("arguments", {}))
                    call_id = raw_call.get("id") or raw_call.get("call_id")
                else:
                    name = getattr(raw_call, "name", None) or getattr(raw_call, "tool_name", None)
                    arguments = getattr(raw_call, "arguments", None)
                    call_id = getattr(raw_call, "id", None)
                if not name:
                    continue
                args_redacted, args_changed = _redact_value(arguments, self.redactor)
                content_changed = content_changed or args_changed
                spec_iri = tool_spec_iris.get(str(name))
                if spec_iri is None:
                    spec_iri = store.ensure_tool_spec(str(name), "", {"type": "object", "properties": {}})
                    tool_spec_iris[str(name)] = spec_iri
                call_iri = store.ensure_tool_call(str(name), args_redacted, spec_iri)
                call_iris.append(call_iri)
                if call_id:
                    call_by_id[str(call_id)] = call_iri
            tool_result_iri = None
            tool_name = raw_message.get("name") or raw_message.get("tool_name") or raw_message.get("toolName")
            if role == "tool":
                call_id = raw_message.get("tool_call_id") or raw_message.get("toolCallId")
                call_iri = call_by_id.get(str(call_id)) if call_id is not None else None
                if call_iri is not None:
                    tool_result_iri = store.ensure_tool_result(
                        call_iri, redacted_content, bool(raw_message.get("is_error"))
                    )
            msg_iri = store.ensure_message(
                role,
                text=text_content,
                content_parts=content_parts,
                tool_calls=call_iris,
                tool_result=tool_result_iri,
                tool_name=str(tool_name) if tool_name else None,
                redacted=content_changed,
            )
            message_iris.append(msg_iri)
            agent_entry: dict[str, Any] = {"role": role, "content": redacted_content}
            if raw_message.get("tool_call_id") is not None:
                agent_entry["tool_call_id"] = raw_message.get("tool_call_id")
            if raw_message.get("name") is not None:
                agent_entry["name"] = raw_message.get("name")
            if raw_calls:
                agent_entry["tool_calls"] = raw_calls
            agent_messages.append(agent_entry)
        array_iri = store.ensure_message_array(message_iris)
        return agent_messages, array_iri, tool_spec_list, tool_spec_iris, call_by_id

    def _tool_specs_by_name(self, store: ProvenanceStore, tools: Sequence[Any] | None):
        normalized = _normalize_tools(tools)
        specs: dict[str, URIRef] = {}
        for spec in normalized:
            specs[spec["name"]] = store.ensure_tool_spec(
                spec["name"],
                spec["description"],
                spec["inputSchema"],
                spec["outputSchema"],
            )
        return normalized, specs

    def _record_run_base(
        self,
        store: ProvenanceStore,
        run_iri: URIRef,
        prompt_iri: URIRef,
        array_iri: URIRef,
        schema_iri: URIRef | None,
        agent_iri: URIRef,
        model_iri: URIRef,
        model_id: str,
        provider: str | None,
        model_version: str | None,
        started_at: str,
        ended_at: str,
    ) -> None:
        runs = store.graph("runs")
        runs.add((run_iri, RDF.type, LLM.GenerationRun))
        runs.add((run_iri, RDF.type, PROV.Activity))
        runs.add((run_iri, PROV.used, prompt_iri))
        runs.add((run_iri, LLM.usedPrompt, prompt_iri))
        runs.add((run_iri, LLM.usedMessageArray, array_iri))
        runs.add((run_iri, PROV.startedAtTime, Literal(started_at, datatype=XSD.dateTime)))
        runs.add((run_iri, PROV.endedAtTime, Literal(ended_at, datatype=XSD.dateTime)))
        runs.add((run_iri, PROV.wasAssociatedWith, agent_iri))
        runs.add((run_iri, LLM.usedModel, model_iri))
        if schema_iri is not None:
            runs.add((run_iri, LLM.usedOutputSchema, schema_iri))
        if model_version:
            runs.add((run_iri, LLM.modelVersion, _lit(model_version)))
        runs.add((agent_iri, RDF.type, URIRef(AGENT + "Agent")))
        runs.add((agent_iri, RDF.type, PROV.Agent))
        runs.add((agent_iri, CORE.name, _lit("se-design")))
        runs.add((model_iri, RDF.type, AI.Model))
        runs.add((model_iri, CORE.name, _lit(model_id)))
        if model_version:
            runs.add((model_iri, LLM.modelVersion, _lit(model_version)))
        if provider:
            provider_iri = URIRef(f"urn:se-design:model-provider:{slugify(provider)}")
            runs.add((model_iri, AI.providedBy, provider_iri))
            runs.add((provider_iri, RDF.type, AI.ModelProvider))
            runs.add((provider_iri, RDF.type, PROV.Agent))
            runs.add((provider_iri, CORE.name, _lit(provider)))

    def _record_usage(self, store: ProvenanceStore, run_iri: URIRef, run_result: Any, run_id: str) -> dict:
        metrics = getattr(run_result, "metrics", None)
        input_tokens = int(getattr(metrics, "input_tokens", 0) or 0) if metrics is not None else 0
        output_tokens = int(getattr(metrics, "output_tokens", 0) or 0) if metrics is not None else 0
        total_tokens = int(getattr(metrics, "total_tokens", 0) or 0) if metrics is not None else 0
        if total_tokens == 0 and (input_tokens or output_tokens):
            total_tokens = input_tokens + output_tokens
        usage = {
            "inputTokens": input_tokens,
            "outputTokens": output_tokens,
            "totalTokens": total_tokens,
        }
        usage_iri = URIRef(self.base_iri + "tokenusage-" + run_id)
        runs = store.graph("runs")
        runs.add((usage_iri, RDF.type, AI.TokenUsage))
        runs.add((usage_iri, CONTEXT.inputTokenCount, _lit(input_tokens)))
        runs.add((usage_iri, CONTEXT.outputTokenCount, _lit(output_tokens)))
        runs.add((usage_iri, CONTEXT.tokenCount, _lit(total_tokens)))
        runs.add((run_iri, AI.hasTokenUsage, usage_iri))
        return usage

    def _provider_metadata(self, run_result: Any) -> tuple[str | None, str | None]:
        finish_reason = None
        provider_request_id = None
        provider_data = getattr(run_result, "model_provider_data", None)
        if isinstance(provider_data, Mapping):
            finish_reason = provider_data.get("finish_reason") or provider_data.get("stop_reason")
            provider_request_id = (
                provider_data.get("request_id")
                or provider_data.get("id")
                or provider_data.get("provider_request_id")
            )
        messages = getattr(run_result, "messages", None) or []
        for message in reversed(messages):
            msg_data = getattr(message, "provider_data", None)
            if isinstance(msg_data, Mapping):
                if finish_reason is None:
                    finish_reason = msg_data.get("finish_reason") or msg_data.get("stop_reason")
                if provider_request_id is None:
                    provider_request_id = (
                        msg_data.get("request_id")
                        or msg_data.get("id")
                        or msg_data.get("provider_request_id")
                    )
            if finish_reason is not None and provider_request_id is not None:
                break
        return (
            str(finish_reason) if finish_reason is not None else None,
            str(provider_request_id) if provider_request_id is not None else None,
        )

    def _record_tool_activity(
        self,
        store: ProvenanceStore,
        run_result: Any,
        run_iri: URIRef,
        run_id: str,
        tool_specs: dict[str, URIRef],
        call_by_id: dict[str, URIRef],
        agent_iri: URIRef,
    ) -> None:
        messages = getattr(run_result, "messages", None) or []
        executions = getattr(run_result, "tools", None) or []
        execution_by_call = {}
        for execution in executions:
            call_id = getattr(execution, "tool_call_id", None)
            if call_id:
                execution_by_call[str(call_id)] = execution
        invocation_index = 0
        for message in messages:
            role = str(getattr(message, "role", "")).lower()
            raw_calls = getattr(message, "tool_calls", None) or []
            call_iris: list[URIRef] = []
            for raw_call in raw_calls:
                if isinstance(raw_call, Mapping):
                    function = raw_call.get("function") if isinstance(raw_call.get("function"), Mapping) else {}
                    name = raw_call.get("name") or function.get("name") or raw_call.get("toolName")
                    arguments = raw_call.get("arguments", function.get("arguments", {}))
                    call_id = raw_call.get("id") or raw_call.get("call_id")
                else:
                    name = getattr(raw_call, "name", None) or getattr(raw_call, "tool_name", None)
                    arguments = getattr(raw_call, "arguments", None)
                    call_id = getattr(raw_call, "id", None)
                if not name:
                    continue
                arg_redacted, arg_changed = _redact_value(arguments, self.redactor)
                spec_iri = tool_specs.get(str(name))
                if spec_iri is None:
                    spec_iri = store.ensure_tool_spec(str(name), "", {"type": "object", "properties": {}})
                    tool_specs[str(name)] = spec_iri
                call_iri = store.ensure_tool_call(str(name), arg_redacted, spec_iri)
                call_iris.append(call_iri)
                if call_id:
                    call_by_id[str(call_id)] = call_iri
                execution = execution_by_call.get(str(call_id)) if call_id else None
                is_error = bool(getattr(execution, "tool_call_error", False)) if execution else False
                if execution is not None:
                    result_value = getattr(execution, "result", None)
                else:
                    result_value = None
                result_redacted, _ = _redact_value(result_value, self.redactor)
                if execution is not None or call_id:
                    result_iri = store.ensure_tool_result(call_iri, result_redacted, is_error)
                    invocation_index += 1
                    invocation_iri = URIRef(self.base_iri + f"toolinvocation-{run_id}-{invocation_index}")
                    runs = store.graph("runs")
                    runs.add((invocation_iri, RDF.type, LLM.ToolInvocation))
                    runs.add((invocation_iri, RDF.type, PROV.Activity))
                    runs.add((invocation_iri, LLM.invokesCall, call_iri))
                    runs.add((invocation_iri, LLM.producedToolResult, result_iri))
                    runs.add((invocation_iri, PROV.wasAssociatedWith, agent_iri))
                    runs.add((invocation_iri, PROV.wasInformedBy, run_iri))
                    if call_id:
                        runs.add((invocation_iri, LLM.providerCallId, _lit(str(call_id))))
            if role == "assistant" and call_iris:
                store.ensure_message(
                    "assistant",
                    text=None,
                    tool_calls=call_iris,
                    generated_by=run_iri,
                )
            if role == "tool":
                call_id = getattr(message, "tool_call_id", None)
                content = getattr(message, "content", None)
                tool_name = getattr(message, "tool_name", None) or getattr(message, "name", None)
                call_iri = call_by_id.get(str(call_id)) if call_id is not None else None
                result_iri = None
                if call_iri is not None:
                    execution = execution_by_call.get(str(call_id)) if call_id else None
                    if execution is not None:
                        result_value = getattr(execution, "result", None)
                        is_error = bool(getattr(execution, "tool_call_error", False))
                    else:
                        result_value = content
                        is_error = False
                    result_redacted, _ = _redact_value(result_value, self.redactor)
                    result_iri = store.ensure_tool_result(call_iri, result_redacted, is_error)
                content_redacted, _ = _redact_value(content, self.redactor)
                store.ensure_message(
                    "tool",
                    text=content_redacted if isinstance(content_redacted, str) else None,
                    content_parts=content_redacted if not isinstance(content_redacted, str) and content_redacted is not None else None,
                    tool_result=result_iri,
                    tool_name=str(tool_name) if tool_name else None,
                    generated_by=run_iri,
                )

    def _save_store(self, store: ProvenanceStore, path: Path | None) -> str | None:
        if path is None:
            return None
        try:
            store.validate()
            store.save(path)
        except (ProvenanceError, OSError) as exc:
            raise LLMError(str(exc)) from exc
        return str(path)

    def generate_text(
        self,
        messages: Any = None,
        *,
        prompt: Any = None,
        tools: Sequence[Any] | None = None,
        media_type: str = "text/markdown",
        run_id: str | None = None,
        now: datetime | str | None = None,
        write: bool = True,
        output_for: str | None = None,
        derived_from: Sequence[str] | None = None,
    ) -> GenerationResult:
        if messages is None:
            messages = prompt
        Agent = self._import_agno()
        model_value = self._resolve_model()
        store, provenance_path = self._project_store()
        agent_messages, array_iri, tool_spec_list, tool_spec_iris, call_by_id = self._prepare_prompt_internal(
            store, messages, tools
        )
        prompt_iri = store.ensure_prompt_input(array_iri, tool_spec_list)
        run_id_value = run_id or new_ulid()
        run_iri = URIRef(self.base_iri + run_id_value)
        agent_iri = URIRef(self.base_iri + "llm-agent")
        started_at = _to_utc(now) or _utc_now()
        agent = self._make_agent(Agent, model_value, _normalize_tools(tools))
        try:
            run_result = agent.run(agent_messages)
            status_error = _run_status_error(run_result)
            if status_error is not None:
                raise RuntimeError(status_error)
        except Exception as exc:
            ended_at = _to_utc(now) or _utc_now()
            model_id, provider, version = self._model_identity(model_value)
            model_iri = URIRef(self.base_iri + "model-" + slugify(f"{provider or 'unknown'}-{model_id}"))
            self._record_run_base(
                store, run_iri, prompt_iri, array_iri, None, agent_iri, model_iri,
                model_id, provider, version, started_at, ended_at,
            )
            store.add("runs", (run_iri, LLM.finishReason, _lit("error")))
            store.add("runs", (run_iri, CORE.description, _text_lit(redact_text(str(exc), None))))
            self._save_store(store, provenance_path if write else None)
            raise LLMError(redact_text(str(exc), None)) from exc
        ended_at = _to_utc(now) or _utc_now()
        model_id, provider, version = self._model_identity(model_value, run_result)
        model_iri = URIRef(self.base_iri + "model-" + slugify(f"{provider or 'unknown'}-{model_id}"))
        self._record_run_base(
            store, run_iri, prompt_iri, array_iri, None, agent_iri, model_iri,
            model_id, provider, version, started_at, ended_at,
        )
        raw_content = getattr(run_result, "content", "")
        raw_text = raw_content if isinstance(raw_content, str) else ("" if raw_content is None else str(raw_content))
        finish_reason, request_id = self._provider_metadata(run_result)
        if finish_reason:
            store.add("runs", (run_iri, LLM.finishReason, _lit(finish_reason)))
        if request_id:
            store.add("runs", (run_iri, LLM.providerRequestId, _lit(request_id)))
        if finish_reason in ("length", "max_tokens"):
            store.add(
                "runs",
                (run_iri, CORE.description, _text_lit("model output was truncated")),
            )
            self._save_store(store, provenance_path if write else None)
            raise LLMError("model output was truncated")
        if not raw_text.strip():
            store.add("runs", (run_iri, LLM.finishReason, _lit("empty")))
            store.add(
                "runs",
                (run_iri, CORE.description, _text_lit("model returned empty text")),
            )
            self._save_store(store, provenance_path if write else None)
            raise LLMError("model returned empty text")
        redacted_text, was_redacted = self.redactor(raw_text)
        output_iri = store.ensure_text_output(
            redacted_text, media_type, run_iri, prompt_iri, agent_iri, redacted=was_redacted
        )
        store.add("runs", (run_iri, PROV.generated, output_iri))
        store.add("runs", (run_iri, LLM.producedOutput, output_iri))
        if output_for:
            store.add("outputs", (output_iri, LLM.generatedOutputFor, URIRef(output_for)))
        for source in derived_from or ():
            store.add("outputs", (output_iri, PROV.wasDerivedFrom, URIRef(source)))
        usage = self._record_usage(store, run_iri, run_result, run_id_value)
        self._record_tool_activity(
            store, run_result, run_iri, run_id_value, tool_spec_iris, call_by_id, agent_iri
        )
        saved = self._save_store(store, provenance_path if write else None)
        return GenerationResult(
            run_id=run_id_value,
            run_iri=str(run_iri),
            prompt_input_iri=str(prompt_iri),
            message_array_iri=str(array_iri),
            output_iri=str(output_iri),
            output=redacted_text,
            raw_text=redacted_text,
            status="succeeded",
            usage=usage,
            model=model_id,
            model_provider=provider,
            model_version=version,
            finish_reason=finish_reason,
            provider_request_id=request_id,
            redacted=was_redacted,
            provenance_file=saved,
            store=store,
        )

    def extract_structured(
        self,
        messages: Any = None,
        output_schema: Any = None,
        *,
        prompt: Any = None,
        tools: Sequence[Any] | None = None,
        schema_version: str | None = None,
        run_id: str | None = None,
        now: datetime | str | None = None,
        write: bool = True,
        derived_from: Sequence[str] | None = None,
    ) -> GenerationResult:
        if messages is None:
            messages = prompt
        if output_schema is None:
            raise LLMError("extract_structured needs an output_schema Pydantic model")
        if hasattr(output_schema, "model_json_schema"):
            try:
                json_schema = output_schema.model_json_schema()
            except Exception as exc:
                raise LLMError(f"cannot build JSON schema for output_schema: {exc}") from exc
        elif hasattr(output_schema, "schema"):
            json_schema = output_schema.schema()
        else:
            raise LLMError("output_schema must be a Pydantic model class")
        schema_name = getattr(output_schema, "__name__", type(output_schema).__name__)
        version = (
            schema_version
            or getattr(output_schema, "__se_schema_version__", None)
            or getattr(output_schema, "schema_version", None)
            or "1"
        )
        Agent = self._import_agno()
        model_value = self._resolve_model()
        store, provenance_path = self._project_store()
        schema_iri = store.ensure_structured_schema(schema_name, str(version), json_schema)
        agent_messages, array_iri, tool_spec_list, tool_spec_iris, call_by_id = self._prepare_prompt_internal(
            store, messages, tools
        )
        prompt_iri = store.ensure_prompt_input(array_iri, tool_spec_list, schema_iri)
        run_id_value = run_id or new_ulid()
        run_iri = URIRef(self.base_iri + run_id_value)
        agent_iri = URIRef(self.base_iri + "llm-agent")
        started_at = _to_utc(now) or _utc_now()
        agent = self._make_agent(Agent, model_value, _normalize_tools(tools))
        try:
            run_result = agent.run(agent_messages, output_schema=output_schema)
            status_error = _run_status_error(run_result)
            if status_error is not None:
                raise RuntimeError(status_error)
        except Exception as exc:
            ended_at = _to_utc(now) or _utc_now()
            model_id, provider, version_value = self._model_identity(model_value)
            model_iri = URIRef(self.base_iri + "model-" + slugify(f"{provider or 'unknown'}-{model_id}"))
            self._record_run_base(
                store, run_iri, prompt_iri, array_iri, schema_iri, agent_iri, model_iri,
                model_id, provider, version_value, started_at, ended_at,
            )
            summary = redact_text(str(exc), None)
            is_validation = "validation" in type(exc).__name__.lower() or "ValidationError" in type(exc).__name__
            if not is_validation:
                # Try to distinguish schema parse failures from provider failures.
                text = str(exc).lower()
                is_validation = "validation" in text or "output_schema" in text or "expected" in text
            finish = "validation_failed" if is_validation else "error"
            store.add("runs", (run_iri, LLM.finishReason, _lit(finish)))
            store.add("runs", (run_iri, CORE.description, _text_lit(summary)))
            if is_validation:
                invalid_iri = store.ensure_structured_output(
                    {"error": summary},
                    schema_iri,
                    run_iri,
                    prompt_iri,
                    agent_iri,
                    validation_status="invalid",
                    redacted=True,
                )
                store.add("runs", (run_iri, PROV.generated, invalid_iri))
                store.add("runs", (run_iri, LLM.producedOutput, invalid_iri))
            self._save_store(store, provenance_path if write else None)
            if is_validation:
                raise LLMValidationError(summary) from exc
            raise LLMError(summary) from exc

        ended_at = _to_utc(now) or _utc_now()
        model_id, provider, version_value = self._model_identity(model_value, run_result)
        model_iri = URIRef(self.base_iri + "model-" + slugify(f"{provider or 'unknown'}-{model_id}"))
        self._record_run_base(
            store, run_iri, prompt_iri, array_iri, schema_iri, agent_iri, model_iri,
            model_id, provider, version_value, started_at, ended_at,
        )
        raw_content = getattr(run_result, "content", None)
        raw_text = raw_content if isinstance(raw_content, str) else ""
        finish_reason, request_id = self._provider_metadata(run_result)
        if finish_reason in ("length", "max_tokens"):
            store.add("runs", (run_iri, LLM.finishReason, _lit(finish_reason)))
            if request_id:
                store.add("runs", (run_iri, LLM.providerRequestId, _lit(request_id)))
            store.add(
                "runs",
                (run_iri, CORE.description, _text_lit("model output was truncated")),
            )
            self._save_store(store, provenance_path if write else None)
            raise LLMError("model output was truncated")
        parsed_value = raw_content
        validation_error = None
        if not isinstance(parsed_value, output_schema):
            try:
                if isinstance(parsed_value, Mapping):
                    parsed_value = output_schema.model_validate(parsed_value)  # type: ignore[attr-defined]
                elif isinstance(parsed_value, str):
                    parsed_value = output_schema.model_validate_json(parsed_value)  # type: ignore[attr-defined]
                else:
                    parsed_value = output_schema.model_validate(parsed_value)  # type: ignore[attr-defined]
            except Exception as exc:
                validation_error = redact_text(str(exc), None)
        if validation_error is None and not isinstance(parsed_value, output_schema):
            validation_error = "structured response did not match output_schema"
        if validation_error is not None:
            store.add("runs", (run_iri, LLM.finishReason, _lit("validation_failed")))
            store.add("runs", (run_iri, CORE.description, _text_lit(validation_error)))
            invalid_iri = store.ensure_structured_output(
                {"error": validation_error},
                schema_iri,
                run_iri,
                prompt_iri,
                agent_iri,
                validation_status="invalid",
                redacted=True,
            )
            store.add("runs", (run_iri, PROV.generated, invalid_iri))
            store.add("runs", (run_iri, LLM.producedOutput, invalid_iri))
            self._save_store(store, provenance_path if write else None)
            raise LLMValidationError(validation_error)

        try:
            if hasattr(parsed_value, "model_dump"):
                result_value = parsed_value.model_dump(mode="json")
            else:
                result_value = json.loads(canonical_json(parsed_value))
        except Exception as exc:
            raise LLMError(f"cannot serialize structured output: {exc}") from exc
        redacted_result, was_redacted = _redact_value(result_value, self.redactor)
        output_iri = store.ensure_structured_output(
            redacted_result,
            schema_iri,
            run_iri,
            prompt_iri,
            agent_iri,
            validation_status="valid",
            redacted=was_redacted,
        )
        store.add("runs", (run_iri, PROV.generated, output_iri))
        store.add("runs", (run_iri, LLM.producedOutput, output_iri))
        for source in derived_from or ():
            store.add("outputs", (output_iri, PROV.wasDerivedFrom, URIRef(source)))
        if was_redacted and hasattr(output_schema, "model_validate"):
            try:
                returned_value = output_schema.model_validate(redacted_result)
            except Exception:
                returned_value = redacted_result
        else:
            returned_value = parsed_value
        usage = self._record_usage(store, run_iri, run_result, run_id_value)
        finish_reason, request_id = self._provider_metadata(run_result)
        if finish_reason:
            store.add("runs", (run_iri, LLM.finishReason, _lit(finish_reason)))
        if request_id:
            store.add("runs", (run_iri, LLM.providerRequestId, _lit(request_id)))
        self._record_tool_activity(
            store, run_result, run_iri, run_id_value, tool_spec_iris, call_by_id, agent_iri
        )
        saved = self._save_store(store, provenance_path if write else None)
        return GenerationResult(
            run_id=run_id_value,
            run_iri=str(run_iri),
            prompt_input_iri=str(prompt_iri),
            message_array_iri=str(array_iri),
            output_iri=str(output_iri),
            output=returned_value,
            raw_text=raw_text,
            parsed=parsed_value,
            structured_output_iri=str(output_iri),
            status="succeeded",
            usage=usage,
            model=model_id,
            model_provider=provider,
            model_version=version_value,
            finish_reason=finish_reason,
            provider_request_id=request_id,
            redacted=was_redacted,
            provenance_file=saved,
            store=store,
        )


def generate_text(
    messages: Any = None,
    *,
    project: str | Path | None = None,
    project_dir: str | Path | None = None,
    prompt: Any = None,
    model: Any = None,
    tools: Sequence[Any] | None = None,
    media_type: str = "text/markdown",
    redaction_patterns: Sequence[str | re.Pattern] | None = None,
    sampling_parameters: Mapping[str, Any] | None = None,
    model_version: str | None = None,
    provider: str | None = None,
    run_id: str | None = None,
    now: datetime | str | None = None,
    write: bool = True,
    output_for: str | None = None,
    derived_from: Sequence[str] | None = None,
    agent_factory: Callable[..., Any] | None = None,
    base_iri: str | None = None,
    project_iri: URIRef | None = None,
    **kwargs,
) -> GenerationResult:
    if kwargs:
        # Allow harmless caller metadata without passing it to the model.
        unknown = set(kwargs) - {"agent", "timestamp", "max_turns", "timeout", "metadata"}
        if unknown:
            raise LLMError(f"unsupported generate_text arguments: {', '.join(sorted(unknown))}")
    adapter = AgnoAdapter(
        project,
        project_dir=project_dir,
        model=model,
        model_version=model_version,
        provider=provider,
        redaction_patterns=redaction_patterns,
        sampling_parameters=sampling_parameters,
        agent_factory=agent_factory,
        base_iri=base_iri,
        project_iri=project_iri,
    )
    return adapter.generate_text(
        messages,
        prompt=prompt,
        tools=tools,
        media_type=media_type,
        run_id=run_id,
        now=now or kwargs.get("timestamp"),
        write=write,
        output_for=output_for,
        derived_from=derived_from,
    )


def extract_structured(
    messages: Any = None,
    output_schema: Any = None,
    *,
    project: str | Path | None = None,
    project_dir: str | Path | None = None,
    prompt: Any = None,
    model: Any = None,
    tools: Sequence[Any] | None = None,
    schema_version: str | None = None,
    redaction_patterns: Sequence[str | re.Pattern] | None = None,
    sampling_parameters: Mapping[str, Any] | None = None,
    model_version: str | None = None,
    provider: str | None = None,
    run_id: str | None = None,
    now: datetime | str | None = None,
    write: bool = True,
    derived_from: Sequence[str] | None = None,
    agent_factory: Callable[..., Any] | None = None,
    base_iri: str | None = None,
    project_iri: URIRef | None = None,
    **kwargs,
) -> GenerationResult:
    if kwargs:
        unknown = set(kwargs) - {"agent", "timestamp", "max_turns", "timeout", "metadata"}
        if unknown:
            raise LLMError(f"unsupported extract_structured arguments: {', '.join(sorted(unknown))}")
    adapter = AgnoAdapter(
        project,
        project_dir=project_dir,
        model=model,
        model_version=model_version,
        provider=provider,
        redaction_patterns=redaction_patterns,
        sampling_parameters=sampling_parameters,
        agent_factory=agent_factory,
        base_iri=base_iri,
        project_iri=project_iri,
    )
    return adapter.extract_structured(
        messages,
        output_schema,
        prompt=prompt,
        tools=tools,
        schema_version=schema_version,
        run_id=run_id,
        now=now or kwargs.get("timestamp"),
        write=write,
        derived_from=derived_from,
    )
