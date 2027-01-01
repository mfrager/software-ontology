import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rdflib import Namespace, RDF, URIRef, XSD

from se_design.cli import main
from se_design.ids import is_ulid, new_ulid
from se_design.project import (
    ProjectError,
    list_elements,
    load_project,
)
from se_design.rdfjson import graph_to_json, json_to_graph, parse_turtle
from se_design.schema import load_scheme

DELIVERY = Namespace("https://schema.example.org/se/delivery#")
DEVOPS = Namespace("https://schema.example.org/se/devops#")
DATA = Namespace("https://schema.example.org/se/data#")


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class ProjectPhase2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, out, err = run_cli("init", str(self.project), "--name", "Phase Two")
        self.assertEqual(code, 0, err)
        self.init_report = json.loads(out)

    def export_data(self):
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def add_json(self, path, payload, *extra):
        code, out, err = run_cli(
            "add", path, "--project", str(self.project),
            "--json", json.dumps(payload), *extra
        )
        return code, out, err

    def update_json(self, path, payload, *extra):
        code, out, err = run_cli(
            "update", path, "--project", str(self.project),
            "--json", json.dumps(payload), *extra
        )
        return code, out, err

    def test_init_layout_and_non_empty_refusal(self):
        config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        for key in ("name", "slug", "baseIri", "projectIri", "rdfFile", "designDir"):
            self.assertIn(key, config)
        self.assertTrue((self.project / "instances.ttl").is_file())
        self.assertTrue((self.project / "design").is_dir())
        self.assertEqual(self.init_report["action"], "init")

        code, out, err = run_cli("init", str(self.project), "--name", "Again")
        self.assertEqual(code, 2)
        self.assertIn("not empty", err)
        self.assertEqual(out, "")

    def test_add_generates_lowercase_ulid_and_uses_it_in_rdf(self):
        code, out, err = self.add_json("requirements", {"title": "Create tasks"})
        self.assertEqual(code, 0, err)
        result = json.loads(out)
        ident = result["value"]["id"]
        self.assertTrue(is_ulid(ident))

        data = self.export_data()
        self.assertEqual(data["requirements"][0]["id"], ident)

        graph = parse_turtle(self.project / "instances.ttl")
        resource = URIRef(f"https://schema.example.org/projects/phase-two#requirements-{ident}")
        core_id = URIRef("https://schema.example.org/se/core#id")
        self.assertIn((resource, core_id, None), graph)
        self.assertIn("requirements-" + ident, (self.project / "instances.ttl").read_text(encoding="utf-8"))

    def test_update_preserves_id_and_rejects_id_change(self):
        code, out, err = self.add_json("elements", {"name": "Root"})
        self.assertEqual(code, 0, err)
        root_id = json.loads(out)["value"]["id"]

        code, out, err = self.add_json(
            f"elements/{root_id}/children", {"name": "Child"}
        )
        self.assertEqual(code, 0, err)
        child_id = json.loads(out)["value"]["id"]
        child_path = f"elements/{root_id}/children/{child_id}"

        code, out, err = self.update_json(child_path, {"status": "accepted"})
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["value"]["id"], child_id)

        other = new_ulid()
        code, out, err = self.update_json(child_path, {"id": other, "name": "Changed"})
        self.assertEqual(code, 2)
        self.assertIn("cannot change id", err)
        child = self.export_data()["elements"][0]["children"][0]
        self.assertEqual(child["id"], child_id)
        self.assertEqual(child["name"], "Child")

        code, out, err = self.update_json(child_path, {"name": "Replaced"}, "--replace")
        self.assertEqual(code, 0, err)
        child = self.export_data()["elements"][0]["children"][0]
        self.assertEqual(child["id"], child_id)
        self.assertEqual(child["name"], "Replaced")
        self.assertNotIn("status", child)

    def test_add_update_remove_recursive_paths_and_last_item(self):
        code, out, err = self.add_json("modules", {"name": "Core"})
        self.assertEqual(code, 0, err)
        core_id = json.loads(out)["value"]["id"]

        code, out, err = self.add_json(
            f"modules/{core_id}/submodules", {"name": "Storage"}
        )
        self.assertEqual(code, 0, err)
        sub_id = json.loads(out)["value"]["id"]
        self.assertNotEqual(core_id, sub_id)
        self.assertTrue(is_ulid(sub_id))

        sub_path = f"modules/{core_id}/submodules/{sub_id}"
        code, out, err = self.update_json(sub_path, {"responsibility": "Stores files"})
        self.assertEqual(code, 0, err)
        module = self.export_data()["modules"][0]
        self.assertEqual(module["submodules"][0]["responsibility"], "Stores files")

        code, out, err = run_cli("remove", sub_path, "--project", str(self.project))
        self.assertEqual(code, 0, err)
        module = self.export_data()["modules"][0]
        self.assertEqual(module["submodules"], [])

        code, out, err = self.add_json("requirements", {"title": "Only"})
        self.assertEqual(code, 0, err)
        req_id = json.loads(out)["value"]["id"]
        code, out, err = run_cli(
            "remove", f"requirements/{req_id}", "--project", str(self.project)
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(self.export_data()["requirements"], [])

        code, out, err = run_cli(
            "remove", "project/label", "--project", str(self.project)
        )
        self.assertEqual(code, 0, err)
        self.assertNotIn("label", self.export_data()["project"])

    def test_list_paging_and_invalid_page_values(self):
        ids = []
        for i in range(5):
            code, out, err = self.add_json("requirements", {"title": f"Req {i}"})
            self.assertEqual(code, 0, err)
            ids.append(json.loads(out)["value"]["id"])

        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project),
            "--offset", "2", "--limit", "2", "--json"
        )
        self.assertEqual(code, 0, err)
        result = json.loads(out)
        self.assertEqual(result["count"], 5)
        self.assertEqual(result["offset"], 2)
        self.assertEqual(result["limit"], 2)
        self.assertEqual(result["returned"], 2)
        self.assertEqual([i["id"] for i in result["items"]], ids[2:4])
        self.assertEqual([i["index"] for i in result["items"]], [2, 3])

        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project),
            "--offset", "4", "--limit", "10", "--json"
        )
        self.assertEqual(json.loads(out)["returned"], 1)

        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project),
            "--offset", "10", "--json"
        )
        result = json.loads(out)
        self.assertEqual(result["returned"], 0)
        self.assertEqual(result["items"], [])

        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project), "--offset", "-1"
        )
        self.assertEqual(code, 2)
        self.assertIn("--offset", err)
        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project), "--limit", "0"
        )
        self.assertEqual(code, 2)
        self.assertIn("--limit", err)

        _, _, schema, _, data = load_project(str(self.project))
        with self.assertRaises(ProjectError):
            list_elements(schema, data, "requirements", offset=-1)
        with self.assertRaises(ProjectError):
            list_elements(schema, data, "requirements", limit=0)

    def test_import_roundtrip_terms_and_convert(self):
        payload = {
            "project": {"name": "Roundtrip", "description": "A project."},
            "requirements": [
                {"title": "Auto identified", "priority": "must", "mandatory": True}
            ],
            "modules": [
                {
                    "name": "Billing",
                    "ownedData": ["invoice"],
                    "dependsOn": [],
                    "submodules": [{"name": "Invoicing"}],
                }
            ],
            "elements": [
                {
                    "name": "Root",
                    "kind": "module",
                    "tags": ["core", "billing"],
                    "children": [
                        {"name": "Child", "kind": "entity", "references": ["REQ-1"]}
                    ],
                }
            ],
            "data": {"stores": [{"name": "DB", "retention": "P30D"}]},
            "security": {"encryptionAtRest": True, "encryptionInTransit": False},
            "bootstrap": {
                "description": "Setup",
                "prerequisites": ["Python 3.10"],
                "steps": [{"order": 1, "action": "pip install -e ."}],
                "verification": ["se-design --help"],
            },
            "build": {
                "description": "Build app",
                "toolchain": "python",
                "commands": ["pytest"],
                "output": "dist",
            },
        }
        payload_file = self.root / "payload.json"
        payload_file.write_text(json.dumps(payload), encoding="utf-8")

        code, out, err = run_cli(
            "import", "--project", str(self.project), "--json", f"@{payload_file}"
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["ok"])

        data = self.export_data()
        req_id = data["requirements"][0]["id"]
        self.assertTrue(is_ulid(req_id))
        module = data["modules"][0]
        self.assertTrue(is_ulid(module["id"]))
        self.assertTrue(is_ulid(module["submodules"][0]["id"]))
        root_el = data["elements"][0]
        self.assertTrue(is_ulid(root_el["id"]))
        self.assertTrue(is_ulid(root_el["children"][0]["id"]))
        self.assertEqual(root_el["tags"], ["core", "billing"])
        self.assertEqual(data["data"]["stores"][0]["retention"], "P30D")
        self.assertIs(data["security"]["encryptionAtRest"], True)
        self.assertIs(data["security"]["encryptionInTransit"], False)
        self.assertEqual(data["bootstrap"]["steps"][0]["order"], 1)
        self.assertEqual(data["build"]["commands"], ["pytest"])

        graph = parse_turtle(self.project / "instances.ttl")
        self.assertIn((None, RDF.type, DELIVERY.ProjectBootstrap), graph)
        self.assertIn((None, RDF.type, DEVOPS.SpecBuild), graph)
        self.assertIn((None, RDF.type, DATA.DataStore), graph)
        retention_values = list(graph.objects(None, DATA.retentionPeriod))
        self.assertEqual(len(retention_values), 1)
        self.assertEqual(retention_values[0].datatype, XSD.duration)

        exported_file = self.root / "exported.json"
        exported_file.write_text(json.dumps(data), encoding="utf-8")
        rdf_file = self.root / "converted.ttl"
        json_file = self.root / "converted.json"
        code, out, err = run_cli(
            "convert", "--from", "json", "--to", "rdf",
            "--project", str(self.project),
            "--input", str(exported_file), "--output", str(rdf_file),
        )
        self.assertEqual(code, 0, err)
        code, out, err = run_cli(
            "convert", "--from", "rdf", "--to", "json",
            "--project", str(self.project),
            "--input", str(rdf_file), "--output", str(json_file),
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(json_file.read_text(encoding="utf-8")), data)

        # Converting from JSON also assigns IDs to resources that omit them.
        raw_json = self.root / "missing-ids.json"
        raw_json.write_text(
            json.dumps({
                "project": {"name": "Generated"},
                "requirements": [{"title": "Auto"}],
                "elements": [{"name": "Root", "children": [{"name": "Child"}]}],
            }),
            encoding="utf-8",
        )
        generated_rdf = self.root / "generated.ttl"
        generated_json = self.root / "generated.json"
        code, out, err = run_cli(
            "convert", "--from", "json", "--to", "rdf",
            "--project", str(self.project),
            "--input", str(raw_json), "--output", str(generated_rdf),
        )
        self.assertEqual(code, 0, err)
        code, out, err = run_cli(
            "convert", "--from", "rdf", "--to", "json",
            "--project", str(self.project),
            "--input", str(generated_rdf), "--output", str(generated_json),
        )
        self.assertEqual(code, 0, err)
        generated = json.loads(generated_json.read_text(encoding="utf-8"))
        self.assertTrue(is_ulid(generated["requirements"][0]["id"]))
        self.assertTrue(is_ulid(generated["elements"][0]["id"]))
        self.assertTrue(is_ulid(generated["elements"][0]["children"][0]["id"]))

    def test_empty_arrays_roundtrip(self):
        payload = {
            "project": {"name": "Empty arrays"},
            "requirements": [],
            "bootstrap": {"prerequisites": [], "verification": []},
            "build": {"commands": []},
        }
        code, out, err = run_cli(
            "import", "--project", str(self.project),
            "--json", json.dumps(payload),
        )
        self.assertEqual(code, 0, err)
        data = self.export_data()
        self.assertEqual(data["requirements"], [])
        self.assertEqual(data["bootstrap"]["prerequisites"], [])
        self.assertEqual(data["bootstrap"]["verification"], [])
        self.assertEqual(data["build"]["commands"], [])

    def test_failed_operations_leave_files_unchanged(self):
        code, out, err = self.add_json("requirements", {"title": "Stable"})
        self.assertEqual(code, 0, err)
        rdf_path = self.project / "instances.ttl"
        before = rdf_path.read_bytes()

        code, out, err = self.add_json(
            "requirements", {"id": "FR-01", "title": "Bad"}
        )
        self.assertEqual(code, 2)
        self.assertIn("lowercase ULID", err)
        self.assertEqual(rdf_path.read_bytes(), before)

        code, out, err = self.add_json(
            "requirements", {"id": new_ulid().upper(), "title": "Bad"}
        )
        self.assertEqual(code, 2)
        self.assertEqual(rdf_path.read_bytes(), before)

        bad_import = json.dumps({
            "project": {"name": "Bad"},
            "requirements": [{"id": "FR-01", "title": "Bad"}],
        })
        code, out, err = run_cli(
            "import", "--project", str(self.project), "--json", bad_import
        )
        self.assertEqual(code, 2)
        self.assertEqual(rdf_path.read_bytes(), before)

        code, out, err = self.update_json(
            "requirements/does-not-exist", {"title": "Nope"}
        )
        self.assertEqual(code, 2)
        self.assertEqual(rdf_path.read_bytes(), before)

        code, out, err = run_cli(
            "remove", "project/name", "--project", str(self.project)
        )
        self.assertEqual(code, 2)
        self.assertEqual(rdf_path.read_bytes(), before)
        self.assertFalse(list(self.project.glob("*.tmp")))

    def test_add_replace_preserves_existing_instance_id(self):
        code, out, err = self.add_json("requirements", {"title": "Original"})
        self.assertEqual(code, 0, err)
        ident = json.loads(out)["value"]["id"]

        code, out, err = self.add_json(
            f"requirements/{ident}", {"title": "Replacement"}, "--replace"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["value"]["id"], ident)
        data = self.export_data()
        self.assertEqual(len(data["requirements"]), 1)
        self.assertEqual(data["requirements"][0]["id"], ident)
        self.assertEqual(data["requirements"][0]["title"], "Replacement")

        code, out, err = self.add_json(
            f"requirements/{ident}", {"id": new_ulid(), "title": "New ID"}, "--replace"
        )
        self.assertEqual(code, 2)
        self.assertIn("cannot change id", err)
        self.assertEqual(self.export_data()["requirements"][0]["id"], ident)

    def test_standalone_rdf_uses_the_typed_project_resource(self):
        schema = load_scheme()
        ident = new_ulid()
        payload = {
            "project": {"name": "Standalone"},
            "requirements": [{"id": ident, "title": "One"}],
        }
        base = "https://example.org/custom#"
        project_iri = URIRef(base + "project")
        graph = json_to_graph(payload, schema.root, project_iri, base)
        data = graph_to_json(graph, schema.root, URIRef("https://example.org/other#project"))
        self.assertEqual(data["project"]["name"], "Standalone")
        self.assertEqual(data["requirements"][0]["id"], ident)


if __name__ == "__main__":
    unittest.main()
