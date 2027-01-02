"""Failure paths for LLM text and structured calls, plus a local OpenAI server."""

import contextlib
import io
import json
import socket
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from pydantic import BaseModel
from rdflib import RDF, URIRef

from se_design.cli import main
from se_design.llm import agno_adapter
from se_design.llm.errors import LLMError, LLMValidationError
from se_design.llm.provenance import LLM, ProvenanceStore
from se_design.planning.operations import decode_plan, generate_plan

VALID_PLAN = """# Generated Plan

## Phase: Discovery

### Section: Requirements

#### Step: Collect inputs
- **Description:** Capture statements.
"""


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class FakeAgent:
    def __init__(self, content=None, *, exc=None, finish_reason="stop"):
        self.content = content
        self.exc = exc
        self.finish_reason = finish_reason

    def run(self, messages, **kwargs):
        if self.exc is not None:
            raise self.exc
        return SimpleNamespace(
            content=self.content,
            metrics=SimpleNamespace(input_tokens=3, output_tokens=4, total_tokens=7),
            messages=[],
            tools=[],
            model="fake-model",
            model_provider="fake-provider",
            model_provider_data={
                "finish_reason": self.finish_reason,
                "request_id": "req-fake",
            },
        )


class RawOut(BaseModel):
    title: str
    count: int


def patch_agent(agent):
    real = agno_adapter.AgnoAdapter

    def patched(project=None, **kwargs):
        kwargs["model"] = "fake"
        kwargs["agent_factory"] = lambda **agent_kwargs: agent
        return real(project, **kwargs)

    return mock.patch.object(agno_adapter, "AgnoAdapter", patched)


class LocalOpenAIServer:
    """Minimal local OpenAI-compatible chat completions server."""

    def __init__(self):
        self.mode = "ok"
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("content-length", "0"))
                body = self.rfile.read(length)
                outer.requests.append((self.path, body))
                if outer.mode == "sleep":
                    time.sleep(2)
                if outer.mode == "500":
                    payload = {
                        "error": {
                            "message": "simulated server failure",
                            "type": "server_error",
                            "code": "server_error",
                        }
                    }
                    self._send(500, payload)
                    return
                finish = "length" if outer.mode == "length" else "stop"
                content = "" if outer.mode == "empty" else VALID_PLAN
                payload = {
                    "id": "chatcmpl-local",
                    "object": "chat.completion",
                    "created": 0,
                    "model": "local-model",
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": content},
                            "finish_reason": finish,
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 2,
                        "completion_tokens": 3,
                        "total_tokens": 5,
                    },
                }
                self._send(200, payload)

            def _send(self, status, payload):
                data = json.dumps(payload).encode("utf-8")
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.port}/v1"


class LLMFailurePathTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Failure Project")
        self.assertEqual(code, 0, err)

    def store(self):
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        store.validate()
        return store

    def test_text_call_errors_record_failure_and_write_no_output(self):
        instances_before = (self.project / "instances.ttl").read_bytes()
        errors = [
            ("timeout.md", TimeoutError("request timed out"), "timed out"),
            ("connection.md", ConnectionError("connection refused"), "refused"),
            ("server.md", RuntimeError("Error code: 500 - server error"), "500"),
        ]
        for filename, exc, text in errors:
            with self.subTest(filename=filename):
                agent = FakeAgent(exc=exc)
                with patch_agent(agent):
                    with self.assertRaises(LLMError) as caught:
                        generate_plan(
                            str(self.project), goal="Plan work", title="Generated Plan",
                            output=filename, now="2027-01-01T00:00:00Z",
                        )
                self.assertIn(text, str(caught.exception))
                self.assertFalse((self.project / "llm" / "plans" / filename).exists())
                self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        store = self.store()
        runs = store.graph("runs")
        run_iris = list(runs.subjects(RDF.type, LLM.GenerationRun))
        self.assertEqual(len(run_iris), 3)
        for run_iri in run_iris:
            finish = {str(value) for value in runs.objects(run_iri, LLM.finishReason)}
            self.assertIn("error", finish)
            descriptions = {str(value) for value in runs.objects(run_iri, URIRef("https://schema.example.org/se/core#description"))}
            self.assertTrue(descriptions)

    def test_empty_and_truncated_text_outputs_are_rejected(self):
        instances_before = (self.project / "instances.ttl").read_bytes()
        cases = [
            (FakeAgent("  \n\t"), "empty.md", "model returned empty text", "empty"),
            (FakeAgent(VALID_PLAN, finish_reason="length"), "truncated.md", "truncated", "length"),
        ]
        for agent, filename, message, finish in cases:
            with self.subTest(filename=filename):
                with patch_agent(agent):
                    with self.assertRaises(LLMError) as caught:
                        generate_plan(
                            str(self.project), goal="Plan work", title="Generated Plan",
                            output=filename, now="2027-01-01T00:00:00Z",
                        )
                self.assertIn(message, str(caught.exception))
                self.assertFalse((self.project / "llm" / "plans" / filename).exists())
                self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        store = self.store()
        runs = store.graph("runs")
        finishes = {str(value) for value in runs.objects(None, LLM.finishReason)}
        self.assertIn("empty", finishes)
        self.assertIn("length", finishes)

    def test_cli_returns_exit_2_on_llm_failure(self):
        agent = FakeAgent(exc=TimeoutError("request timed out"))
        with patch_agent(agent):
            code, _out, err = run_cli(
                "plan", "generate", "--project", str(self.project),
                "--goal", "Plan work", "--output", "failed.md",
            )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertIn("timed out", err)
        self.assertFalse((self.project / "llm" / "plans" / "failed.md").exists())

    def test_structured_output_validation_and_truncation_failures(self):
        instances_before = (self.project / "instances.ttl").read_bytes()
        cases = [
            (FakeAgent({"title": "Only title"}), "count"),
            (FakeAgent("not json at all"), "validation"),
            (FakeAgent([1, 2, 3]), "validation"),
            (FakeAgent({"title": "T", "count": 1}, finish_reason="length"), "truncated"),
        ]
        for agent, message in cases:
            with self.subTest(message=message):
                with patch_agent(agent):
                    with self.assertRaises(LLMError) as caught:
                        agno_adapter.extract_structured(
                            "extract data",
                            RawOut,
                            project=str(self.project),
                            model="fake",
                            now="2027-01-01T00:00:00Z",
                        )
                self.assertIn(message, str(caught.exception))
                self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        store = self.store()
        outputs = store.graph("outputs")
        runs = store.graph("runs")
        finishes = {str(value) for value in runs.objects(None, LLM.finishReason)}
        self.assertIn("validation_failed", finishes)
        self.assertIn("length", finishes)
        invalid = list(outputs.subjects(LLM.validationStatus, None))
        self.assertTrue(invalid)

    @unittest.skipUnless(
        __import__("importlib").util.find_spec("agno") is not None,
        "Agno optional extra is not installed",
    )
    def test_local_openai_compatible_server_success_and_failures(self):
        from agno.models.openai import OpenAIChat

        def model_for(server):
            return OpenAIChat(
                id="local-model",
                api_key="local-test-key",
                base_url=server.base_url,
                timeout=10,
                temperature=0,
                max_retries=0,
            )

        instances_before = (self.project / "instances.ttl").read_bytes()
        with LocalOpenAIServer() as server:
            okay = generate_plan(
                str(self.project), goal="Plan work", title="Generated Plan",
                output="local-ok.md", model=model_for(server),
                now="2027-01-01T00:00:00Z",
            )
            self.assertTrue(okay["ok"])
            output_path = Path(okay["output"]["file"])
            self.assertEqual(output_path.read_text(encoding="utf-8"), VALID_PLAN)
            self.assertEqual(okay["model"], "local-model")
            decoded = decode_plan(str(self.project), input=str(output_path))
            self.assertEqual(decoded["title"], "Generated Plan")
            self.assertEqual(decoded["derivedFromOutput"], okay["output"]["iri"])
            self.assertTrue(server.requests)
            after_decode = (self.project / "instances.ttl").read_bytes()

            for mode, message, filename in (
                ("500", "simulated server failure", "local-500.md"),
                ("empty", "model returned empty text", "local-empty.md"),
            ):
                with self.subTest(mode=mode):
                    server.mode = mode
                    with self.assertRaises(LLMError) as caught:
                        generate_plan(
                            str(self.project), goal="Plan work", title="Generated Plan",
                            output=filename, model=model_for(server),
                            now="2027-01-01T00:00:00Z",
                        )
                    self.assertTrue(
                        message in str(caught.exception),
                        str(caught.exception),
                    )
                    self.assertFalse((self.project / "llm" / "plans" / filename).exists())
                    self.assertEqual(
                        (self.project / "instances.ttl").read_bytes(), after_decode
                    )

        store = self.store()
        runs = store.graph("runs")
        finishes = {str(value) for value in runs.objects(None, LLM.finishReason)}
        self.assertIn("error", finishes)
        self.assertIn("empty", finishes)


if __name__ == "__main__":
    unittest.main()
