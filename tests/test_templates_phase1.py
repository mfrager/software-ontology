import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from rdflib import Graph, Namespace

from se_design.cli import main
from se_design.ids import new_ulid
from se_design.render import render_documents, render_markdown
from se_design.schema import load_scheme
from se_design.templates import (
    TMPL,
    TemplateError,
    default_template_path,
    load_default_template_set,
    load_template_set,
)

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


BASE_TTL = """@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ex: <https://example.org/t#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


class TemplatePhase1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project"
        code, out, err = run_cli("init", str(self.project), "--name", "Template Project")
        self.assertEqual(code, 0, err)

    def import_payload(self, payload):
        code, out, err = run_cli(
            "import", "--project", str(self.project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def write_template(self, name, body):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(BASE_TTL + body, encoding="utf-8")
        return path

    def set_config_template(self, key, value):
        config_path = self.project / "project.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config[key] = value
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    def test_default_template_set_and_package_copies(self):
        for name in ("template-vocabulary.ttl", "template-shapes.ttl", "default-templates.ttl"):
            source = ROOT / "skos" / name
            packaged = ROOT / "se_design" / "data" / name
            self.assertTrue(source.is_file(), name)
            self.assertTrue(packaged.is_file(), name)
            self.assertEqual(source.read_bytes(), packaged.read_bytes(), name)
        self.assertTrue(default_template_path().is_file())
        graph = Graph()
        graph.parse(default_template_path(), format="turtle")
        self.assertEqual(len(list(graph.subjects(None, TMPL.TemplateSet))), 1)
        vocab = Graph()
        vocab.parse(ROOT / "skos" / "template-vocabulary.ttl", format="turtle")
        self.assertTrue(list(vocab.triples((TMPL.templateFile, None, None))))
        shapes = Graph()
        shapes.parse(ROOT / "skos" / "template-shapes.ttl", format="turtle")
        self.assertTrue(len(shapes) > 0)

        templates = load_default_template_set(self.schema)
        self.assertEqual(templates.document.output_name, "design-spec.md")
        self.assertEqual(templates.document.split_mode, "auto")
        self.assertEqual(templates.document.split_threshold, 200)
        self.assertEqual(templates.document.chunk_size, 100)
        ordered = templates.ordered_sections()
        self.assertEqual(len(ordered), len(self.schema.root.children))
        self.assertEqual(templates.missing_policy, "omit")
        self.assertEqual(templates.empty_policy, "omit")
        metadata = ordered[0]
        self.assertEqual(metadata.schema_node.key, "project")
        self.assertEqual(metadata.description_override, "")

    def test_default_omits_empty_sections_fields_and_items(self):
        title_only_id = new_ulid()
        item_id = new_ulid()
        payload = {
            "project": {
                "name": "Template Project",
                "label": "Template Project",
                "summary": "   ",
            },
            "requirements": [
                {"id": title_only_id, "title": "Create tasks", "mandatory": False},
                {"id": item_id},
            ],
            "architecture": {},
        }
        self.import_payload(payload)
        code, out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertNotIn("_Not specified._", text)
        self.assertNotIn("## Goals", text)
        self.assertNotIn("## Glossary", text)
        self.assertNotIn("## Architecture", text)
        self.assertNotIn("## Project Bootstrap", text)
        self.assertIn("## Requirements", text)
        self.assertIn("### Create tasks", text)
        self.assertIn(f"- **Identifier:** {title_only_id}", text)
        self.assertIn("- **Mandatory:** No", text)
        self.assertNotIn(f"- **Identifier:** {item_id}", text)
        self.assertNotIn("- **Description:**", text)
        self.assertNotIn("- **Priority:**", text)
        self.assertNotIn("#### Acceptance Criteria", text)
        self.assertNotIn("- **Summary:**", text)
        self.assertEqual(report["sections"], ["requirements"])
        self.assertEqual(report["stats"]["sections"], 1)
        self.assertIsNone(
            __import__("re").search(r"^#{7,} ", text, flags=__import__("re").MULTILINE)
        )

    def test_id_only_item_and_empty_nested_sections_are_omitted(self):
        data = {
            "project": {"name": "P", "label": "P"},
            "requirements": [{"id": new_ulid()}],
            "modules": [{"id": new_ulid()}],
        }
        text = render_markdown(data, self.schema.root, {"name": "P"})
        self.assertNotIn("## Requirements", text)
        self.assertNotIn("## Modules", text)
        self.assertNotIn("_Not specified._", text)
        data["modules"] = [{"id": new_ulid(), "name": "Core", "submodules": []}]
        text = render_markdown(data, self.schema.root, {"name": "P"})
        self.assertIn("## Modules", text)
        self.assertIn("### Core", text)
        self.assertNotIn("#### Submodules", text)
        only_header = render_markdown(
            {"project": {}}, self.schema.root, {"name": "Empty"}
        )
        self.assertIn("# Empty — Design Specification", only_header)
        self.assertNotIn("## ", only_header)

    def test_cli_and_config_template_selection_and_precedence(self):
        custom = self.write_template(
            "templates/cli.ttl",
            """ex:Set a tmpl:TemplateSet ; rdfs:label "CLI Set" ; tmpl:version "1" ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:outputName "design-spec.md" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 ; tmpl:label "Needs" ; tmpl:description "From CLI." ; tmpl:field ex:Title, ex:Priority .
