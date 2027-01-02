import contextlib
import hashlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rdflib import Graph, Namespace, RDF, URIRef

from se_design.cli import main
from se_design.ids import encode_ulid
from se_design.llm import agno_adapter
from se_design.llm.analysis import analyze_project, build_analysis_packet
from se_design.llm.provenance import (
    CORE,
    LLM,
    PROV,
    SOURCE,
    ProvenanceStore,
    generated_by_map,
)
from se_design.render import render_markdown
from se_design.schema import load_scheme
from se_design.templates import load_template_set

BASE_TTL = """@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ex: <https://example.org/t#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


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
        self.kwargs = {}

    def run(self, messages, **kwargs):
        self.run_calls.append((messages, kwargs))
        return SimpleNamespace(
            content=self.content,
            metrics=SimpleNamespace(input_tokens=5, output_tokens=6, total_tokens=11),
            messages=[],
            tools=[],
            model="stub-model",
            model_provider="stub",
            model_provider_data={"finish_reason": "stop", "request_id": "req-stub"},
        )


def agent_factory_for(content):
    agent = FakeAgent(content)

    def factory(**kwargs):
        return agent

    return factory, agent


class AnalysisPhase3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Task Manager")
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

    def add_requirement_input(self, text="Users must create tasks with a title."):
        code, out, err = run_cli(
            "require", "--project", str(self.project), "--text", text
        )
        self.assertEqual(code, 0, err)
        return json.loads(out)["created"][0]

    def run_analyze(self, content, scope="project", output="llm/analysis/overview.md"):
        factory, agent = agent_factory_for(content)
        report = analyze_project(
            str(self.project),
            scope=scope,
            output=output,
            model="fake",
            agent_factory=factory,
            now="2027-01-01T00:00:00Z",
        )
        return report, agent

    def write_analysis(self, text="# Analysis\n\n## Requirements\n- Quick task entry\n"):
        path = self.project / "llm" / "analysis" / "overview.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def base_extraction(self):
        return {
            "requirements": [
                {
                    "ref": "r1",
                    "name": "Quick task entry",
                    "description": "Users can create a task.",
                    "priority": "high",
                    "mandatory": True,
                    "acceptanceCriteria": ["Task is saved."],
                    "confidence": 0.9,
                    "rationale": "Supported by the input.",
                    "evidence": ["Users must create tasks with a title."],
                }
            ],
            "designElements": [
                {
                    "ref": "e1",
                    "name": "Task API",
                    "kind": "component",
                    "description": "Handles tasks.",
                    "children": ["e2"],
                },
                {
                    "ref": "e2",
                    "name": "Task store",
                    "kind": "data concept",
                    "description": "Stores tasks.",
                    "references": ["r1"],
                },
            ],
            "layouts": [
                {
                    "ref": "l1",
                    "name": "Dashboard layout",
                    "layoutType": "grid",
                    "regions": ["main"],
                    "breakpoints": ["md"],
                    "constraints": ["Accessible"],
                }
            ],
            "themes": [
                {
                    "ref": "t1",
                    "name": "Default theme",
                    "palette": "blue",
                    "typography": "sans",
                    "spacing": "4px",
                    "density": "compact",
                    "motion": "fast",
                    "tokenValues": ["primary=blue"],
                }
            ],
            "softwarePlatforms": [
                {
                    "ref": "s1",
                    "name": "Python",
                    "technologyType": "runtime",
                    "version": "3.14",
                    "role": "application runtime",
                    "constraints": ["Linux"],
                }
            ],
            "hardwarePlatforms": [
                {
                    "ref": "h1",
                    "name": "Application server",
                    "hardwareType": "system",
                    "quantity": 1,
                    "specifications": "4 CPU, 16 GB RAM",
                }
            ],
        }

    def run_extract(self, extraction, scope="project", replace_proposals=False):
        factory, agent = agent_factory_for(extraction)
        # Use the CLI with a patched adapter that injects the stub agent.
        real = agno_adapter.AgnoAdapter

        def patched(project=None, **kwargs):
            kwargs["model"] = "fake"
            kwargs["agent_factory"] = factory
            return real(project, **kwargs)

        args = [
            "llm",
            "extract",
            "--project",
            str(self.project),
            "--analysis",
            "llm/analysis/overview.md",
            "--scope",
            scope,
        ]
        if replace_proposals:
            args.append("--replace-proposals")
        with mock.patch.object(agno_adapter, "AgnoAdapter", patched):
            return run_cli(*args)

    def test_packet_header_digest_and_stability(self):
        self.import_payload(
            {
                "project": {"name": "Task Manager", "label": "Task Manager"},
                "requirementInputs": [
                    {
                        "id": ulid(1),
                        "title": "Quick task entry",
                        "text": "Users must create tasks with a title.",
                        "language": "en",
                        "scope": {"kind": "project"},
                        "status": "received",
                    }
                ],
                "openQuestions": [{"id": ulid(2), "question": "Which database?"}],
            }
        )
        config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        schema = self.schema
        data = self.export_data()
        cfg = config
        first, info = build_analysis_packet(schema, data, cfg, "project")
        second, info2 = build_analysis_packet(schema, data, cfg, "project")
        self.assertEqual(first, second)
        self.assertEqual(info["digest"], info2["digest"])
        self.assertIn("https://schema.example.org/projects/task-manager#project", first)
        self.assertIn(f"- **Schema version:** {schema.version}", first)
        self.assertIn("## Allowed schema", first)
        self.assertIn("## Current values", first)
        self.assertIn("## Requirement inputs", first)
        self.assertIn("## Open questions", first)
        self.assertIn("Users must create tasks with a title.", first)
        self.assertIn("Which database?", first)
        self.assertIn(f"Packet digest:** {info['digest']}", first)
        # The digest covers the packet without the digest line.
        without_digest = "\n".join(
            line for line in first.splitlines() if "Packet digest" not in line
        ) + "\n"
        self.assertEqual(info["digest"], "sha256:" + hashlib.sha256(without_digest.encode("utf-8")).hexdigest())
        self.assertTrue(info["iri"].startswith("urn:se-design:llm:packet:"))
        # A project change changes the packet digest.
        data2 = self.export_data()
        data2["project"]["summary"] = "Changed."
        third, info3 = build_analysis_packet(schema, data2, cfg, "project")
        self.assertNotEqual(info["digest"], info3["digest"])

    def test_analyze_cli_records_packet_run_and_text_output(self):
        self.add_requirement_input()
        analysis_text = "# Analysis\n\n## Requirements\n- Quick task entry\n"
        factory, agent = agent_factory_for(analysis_text)
        real = agno_adapter.AgnoAdapter

        def patched(project=None, **kwargs):
            kwargs["model"] = "fake"
            kwargs["agent_factory"] = factory
            return real(project, **kwargs)

        with mock.patch.object(agno_adapter, "AgnoAdapter", patched):
            code, out, err = run_cli(
                "llm",
                "analyze",
                "--project",
                str(self.project),
                "--scope",
                "project",
                "--output",
                "llm/analysis/overview.md",
            )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        output_path = Path(report["output"]["file"])
        self.assertEqual(output_path.read_text(encoding="utf-8"), analysis_text)
        self.assertTrue(Path(report["packet"]["file"]).is_file())
        messages, kwargs = agent.run_calls[0]
        self.assertNotIn("output_schema", kwargs)
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        prompts = store.graph("prompts")
        runs = store.graph("runs")
        outputs = store.graph("outputs")
        packet_iri = URIRef(report["packet"]["iri"])
        self.assertIn((packet_iri, RDF.type, LLM.DesignAnalysisPacket), prompts)
        self.assertIn((packet_iri, RDF.type, SOURCE.SourceSnapshot), prompts)
        self.assertIn((packet_iri, LLM.appliesToProject, URIRef("https://schema.example.org/projects/task-manager#project")), prompts)
        self.assertIn((URIRef(report["output"]["runIri"]), PROV.used, packet_iri), runs)
        output_iri = URIRef(report["output"]["iri"])
        self.assertIn((output_iri, PROV.wasDerivedFrom, packet_iri), outputs)
        self.assertTrue(any(str(o) == "text/markdown" for o in outputs.objects(output_iri, LLM.mediaType)))
        store.validate()

        # Missing model fails with exit code 2 and leaves prior output unchanged.
        before = output_path.read_bytes()
        with mock.patch.dict("os.environ", {}, clear=True):
            code, out, err = run_cli(
                "llm", "analyze", "--project", str(self.project), "--output", "llm/analysis/overview.md"
            )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertEqual(output_path.read_bytes(), before)

        # Output must stay inside llm/analysis.
        code, out, err = run_cli(
            "llm", "analyze", "--project", str(self.project), "--output", "other/out.md"
        )
        self.assertEqual(code, 2)
        self.assertIn("llm/analysis", err)

    def test_extract_six_groups_status_provenance_and_links(self):
        requirement_input = self.add_requirement_input()
        self.write_analysis()
        extraction = self.base_extraction()
        extraction["requirements"][0]["derivedFromInputId"] = requirement_input["id"]
        code, out, err = self.run_extract(extraction)
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["counts"]["requirements"], 1)
        self.assertEqual(report["counts"]["designElements"], 2)
        self.assertEqual(report["counts"]["layouts"], 1)
        self.assertEqual(report["counts"]["themes"], 1)
        self.assertEqual(report["counts"]["softwarePlatforms"], 1)
        self.assertEqual(report["counts"]["hardwarePlatforms"], 1)
        self.assertEqual(report["warnings"], [])
        data = self.export_data()
        requirement = data["requirements"][0]
        self.assertEqual(requirement["status"], "proposed")
        self.assertEqual(requirement["origin"], "llm")
        self.assertEqual(requirement["confidence"], 0.9)
        self.assertEqual(requirement["rationale"], "Supported by the input.")
        self.assertEqual(requirement["evidence"], "Users must create tasks with a title.")
        self.assertTrue(requirement["acceptanceCriteria"][0]["description"])
        self.assertEqual(data["elements"][0]["name"], "Task API")
        self.assertEqual(data["elements"][0]["children"][0]["name"], "Task store")
        self.assertEqual(data["elements"][0]["children"][0]["references"], [requirement["id"]])
        self.assertEqual(data["design"]["layouts"][0]["layoutType"], "grid")
        self.assertEqual(data["design"]["themes"][0]["palette"], "blue")
        self.assertEqual(data["platform"]["software"][0]["technologyType"], "runtime")
        self.assertEqual(data["platform"]["hardware"][0]["quantity"], 1)

        # Typed RDF with proposal status and full provenance links.
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        store.validate()
        project_graph = Graph()
        project_graph.parse(self.project / "instances.ttl", format="turtle")
        req_iri = URIRef(report["created"][0]["iri"])
        self.assertIn((req_iri, RDF.type, URIRef("https://schema.example.org/se/requirement#Requirement")), project_graph)
        self.assertTrue(any(str(o) == "proposed" for o in project_graph.objects(req_iri, LLM.proposalStatus)))
        self.assertIn((req_iri, PROV.wasGeneratedBy, URIRef(report["runIri"])), project_graph)
        self.assertIn((req_iri, LLM.extractedFrom, URIRef(report["structuredOutputIri"])), project_graph)
        input_iri = URIRef(f"https://schema.example.org/projects/task-manager#requirementinputs-{requirement_input['id']}")
        self.assertIn((req_iri, LLM.derivedFromRequirementInput, input_iri), project_graph)
        self.assertIn((input_iri, LLM.hasDerivedRequirement, req_iri), project_graph)
        candidates = store.graph("candidates")
        self.assertIn((req_iri, RDF.type, URIRef("https://schema.example.org/se/requirement#Requirement")), candidates)
        self.assertIn((req_iri, LLM.extractedFrom, URIRef(report["structuredOutputIri"])), candidates)
        self.assertTrue(any(str(v) == requirement["id"] for v in candidates.objects(req_iri, CORE.id)))
        # Structured extraction run used the structured schema and analysis output.
        outputs = store.graph("outputs")
        runs = store.graph("runs")
        structured_iri = URIRef(report["structuredOutputIri"])
        self.assertTrue(any(str(o) == "valid" for o in outputs.objects(structured_iri, LLM.validationStatus)))
        self.assertTrue(any(runs.objects(URIRef(report["runIri"]), LLM.usedOutputSchema)))

        # Trace finds candidates.
        code, trace_out, err = run_cli(
            "llm", "trace", "--project", str(self.project), "--resource", report["structuredOutputIri"], "--json"
        )
        self.assertEqual(code, 0, err)
        trace = json.loads(trace_out)
        self.assertTrue(any(c["iri"] == str(req_iri) for c in trace["output"]["candidates"]))

    def test_extract_invalid_dto_records_failure_and_changes_nothing(self):
        self.write_analysis()
        instances_before = (self.project / "instances.ttl").read_bytes()
        extraction = self.base_extraction()
        extraction["requirements"][0]["confidence"] = 2.0
        code, out, err = self.run_extract(extraction)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("error:", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        store = ProvenanceStore.load(self.project / "provenance.ttl")
        runs = store.graph("runs")
        outputs = store.graph("outputs")
        failed = list(runs.subjects(RDF.type, LLM.GenerationRun))
        self.assertTrue(failed)
        self.assertIn("validation_failed", {str(o) for o in runs.objects(failed[0], LLM.finishReason)})
        invalid = list(outputs.subjects(RDF.type, LLM.StructuredOutputResult))
        self.assertTrue(invalid)
        self.assertIn("invalid", {str(o) for o in outputs.objects(invalid[0], LLM.validationStatus)})
        self.assertEqual(list(store.graph("candidates")), [])

    def test_extract_duplicate_candidates_and_existing_match_warning(self):
        self.write_analysis()
        instances_before = (self.project / "instances.ttl").read_bytes()
        duplicate = self.base_extraction()
        duplicate["requirements"].append(
            {"ref": "r2", "name": "Quick task entry", "description": "Duplicate name."}
        )
        code, out, err = self.run_extract(duplicate)
        self.assertEqual(code, 2)
        self.assertIn("duplicate candidate", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)

        duplicate_ref = self.base_extraction()
        duplicate_ref["layouts"].append({"ref": "l1", "name": "Other", "layoutType": "grid"})
        code, out, err = self.run_extract(duplicate_ref)
        self.assertEqual(code, 2)
        self.assertIn("duplicate candidate ref", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)

        # Existing accepted data is never overwritten; a match produces a warning.
        accepted = {"id": ulid(90), "title": "Quick task entry", "status": "accepted", "origin": "manual"}
        self.import_payload({"project": {"name": "Task Manager", "label": "Task Manager"}, "requirements": [accepted]})
        instances_before = (self.project / "instances.ttl").read_bytes()
        code, out, err = self.run_extract(self.base_extraction())
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(any("requirements:quick-task-entry" in w for w in report["warnings"]))
        self.assertIn("warning:", err)
        data = self.export_data()
        titles = {entry["id"]: entry.get("title") for entry in data["requirements"]}
        self.assertEqual(titles[accepted["id"]], "Quick task entry")
        self.assertEqual(len(data["requirements"]), 2)
        self.assertEqual(data["requirements"][0], accepted)
        self.assertEqual(data["requirements"][1]["status"], "proposed")

    def test_extract_out_of_scope_candidate_is_rejected(self):
        module_a = ulid(10)
        module_b = ulid(11)
        self.import_payload(
            {
                "project": {"name": "Task Manager", "label": "Task Manager"},
                "modules": [
                    {"id": module_a, "name": "Core"},
                    {"id": module_b, "name": "Billing"},
                ],
            }
        )
        self.write_analysis()
        instances_before = (self.project / "instances.ttl").read_bytes()
        extraction = self.base_extraction()
        extraction["requirements"][0]["scopePath"] = f"modules/{module_b}"
        code, out, err = self.run_extract(extraction, scope=f"modules/{module_a}")
        self.assertEqual(code, 2)
        self.assertIn("outside selected scope", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)

        # In-scope candidate succeeds and links to the part scope.
        extraction["requirements"][0]["scopePath"] = f"modules/{module_a}"
        code, out, err = self.run_extract(extraction, scope=f"modules/{module_a}")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        req_iri = URIRef(report["created"][0]["iri"])
        project_graph = Graph()
        project_graph.parse(self.project / "instances.ttl", format="turtle")
        module_iri = URIRef(f"https://schema.example.org/projects/task-manager#modules-{module_a}")
        self.assertIn((req_iri, LLM.appliesToPart, module_iri), project_graph)
        self.assertEqual(self.export_data()["requirements"][0]["scope"], f"modules/{module_a}")

    def test_extract_hardware_value_validation_and_replace_proposals(self):
        self.write_analysis()
        instances_before = (self.project / "instances.ttl").read_bytes()
        bad = self.base_extraction()
        bad["hardwarePlatforms"][0]["specifications"] = {"memory": 16}
        code, out, err = self.run_extract(bad)
        self.assertEqual(code, 2)
        self.assertIn("specifications", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)

        code, out, err = self.run_extract(self.base_extraction())
        self.assertEqual(code, 0, err)
        first = self.export_data()
        first_ids = {entry["id"] for entry in first["requirements"]}
        # Add an accepted candidate that replace must keep.
        accepted_id = ulid(77)
        code, out, err = run_cli(
            "add",
            "requirements",
            "--project",
            str(self.project),
            "--json",
            json.dumps({"id": accepted_id, "title": "Accepted work", "status": "accepted", "origin": "manual"}),
        )
        self.assertEqual(code, 0, err)
        code, out, err = self.run_extract(self.base_extraction(), replace_proposals=True)
        self.assertEqual(code, 0, err)
        data = self.export_data()
        ids = [entry["id"] for entry in data["requirements"]]
        self.assertIn(accepted_id, ids)
        self.assertEqual(len(ids), 2)
        self.assertNotIn(next(iter(first_ids)), ids)

    def test_build_renders_proposals_deterministically_and_never_calls_llm(self):
        requirement_input = self.add_requirement_input()
        self.write_analysis()
        extraction = self.base_extraction()
        extraction["requirements"][0]["derivedFromInputId"] = requirement_input["id"]
        code, out, err = self.run_extract(extraction)
        self.assertEqual(code, 0, err)
        report = json.loads(out)

        with mock.patch.object(agno_adapter, "generate_text", side_effect=AssertionError("LLM called")), mock.patch.object(
            agno_adapter, "extract_structured", side_effect=AssertionError("LLM called")
        ):
            code, build_out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        first_bytes = {
            path.relative_to(self.project / "design").as_posix(): path.read_bytes()
            for path in (self.project / "design").rglob("*")
            if path.is_file()
        }
        code, build_out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        second_bytes = {
            path.relative_to(self.project / "design").as_posix(): path.read_bytes()
            for path in (self.project / "design").rglob("*")
            if path.is_file()
        }
        self.assertEqual(first_bytes, second_bytes)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        for heading in ("## Requirements", "## Design Elements", "## Requirement Inputs", "## Design", "## Platform"):
            self.assertIn(heading, text)
        self.assertIn("Quick task entry", text)
        self.assertIn("- **Status:** proposed", text)
        self.assertIn("- **Origin:** llm", text)
        self.assertIn("- **Generated by:** Generated by run", text)
        self.assertIn("Dashboard layout", text)
        self.assertIn("Default theme", text)
        self.assertIn("Python", text)
        self.assertIn("Application server", text)
        self.assertIn("derivedFromRequirementInput", (self.project / "instances.ttl").read_text(encoding="utf-8"))
        self.assertNotIn("derivedFromRequirementInput", text)
        self.assertIn(report["created"][0]["id"], text)

        # Graph provenance map is stable and keyed by instance ULID.
        graph = Graph()
        graph.parse(self.project / "instances.ttl", format="turtle")
        mapping = generated_by_map(graph)
        self.assertIn(report["created"][0]["id"], mapping)
        self.assertIn("Generated by run", mapping[report["created"][0]["id"]])

    def test_template_conditions_for_all_accepted_and_proposed_items(self):
        accepted_id = ulid(31)
        proposed_id = ulid(32)
        data = {
            "project": {"name": "P", "label": "P"},
            "requirements": [
                {"id": accepted_id, "title": "Accepted item", "status": "accepted"},
                {"id": proposed_id, "title": "Proposed item", "status": "proposed"},
                {"id": ulid(33), "title": "Plain item"},
            ],
        }

        def render_with(condition):
            ttl = (
                "ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .\n"
                "ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .\n"
                "ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .\n"
                "ex:Item a tmpl:ItemTemplate ; tmpl:appliesTo ps:RequirementItem ; "
                f'tmpl:condition "{condition}" .\n'
            )
            path = self.root / f"template-{abs(hash(condition))}.ttl"
            path.write_text(BASE_TTL + ttl, encoding="utf-8")
            templates = load_template_set(path, self.schema)
            return render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)

        all_text = render_with("missing(status) or status != 'rejected'")
        self.assertIn("Accepted item", all_text)
        self.assertIn("Proposed item", all_text)
        self.assertIn("Plain item", all_text)
        accepted_text = render_with("status == 'accepted'")
        self.assertIn("Accepted item", accepted_text)
        self.assertNotIn("Proposed item", accepted_text)
        self.assertNotIn("Plain item", accepted_text)
        proposed_text = render_with("status == 'proposed'")
        self.assertIn("Proposed item", proposed_text)
        self.assertNotIn("Accepted item", proposed_text)

    def test_proposed_and_accepted_build_views_are_deterministic(self):
        requirement_input = self.add_requirement_input()
        self.write_analysis()
        extraction = self.base_extraction()
        extraction["requirements"][0]["derivedFromInputId"] = requirement_input["id"]
        code, out, err = self.run_extract(extraction)
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        req_id = report["created"][0]["id"]
        code, out, err = run_cli(
            "update",
            f"requirements/{req_id}",
            "--project",
            str(self.project),
            "--json",
            json.dumps({"status": "accepted"}),
        )
        self.assertEqual(code, 0, err)
        # Updating a candidate preserves stored provenance links.
        graph = Graph()
        graph.parse(self.project / "instances.ttl", format="turtle")
        req_iri = URIRef(report["created"][0]["iri"])
        self.assertTrue(list(graph.objects(req_iri, PROV.wasGeneratedBy)))
        self.assertTrue(list(graph.objects(req_iri, LLM.extractedFrom)))

        data = self.export_data()
        accepted_template = (
            "ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .\n"
            "ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .\n"
            "ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .\n"
            "ex:Item a tmpl:ItemTemplate ; tmpl:appliesTo ps:RequirementItem ; "
            'tmpl:condition "status == \'accepted\'" .\n'
        )
        proposed_template = accepted_template.replace("status == 'accepted'", "status == 'proposed'")
        for label, body in (("accepted", accepted_template), ("proposed", proposed_template)):
            path = self.root / f"view-{label}.ttl"
            path.write_text(BASE_TTL + body, encoding="utf-8")
            templates = load_template_set(path, self.schema)
            first = render_markdown(
                data, self.schema.root, {"name": "Task Manager"}, templates=templates
            )
            second = render_markdown(
                data, self.schema.root, {"name": "Task Manager"}, templates=templates
            )
            self.assertEqual(first, second)
            if label == "accepted":
                self.assertIn("Quick task entry", first)
            else:
                self.assertNotIn("Quick task entry", first)


if __name__ == "__main__":
    unittest.main()
