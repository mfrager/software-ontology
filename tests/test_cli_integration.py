import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from se_design.cli import main
from se_design.ids import is_ulid
from se_design.project import inspect_hierarchy, load_project


def run_cli(*args, stdin_text=None):
    out = io.StringIO()
    err = io.StringIO()
    old_stdin = sys.stdin
    if stdin_text is not None:
        sys.stdin = io.StringIO(stdin_text)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
    finally:
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()


class CliIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, out, err = run_cli("init", str(self.project), "--name", "Integration")
        self.assertEqual(code, 0, err)
        self.init_report = json.loads(out)

    def write_json(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def test_payload_file_stdin_and_readable_outputs(self):
        payload_file = self.write_json("requirement.json", {"title": "From file"})
        code, out, err = run_cli(
            "add", "requirements", "--project", str(self.project),
            "--json", f"@{payload_file}",
        )
        self.assertEqual(code, 0, err)
        req_id = json.loads(out)["value"]["id"]
        self.assertTrue(is_ulid(req_id))

        update_file = self.write_json("update.json", {"priority": "high"})
        code, out, err = run_cli(
            "update", f"requirements/{req_id}", "--project", str(self.project),
            "--json", f"@{update_file}",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["value"]["priority"], "high")

        code, out, err = run_cli(
            "add", "requirements", "--project", str(self.project),
            "--json", "-", stdin_text='{"title":"From stdin"}',
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(is_ulid(json.loads(out)["value"]["id"]))

        # import from stdin
        code, exported, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        data = json.loads(exported)
        data["requirements"].append({"title": "Imported via stdin"})
        code, out, err = run_cli(
            "import", "--project", str(self.project),
            "--json", "-", stdin_text=json.dumps(data),
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["ok"])
        code, exported, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(len(json.loads(exported)["requirements"]), 3)

        # tree and list readable output and JSON output
        code, out, err = run_cli("tree", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.assertIn("- Project", out)
        code, out, err = run_cli("tree", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        self.assertIn("children", json.loads(out))

        code, out, err = run_cli("list", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.assertIn("Project sections:", out)
        code, out, err = run_cli("list", "requirements", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.assertIn("From file", out)
        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["count"], 3)

    def test_data_errors_return_exit_code_2(self):
        code, out, err = run_cli("add", "requirements", "--project", str(self.project), "--json", "{bad json")
        self.assertEqual(code, 2)
        self.assertIn("invalid JSON", err)
        self.assertEqual(out, "")

        code, out, err = run_cli("add", "unknown-field", "--project", str(self.project), "--json", "{}")
        self.assertEqual(code, 2)
        self.assertIn("unknown field", err)

        code, out, err = run_cli("export", "--project", str(self.root / "missing"))
        self.assertEqual(code, 2)
        self.assertIn("not a project directory", err)

        code, out, err = run_cli("remove", "project/name", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("missing required field", err)

    def test_full_lifecycle(self):
        modules_file = self.write_json("core-module.json", {"name": "Core"})
        code, out, err = run_cli(
            "add", "modules", "--project", str(self.project),
            "--json", f"@{modules_file}",
        )
        self.assertEqual(code, 0, err)
        core_id = json.loads(out)["value"]["id"]

        billing = {"name": "Billing", "dependsOn": [core_id]}
        code, out, err = run_cli(
            "add", "modules", "--project", str(self.project),
            "--json", "-", stdin_text=json.dumps(billing),
        )
        self.assertEqual(code, 0, err)
        billing_id = json.loads(out)["value"]["id"]

        req_file = self.write_json("req.json", {"title": "Create tasks"})
        code, out, err = run_cli(
            "add", "requirements", "--project", str(self.project),
            "--json", f"@{req_file}",
        )
        self.assertEqual(code, 0, err)
        req_id = json.loads(out)["value"]["id"]

        code, out, err = run_cli(
            "add", "elements", "--project", str(self.project),
            "--json", "-", stdin_text='{"name":"Billing root"}',
        )
        self.assertEqual(code, 0, err)
        root_id = json.loads(out)["value"]["id"]

        child_file = self.write_json(
            "child.json", {"name": "Invoice child", "references": [req_id]}
        )
        code, out, err = run_cli(
            "add", f"elements/{root_id}/children", "--project", str(self.project),
            "--json", f"@{child_file}",
        )
        self.assertEqual(code, 0, err)
        child_id = json.loads(out)["value"]["id"]

        code, out, err = run_cli(
            "list", "requirements", "--project", str(self.project), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["count"], 1)
        code, out, err = run_cli(
            "list", f"elements/{root_id}/children", "--project", str(self.project),
            "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["count"], 1)

        status_file = self.write_json("status.json", {"status": "accepted"})
        code, out, err = run_cli(
            "update", f"elements/{root_id}/children/{child_id}",
            "--project", str(self.project), "--json", f"@{status_file}",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["value"]["status"], "accepted")

        exported_file = self.root / "exported.json"
        code, out, err = run_cli(
            "export", "--project", str(self.project), "--output", str(exported_file)
        )
        self.assertEqual(code, 0, err)
        exported = json.loads(exported_file.read_text(encoding="utf-8"))

        rdf_file = self.root / "converted.ttl"
        json_file = self.root / "roundtrip.json"
        code, _, err = run_cli(
            "convert", "--from", "json", "--to", "rdf",
            "--project", str(self.project),
            "--input", str(exported_file), "--output", str(rdf_file),
        )
        self.assertEqual(code, 0, err)
        code, _, err = run_cli(
            "convert", "--from", "rdf", "--to", "json",
            "--project", str(self.project),
            "--input", str(rdf_file), "--output", str(json_file),
        )
        self.assertEqual(code, 0, err)
        roundtrip = json.loads(json_file.read_text(encoding="utf-8"))
        self.assertEqual(roundtrip, exported)

        code, _, err = run_cli(
            "import", "--project", str(self.project),
            "--json", f"@{json_file}",
        )
        self.assertEqual(code, 0, err)
        code, final_out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        final_data = json.loads(final_out)
        self.assertEqual(final_data, exported)
        billing_module = next(m for m in final_data["modules"] if m["id"] == billing_id)
        self.assertEqual(billing_module["dependsOn"], [core_id])
        self.assertEqual(final_data["modules"][0]["id"], core_id)

        code, out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "single")
        design_spec = self.project / "design" / "design-spec.md"
        self.assertTrue(design_spec.is_file())
        text = design_spec.read_text(encoding="utf-8")
        self.assertIn("Billing", text)
        self.assertIn("Invoice child", text)
        self.assertIn("Create tasks", text)

        code, _, err = run_cli("build", "--project", str(self.project), "--split")
        self.assertEqual(code, 0, err)
        index = (self.project / "design" / "index.md").read_text(encoding="utf-8")
        self.assertIn("Document Map", index)

        code, out, err = run_cli("migrate", "--project", str(self.project))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["mapped"], 0)

        _, _, _, _, data = load_project(str(self.project))
        stats = inspect_hierarchy(data)
        self.assertEqual(stats["modules"], 2)
        self.assertEqual(stats["elements"], 2)
        self.assertEqual(stats["moduleDependencies"], 1)

    def test_unsafe_project_paths_are_rejected(self):
        config_path = self.project / "project.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        outside = self.root / "outside-design"
        config["designDir"] = "../outside-design"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        code, out, err = run_cli("build", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("stay inside the project", err)
        self.assertFalse(outside.exists())

        config = json.loads((self.project / "project.json").read_text(encoding="utf-8"))
        config["designDir"] = "design"
        config["storage"] = "sharded"
        config["shardDir"] = "../outside-shards"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        code, out, err = run_cli("export", "--project", str(self.project))
        self.assertEqual(code, 2)
        self.assertIn("shardDir", err)


if __name__ == "__main__":
    unittest.main()