ex:Title a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 ; tmpl:label "Need" .
ex:Priority a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementPriority ; tmpl:order 2 ; tmpl:missingPolicy "placeholder" .
""",
        )
        config = self.write_template(
            "templates/config.ttl",
            """ex:Set a tmpl:TemplateSet ; rdfs:label "Config Set" ; tmpl:version "1" ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:outputName "design-spec.md" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo "requirements" ; tmpl:order 1 ; tmpl:label "Config Needs" ; tmpl:description "From config." .
""",
        )
        self.import_payload(
            {
                "project": {"name": "Template Project", "label": "Template Project"},
                "requirements": [{"id": new_ulid(), "title": "Do it"}],
            }
        )
        self.set_config_template("template", "templates/config.ttl")
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Config Needs", text)
        self.assertIn("_From config._", text)
        self.assertIn("### Do it", text)
        self.assertIn("- **Title:** Do it", text)

        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(custom), "--json"
        )
        self.assertEqual(code, 0, err)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Needs", text)
        self.assertIn("_From CLI._", text)
        self.assertIn("- **Need:** Do it", text)
        self.assertIn("- **Priority:** _Not specified._", text)
        self.assertNotIn("- **Identifier:**", text)

        self.set_config_template("templateSet", "templates/config.ttl")
        config_path = self.project / "project.json"
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        cfg.pop("template", None)
        config_path.write_text(json.dumps(cfg), encoding="utf-8")
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Config Needs", text)

    def test_policies_static_sections_and_errors_leave_previous_output_unchanged(self):
        self.import_payload({"project": {"name": "P", "label": "P"}})
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        design = self.project / "design"
        before = {p.name: p.read_bytes() for p in design.rglob("*") if p.is_file()}

        placeholder = self.write_template(
            "templates/placeholder.ttl",
            """ex:Set a tmpl:TemplateSet ; tmpl:missingPolicy "placeholder" ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Glossary, ex:Static .
