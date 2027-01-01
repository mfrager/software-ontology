import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rdflib import Literal, Namespace, RDF, XSD

from se_design.cli import main
from se_design.ids import is_ulid, new_ulid
from se_design.rdfjson import parse_turtle, serialize_turtle

ARCH = Namespace("https://schema.example.org/se/architecture#")


def run_cli(*args, stdin_text=None):
    out = io.StringIO()
    err = io.StringIO()
    old_stdin = None
    if stdin_text is not None:
        old_stdin = __import__("sys").stdin
        __import__("sys").stdin = io.StringIO(stdin_text)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
    finally:
        if stdin_text is not None:
            __import__("sys").stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


class MigrationPhase5Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "legacy"
        code, _, err = run_cli("init", str(self.project), "--name", "Legacy")
        self.assertEqual(code, 0, err)

        self.ids = {
            "req": new_ulid(),
            "module": new_ulid(),
            "core": new_ulid(),
            "entity": new_ulid(),
            "root": new_ulid(),
            "child": new_ulid(),
        }
        payload = {
            "project": {"name": "Legacy"},
            "requirements": [{"id": self.ids["req"], "title": "Create tasks"}],
            "modules": [
                {
                    "id": self.ids["module"],
                    "name": "Billing",
                    "dependsOn": [self.ids["core"]],
                    "ownedData": [self.ids["entity"]],
                    "submodules": [{"id": self.ids["core"], "name": "Core"}],
                }
            ],
            "elements": [
                {
                    "id": self.ids["root"],
                    "name": "Root",
                    "references": [self.ids["req"], self.ids["module"]],
                    "children": [
                        {
                            "id": self.ids["child"],
                            "name": "Child",
                            "references": [self.ids["core"]],
                            "children": [],
                        }
                    ],
                }
            ],
            "data": {"entities": [{"id": self.ids["entity"], "name": "Invoice"}]},
        }
        code, _, err = run_cli(
            "import", "--project", str(self.project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        self.rdf_path = self.project / "instances.ttl"
        text = self.rdf_path.read_text(encoding="utf-8")
        self.old_ids = {
            "req": "FR-01",
            "module": "billing",
            "core": "core",
            "entity": "invoice",
            "root": "E-1",
            "child": "E-1-1",
        }
        for key, new_id in self.ids.items():
            text = text.replace(new_id, self.old_ids[key])
        self.rdf_path.write_text(text, encoding="utf-8")
        self.old_bytes = self.rdf_path.read_bytes()
        self.old_list_helpers = {
            str(s)
            for s in parse_turtle(self.rdf_path).subjects()
            if "#list-" in str(s)
        }

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_migrate_old_ids_rewrites_ids_references_and_iris(self):
        before_config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertTrue(report["ok"])
        self.assertEqual(report["action"], "migrate")
        self.assertEqual(report["mapped"], 6)
        self.assertEqual(report["generatedIds"], 0)
        self.assertEqual(report["referencesUpdated"], 5)
        self.assertEqual(set(report["mappings"]), set(self.old_ids.values()))
        for old, new in report["mappings"].items():
            self.assertTrue(is_ulid(new), (old, new))
        self.assertEqual(len(set(report["mappings"].values())), 6)

        after_config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(after_config["baseIri"], before_config["baseIri"])
        self.assertEqual(after_config["projectIri"], before_config["projectIri"])

        data = self.export_data()
        mapping = report["mappings"]
        self.assertEqual(data["requirements"][0]["id"], mapping["FR-01"])
        module = data["modules"][0]
        self.assertEqual(module["id"], mapping["billing"])
        self.assertEqual(module["dependsOn"], [mapping["core"]])
        self.assertEqual(module["ownedData"], [mapping["invoice"]])
        self.assertEqual(module["submodules"][0]["id"], mapping["core"])
        self.assertEqual(data["data"]["entities"][0]["id"], mapping["invoice"])
        root = data["elements"][0]
        self.assertEqual(root["id"], mapping["E-1"])
        self.assertEqual(root["references"], [mapping["FR-01"], mapping["billing"]])
        child = root["children"][0]
        self.assertEqual(child["id"], mapping["E-1-1"])
        self.assertEqual(child["references"], [mapping["core"]])

        rdf_text = self.rdf_path.read_text(encoding="utf-8")
        for old in self.old_ids.values():
            self.assertNotIn(f'"{old}"', rdf_text)
        self.assertIn(f"requirements-{mapping['FR-01']}", rdf_text)
        self.assertIn(f"modules-{mapping['billing']}", rdf_text)
        new_graph = parse_turtle(self.rdf_path)
        new_list_helpers = {
            str(s) for s in new_graph.subjects() if "#list-" in str(s)
        }
        self.assertEqual(new_list_helpers, self.old_list_helpers)

        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        self.assertTrue((self.project / "design" / "design-spec.md").is_file())

        # A second migration has nothing to change and leaves the file alone.
        stable_bytes = self.rdf_path.read_bytes()
        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report2 = json.loads(out)
        self.assertEqual(report2["mapped"], 0)
        self.assertEqual(report2["referencesUpdated"], 0)
        self.assertEqual(self.rdf_path.read_bytes(), stable_bytes)

    def test_migrate_fails_when_reference_target_has_no_mapping(self):
        graph = parse_turtle(self.rdf_path)
        module_iri = next(graph.subjects(ARCH.dependsOnModule, None))
        list_head = graph.value(module_iri, ARCH.dependsOnModule)
        old_literal = next(graph.objects(list_head, RDF.first))
        graph.remove((list_head, RDF.first, old_literal))
        graph.add((list_head, RDF.first, Literal("missing-module", datatype=XSD.string)))
        self.rdf_path.write_text(serialize_turtle(graph), encoding="utf-8")
        before = self.rdf_path.read_bytes()

        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("has no mapping", err)
        self.assertEqual(out, "")
        self.assertEqual(self.rdf_path.read_bytes(), before)

    def test_migrate_rejects_duplicate_old_ids(self):
        graph = parse_turtle(self.rdf_path)
        core_ns = Namespace("https://schema.example.org/se/core#")
        entity_iri = next(
            s for s in graph.subjects(core_ns.id, Literal("invoice", datatype=XSD.string))
        )
        graph.remove((entity_iri, core_ns.id, Literal("invoice", datatype=XSD.string)))
        graph.add((entity_iri, core_ns.id, Literal("FR-01", datatype=XSD.string)))
        self.rdf_path.write_text(serialize_turtle(graph), encoding="utf-8")
        before = self.rdf_path.read_bytes()

        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("duplicate id", err)
        self.assertEqual(out, "")
        self.assertEqual(self.rdf_path.read_bytes(), before)

    def test_migrate_handles_missing_id_by_generating_one(self):
        # A resource without core:id should receive a new ULID.
        graph = parse_turtle(self.rdf_path)
        core_ns = Namespace("https://schema.example.org/se/core#")
        child_iri = next(
            s for s in graph.subjects(core_ns.id, Literal("E-1-1", datatype=XSD.string))
        )
        graph.remove((child_iri, core_ns.id, None))
        self.rdf_path.write_text(serialize_turtle(graph), encoding="utf-8")
        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["generatedIds"], 1)
        data = self.export_data()
        self.assertTrue(is_ulid(data["elements"][0]["children"][0]["id"]))


if __name__ == "__main__":
    unittest.main()
