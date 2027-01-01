import io
import json
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from se_design.cli import main
from se_design.ids import is_ulid, new_ulid
from se_design.project import (
    ProjectError,
    assign_missing_ids,
    inspect_hierarchy,
)
from se_design.schema import load_scheme, validate_value


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class HierarchyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def valid_data(self):
        core = new_ulid()
        billing = new_ulid()
        entity = new_ulid()
        store = new_ulid()
        root_el = new_ulid()
        child_el = new_ulid()
        return {
            "project": {"name": "Hierarchy"},
            "data": {
                "entities": [{"id": entity, "name": "Invoice"}],
                "stores": [{"id": store, "name": "Main DB"}],
            },
            "modules": [
                {
                    "id": billing,
                    "name": "Billing",
                    "dependsOn": [core],
                    "ownedData": [entity, store, "legacy-ledger"],
                    "submodules": [
                        {"id": core, "name": "Core", "dependsOn": []}
                    ],
                }
            ],
            "elements": [
                {
                    "id": root_el,
                    "name": "Billing root",
                    "references": [child_el, "docs/billing.md"],
                    "children": [
                        {
                            "id": child_el,
                            "name": "Invoice child",
                            "references": ["https://example.org/spec"],
                        }
                    ],
                }
            ],
        }

    def test_valid_modular_and_hierarchical_data_passes(self):
        data = self.valid_data()
        validate_value(self.schema.root, data, "project", require_required=True)
        stats = inspect_hierarchy(data)
        self.assertEqual(
            stats,
            {
                "modules": 2,
                "maxModuleDepth": 2,
                "elements": 2,
                "maxElementDepth": 2,
                "moduleDependencies": 1,
            },
        )

    def test_module_validation_errors(self):
        data = self.valid_data()
        module = data["modules"][0]
        module["dependsOn"] = [new_ulid()]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("depends on unknown module", str(ctx.exception))

        data = self.valid_data()
        module = data["modules"][0]
        module["dependsOn"] = [module["id"]]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("dependency cycle", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["submodules"][0]["id"] = data["modules"][0]["id"]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("duplicate module id", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["id"] = "billing"
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("lowercase ULID", str(ctx.exception))

        data = self.valid_data()
        del data["modules"][0]["submodules"][0]["id"]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("missing id", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["dependsOn"] = ["core"]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("lowercase ULID", str(ctx.exception))

    def test_module_owned_data_validation(self):
        data = self.valid_data()
        data["modules"][0]["ownedData"] = [new_ulid()]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("owns unknown data", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["ownedData"] = [""]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("invalid ownedData reference", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["ownedData"] = [new_ulid().upper()]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("invalid ownedData ULID", str(ctx.exception))

        data = self.valid_data()
        data["modules"][0]["ownedData"] = ["legacy-ledger"]
        inspect_hierarchy(data)

    def test_element_validation_errors(self):
        data = self.valid_data()
        data["elements"][0]["children"][0]["id"] = data["elements"][0]["id"]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("duplicate element id", str(ctx.exception))

        data = self.valid_data()
        data["elements"][0]["id"] = "E-1"
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("lowercase ULID", str(ctx.exception))

        data = self.valid_data()
        del data["elements"][0]["children"][0]["id"]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("missing id", str(ctx.exception))

        data = self.valid_data()
        data["elements"][0]["references"] = [new_ulid()]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("unknown reference", str(ctx.exception))

        data = self.valid_data()
        data["elements"][0]["references"] = [new_ulid().upper()]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("invalid reference ULID", str(ctx.exception))

        data = self.valid_data()
        data["elements"][0]["references"] = [""]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("invalid reference", str(ctx.exception))

        data = self.valid_data()
        data["elements"][0]["references"] = ["docs/billing.md"]
        inspect_hierarchy(data)

    def test_large_module_tree_with_chain_dependencies(self):
        ids = [new_ulid() for _ in range(200)]
        modules = []
        for i, ident in enumerate(ids):
            modules.append(
                {
                    "id": ident,
                    "name": f"Module {i}",
                    "dependsOn": [ids[i - 1]] if i else [],
                }
            )
        data = {"modules": modules}
        stats = inspect_hierarchy(data)
        self.assertEqual(stats["modules"], 200)
        self.assertEqual(stats["moduleDependencies"], 199)
        modules[0]["dependsOn"] = [ids[-1]]
        with self.assertRaises(ProjectError) as ctx:
            inspect_hierarchy(data)
        self.assertIn("dependency cycle", str(ctx.exception))

    def test_validation_and_id_assignment_are_iterative_for_deep_trees(self):
        depth = 1500
        root = {"name": "L1"}
        current = root
        for i in range(2, depth + 1):
            child = {"name": f"L{i}"}
            current["children"] = [child]
            current = child
        payload = {
            "project": {"name": "Deep"},
            "elements": [root],
            "modules": [
                {"name": "Root module", "submodules": [{"name": "Child module"}]}
            ],
        }
        # These functions must not hit Python's recursion limit at 1500 levels.
        assign_missing_ids(self.schema.root, payload, "project")
        validate_value(self.schema.root, payload, "project", require_required=True)
        stats = inspect_hierarchy(payload)
        self.assertEqual(stats["elements"], depth)
        self.assertEqual(stats["maxElementDepth"], depth)
        self.assertEqual(stats["modules"], 2)
        self.assertEqual(stats["maxModuleDepth"], 2)
        self.assertTrue(is_ulid(payload["elements"][0]["id"]))

    def test_cli_deep_edit_and_large_project_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _, err = run_cli("init", str(project), "--name", "Large")
            self.assertEqual(code, 0, err)

            root = {"name": "L1"}
            current = root
            for i in range(2, 61):
                child = {"name": f"L{i}"}
                current["children"] = [child]
                current = child
            payload = {
                "project": {"name": "Large"},
                "requirements": [{"title": f"Requirement {i}"} for i in range(250)],
                "modules": [{"name": "Core"}, {"name": "Billing"}],
                "elements": [root],
            }
            payload_file = Path(tmp) / "payload.json"
            payload_file.write_text(json.dumps(payload), encoding="utf-8")
            code, _, err = run_cli(
                "import", "--project", str(project), "--json", f"@{payload_file}"
            )
            self.assertEqual(code, 0, err)

            code, out, err = run_cli("export", "--project", str(project))
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            node = data["elements"][0]
            path = ["elements", node["id"]]
            for _ in range(59):
                node = node["children"][0]
                path.extend(["children", node["id"]])
            code, out, err = run_cli(
                "update", "/".join(path), "--project", str(project),
                "--json", '{"status":"accepted"}'
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["value"]["status"], "accepted")

            code, out, err = run_cli(
                "list", "requirements", "--project", str(project),
                "--offset", "245", "--limit", "50", "--json"
            )
            self.assertEqual(code, 0, err)
            page = json.loads(out)
            self.assertEqual(page["count"], 250)
            self.assertEqual(page["returned"], 5)
            self.assertTrue(all("value" not in item for item in page["items"]))
            code, out, err = run_cli(
                "list", "requirements", "--project", str(project),
                "--offset", "0", "--limit", "1", "--values", "--json"
            )
            self.assertEqual(code, 0, err)
            self.assertIn("value", json.loads(out)["items"][0])

            started = time.perf_counter()
            code, out, err = run_cli("build", "--project", str(project), "--json")
            elapsed = time.perf_counter() - started
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertEqual(report["mode"], "split")
            self.assertEqual(report["stats"]["maxElementDepth"], 60)
            self.assertEqual(report["stats"]["elements"], 60)
            self.assertGreater(report["stats"]["singleDocumentBytes"], 0)
            self.assertLess(elapsed, 30)

    def test_cli_build_rejects_invalid_hierarchy(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _, err = run_cli("init", str(project), "--name", "Bad Modules")
            self.assertEqual(code, 0, err)
            missing = new_ulid()
            payload = {
                "project": {"name": "Bad Modules"},
                "modules": [{"name": "Billing", "dependsOn": [missing]}],
            }
            code, _, err = run_cli(
                "import", "--project", str(project), "--json", json.dumps(payload)
            )
            self.assertEqual(code, 0, err)
            code, out, err = run_cli("build", "--project", str(project), "--json")
            self.assertEqual(code, 2)
            self.assertIn("depends on unknown module", err)
            self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