ex:Glossary a tmpl:SectionTemplate ; tmpl:appliesTo ps:Glossary ; tmpl:order 1 .
ex:Static a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals ; tmpl:order 2 ; tmpl:label "Static Goals" ; tmpl:description "Always present." ; tmpl:requiresData false .
""",
        )
        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(placeholder), "--json"
        )
        self.assertEqual(code, 0, err)
        text = (design / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Glossary", text)
        self.assertIn("## Static Goals", text)
        self.assertIn("_Always present._", text)
        self.assertIn("_Not specified._", text)

        # Restore baseline before testing failures.
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        before = {p.name: p.read_bytes() for p in design.rglob("*") if p.is_file()}

        error_section = self.write_template(
            "templates/error-section.ttl",
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Glossary .
ex:Glossary a tmpl:SectionTemplate ; tmpl:appliesTo ps:Glossary ; tmpl:missingPolicy "error" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(error_section), "--json"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("no present data", err)
        after = {p.name: p.read_bytes() for p in design.rglob("*") if p.is_file()}
        self.assertEqual(after, before)

        error_field = self.write_template(
            "templates/error-field.ttl",
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:Title .
ex:Title a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:missingPolicy "error" .
""",
        )
        self.import_payload(
            {
                "project": {"name": "P", "label": "P"},
                "requirements": [{"id": new_ulid(), "description": "No title"}],
            }
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(error_field), "--json"
        )
        self.assertEqual(code, 2)
        self.assertIn("missing value", err)

        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(self.root / "missing.ttl"), "--json"
        )
        self.assertEqual(code, 2)
        self.assertIn("cannot read template file", err)

    def test_template_config_path_safety(self):
        self.set_config_template("template", "../outside.ttl")
        code, out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("template must stay inside the project directory", err)

    def test_template_validation_errors(self):
        def parse(body):
            path = self.root / f"invalid-{new_ulid()}.ttl"
            path.write_text(BASE_TTL + body, encoding="utf-8")
            return path

        invalid_bodies = {
            "no set": "ex:Doc a tmpl:DocumentTemplate .",
            "multiple sets": """
ex:Set1 a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Set2 a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "unknown appliesTo": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:DoesNotExist .
""",
            "unknown key": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo "nope" .
""",
            "unsupported engine": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:engine "other" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "missing jinja file": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:templateFile "x.j2" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "bad condition": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:condition "bogus(title)" .
""",
            "bad heading level": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:headingLevel 7 .
""",
            "bad order": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order -1 .
""",
            "bad policy": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:missingPolicy "hide" .
""",
            "bad output": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:outputName "../out.md" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "missing section ref": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Missing .
""",
            "duplicate section target": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:A, ex:B .
ex:A a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 .
ex:B a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 2 .
""",
            "bad binding path": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:binding "../escape" .
""",
            "unknown binding key": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:binding "doesNotExist" .
""",
            "unresolved field": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:F .
ex:F a tmpl:FieldTemplate ; tmpl:appliesTo ps:ModuleName .
""",
            "duplicate field": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:F1, ex:F2 .
ex:F1 a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 .
ex:F2 a tmpl:FieldTemplate ; tmpl:binding "title" ; tmpl:order 2 .
""",
        }
        expected_fragments = {
            "no set": "exactly one tmpl:TemplateSet",
            "multiple sets": "exactly one tmpl:TemplateSet",
            "unknown appliesTo": "does not resolve",
            "unknown key": "does not resolve",
            "unsupported engine": "unsupported template engine",
            "missing jinja file": "not found in allowed template roots",
            "bad condition": "unknown expression function",
            "bad heading level": "at most 6",
            "bad order": "at least 0",
            "bad policy": "missingPolicy",
            "bad output": "outputName",
            "missing section ref": "not a section template",
            "duplicate section target": "same root section",
            "bad binding path": "unsafe path",
            "unknown binding key": "unknown schema field",
            "unresolved field": "direct field",
            "duplicate field": "duplicate field",
        }
        for label, body in invalid_bodies.items():
            with self.subTest(label=label):
                path = parse(body)
                with self.assertRaises(TemplateError) as caught:
                    load_template_set(path, self.schema)
                self.assertIn(expected_fragments[label], str(caught.exception))

    def test_render_does_not_depend_on_graph_iteration_order(self):
        data = {
            "project": {"name": "Order", "label": "Order"},
            "requirements": [
                {"id": new_ulid(), "title": "A", "priority": "high"},
                {"id": new_ulid(), "title": "B"},
            ],
            "modules": [{"id": new_ulid(), "name": "Core"}],
        }
        first = render_markdown(data, self.schema.root, {"name": "Order"})
        for _ in range(3):
            self.assertEqual(
                render_markdown(data, self.schema.root, {"name": "Order"}), first
            )


if __name__ == "__main__":
    unittest.main()
