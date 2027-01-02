"""Cross-plan dependencies, ordering, status transitions, and revision history."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rdflib import Dataset, Graph, RDF, URIRef

from se_design.cli import main
from se_design.ids import encode_ulid
from se_design.llm import agno_adapter
from se_design.llm.provenance import LLM, PROV
from se_design.planning.errors import PlanningError
from se_design.planning.operations import (
    decode_plan,
    generate_plan,
    update_plan_status,
)
from se_design.planning.semantics import validate_plan_dependencies
from se_design.planning.model import validate_portable_model


def ulid(n: int) -> str:
    return encode_ulid(1_700_000_000_000, n.to_bytes(10, "big"))


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class SequenceAgent:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def run(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        content = self.replies.pop(0) if self.replies else self.replies[-1]
        return SimpleNamespace(
            content=content,
            metrics=SimpleNamespace(input_tokens=1, output_tokens=1, total_tokens=2),
            messages=[],
            tools=[],
            model="fake-model",
            model_provider="fake",
            model_provider_data={"finish_reason": "stop", "request_id": "req"},
        )


def plan_md(title, phase_id, step_id, depends=None, status=None):
    lines = [f"# {title}", ""]
    if status:
        lines.append(f"- **Status:** {status}")
        lines.append("")
    lines += [
        "## Phase: Build",
        f"<!-- plan-node: {phase_id} -->",
        "",
        "#### Step: Work",
        f"<!-- plan-node: {step_id} -->",
        "",
    ]
    if depends:
        lines.append(f"- **Depends on:** {depends}")
    return "\n".join(lines)


def patch_agent(agent):
    real = agno_adapter.AgnoAdapter

    def patched(project=None, **kwargs):
        kwargs["model"] = "fake"
        kwargs["agent_factory"] = lambda **agent_kwargs: agent
        return real(project, **kwargs)

    return mock.patch.object(agno_adapter, "AgnoAdapter", patched)


class PlanDomainSemanticsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Semantics Project")
        self.assertEqual(code, 0, err)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def write(self, name, text):
        path = self.project / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_cross_plan_dependencies_are_resolved_and_reported(self):
        plan_a = self.write(
            "a.md", plan_md("Plan A", ulid(701), ulid(702), depends=ulid(712))
        )
        plan_b = self.write("b.md", plan_md("Plan B", ulid(711), ulid(712)))
        self.assertTrue(decode_plan(str(self.project), input=str(plan_a))["ok"])
        self.assertTrue(decode_plan(str(self.project), input=str(plan_b))["ok"])
        data = self.export_data()
        self.assertEqual(len(data["plans"]), 2)
        report = validate_plan_dependencies(data)
        self.assertEqual(
            report["crossPlanNodeDependencies"],
            [
                {
                    "fromNode": ulid(702),
                    "fromPlan": data["plans"][0]["id"],
                    "toNode": ulid(712),
                    "toPlan": data["plans"][1]["id"],
                }
            ],
        )
        self.assertEqual(report["unresolved"], [])

    def test_cross_plan_dependency_cycle_is_rejected_before_write(self):
        plan_a = self.write(
            "a.md", plan_md("Plan A", ulid(721), ulid(722), depends=ulid(732))
        )
        plan_b = self.write(
            "b.md", plan_md("Plan B", ulid(731), ulid(732), depends=ulid(722))
        )
        self.assertTrue(decode_plan(str(self.project), input=str(plan_a))["ok"])
        before = self.export_data()
        code, _out, err = run_cli(
            "plan", "decode", "--project", str(self.project), "--input", str(plan_b)
        )
        self.assertEqual(code, 2)
        self.assertIn("dependency cycle", err)
        self.assertEqual(self.export_data(), before)

    def test_plan_level_dependency_cycle_and_duplicate_node_ids(self):
        cycle = {
            "plans": [
                {
                    "id": ulid(741),
                    "title": "Alpha",
                    "items": [
                        {"id": ulid(742), "kind": "phase", "title": "A", "dependsOn": [ulid(743)]}
                    ],
                },
                {
                    "id": ulid(743),
                    "title": "Beta",
                    "items": [
                        {"id": ulid(744), "kind": "phase", "title": "B", "dependsOn": [ulid(741)]}
                    ],
                },
            ]
        }
        with self.assertRaises(PlanningError) as caught:
            validate_plan_dependencies(cycle)
        self.assertIn("plan dependency cycle", str(caught.exception))

        acyclic = {
            "plans": [
                {
                    "id": ulid(745),
                    "title": "Alpha",
                    "items": [
                        {"id": ulid(746), "kind": "phase", "title": "A", "dependsOn": ["Beta"]}
                    ],
                },
                {
                    "id": ulid(747),
                    "title": "Beta",
                    "items": [
                        {"id": ulid(748), "kind": "phase", "title": "B"}
                    ],
                },
            ]
        }
        report = validate_plan_dependencies(acyclic)
        self.assertEqual(
            report["crossPlanDependencies"],
            [{"fromPlan": ulid(745), "toPlan": ulid(747)}],
        )

        duplicate = {
            "plans": [
                {
                    "id": ulid(749),
                    "title": "One",
                    "items": [{"id": ulid(750), "kind": "phase", "title": "Same"}],
                },
                {
                    "id": ulid(751),
                    "title": "Two",
                    "items": [{"id": ulid(750), "kind": "phase", "title": "Same"}],
                },
            ]
        }
        with self.assertRaises(PlanningError) as caught:
            validate_plan_dependencies(duplicate)
        self.assertIn("duplicate plan node id", str(caught.exception))

    def test_topological_order_respects_dependencies_and_document_order(self):
        text = (
            "# Ordered Plan\n\n"
            "## Phase: Build\n"
            f"<!-- plan-node: {ulid(800)} -->\n\n"
            "### Section: Last\n"
            f"<!-- plan-node: {ulid(802)} -->\n"
            "- **Depends on:** Middle\n\n"
            "### Section: First\n"
            f"<!-- plan-node: {ulid(801)} -->\n\n"
            "### Section: Middle\n"
            f"<!-- plan-node: {ulid(803)} -->\n"
            "- **Depends on:** First\n"
        )
        path = self.write("ordered.md", text)
        decoded = decode_plan(str(self.project), input=str(path))
        data = self.export_data()
        report = validate_plan_dependencies(data)
        order = report["plans"][decoded["planId"]]["order"]
        self.assertEqual(order, [ulid(800), ulid(801), ulid(803), ulid(802)])

    def test_status_transitions_validate_and_persist(self):
        path = self.write(
            "status.md", plan_md("Status Plan", ulid(811), ulid(812), status="proposed")
        )
        decoded = decode_plan(str(self.project), input=str(path))
        plan_id = decoded["planId"]

        first = update_plan_status(str(self.project), plan_id=plan_id, status="accepted")
        self.assertTrue(first["changed"])
        self.assertEqual(first["previousStatus"], "proposed")
        self.assertEqual(self.export_data()["plans"][0]["status"], "accepted")

        again = update_plan_status(str(self.project), plan_id=plan_id, status="accepted")
        self.assertFalse(again["changed"])

        update_plan_status(str(self.project), plan_id=plan_id, status="active")
        update_plan_status(str(self.project), plan_id=plan_id, status="done")
        self.assertEqual(self.export_data()["plans"][0]["status"], "done")

        with self.assertRaises(PlanningError) as caught:
            update_plan_status(str(self.project), plan_id=plan_id, status="active")
        self.assertIn("invalid plan status transition", str(caught.exception))
        with self.assertRaises(PlanningError) as caught:
            update_plan_status(str(self.project), plan_id=plan_id, status="imaginary")
        self.assertIn("unknown plan status", str(caught.exception))
        self.assertEqual(self.export_data()["plans"][0]["status"], "done")

    def test_revision_history_keeps_plan_id_and_links_all_versions(self):
        version1 = (
            "# History Plan\n\n"
            "## Phase: Discovery\n\n"
            "#### Step: One\n"
            "- **Description:** First step.\n"
        )
        version2 = (
            "# History Plan\n\n"
            "## Phase: Discovery\n\n"
            "### Section: Delivery\n\n"
            "#### Step: Two\n"
            "- **Description:** Second step.\n"
        )
        version3 = (
            "# History Plan\n\n"
            "## Phase: Discovery\n\n"
            "#### Step: Three\n"
            "- **Description:** Third step.\n"
        )
        agent = SequenceAgent([version1, version2, version3])
        with patch_agent(agent):
            first = generate_plan(
                str(self.project), goal="Plan work", title="History Plan",
                output="v1.md", now="2027-01-01T00:00:00Z",
            )
            first_path = Path(first["output"]["file"])
            decoded = decode_plan(str(self.project), input=str(first_path))
            plan_id = decoded["planId"]

            second = generate_plan(
                str(self.project), goal="Revise plan", title="History Plan",
                output="v2.md", revise=str(first_path), now="2027-01-01T00:01:00Z",
            )
            second_path = Path(second["output"]["file"])
            self.assertEqual(second["derivedFrom"], first["output"]["iri"])
            replaced = decode_plan(
                str(self.project), input=str(second_path), replace=True
            )
            self.assertEqual(replaced["planId"], plan_id)
            self.assertTrue(replaced["replaced"])

            third = generate_plan(
                str(self.project), goal="Revise again", title="History Plan",
                output="v3.md", revise=str(second_path), now="2027-01-01T00:02:00Z",
            )
            third_path = Path(third["output"]["file"])
            self.assertEqual(third["derivedFrom"], second["output"]["iri"])
            replaced_again = decode_plan(
                str(self.project), input=str(third_path), replace=True
            )
            self.assertEqual(replaced_again["planId"], plan_id)

        data = self.export_data()
        self.assertEqual(len(data["plans"]), 1)
        plan = data["plans"][0]
        self.assertEqual(plan["id"], plan_id)
        self.assertEqual(plan["title"], "History Plan")
        self.assertEqual(plan["items"][0]["children"][0]["title"], "Three")
        validate_portable_model(data)

        dataset = Dataset()
        dataset.parse(self.project / "provenance.ttl", format="trig")
        outputs = dataset.graph(URIRef("urn:se-design:graph:outputs"))
        runs = dataset.graph(URIRef("urn:se-design:graph:runs"))
        output1 = URIRef(first["output"]["iri"])
        output2 = URIRef(second["output"]["iri"])
        output3 = URIRef(third["output"]["iri"])
        self.assertIn((output2, PROV.wasDerivedFrom, output1), outputs)
        self.assertIn((output3, PROV.wasDerivedFrom, output2), outputs)
        self.assertEqual(len(list(outputs.subjects(RDF.type, LLM.TextOutput))), 3)
        self.assertEqual(len(list(runs.subjects(RDF.type, LLM.GenerationRun))), 3)
        project_graph = Graph()
        project_graph.parse(self.project / "instances.ttl", format="turtle")
        plan_iri = URIRef(replaced_again["planIri"])
        derived = set(project_graph.objects(plan_iri, PROV.wasDerivedFrom))
        self.assertIn(output1, derived)
        self.assertIn(output2, derived)
        self.assertIn(output3, derived)


if __name__ == "__main__":
    unittest.main()
