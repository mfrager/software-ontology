import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rdflib import Dataset, Graph, Literal, Namespace, URIRef

from se_design.cli import main
from se_design.ids import encode_ulid
from se_design.llm import agno_adapter
from se_design.planning.codec import result_to_delivery_plan
from se_design.planning.errors import PlanningError
from se_design.planning.markdown import (
    PlanMarkdownError,
    decode_plan_markdown,
    render_plan_markdown,
)
from se_design.planning.model import PLAN, problem_digest, validate_portable_model
from se_design.planning.operations import solve_planning, validate_planning
from se_design.render import render_markdown
from se_design.schema import load_scheme


def ulid(n: int) -> str:
    return encode_ulid(1_700_000_000_000, n.to_bytes(10, "big"))


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class FakeAgent:
    def __init__(self, content):
        self.content = content
        self.run_calls = []

    def run(self, messages, **kwargs):
        self.run_calls.append((messages, kwargs))
        return SimpleNamespace(
            content=self.content,
            metrics=SimpleNamespace(input_tokens=3, output_tokens=4, total_tokens=7),
            messages=[],
            tools=[],
            model="stub-model",
            model_provider="stub",
            model_provider_data={"finish_reason": "stop", "request_id": "req-plan"},
        )


class PlanningPhase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Planning Project")
        self.assertEqual(code, 0, err)

    def import_payload(self, payload):
        code, out, err = run_cli(
            "import", "--project", str(self.project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def base_payload(self):
        return {
            "project": {"name": "Planning Project", "label": "Planning Project"},
            "planning": {
                "domains": [
                    {
                        "id": ulid(1),
                        "name": "delivery",
                        "types": [{"id": ulid(2), "name": "item"}, {"id": ulid(3), "name": "box"}],
                        "fluents": [
                            {"id": ulid(4), "name": "done", "fluentKind": "boolean"},
                            {"id": ulid(5), "name": "cost", "fluentKind": "numeric"},
                        ],
                        "actions": [
                            {
                                "id": ulid(6),
                                "name": "start",
                                "parameters": ["?x - item"],
                                "precondition": "(not (done ?x))",
                                "effect": "(done ?x)",
                            }
                        ],
                    }
                ],
                "problems": [
                    {
                        "id": ulid(7),
                        "name": "delivery-1",
                        "domain": ulid(1),
                        "objects": ["a - item"],
                        "initial": ["(not (done a))"],
                        "goals": ["(done a)"],
                    }
                ],
            },
        }

    def write_source(self, name, text):
        path = self.project / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_portable_model_validation_features_and_digest(self):
        payload = self.base_payload()
        report = validate_portable_model(payload)
        features = report["problems"][ulid(7)]["features"]
        self.assertEqual(features, ["classical", "numeric"])
        self.assertTrue(report["problems"][ulid(7)]["digest"].startswith("sha256:"))
        self.assertEqual(problem_digest(payload, ulid(7)), report["problems"][ulid(7)]["digest"])

        self.import_payload(payload)
        graph = Graph()
        graph.parse(self.project / "instances.ttl", format="turtle")
        domain_iri = URIRef(f"https://schema.example.org/projects/planning-project#planning-domains-{ulid(1)}")
        values = {str(value).rsplit("#", 1)[-1] for value in graph.objects(domain_iri, PLAN.usesFeature)}
        self.assertIn("Classical", values)
        self.assertIn("Numeric", values)
        problem_iri = URIRef(f"https://schema.example.org/projects/planning-project#planning-problems-{ulid(7)}")
        digest = next(graph.objects(problem_iri, PLAN.problemDigest), None)
        self.assertIsInstance(digest, Literal)
        self.assertEqual(str(digest), report["problems"][ulid(7)]["digest"])

        # Feature flags include temporal and hierarchical constructs.
        hierarchical = {
            "planning": {
                "domains": [
                    {
                        "id": ulid(20),
                        "name": "htn",
                        "types": [{"id": ulid(21), "name": "item"}],
                        "actions": [
                            {"id": ulid(22), "name": "work", "parameters": ["?x - item"], "duration": "(+ 1 1)"}
                        ],
                        "tasks": [{"id": ulid(23), "name": "deliver", "parameters": []}],
                        "methods": [
                            {
                                "id": ulid(24),
                                "name": "default",
                                "task": "deliver",
                                "subtasks": ["work"],
                            }
                        ],
                    }
                ],
                "problems": [
                    {
                        "id": ulid(25),
                        "name": "htn-1",
                        "domain": ulid(20),
                        "taskNetwork": "deliver",
                    }
                ],
            }
        }
        hreport = validate_portable_model(hierarchical)
        self.assertEqual(
            hreport["problems"][ulid(25)]["features"],
            ["classical", "hierarchical", "numeric", "temporal"],
        )

    def test_portable_model_validation_failures(self):
        cases = []

        unknown_domain = self.base_payload()
        unknown_domain["planning"]["problems"][0]["domain"] = ulid(99)
        cases.append((unknown_domain, "unknown domain"))

        cycle = self.base_payload()
        cycle["planning"]["domains"][0]["types"] = [
            {"id": ulid(2), "name": "a", "superTypes": ["b"]},
            {"id": ulid(3), "name": "b", "superTypes": ["a"]},
        ]
        cases.append((cycle, "cycle"))

        duplicate = self.base_payload()
        duplicate["planning"]["domains"][0]["actions"].append(
            {"id": ulid(30), "name": "done", "parameters": []}
        )
        cases.append((duplicate, "duplicate symbol"))

        bad_method = self.base_payload()
        bad_method["planning"]["domains"][0]["tasks"] = [{"id": ulid(31), "name": "root"}]
        bad_method["planning"]["domains"][0]["methods"] = [
            {"id": ulid(32), "name": "m", "task": "root", "subtasks": ["missing"]}
        ]
        cases.append((bad_method, "unknown subtask"))

        bad_result = self.base_payload()
        bad_result["planning"]["runs"] = [
            {"id": ulid(33), "problem": ulid(7), "engine": "x", "status": "solved"}
        ]
        bad_result["planning"]["results"] = [
            {
                "id": ulid(34),
                "problem": ulid(7),
                "run": ulid(33),
                "status": "solved",
                "resultKind": "sequential",
                "actions": [{"id": ulid(35), "action": ulid(6), "parameters": []}],
            }
        ]
        cases.append((bad_result, "expects 1 parameters"))

        partial = self.base_payload()
        partial["planning"]["runs"] = [
            {"id": ulid(36), "problem": ulid(7), "engine": "x", "status": "timeout"}
        ]
        partial["planning"]["results"] = [
            {
                "id": ulid(37),
                "problem": ulid(7),
                "run": ulid(36),
                "status": "timeout",
                "actions": [{"id": ulid(38), "action": ulid(6), "parameters": ["a - item"]}],
            }
        ]
        cases.append((partial, "partial result"))

        for payload, message in cases:
            with self.subTest(message=message):
                with self.assertRaises(PlanningError) as ctx:
                    validate_portable_model(payload)
                self.assertIn(message, str(ctx.exception))

    def test_web_pddl_import_export_roundtrip_and_source_files(self):
        domain_text = """(define (domain blocks)
  (:types block table - object)
  (:types (T-> block table))
  (:extends base-domain)
  (:constants table1 - table)
  (:predicates (on ?x - block ?y - block) (clear ?x - block))
  (:functions (cost ?x - block) - number)
  (:axioms (forall (?x - block) (imply (on ?x ?x) (clear ?x))))
  (:query (and (on ?x ?y)))
)
"""
        problem_text = """(define (problem blocks-1)
  (:domain blocks)
  (:objects a b - block)
  (:facts (on a b) (clear a))
  (:query (exists (?x - block) (clear ?x)))
)
"""
        domain = self.write_source("domain.webpddl", domain_text)
        problem = self.write_source("problem.webpddl", problem_text)
        code, out, err = run_cli(
            "plan", "import", "--project", str(self.project), "--format", "web-pddl",
            "--domain", str(domain), "--problem", str(problem),
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        problem_id = report["problem"]["id"]
        first = self.export_data()["planning"]
        self.assertTrue((self.project / "planning" / "sources" / "domain.webpddl").is_file())
        self.assertEqual(
            report["domain"]["sourceDigest"],
            "sha256:" + hashlib.sha256(domain_text.encode("utf-8")).hexdigest(),
        )

        code, out, err = run_cli(
            "plan", "export", "--project", str(self.project), "--problem", problem_id,
            "--format", "web-pddl", "--output", "exported.webpddl",
        )
        self.assertEqual(code, 0, err)
        export_report = json.loads(out)
        exported_path = self.project / "planning" / "plans" / "exported.webpddl"
        self.assertTrue(exported_path.is_file())
        self.assertEqual(export_report["omitted"], [])
        exported_text = exported_path.read_text(encoding="utf-8")
        self.assertIn("(T->", exported_text)
        self.assertIn("(:axioms", exported_text)
        self.assertIn("(:query", exported_text)

        code, out, err = run_cli(
            "plan", "import", "--project", str(self.project), "--format", "web-pddl",
            "--input", str(exported_path), "--name", "blocks-copy",
        )
        self.assertEqual(code, 0, err)
        second_report = json.loads(out)
        second_domain = next(
            item for item in self.export_data()["planning"]["domains"]
            if item["id"] == second_report["domain"]["id"]
        )
        first_domain = first["domains"][0]
        def without_ids(value):
            if isinstance(value, dict):
                return {k: without_ids(v) for k, v in value.items() if k != "id"}
            if isinstance(value, list):
                return [without_ids(v) for v in value]
            return value

        for key in ("types", "fluents", "constants", "constraints", "queries", "imports", "sourceFormat"):
            self.assertEqual(
                without_ids(first_domain.get(key)),
                without_ids(second_domain.get(key)),
                key,
            )
        first_problem = first["problems"][0]
        second_problem = next(
            item for item in self.export_data()["planning"]["problems"]
            if item["id"] == second_report["problem"]["id"]
        )
        for key in ("objects", "initial", "goals", "constraints", "queries"):
            self.assertEqual(first_problem.get(key), second_problem.get(key), key)

    def test_web_pddl_unsupported_failures_and_ontology_only(self):
        payload = self.base_payload()
        self.import_payload(payload)
        before = self.export_data()
        output = self.project / "planning" / "plans" / "lossy.webpddl"
        code, _out, err = run_cli(
            "plan", "export", "--project", str(self.project), "--problem", ulid(7),
            "--format", "web-pddl", "--output", "lossy.webpddl",
        )
        self.assertEqual(code, 2)
        self.assertIn("actions", err)
        self.assertFalse(output.exists())
        self.assertEqual(self.export_data(), before)

        code, out, err = run_cli(
            "plan", "export", "--project", str(self.project), "--problem", ulid(7),
            "--format", "web-pddl", "--output", "ontology.webpddl", "--ontology-only",
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ontologyOnly"])
        self.assertIn("goals", report["omitted"])
        self.assertTrue((self.project / "planning" / "plans" / "ontology.webpddl").is_file())

        # A malformed source fails with exit code 2 and changes no project data.
        bad = self.write_source("bad.webpddl", "(define (domain broken)")
        code, _out, err = run_cli(
            "plan", "import", "--project", str(self.project), "--format", "web-pddl",
            "--domain", str(bad),
        )
        self.assertEqual(code, 2)
        self.assertEqual(self.export_data(), before)

    def test_up_extra_missing_fails_cleanly(self):
        payload = self.base_payload()
        self.import_payload(payload)
        before = self.export_data()
        if "unified_planning" in sys.modules:
            self.skipTest("Unified Planning is installed in this environment")
        code, _out, err = run_cli(
            "plan", "import", "--project", str(self.project), "--format", "pddl",
            "--domain", str(self.write_source("d.pddl", "(define (domain d))")),
        )
        self.assertEqual(code, 2)
        self.assertIn("planning", err)
        code, _out, err = run_cli(
            "plan", "export", "--project", str(self.project), "--problem", ulid(7),
            "--format", "pddl", "--output", "x.pddl",
        )
        self.assertEqual(code, 2)
        self.assertIn("planning", err)
        self.assertEqual(self.export_data(), before)
        self.assertFalse((self.project / "planning" / "plans" / "x.pddl").exists())

    def test_stub_solver_validate_and_result_conversion(self):
        self.import_payload(self.base_payload())

        class Backend:
            def solve(self, domain, problem, engine=None, anytime=False):
                return {
                    "status": "solved",
                    "engine": "stub-engine",
                    "engineVersion": "9.1",
                    "upVersion": "stub-up",
                    "resultKind": "sequential",
                    "actions": [
                        {"action": ulid(6), "parameters": ["a - item"], "startTime": "0"}
                    ],
                }

        report = solve_planning(
            str(self.project), problem_id=ulid(7), backend=Backend(),
            output="solved.md", now="2027-01-01T00:00:00Z",
        )
        self.assertEqual(report["status"], "solved")
        self.assertEqual(report["actions"], 1)
        solved_md = self.project / "planning" / "plans" / "solved.md"
        self.assertTrue(solved_md.is_file())
        self.assertIn("## Step: start", solved_md.read_text(encoding="utf-8"))

        data = self.export_data()
        run_record = next(item for item in data["planning"]["runs"] if item["id"] == report["runId"])
        self.assertEqual(run_record["engine"], "stub-engine")
        self.assertEqual(run_record["engineVersion"], "9.1")
        self.assertEqual(run_record["problemDigest"], report["problemDigest"])
        dataset = Dataset()
        dataset.parse(self.project / "provenance.ttl", format="trig")
        planning_graph = dataset.graph("urn:se-design:graph:planning")
        run_iri = URIRef(f"https://schema.example.org/projects/planning-project#planning-runs-{report['runId']}")
        self.assertEqual(len(list(planning_graph.triples((run_iri, None, None)))) > 0, True)
        self.assertIn(
            (run_iri, URIRef("http://www.w3.org/ns/prov#used"), URIRef(f"https://schema.example.org/projects/planning-project#planning-problems-{ulid(7)}")),
            planning_graph,
        )

        class Validator:
            def validate(self, domain, problem, result, engine=None):
                self.called_with = result["id"]
                return {"valid": True, "status": "solved", "engine": "stub-validator", "message": ""}

        validation = validate_planning(
            str(self.project), problem_id=ulid(7), result_id=report["resultId"],
            backend=Validator(), now="2027-01-01T00:00:01Z",
        )
        self.assertTrue(validation["valid"])
        self.assertEqual(validation["status"], "solved")
        after = self.export_data()
        self.assertEqual(len(after["planning"]["runs"]), 2)
        self.assertEqual(len(after["planning"]["results"]), 2)

        plan = result_to_delivery_plan(after, ulid(7), report["resultId"])
        self.assertEqual(plan["realizes"], ulid(7))
        self.assertEqual(plan["result"], report["resultId"])
        step = plan["items"][0]
        result_record = next(item for item in after["planning"]["results"] if item["id"] == report["resultId"])
        self.assertEqual(step["id"], result_record["actions"][0]["id"])
        rendered = render_plan_markdown(plan)
        self.assertIn("## Step: start", rendered)
        decoded = decode_plan_markdown(rendered)
        self.assertEqual(decoded["plan"]["items"][0]["id"], step["id"])

    def test_unsolved_result_has_no_partial_actions(self):
        self.import_payload(self.base_payload())

        class TimeoutBackend:
            def solve(self, domain, problem, engine=None, anytime=False):
                return {
                    "status": "timeout",
                    "engine": "stub",
                    "actions": [{"action": ulid(6), "parameters": ["a - item"]}],
                }

        report = solve_planning(
            str(self.project), problem_id=ulid(7), backend=TimeoutBackend(),
            now="2027-01-01T00:00:00Z",
        )
        self.assertEqual(report["status"], "timeout")
        data = self.export_data()
        result = next(item for item in data["planning"]["results"] if item["id"] == report["resultId"])
        self.assertEqual(result["status"], "timeout")
        self.assertNotIn("actions", result)
        with self.assertRaises(PlanningError):
            result_to_delivery_plan(data, ulid(7), report["resultId"])

    def test_plan_markdown_roundtrip_reordered_and_malformed(self):
        text = """# Delivery Plan

- **Summary:** Do work.
- **Goal:** Ship it.
- **Status:** predicted

## Phase: Discovery
- **Purpose:** Confirm.

### Section: Requirements

#### Step: Collect inputs
- **Description:** Capture statements.
- **Owner:** Product lead
- **Depends on:** 01mb9a55zqg6qdqw5evcamx7a2
- **Addresses:** requirements
- **Acceptance:** Inputs stored.

Some note text.

```text
code note
```
"""
        decoded = decode_plan_markdown(text)
        plan = decoded["plan"]
        self.assertEqual(plan["items"][0]["title"], "Discovery")
        step = plan["items"][0]["children"][0]["children"][0]
        self.assertEqual(step["entryCriteria"] if "entryCriteria" in step else step["exitCriteria"], ["Inputs stored."])
        self.assertIn("Some note text.", step["note"])
        self.assertIn("code note", step["note"])

        rendered = render_plan_markdown(plan)
        self.assertIn("<!-- plan-node: " + step["id"] + " -->", rendered)
        again = decode_plan_markdown(rendered, plan_id=plan["id"])["plan"]

        def strip_notes(value):
            if isinstance(value, dict):
                return {k: strip_notes(v) for k, v in value.items() if k != "note"}
            if isinstance(value, list):
                return [strip_notes(v) for v in value]
            return value

        self.assertEqual(strip_notes(again), strip_notes(plan))
        self.assertEqual(again["items"][0]["children"][0]["children"][0]["id"], step["id"])

        malformed = [
            "# Title\n## Nope\n",
            "# Title\n## Phase: P\n#### Milestone: M\n##### Step: child\n",
            "# A\n# B\n## Phase: P\n",
            "# A\n## Phase: P\n<!-- plan-node: not-a-ulid -->\n",
            "# A\n## Phase: P\n- **Depends on:** P\n",
        ]
        for bad in malformed:
            with self.subTest(bad=bad):
                with self.assertRaises(PlanMarkdownError) as ctx:
                    decode_plan_markdown(bad)
                self.assertGreaterEqual(ctx.exception.line, 1)
                self.assertGreaterEqual(ctx.exception.column, 1)
                self.assertIn("line ", str(ctx.exception))

    def test_plan_decode_replace_and_render_cli(self):
        md = self.write_source(
            "plan.md",
            """# Delivery Plan

## Phase: Discovery
<!-- plan-node: 01mb9a55zqg6qdqw5evcamx7a1 -->

- **Purpose:** Confirm.

### Section: Requirements
<!-- plan-node: 01mb9a55zqg6qdqw5evcamx7a2 -->

#### Step: Collect
<!-- plan-node: 01mb9a55zqg6qdqw5evcamx7a3 -->

- **Description:** Capture.
""",
        )
        code, out, err = run_cli("plan", "decode", "--project", str(self.project), "--input", str(md))
        self.assertEqual(code, 0, err)
        first = json.loads(out)
        self.assertFalse(first["replaced"])
        plan_id = first["planId"]
        code, out, err = run_cli(
            "plan", "render", "--project", str(self.project), "--plan", plan_id,
            "--output", "render.md",
        )
        self.assertEqual(code, 0, err)
        rendered_path = self.project / "planning" / "plans" / "render.md"
        self.assertTrue(rendered_path.is_file())
        self.assertIn("<!-- plan-node: 01mb9a55zqg6qdqw5evcamx7a1 -->", rendered_path.read_text(encoding="utf-8"))

        code, out, err = run_cli(
            "plan", "decode", "--project", str(self.project),
            "--input", str(rendered_path), "--replace",
        )
        self.assertEqual(code, 0, err)
        second = json.loads(out)
        self.assertTrue(second["replaced"])
        self.assertEqual(second["planId"], plan_id)
        self.assertEqual(len(self.export_data()["plans"]), 1)

        code, out, err = run_cli("plan", "render", "--project", str(self.project), "--plan", plan_id)
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("# Delivery Plan"))

        bad = self.write_source("bad.md", "# Title\n## Invalid heading\n")
        before = self.export_data()
        code, _out, err = run_cli("plan", "decode", "--project", str(self.project), "--input", str(bad))
        self.assertEqual(code, 2)
        self.assertIn("line 2, column", err)
        self.assertEqual(self.export_data(), before)

    def test_plan_generate_no_output_schema_and_decode_provenance(self):
        plan_md = """# Delivery Plan

- **Summary:** Phased delivery.
- **Goal:** Ship a task manager.

## Phase: Discovery

### Section: Requirements

#### Step: Collect inputs
- **Description:** Capture statements.
"""
        agent = FakeAgent(plan_md)
        real = agno_adapter.AgnoAdapter

        def patched(project=None, **kwargs):
            kwargs["model"] = "fake"
            kwargs["agent_factory"] = lambda **agent_kwargs: agent
            return real(project, **kwargs)

        with mock.patch.object(agno_adapter, "AgnoAdapter", patched):
            code, out, err = run_cli(
                "plan", "generate", "--project", str(self.project), "--scope", "project",
                "--goal", "Ship a task manager", "--output", "llm/plans/delivery-plan.md",
            )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        output_path = self.project / "llm" / "plans" / "delivery-plan.md"
        self.assertTrue(output_path.is_file())
        self.assertEqual(output_path.read_text(encoding="utf-8"), plan_md)
        self.assertEqual(len(agent.run_calls), 1)
        self.assertNotIn("output_schema", agent.run_calls[0][1])
        prompt_text = "\n".join(str(message.get("content", "")) for message in agent.run_calls[0][0])
        self.assertIn("Phase:", prompt_text)
        self.assertIn("Do not write plan-node HTML comments", prompt_text)
        self.assertEqual(self.export_data().get("plans"), None)

        code, out, err = run_cli(
            "plan", "decode", "--project", str(self.project),
            "--input", "llm/plans/delivery-plan.md",
        )
        self.assertEqual(code, 0, err)
        decoded = json.loads(out)
        self.assertEqual(decoded["derivedFromOutput"], report["output"]["iri"])
        self.assertEqual(decoded["derivedFromRun"], report["output"]["runIri"])
        graph = Graph()
        graph.parse(self.project / "instances.ttl", format="turtle")
        plan_iri = URIRef(decoded["planIri"])
        self.assertIn(
            (plan_iri, URIRef("http://www.w3.org/ns/prov#wasDerivedFrom"), URIRef(report["output"]["iri"])),
            graph,
        )

    def test_build_is_deterministic_with_planning_and_plans(self):
        payload = self.base_payload()
        payload["plans"] = [
            {
                "id": ulid(50),
                "title": "Delivery Plan",
                "summary": "Phased delivery.",
                "goal": "Deliver.",
                "status": "proposed",
                "scope": {"kind": "project"},
                "items": [
                    {
                        "id": ulid(51),
                        "kind": "phase",
                        "title": "Discovery",
                        "purpose": "Confirm.",
                        "children": [
                            {
                                "id": ulid(52),
                                "kind": "step",
                                "title": "Collect",
                                "description": "Capture.",
                            }
                        ],
                    }
                ],
            }
        ]
        self.import_payload(payload)
        with mock.patch.object(agno_adapter, "generate_text", side_effect=AssertionError("LLM called")):
            code, _out, err = run_cli("build", "--project", str(self.project))
            self.assertEqual(code, 0, err)
            first_html = (self.project / "design" / "design-spec.md").read_bytes()
            first_manifest = (self.project / "design" / "manifest.json").read_bytes()
            code, _out, err = run_cli("build", "--project", str(self.project))
            self.assertEqual(code, 0, err)
            self.assertEqual((self.project / "design" / "design-spec.md").read_bytes(), first_html)
            self.assertEqual((self.project / "design" / "manifest.json").read_bytes(), first_manifest)
        self.assertNotIn("unified_planning", sys.modules)
        self.assertNotIn("laurus", sys.modules)
        text = first_html.decode("utf-8")
        self.assertIn("## Plans", text)
        self.assertIn("## Planning", text)
        self.assertIn("### Delivery Plan", text)
        self.assertIn("##### Discovery", text)
        self.assertLessEqual(max(len(m) for m in re.findall(r"^(#+) ", text, re.M)), 6)

    def test_planning_validation_edge_cases(self):
        # Disjoint types in the same equality group fail.
        payload = self.base_payload()
        payload["planning"]["domains"][0]["types"] = [
            {"id": ulid(2), "name": "a", "sameAsType": "b", "disjointType": "b"},
            {"id": ulid(3), "name": "b"},
        ]
        with self.assertRaises(PlanningError):
            validate_portable_model(payload)
        # Bad expression syntax fails.
        payload = self.base_payload()
        payload["planning"]["domains"][0]["actions"][0]["precondition"] = "(and (done ?x)"
        with self.assertRaises(PlanningError):
            validate_portable_model(payload)
        # HDDL export requires a hierarchical model.
        self.import_payload(self.base_payload())
        from se_design.planning import formats

        with self.assertRaises(PlanningError) as ctx:
            formats.export_portable(
                self.export_data()["planning"]["domains"][0],
                self.export_data()["planning"]["problems"][0],
                "hddl",
            )
        self.assertIn("hierarchical", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
