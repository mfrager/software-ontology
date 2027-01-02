import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

try:
    from agno.models.base import Model as AgnoModel
    from agno.models.response import ModelResponse
    HAS_AGNO = True
except Exception:  # pragma: no cover - optional dependency
    AgnoModel = object
    ModelResponse = None
    HAS_AGNO = False

from pydantic import BaseModel
from rdflib import Namespace, RDF, URIRef

from se_design.cli import main
from se_design.llm.agno_adapter import extract_structured, generate_text
from se_design.llm.errors import LLMUnavailableError, LLMValidationError
from se_design.llm.provenance import LLM, PROV, ProvenanceStore

BASE = Namespace("https://schema.example.org/se/")


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


if HAS_AGNO:
    class StubModel(AgnoModel):
        def __init__(self, replies):
            super().__init__(id="stub-model", name="Stub", provider="test")
            object.__setattr__(self, "replies", list(replies))
            object.__setattr__(self, "calls", [])

        def invoke(self, messages, assistant_message, **kwargs):
            self.calls.append((messages, assistant_message, kwargs))
            reply = self.replies.pop(0) if self.replies else {"content": "done"}
            return ModelResponse(**reply)

        def ainvoke(self, *args, **kwargs):
            raise NotImplementedError

        def invoke_stream(self, *args, **kwargs):
            raise NotImplementedError

        def ainvoke_stream(self, *args, **kwargs):
            raise NotImplementedError

        def _parse_provider_response(self, response, **kwargs):
            return response

        def _parse_provider_response_delta(self, response):
            return response


class FakeAgent:
    def __init__(self, content, **kwargs):
        self.content = content
        self.kwargs = kwargs
        self.run_calls = []

    def run(self, messages, **kwargs):
        self.run_calls.append((messages, kwargs))
        return SimpleNamespace(
            content=self.content,
            metrics=SimpleNamespace(input_tokens=3, output_tokens=4, total_tokens=7),
            messages=[],
            tools=[],
            model="fake-model",
            model_provider="fake-provider",
            model_provider_data={"finish_reason": "stop", "request_id": "req-fake"},
        )


class RawOut(BaseModel):
    title: str
    count: int


