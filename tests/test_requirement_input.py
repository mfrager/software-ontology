import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from rdflib import Dataset, Literal, RDF, URIRef

from se_design.cli import main
from se_design.ids import is_ulid
from se_design.llm.provenance import (
    LLM,
    PROV,
    PROVENANCE,
    ProvenanceStore,
)


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class RequirementInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, _out, err = run_cli("init", str(self.project), "--name", "Requirement Test")
        self.assertEqual(code, 0, err)

    def test_text_stored_verbatim_with_scope_links_and_provenance(self):
        text = "  A user must enter a task in one line.\n"
        code, out, err = run_cli(
            "require",
            "--project", str(self.project),
            "--scope", "project",
            "--title", "Quick task entry",
            "--text", text,
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["count"], 1)
        item = report["created"][0]
        self.assertTrue(is_ulid(item["id"]))
        self.assertEqual(item["text"], text)
        self.assertEqual(item["language"], "en")
        self.assertEqual(item["status"], "received")
        self.assertEqual(item["scope"], {"kind": "project"})

        code, exported, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        data = json.loads(exported)
        self.assertEqual(data["requirementInputs"][0]["text"], text)
        self.assertEqual(data["requirementInputs"][0]["title"], "Quick task entry")

        dataset = Dataset()
        dataset.parse(self.project / "instances.ttl", format="turtle")
        input_iri = URIRef(
            f"https://schema.example.org/projects/requirement-test#requirementinputs-{item['id']}"
        )
        graph = dataset
        self.assertIn((input_iri, RDF.type, LLM.RequirementInput), graph)
        self.assertIn((input_iri, LLM.appliesToProject, URIRef("https://schema.example.org/projects/requirement-test#project")), graph)
        self.assertTrue(any(str(value) == "en" for value in graph.objects(input_iri, LLM.inputLanguage)))
        self.assertTrue(any(str(o) == text for o in graph.objects(input_iri, LLM.inputText)))
        self.assertTrue(any(str(o) == "received" for o in graph.objects(input_iri, LLM.proposalStatus)))
        # The generic scope descriptor is not written.
        self.assertEqual(list(graph.objects(input_iri, LLM.scope)), [])

        prov_ds = Dataset()
        prov_ds.parse(self.project / "provenance.ttl", format="trig")
        runs = prov_ds.graph(URIRef("urn:se-design:graph:runs"))
        activities = list(runs.subjects(RDF.type, PROVENANCE.EngineeringActivity))
        self.assertEqual(len(activities), 1)
        activity = activities[0]
        self.assertIn((activity, PROV.generated, input_iri), runs)
        self.assertIn((input_iri, PROV.wasGeneratedBy, activity), runs)
        expected_digest = "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
        self.assertTrue(any(str(value) == expected_digest for value in runs.objects(input_iri, LLM.contentDigest)))
        self.assertTrue(any(str(value) == expected_digest for value in runs.objects(activity, LLM.contentDigest)))
        self.assertTrue(any(runs.objects(activity, PROV.startedAtTime)))

        code, trace_out, err = run_cli(
            "llm", "trace", "--project", str(self.project), "--json"
        )
        self.assertEqual(code, 0, err)
        trace = json.loads(trace_out)
        self.assertEqual(trace["counts"]["runs"], 1)

    def test_file_whole_and_split_paragraphs(self):
        source = self.root / "notes" / "billing-requirements.txt"
        source.parent.mkdir()
        source.write_text(
            "First paragraph stays whole.\n\n- Users can view invoices.\n- Users can pay invoices.\n",
            encoding="utf-8",
        )
        raw = source.read_text(encoding="utf-8")
        code, out, err = run_cli(
            "require",
            "--project", str(self.project),
            "--file", str(source),
            "--language", "en-US",
        )
        self.assertEqual(code, 0, err)
        item = json.loads(out)["created"][0]
        self.assertEqual(item["text"], raw)
        self.assertEqual(item["language"], "en-US")
        prov_text = (self.project / "provenance.ttl").read_text(encoding="utf-8")
        self.assertIn("billing-requirements.txt", prov_text)
        self.assertIn("sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest(), prov_text)

        code, out, err = run_cli(
            "require",
            "--project", str(self.project),
            "--file", str(source),
            "--split", "paragraphs",
        )
        self.assertEqual(code, 0, err)
        created = json.loads(out)["created"]
        self.assertEqual([entry["text"] for entry in created], [
            "First paragraph stays whole.",
            "Users can view invoices.",
            "Users can pay invoices.",
        ])
        self.assertEqual(len({entry["id"] for entry in created}), 3)
        for entry in created:
            self.assertTrue(is_ulid(entry["id"]))

    def test_part_scope_path_and_instance_id(self):
        code, out, err = run_cli(
            "add", "modules", "--project", str(self.project),
            "--json", '{"name": "Billing", "responsibility": "Billing work."}',
        )
        self.assertEqual(code, 0, err)
        module_id = json.loads(out)["value"]["id"]

        code, out, err = run_cli(
            "require", "--project", str(self.project),
            "--scope", f"modules/{module_id}",
            "--text", "Billing must keep an audit trail.",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(
            json.loads(out)["scope"],
            {"kind": "part", "target": f"modules/{module_id}"},
        )

        code, out, err = run_cli(
            "require", "--project", str(self.project),
            "--scope", module_id,
            "--text", "Billing must reject invalid totals.",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(
            json.loads(out)["scope"],
            {"kind": "part", "target": f"modules/{module_id}"},
        )

        code, exported, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        items = json.loads(exported)["requirementInputs"]
        self.assertEqual(len(items), 2)
        for item in items:
            self.assertEqual(item["scope"], {"kind": "part", "target": f"modules/{module_id}"})
        dataset = Dataset()
        dataset.parse(self.project / "instances.ttl", format="turtle")
        input_iri = URIRef(
            f"https://schema.example.org/projects/requirement-test#requirementinputs-{items[0]['id']}"
        )
        target_iri = URIRef(
            f"https://schema.example.org/projects/requirement-test#modules-{module_id}"
        )
        self.assertIn((input_iri, LLM.appliesToPart, target_iri), dataset)
        self.assertTrue(any(str(o) == f"modules/{module_id}" for o in dataset.objects(input_iri, LLM.scopePath)))
        self.assertEqual(list(dataset.objects(input_iri, LLM.scope)), [])

    def test_scope_error_leaves_project_and_provenance_unchanged(self):
        instances_before = (self.project / "instances.ttl").read_bytes()
        provenance_before = (self.project / "provenance.ttl").exists()
        code, out, err = run_cli(
            "require", "--project", str(self.project),
            "--scope", "modules/01mb9a55zqg6qdqw5evcamx79e",
            "--text", "Must not be stored.",
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertEqual(out, "")
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        self.assertEqual((self.project / "provenance.ttl").exists(), provenance_before)

    def test_invalid_language_and_empty_text_fail_before_write(self):
        before = (self.project / "instances.ttl").read_bytes()
        code, _out, err = run_cli(
            "require", "--project", str(self.project),
            "--language", "not a tag",
            "--text", "x",
        )
        self.assertEqual(code, 2)
        self.assertIn("language", err)
        code, _out, err = run_cli(
            "require", "--project", str(self.project),
            "--text", "   ",
        )
        self.assertEqual(code, 2)
        self.assertIn("empty", err)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
