import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from se_design.cli import main
from se_design.planning.markdown import (
    PlanMarkdownError,
    decode_plan_markdown,
    render_plan_markdown,
)
from se_design.planning.operations import decode_plan
from se_design.planning.model import validate_portable_model

GOLDEN_DIR = Path(__file__).resolve().parent / "golden" / "plans"


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


def without_plan_id(plan):
    return {key: value for key, value in plan.items() if key != "id"}


def without_empty_lists(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if isinstance(item, list) and not item:
                continue
            cleaned[key] = without_empty_lists(item)
        return cleaned
    if isinstance(value, list):
        return [without_empty_lists(item) for item in value]
    return value


class PlanGoldenMasterTests(unittest.TestCase):
    def decode_golden(self, stem, plan_id):
        text = (GOLDEN_DIR / f"{stem}.md").read_text(encoding="utf-8")
        expected = json.loads(
            (GOLDEN_DIR / f"{stem}.expected.json").read_text(encoding="utf-8")
        )
        report = decode_plan_markdown(text, plan_id=plan_id)
        self.assertEqual(report, expected)
        return report

    def test_01_basic_golden_extraction_and_roundtrip(self):
        report = self.decode_golden("01_basic", "01m00000000000000000000000")
        plan = report["plan"]
        self.assertEqual(plan["title"], "Basic Delivery Plan")
        self.assertEqual(plan["items"][0]["kind"], "phase")
        self.assertEqual(plan["items"][0]["children"][0]["kind"], "section")
        self.assertEqual(
            plan["items"][0]["children"][0]["children"][0]["kind"], "step"
        )
        self.assertEqual(report["warnings"], [])
        rendered = render_plan_markdown(plan)
        self.assertEqual(
            decode_plan_markdown(rendered, plan_id=plan["id"]), report
        )

    def test_02_nested_fields_golden_extraction_and_roundtrip(self):
        report = self.decode_golden("02_nested_fields", "01m00000000000000000000009")
        plan = report["plan"]
        alpha = plan["items"][0]
        beta = plan["items"][1]
        self.assertEqual(alpha["title"], "Alpha")
        self.assertEqual(beta["title"], "Beta")
        interview = alpha["children"][0]["children"][0]
        self.assertEqual(interview["title"], "Interview users")
        self.assertEqual(
            interview["dependsOn"], ["01m00000000000000000000011"]
        )
        self.assertEqual(
            interview["addresses"], ["requirements", "design/elements"]
        )
        self.assertEqual(
            interview["produces"], ["user-notes.md", "interview-log.md"]
        )
        self.assertEqual(interview["exitCriteria"], ["Findings are reviewed."])
        self.assertIn("- **Risk:** Scheduling may slip.", interview["note"])
        self.assertIn("sample code fence", interview["note"])
        self.assertEqual(report["warnings"], [])
        rendered = render_plan_markdown(plan)
        self.assertEqual(
            decode_plan_markdown(rendered, plan_id=plan["id"]), report
        )

    def test_03_full_golden_extraction_and_roundtrip(self):
        report = self.decode_golden("03_full", "01m00000000000000000000109")
        plan = report["plan"]
        self.assertEqual(plan["status"], "active")
        self.assertEqual(plan["realizes"], "01m00000000000000000000100")
        self.assertEqual(plan["result"], "01m00000000000000000000101")
        self.assertIn("plan note fence", plan["note"])
        foundation = plan["items"][0]
        research = foundation["children"][0]
        deeper_step = research["children"][1]["children"][0]
        self.assertEqual(deeper_step["kind"], "step")
        self.assertEqual(deeper_step["title"], "Record decisions")
        architecture = foundation["children"][1]
        self.assertEqual(architecture["children"][0]["kind"], "milestone")
        self.assertEqual(
            architecture["children"][1]["children"][0]["title"], "Draft API"
        )
        self.assertEqual(report["warnings"], [])
        rendered = render_plan_markdown(plan)
        self.assertEqual(
            decode_plan_markdown(rendered, plan_id=plan["id"]), report
        )

    def test_04_invalid_nesting_golden_error(self):
        expected = json.loads(
            (GOLDEN_DIR / "04_invalid_nesting.expected.json").read_text(
                encoding="utf-8"
            )
        )
        text = (GOLDEN_DIR / "04_invalid_nesting.md").read_text(encoding="utf-8")
        with self.assertRaises(PlanMarkdownError) as caught:
            decode_plan_markdown(text)
        self.assertEqual(caught.exception.message, expected["error"])
        self.assertEqual(caught.exception.line, expected["line"])
        self.assertEqual(caught.exception.column, expected["column"])

    def test_06_complex_edges_golden_extraction_warnings_and_crlf(self):
        report = self.decode_golden(
            "05_complex_edges", "01m00000000000000000000019"
        )
        plan = report["plan"]
        self.assertEqual(plan["summary"], "Final summary.")
        self.assertIn("- **Unknown plan field:** ignored into note", plan["note"])
        gather = plan["items"][0]["children"][0]["children"][0]
        self.assertEqual(gather["description"], "Final description.")
        self.assertEqual(gather["dependsOn"], [])
        self.assertEqual(
            gather["addresses"], ["requirements", "requirements", "design"]
        )
        self.assertEqual(gather["entryCriteria"], ["Start one.", "Start two."])
        self.assertEqual(gather["exitCriteria"], ["Done one.", "Done two."])
        self.assertIn("- **Mystery field:** ignored as note", gather["note"])
        nested = gather["children"][0]
        self.assertEqual(nested["dependsOn"][0], "Gather input")
        self.assertEqual(nested["addresses"], [])
        self.assertIn("## Phase: Fake heading in fence", nested["note"])
        self.assertEqual(
            report["warnings"],
            [
                "plan node '01m00000000000000000000023': unresolved dependency "
                "'External vendor review' preserved as text"
            ],
        )

        crlf_text = (GOLDEN_DIR / "05_complex_edges.md").read_text(
            encoding="utf-8"
        ).replace("\n", "\r\n")
        crlf_report = decode_plan_markdown(
            crlf_text, plan_id="01m00000000000000000000019"
        )
        self.assertEqual(crlf_report, report)

        rendered = render_plan_markdown(plan)
        self.assertEqual(
            without_empty_lists(
                decode_plan_markdown(rendered, plan_id=plan["id"])
            ),
            without_empty_lists(report),
        )

    def test_07_invalid_golden_error_cases(self):
        for stem in (
            "04_invalid_nesting",
            "06_dependency_cycle",
            "07_duplicate_node_id",
            "08_missing_h1",
            "09_wrong_nesting",
            "12_self_dependency",
            "13_empty_node_title",
            "14_duplicate_h1",
        ):
            with self.subTest(stem=stem):
                expected = json.loads(
                    (GOLDEN_DIR / f"{stem}.expected.json").read_text(
                        encoding="utf-8"
                    )
                )
                text = (GOLDEN_DIR / f"{stem}.md").read_text(
                    encoding="utf-8"
                )
                with self.assertRaises(PlanMarkdownError) as caught:
                    decode_plan_markdown(text)
                self.assertEqual(caught.exception.message, expected["error"])
                self.assertEqual(caught.exception.line, expected["line"])
                self.assertEqual(caught.exception.column, expected["column"])

    def test_08_edge_golden_into_project_preserves_warnings_and_render(self):
        expected = json.loads(
            (GOLDEN_DIR / "05_complex_edges.expected.json").read_text(
                encoding="utf-8"
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _out, err = run_cli("init", str(project), "--name", "Edge Project")
            self.assertEqual(code, 0, err)
            report = decode_plan(
                str(project), input=str(GOLDEN_DIR / "05_complex_edges.md")
            )
            self.assertEqual(report["nodeCount"], 7)
            for warning in expected["warnings"]:
                self.assertIn(warning, report["warnings"])
            data = json.loads(run_cli("export", "--project", str(project))[1])
            plan = data["plans"][0]
            self.assertEqual(
                without_plan_id(without_empty_lists(plan)),
                without_plan_id(without_empty_lists(expected["plan"])),
            )
            code, rendered_out, err = run_cli(
                "plan", "render", "--project", str(project), "--plan", plan["id"]
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(
                without_empty_lists(
                    decode_plan_markdown(
                        rendered_out, plan_id=plan["id"]
                    )["plan"]
                ),
                without_empty_lists(plan),
            )

    def test_09_reference_resolution_with_project_data(self):
        module_id = "01m00000000000000000000101"
        requirement_id = "01m00000000000000000000102"
        element_id = "01m00000000000000000000103"
        expected = json.loads(
            (GOLDEN_DIR / "10_reference_resolution.expected.json").read_text(
                encoding="utf-8"
            )
        )
        payload = {
            "project": {
                "name": "Reference Project",
                "label": "Reference Project",
            },
            "modules": [
                {
                    "id": module_id,
                    "name": "Task Core",
                    "responsibility": "Stores tasks.",
                }
            ],
            "requirements": [
                {
                    "id": requirement_id,
                    "title": "Add tasks",
                    "description": "One user can add tasks.",
                }
            ],
            "elements": [
                {
                    "id": element_id,
                    "name": "Task Store",
                    "description": "Stores tasks.",
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _out, err = run_cli(
                "init", str(project), "--name", "Reference Project"
            )
            self.assertEqual(code, 0, err)
            code, _out, err = run_cli(
                "import",
                "--project",
                str(project),
                "--json",
                json.dumps(payload),
            )
            self.assertEqual(code, 0, err)

            report = decode_plan(
                str(project),
                input=str(GOLDEN_DIR / "10_reference_resolution.md"),
            )
            self.assertEqual(report["nodeCount"], 3)
            self.assertEqual(
                report["warnings"],
                [
                    "line 17 dependsOn: unresolved reference "
                    "'01m00000000000000000000211' preserved as text",
                    "line 18 produces: unresolved reference "
                    "'module-report.md' preserved as text",
                ],
            )
            data = json.loads(run_cli("export", "--project", str(project))[1])
            plan = data["plans"][0]
            step = plan["items"][0]["children"][0]["children"][0]
            self.assertEqual(step["owner"], f"modules/{module_id}")
            self.assertEqual(
                step["addresses"],
                [
                    f"requirements/{requirement_id}",
                    f"modules/{module_id}",
                    f"modules/{module_id}",
                    f"elements/{element_id}",
                ],
            )
            self.assertEqual(
                step["dependsOn"], ["01m00000000000000000000211"]
            )
            self.assertEqual(step["produces"], ["module-report.md"])
            self.assertEqual(
                without_plan_id(plan),
                without_plan_id(expected["plan"]),
            )
            validate_portable_model(data)

            code, rendered_out, err = run_cli(
                "plan", "render", "--project", str(project), "--plan", plan["id"]
            )
            self.assertEqual(code, 0, err)
            rendered_plan = decode_plan_markdown(
                rendered_out, plan_id=plan["id"]
            )["plan"]
            self.assertEqual(rendered_plan["items"][0]["children"][0]["children"][0]["owner"], f"modules/{module_id}")

    def test_10_deep_headings_max_depth_and_render_idempotence(self):
        report = self.decode_golden(
            "11_deep_headings", "01m00000000000000000000219"
        )
        plan = report["plan"]
        phase_one = plan["items"][0]
        section = phase_one["children"][0]
        level_four = section["children"][0]
        level_five = level_four["children"][0]
        level_six = level_five["children"][0]
        self.assertEqual(level_four["title"], "Level Four")
        self.assertEqual(level_five["kind"], "step")
        self.assertEqual(level_six["kind"], "milestone")
        self.assertEqual(level_six["title"], "Level Six")
        self.assertEqual(
            section["children"][1]["title"], "Sibling Milestone"
        )
        six_hash = phase_one["children"][1]["children"][0]
        self.assertEqual(six_hash["title"], "Six Hash Step")
        direct = plan["items"][1]["children"][0]
        self.assertEqual(direct["title"], "Direct Deep Milestone")
        self.assertEqual(report["warnings"], [])
        rendered = render_plan_markdown(plan)
        decoded = decode_plan_markdown(rendered, plan_id=plan["id"])
        self.assertEqual(decoded, report)
        self.assertEqual(render_plan_markdown(decoded["plan"]), rendered)

    def test_11_matching_node_ids_update_preserves_plan_id_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _out, err = run_cli(
                "init", str(project), "--name", "Update Project"
            )
            self.assertEqual(code, 0, err)
            original = decode_plan(
                str(project), input=str(GOLDEN_DIR / "03_full.md")
            )
            self.assertTrue(original["ok"])
            original_plan_id = original["planId"]
            self.assertFalse(original["replaced"])

            updated = decode_plan(
                str(project),
                input=str(GOLDEN_DIR / "15_updated_matching_ids.md"),
            )
            self.assertTrue(updated["replaced"])
            self.assertEqual(updated["planId"], original_plan_id)
            self.assertEqual(updated["title"], "Full Delivery Plan Updated")

            code, out, err = run_cli("export", "--project", str(project))
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertEqual(len(data["plans"]), 1)
            plan = data["plans"][0]
            self.assertEqual(plan["id"], original_plan_id)
            self.assertEqual(plan["title"], "Full Delivery Plan Updated")
            self.assertEqual(plan["summary"], "Updated plan with matching node IDs.")
            self.assertEqual(
                plan["realizes"], "01m00000000000000000000100"
            )
            self.assertEqual(plan["result"], "01m00000000000000000000101")
            delivery = plan["items"][1]["children"][0]["children"][0]
            self.assertEqual(delivery["title"], "Deploy service v2")
            self.assertIn("Updated service is live.", delivery["exitCriteria"])
            validate_portable_model(data)

            code, rendered_out, err = run_cli(
                "plan", "render", "--project", str(project), "--plan", plan["id"]
            )
            self.assertEqual(code, 0, err)
            self.assertIn("- **Realizes:** 01m00000000000000000000100", rendered_out)
            self.assertIn("- **Result:** 01m00000000000000000000101", rendered_out)
            self.assertIn("#### Step: Deploy service v2", rendered_out)

    def test_05_golden_extraction_into_project_and_validation(self):
        expected = json.loads(
            (GOLDEN_DIR / "03_full.expected.json").read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            code, _out, err = run_cli("init", str(project), "--name", "Golden Project")
            self.assertEqual(code, 0, err)

            source = GOLDEN_DIR / "03_full.md"
            report = decode_plan(str(project), input=str(source))
            self.assertEqual(report["action"], "plan decode")
            self.assertTrue(report["ok"])
            self.assertEqual(report["title"], "Full Delivery Plan")
            self.assertEqual(report["nodeCount"], 12)
            self.assertEqual(
                report["planId"],
                next(
                    item["id"]
                    for item in json.loads(
                        run_cli("export", "--project", str(project))[1]
                    )["plans"]
                ),
            )

            code, out, err = run_cli("export", "--project", str(project))
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertEqual(len(data["plans"]), 1)
            plan = data["plans"][0]
            self.assertEqual(
                without_plan_id(plan), without_plan_id(expected["plan"])
            )
            validate_portable_model(data)

            code, rendered_out, err = run_cli(
                "plan", "render", "--project", str(project), "--plan", plan["id"]
            )
            self.assertEqual(code, 0, err)
            rendered_plan = decode_plan_markdown(
                rendered_out, plan_id=plan["id"]
            )["plan"]
            self.assertEqual(
                rendered_plan, decode_plan_markdown(
                    (GOLDEN_DIR / "03_full.md").read_text(encoding="utf-8"),
                    plan_id=plan["id"],
                )["plan"]
            )


if __name__ == "__main__":
    unittest.main()