@unittest.skipUnless(HAS_AGNO, "Agno optional extra is not installed")
class AgnoAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Adapter Test")
        self.assertEqual(code, 0, err)

    def test_generate_text_records_chain_and_reuses_nodes(self):
        model = StubModel([
            {"content": "Generated markdown", "provider_data": {"request_id": "req-1", "finish_reason": "stop"}},
            {"content": "Generated markdown", "provider_data": {"request_id": "req-2", "finish_reason": "stop"}},
        ])
        messages = [
            {"role": "system", "content": "You are an analyst."},
            {"role": "user", "content": "Analyze this."},
        ]
        first = generate_text(messages, project=self.project, model=model)
        second = generate_text(messages, project=self.project, model=model)
        self.assertEqual(first.output, "Generated markdown")
        self.assertEqual(first.finish_reason, "stop")
        self.assertEqual(first.provider_request_id, "req-1")
        self.assertEqual(first.model, "stub-model")
        self.assertEqual(first.usage, {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0})
        self.assertEqual(first.prompt_input_iri, second.prompt_input_iri)
        self.assertEqual(first.message_array_iri, second.message_array_iri)
        self.assertEqual(first.output_iri, second.output_iri)
        self.assertNotEqual(first.run_iri, second.run_iri)
        self.assertEqual(len(model.calls), 2)

        store = ProvenanceStore.load(self.project / "provenance.ttl")
        prompts = store.graph("prompts")
        runs = store.graph("runs")
        outputs = store.graph("outputs")
        run_iri = URIRef(first.run_iri)
        prompt_iri = URIRef(first.prompt_input_iri)
        array_iri = URIRef(first.message_array_iri)
        output_iri = URIRef(first.output_iri)
        self.assertIn((run_iri, LLM.usedPrompt, prompt_iri), runs)
        self.assertIn((run_iri, LLM.usedMessageArray, array_iri), runs)
        self.assertIn((prompt_iri, LLM.usedMessageArray, array_iri), prompts)
        self.assertIn((output_iri, PROV.wasGeneratedBy, run_iri), outputs)
        self.assertIn((output_iri, PROV.wasDerivedFrom, prompt_iri), outputs)
        model_iri = next(runs.objects(run_iri, LLM.usedModel))
        self.assertIn((model_iri, RDF.type, URIRef("https://schema.example.org/se/ai#Model")), runs)
        self.assertTrue(
            any(
                str(value) == "stub-model"
                for value in runs.objects(model_iri, URIRef("https://schema.example.org/se/core#name"))
            )
        )
        # Equal messages and arrays are reused across repeated prompts.
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.MessageArray))), 1)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.Message))), 2)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.PromptInput))), 1)
        self.assertEqual(len(list(runs.subjects(RDF.type, LLM.GenerationRun))), 2)
        self.assertEqual(len(list(outputs.subjects(RDF.type, LLM.TextOutput))), 1)
        store.validate()

        code, trace_out, err = run_cli(
            "llm", "trace", "--project", str(self.project),
            "--resource", first.output_iri, "--json",
        )
        self.assertEqual(code, 0, err)
        trace = json.loads(trace_out)
        self.assertEqual(trace["output"]["run"], first.run_iri)
        self.assertEqual(trace["output"]["generationRun"]["promptInput"], first.prompt_input_iri)

    def test_text_call_never_passes_output_schema(self):
        fake = FakeAgent("plain text")

        def factory(**kwargs):
            return fake

        generate_text("hello", project=self.project, model="fake", agent_factory=factory)
        self.assertEqual(len(fake.run_calls), 1)
        _messages, run_kwargs = fake.run_calls[0]
        self.assertNotIn("output_schema", run_kwargs)

    def test_extract_structured_passes_output_schema_and_validates(self):
        fake = FakeAgent({"title": "T", "count": 2})

        def factory(**kwargs):
            return fake

        result = extract_structured(
            "extract data",
            RawOut,
            project=self.project,
            model="fake",
            agent_factory=factory,
        )
        self.assertIsInstance(result.output, RawOut)
        self.assertEqual(result.output.title, "T")
        _messages, run_kwargs = fake.run_calls[0]
        self.assertIs(run_kwargs.get("output_schema"), RawOut)
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        prompts = store.graph("prompts")
        outputs = store.graph("outputs")
        runs = store.graph("runs")
        schema_iris = list(prompts.subjects(RDF.type, LLM.StructuredOutputSchema))
        self.assertEqual(len(schema_iris), 1)
        schema_iri = schema_iris[0]
        self.assertTrue(any(str(o) == "RawOut" for o in prompts.objects(schema_iri, LLM.schemaName)))
        result_iri = URIRef(result.output_iri)
        self.assertIn((result_iri, RDF.type, LLM.StructuredOutputResult), outputs)
        values = {str(o) for o in outputs.objects(result_iri, LLM.validationStatus)}
        self.assertIn("valid", values)
        self.assertIn((result_iri, LLM.usedSchema, schema_iri), outputs)
        prompt_iri = URIRef(result.prompt_input_iri)
        self.assertIn((prompt_iri, LLM.usedOutputSchema, schema_iri), prompts)
        run_iri = URIRef(result.run_iri)
        self.assertIn((run_iri, LLM.usedOutputSchema, schema_iri), runs)
        store.validate()

    def test_tool_calls_are_captured(self):
        recorded = []

        def add(a: int, b: int) -> int:
            """Add two numbers."""
            recorded.append((a, b))
            return a + b

        model = StubModel([
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "add", "arguments": json.dumps({"a": 1, "b": 2})},
                    }
                ],
            },
            {
                "content": "The sum is 3.",
                "provider_data": {"request_id": "req-tools", "finish_reason": "stop"},
            },
        ])
        result = generate_text(
            [{"role": "user", "content": "Add 1 and 2."}],
            project=self.project,
            model=model,
            tools=[add],
        )
        self.assertEqual(recorded, [(1, 2)])
        self.assertEqual(result.output, "The sum is 3.")
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        prompts = store.graph("prompts")
        runs = store.graph("runs")
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.ToolSpec))), 1)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.ToolCall))), 1)
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.ToolResult))), 1)
        self.assertEqual(len(list(runs.subjects(RDF.type, LLM.ToolInvocation))), 1)
        call = next(prompts.subjects(RDF.type, LLM.ToolCall))
        result_node = next(prompts.subjects(RDF.type, LLM.ToolResult))
        self.assertTrue(any(str(o) == "add" for o in prompts.objects(call, LLM.toolName)))
        self.assertIn((result_node, LLM.resultOfCall, call), prompts)
        self.assertTrue(any(str(json.loads(str(o))) == "3" for o in prompts.objects(result_node, LLM.resultJson)))
        invocation = next(runs.subjects(RDF.type, LLM.ToolInvocation))
        self.assertIn((invocation, LLM.invokesCall, call), runs)
        self.assertIn((invocation, LLM.producedToolResult, result_node), runs)
        self.assertTrue(any(str(o) == "call_1" for o in runs.objects(invocation, LLM.providerCallId)))
        # Assistant tool call and tool messages are recorded.
        self.assertEqual(len(list(prompts.subjects(RDF.type, LLM.Message))), 3)
        store.validate()

    def test_validation_failure_records_failed_run_and_keeps_project_unchanged(self):
        code, _out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        design_dir = self.project / "design"
        design_before = {
            path.relative_to(design_dir): path.read_bytes()
            for path in design_dir.rglob("*")
            if path.is_file()
        }
        instances_before = (self.project / "instances.ttl").read_bytes()
        model = StubModel([
            {"content": '{"title": "Missing count"}', "provider_data": {"request_id": "req-bad"}}
        ])
        with self.assertRaises(LLMValidationError):
            extract_structured(
                "extract",
                RawOut,
                project=self.project,
                model=model,
            )
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        design_after = {
            path.relative_to(design_dir): path.read_bytes()
            for path in design_dir.rglob("*")
            if path.is_file()
        }
        self.assertEqual(design_after, design_before)
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        runs = store.graph("runs")
        outputs = store.graph("outputs")
        failed_runs = list(runs.subjects(RDF.type, LLM.GenerationRun))
        self.assertEqual(len(failed_runs), 1)
        self.assertIn("validation_failed", {str(o) for o in runs.objects(failed_runs[0], LLM.finishReason)})
        invalid_results = list(outputs.subjects(RDF.type, LLM.StructuredOutputResult))
        self.assertEqual(len(invalid_results), 1)
        self.assertIn("invalid", {str(o) for o in outputs.objects(invalid_results[0], LLM.validationStatus)})

    def test_missing_model_returns_error_without_data_change(self):
        instances_before = (self.project / "instances.ttl").read_bytes()
        provenance_before = (self.project / "provenance.ttl").exists()
        with self.assertRaises(LLMUnavailableError):
            generate_text("hello", project=self.project, model=None)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        self.assertEqual((self.project / "provenance.ttl").exists(), provenance_before)

    def test_secrets_are_redacted_before_storage(self):
        secret = "sk-abcdefghijklmnopqrstuvwxyz123456"
        model = StubModel([
            {"content": f"Your key {secret} is visible.", "provider_data": {"request_id": "req-redact"}}
        ])
        result = generate_text(
            f"Use this key: {secret}",
            project=self.project,
            model=model,
        )
        self.assertTrue(result.redacted)
        self.assertNotIn(secret, result.output)
        text = (self.project / "provenance.ttl").read_text(encoding="utf-8")
        self.assertNotIn(secret, text)
        self.assertIn("[REDACTED]", text)
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        prompts = store.graph("prompts")
        outputs = store.graph("outputs")
        self.assertTrue(
            any("[REDACTED]" in str(value) for value in prompts.objects(None, LLM.text))
        )
        self.assertTrue(any(
            any(str(value).lower() == "true" for value in prompts.objects(message, LLM.redacted))
            for message in prompts.subjects(RDF.type, LLM.Message)
        ))
        self.assertTrue(any(
            any(str(value).lower() == "true" for value in outputs.objects(output, LLM.redacted))
            for output in outputs.subjects(RDF.type, LLM.TextOutput)
        ))
        store.validate()


if __name__ == "__main__":
    unittest.main()
