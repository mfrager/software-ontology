import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from se_design.cli import main
from se_design.ids import is_ulid, new_ulid
from se_design.project import assign_missing_ids
from se_design.render import render_documents, render_markdown
from se_design.schema import load_scheme


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


def markdown_links(text):
    return re.findall(r"\[[^\]]*\]\(([^)]+)\)", text)


class RenderPhase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def make_project(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        project = Path(tmp.name) / "project"
        code, _, err = run_cli("init", str(project), "--name", "Render Project")
        self.assertEqual(code, 0, err)
        return project

    def import_payload(self, project, payload):
        code, out, err = run_cli(
            "import", "--project", str(project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def small_payload(self):
        req_id = new_ulid()
        module_id = new_ulid()
        dep_id = new_ulid()
        element_id = new_ulid()
        child_id = new_ulid()
        return {
            "project": {
                "name": "Task Manager",
                "label": "Task Manager",
                "description": "A small task manager.",
                "version": "1.0.0",
            },
            "requirements": [
                {
                    "id": req_id,
                    "title": "Create tasks",
                    "description": "Users can create a task.",
                    "priority": "high",
                    "mandatory": True,
                    "acceptanceCriteria": [
                        {"description": "A valid task is saved."}
                    ],
                }
            ],
            "modules": [
                {
                    "id": module_id,
                    "name": "Billing",
                    "responsibility": "Owns invoices.",
                    "publicInterface": "billing API",
                    "dependsOn": [dep_id],
                    "ownedData": ["external-ledger"],
                    "submodules": [{"id": dep_id, "name": "Core"}],
                }
            ],
            "elements": [
                {
                    "id": element_id,
                    "name": "Billing root",
                    "kind": "module",
                    "summary": "Root element summary.",
                    "details": [{"key": "owner", "value": "Payments team"}],
                    "children": [
                        {
                            "id": child_id,
                            "name": "Invoice entity",
                            "kind": "entity",
                            "references": ["docs/billing.md"],
                            "children": [],
                        }
                    ],
                }
            ],
            "bootstrap": {
                "description": "Set up the workspace.",
                "prerequisites": ["Python 3.10"],
                "steps": [{"order": 1, "action": "pip install -e ."}],
                "verification": ["se-design --help"],
            },
            "build": {
                "toolchain": "Python 3.10",
                "commands": ["pytest"],
                "output": "dist",
            },
            "openQuestions": [{"id": new_ulid(), "question": "How are refunds handled?"}],
            "glossary": [{"term": "Task", "definition": "A unit of work."}],
        }

    def test_single_document_content_titles_and_missing_fields(self):
        project = self.make_project()
        payload = self.small_payload()
        self.import_payload(project, payload)
        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "single")
        self.assertEqual(report["relativeOutput"], "design/design-spec.md")
        text = (project / "design" / "design-spec.md").read_text(encoding="utf-8")

        # Only populated top-level sections follow the scheme order.
        top_headings = [line[3:] for line in text.splitlines() if line.startswith("## ")]
        self.assertEqual(top_headings[0], "Project Metadata")
        expected_sections = [
            child.label
            for child in self.schema.root.children
            if child.key != "project" and child.key in payload
        ]
        self.assertEqual(top_headings[1:], expected_sections)

        # Readable titles are used, not ULIDs. ULIDs stay in metadata.
        headings = [line for line in text.splitlines() if line.startswith("#")]
        req_id = payload["requirements"][0]["id"]
        self.assertIn("### Create tasks", headings)
        self.assertNotIn(f"### {req_id}", headings)
        self.assertIn(f"- **Identifier:** {req_id}", text)
        self.assertIn("### Billing", headings)
        self.assertNotIn("### " + payload["modules"][0]["id"], headings)
        self.assertIn("### How are refunds handled?", headings)

        # Requirements, modules, elements, bootstrap, and build content is present.
        self.assertIn("A valid task is saved.", text)
        self.assertIn("billing API", text)
        self.assertIn("billing API", text)
        self.assertIn("#### Submodules", text)
        self.assertIn("### Core", text)
        self.assertIn("### Billing root", text)
        self.assertIn("#### Details", text)
        self.assertIn("owner", text)
        self.assertIn("### Invoice entity", text)
        self.assertIn("Set up the workspace.", text)
        self.assertIn("pip install -e .", text)
        self.assertIn("pytest", text)

        # Empty sections and missing fields are omitted by default.
        self.assertNotIn("## Goals", text)
        self.assertNotIn("_Not specified._", text)
        self.assertIn("- **Priority:** high", text)
        self.assertIn("#### Acceptance Criteria", text)

    def test_single_and_split_switching_cleans_stale_files(self):
        project = self.make_project()
        self.import_payload(project, self.small_payload())
        design = project / "design"

        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        report_single = json.loads(out)
        manifest = json.loads((design / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "single")
        self.assertEqual(manifest["documents"], ["design-spec.md"])
        self.assertEqual(manifest["schemaVersion"], self.schema.version)
        first_doc = (design / "design-spec.md").read_bytes()
        first_manifest = (design / "manifest.json").read_bytes()

        # Repeated build is byte-identical.
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual((design / "design-spec.md").read_bytes(), first_doc)
        self.assertEqual((design / "manifest.json").read_bytes(), first_manifest)

        # Force split mode: old single document is removed; index links resolve.
        code, out, err = run_cli("build", "--project", str(project), "--split", "--json")
        self.assertEqual(code, 0, err)
        report_split = json.loads(out)
        self.assertEqual(report_split["mode"], "split")
        self.assertFalse((design / "design-spec.md").exists())
        index = (design / "index.md").read_text(encoding="utf-8")
        self.assertIn("## Project Scale", index)
        self.assertIn("## Document Map", index)
        links = [link for link in markdown_links(index) if not link.startswith(("http://", "https://", "#"))]
        self.assertTrue(links)
        for link in links:
            self.assertTrue((design / link).is_file(), link)
        manifest = json.loads((design / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "split")
        self.assertIn("index.md", manifest["documents"])
        for doc in manifest["documents"]:
            self.assertTrue((design / doc).is_file(), doc)
        self.assertTrue((design / "sections").is_dir())

        # Switch back to single mode: stale section files and index are removed.
        code, _, err = run_cli("build", "--project", str(project), "--single", "--json")
        self.assertEqual(code, 0, err)
        self.assertTrue((design / "design-spec.md").is_file())
        self.assertFalse((design / "index.md").exists())
        self.assertFalse((design / "sections").exists())
        manifest = json.loads((design / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["mode"], "single")
        self.assertEqual(manifest["documents"], ["design-spec.md"])

    def test_large_project_auto_split_chunk_boundaries_and_ranges(self):
        project = self.make_project()
        payload = {
            "project": {"name": "Large Render"},
            "requirements": [
                {"id": new_ulid(), "title": f"Requirement {i + 1}"}
                for i in range(250)
            ],
        }
        self.import_payload(project, payload)
        design = project / "design"

        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "split")
        self.assertEqual(report["stats"]["maxTopLevelArray"], 250)
        self.assertEqual(report["stats"]["sections"], 1)
        expected_parts = [
            "sections/03-requirements-part-001.md",
            "sections/03-requirements-part-002.md",
            "sections/03-requirements-part-003.md",
        ]
        for rel in expected_parts:
            self.assertIn(rel, report["relativeDocuments"])
            self.assertTrue((design / rel).is_file(), rel)
        index = (design / "index.md").read_text(encoding="utf-8")
        for rel in expected_parts:
            self.assertIn(rel, markdown_links(index))
        part1 = (design / expected_parts[0]).read_text(encoding="utf-8")
        part2 = (design / expected_parts[1]).read_text(encoding="utf-8")
        part3 = (design / expected_parts[2]).read_text(encoding="utf-8")
        self.assertIn("Items 1–100 of 250", part1)
        self.assertIn("Items 101–200 of 250", part2)
        self.assertIn("Items 201–250 of 250", part3)
        self.assertIn("Requirement 1", part1)
        self.assertNotIn("Requirement 101", part1)
        self.assertIn("Requirement 101", part2)
        self.assertIn("Requirement 250", part3)

        # Custom chunk size changes part boundaries and cleans old part files.
        code, out, err = run_cli(
            "build", "--project", str(project), "--chunk-size", "60", "--json"
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        req_docs = [d for d in report["relativeDocuments"] if "requirements-part-" in d]
        self.assertEqual(len(req_docs), 5)
        self.assertTrue((design / "sections/03-requirements-part-001.md").is_file())
        for rel in req_docs:
            self.assertTrue((design / rel).is_file(), rel)
        self.assertFalse((design / "sections/03-requirements-part-006.md").exists())
        part5 = (design / req_docs[-1]).read_text(encoding="utf-8")
        self.assertIn("Items 241–250 of 250", part5)

        # --single overrides auto split and removes split files.
        code, out, err = run_cli("build", "--project", str(project), "--single", "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["mode"], "single")
        self.assertTrue((design / "design-spec.md").is_file())
        self.assertFalse((design / "index.md").exists())
        self.assertFalse((design / "sections").exists())

    def test_deep_recursive_modules_and_elements_render(self):
        depth = 1100
        module = {"name": "M1"}
        current = module
        for i in range(2, depth + 1):
            child = {"name": f"M{i}"}
            current["submodules"] = [child]
            current = child
        element = {"name": "L1"}
        current = element
        for i in range(2, depth + 1):
            child = {"name": f"L{i}"}
            current["children"] = [child]
            current = child
        data = {
            "project": {"name": "Deep"},
            "modules": [module],
            "elements": [element],
        }
        assign_missing_ids(self.schema.root, data, "project")
        config = {"name": "Deep"}
        text = render_markdown(data, self.schema.root, config)
        self.assertIn("M1100", text)
        self.assertIn("L1100", text)
        self.assertIsNone(re.search(r"^#{7,} ", text, flags=re.MULTILINE))
        mode, files, stats = render_documents(data, self.schema.root, config, split=False)
        self.assertEqual(mode, "single")
        self.assertEqual(stats["maxModuleDepth"], depth)
        self.assertEqual(stats["maxElementDepth"], depth)
        self.assertIn("L1100", files["design-spec.md"])

    def test_missing_sections_and_fields_are_stable(self):
        first = render_markdown(
            {"project": {"name": "Minimal"}},
            self.schema.root,
            {"name": "Minimal"},
        )
        second = render_markdown(
            {"project": {"name": "Minimal"}},
            self.schema.root,
            {"name": "Minimal"},
        )
        self.assertEqual(first, second)
        self.assertIn("## Project Metadata", first)
        self.assertIn("- **Name:** Minimal", first)
        self.assertNotIn("## Glossary", first)
        self.assertNotIn("_Not specified._", first)
        self.assertNotIn("- **Summary:**", first)

    def test_build_report_text_and_json_fields(self):
        project = self.make_project()
        self.import_payload(project, self.small_payload())
        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        for key in (
            "output", "mode", "relativeOutput", "documents", "relativeDocuments",
            "sections", "stats", "schemaVersion",
        ):
            self.assertIn(key, report)
        self.assertTrue(Path(report["output"]).is_file())
        self.assertEqual(report["relativeOutput"], "design/design-spec.md")

        code, out, err = run_cli("build", "--project", str(project))
        self.assertEqual(code, 0, err)
        self.assertIn("Generated ", out)
        self.assertIn("Mode: single; documents: 1", out)
        self.assertIn("Scale:", out)
        self.assertIn("module dependencies", out)

    def test_failed_build_leaves_previous_design_files_unchanged(self):
        project = self.make_project()
        self.import_payload(project, self.small_payload())
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        design = project / "design"
        before = {
            path.relative_to(design).as_posix(): path.read_bytes()
            for path in design.rglob("*")
            if path.is_file()
        }

        missing = new_ulid()
        payload = {
            "project": {"name": "Render Project"},
            "modules": [{"name": "Bad", "dependsOn": [missing]}],
        }
        self.import_payload(project, payload)
        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 2)
        self.assertIn("depends on unknown module", err)
        self.assertEqual(out, "")
        after = {
            path.relative_to(design).as_posix(): path.read_bytes()
            for path in design.rglob("*")
            if path.is_file()
        }
        self.assertEqual(after, before)


if __name__ == "__main__":
    unittest.main()
