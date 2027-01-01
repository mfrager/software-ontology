import hashlib
import io
import json
import re
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from se_design.cli import main
from se_design.ids import new_ulid
from se_design.render import render_build, render_documents, render_markdown
from se_design.schema import load_scheme
from se_design.templates import TemplateError, load_template_set

ROOT = Path(__file__).resolve().parents[1]
BASE_TTL = """@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ex: <https://example.org/t#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""


def run_cli(*args):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


def markdown_links(text):
    return re.findall(r"\[[^\]]*\]\(([^)]+)\)", text)


class TemplatePhase3Tests(unittest.TestCase):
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

    def write_template(self, body, name="templates/templates.ttl"):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(BASE_TTL + body, encoding="utf-8")
        return path

    def write_file(self, rel, text):
        path = self.project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def sample_payload(self, requirements=3):
        return {
            "project": {
                "name": "Template Project",
                "label": "Template Project",
                "description": "A project.",
            },
            "requirements": [
                {"id": new_ulid(), "title": f"Requirement {i + 1}"}
                for i in range(requirements)
            ],
            "goals": [{"title": "Goal One"}],
        }

    def set_config(self, **values):
        path = self.project / "project.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config.update(values)
        path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    def design_files(self):
        design = self.project / "design"
        return {
            path.relative_to(design).as_posix(): path.read_bytes()
            for path in design.rglob("*")
            if path.is_file()
        }

    def test_template_output_names_manifest_digests_and_determinism(self):
        self.import_payload(self.sample_payload(3))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; rdfs:label "Custom Set" ; tmpl:version "2.5.0" ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:title "Spec for {project}" ; tmpl:header "Custom introductory text." ; tmpl:footer "Custom footer text." ; tmpl:outputName "out/{slug}-spec.md" ; tmpl:splitMode "single" ; tmpl:section ex:ProjectSection, ex:Req .
ex:ProjectSection a tmpl:SectionTemplate ; tmpl:appliesTo ps:Project ; tmpl:order 1 ; tmpl:description "" .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 2 ; tmpl:outputName "unused-single-name.md" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "single")
        self.assertEqual(report["relativeOutput"], "design/out/template-project-spec.md")
        design = self.project / "design"
        text = (design / "out" / "template-project-spec.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Spec for Template Project"))
        self.assertIn("_Custom introductory text._", text)
        self.assertIn("Custom footer text.", text)
        self.assertIn("## Requirements", text)

        manifest = json.loads((design / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["documents"], ["out/template-project-spec.md"])
        self.assertEqual(manifest["outputs"][0]["kind"], "document")
        expected_digest = hashlib.sha256(template_path.read_bytes()).hexdigest()
        for key in ("template", "templateSet"):
            meta = manifest[key]
            self.assertEqual(meta["iri"], "https://example.org/t#Set")
            self.assertEqual(meta["label"], "Custom Set")
            self.assertEqual(meta["version"], "2.5.0")
            self.assertEqual(meta["graphDigest"], expected_digest)
            self.assertEqual(meta["files"], [])
            self.assertEqual(meta["digests"], {})
        first_manifest = (design / "manifest.json").read_bytes()
        first_doc = (design / "out" / "template-project-spec.md").read_bytes()

        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual((design / "manifest.json").read_bytes(), first_manifest)
        self.assertEqual((design / "out" / "template-project-spec.md").read_bytes(), first_doc)

        # Switching to the default template removes stale template-driven output.
        config_path = self.project / "project.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config.pop("template", None)
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        self.assertTrue((design / "design-spec.md").is_file())
        self.assertFalse((design / "out" / "template-project-spec.md").exists())

    def test_template_split_output_names_parts_ranges_and_custom_index(self):
        self.import_payload(self.sample_payload(5))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:version "3.0" ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:title "Custom Index" ; tmpl:indexTitle "Custom Document Index" ; tmpl:indexHeader "Index introduction." ; tmpl:footer "Index footer." ; tmpl:outputName "reference.md" ; tmpl:splitMode "split" ; tmpl:chunkSize 2 ; tmpl:section ex:Req, ex:Goals .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 ; tmpl:outputName "parts/{key}-{part:03d}.md" .
ex:Goals a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals ; tmpl:order 2 ; tmpl:outputName "topics/{slug}.md" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "split")
        self.assertEqual(report["relativeOutput"], "design/reference.md")
        design = self.project / "design"
        self.assertIn("reference.md", report["relativeDocuments"])
        self.assertNotIn("index.md", report["relativeDocuments"])
        self.assertTrue((design / "reference.md").is_file())
        self.assertFalse((design / "index.md").exists())
        index = (design / "reference.md").read_text(encoding="utf-8")
        self.assertTrue(index.startswith("# Custom Document Index"))
        self.assertIn("_Index introduction._", index)
        self.assertIn("Index footer.", index)
        links = markdown_links(index)
        self.assertIn("parts/requirements-001.md", links)
        self.assertIn("parts/requirements-002.md", links)
        self.assertIn("parts/requirements-003.md", links)
        self.assertIn("topics/goals.md", links)
        for link in links:
            self.assertTrue((design / link).is_file(), link)
        for part in range(1, 4):
            self.assertTrue((design / f"parts/requirements-{part:03d}.md").is_file())

        manifest = json.loads((design / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["documents"][0], "reference.md")
        outputs = manifest["outputs"]
        self.assertEqual(outputs[0]["kind"], "index")
        parts = [entry for entry in outputs if entry["kind"] == "part"]
        self.assertEqual(len(parts), 3)
        self.assertEqual(
            [(p["part"], p["startIndex"], p["endIndex"], p["total"]) for p in parts],
            [(1, 1, 2, 5), (2, 3, 4, 5), (3, 5, 5, 5)],
        )
        goals = next(entry for entry in outputs if entry.get("section") == "goals")
        self.assertEqual(goals["path"], "topics/goals.md")
        self.assertEqual(goals["kind"], "section")

    def test_template_split_modes_thresholds_and_chunk_overrides(self):
        self.import_payload(self.sample_payload(5))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:splitMode "split" ; tmpl:splitThreshold 2 ; tmpl:chunkSize 2 ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["mode"], "split")
        parts = [d for d in report["relativeDocuments"] if "requirements-part-" in d]
        self.assertEqual(len(parts), 3)

        # CLI --chunk-size overrides the template chunkSize.
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path),
            "--chunk-size", "1", "--json",
        )
        self.assertEqual(code, 0, err)
        parts = [d for d in json.loads(out)["relativeDocuments"] if "requirements-part-" in d]
        self.assertEqual(len(parts), 5)

        # CLI --single overrides the template split mode.
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path),
            "--single", "--json",
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["mode"], "single")
        self.assertTrue((self.project / "design" / "design-spec.md").is_file())

        # A template can force single mode even when the array is large.
        single_template = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:splitMode "single" ; tmpl:splitThreshold 1 ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "templates/single.ttl",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(single_template), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["mode"], "single")

        # Auto mode uses the template threshold, not only the built-in 200.
        auto_template = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:splitMode "auto" ; tmpl:splitThreshold 2 ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "templates/auto.ttl",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(auto_template), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["mode"], "split")

    def test_jinja_document_single_and_split_index(self):
        self.import_payload(self.sample_payload(2))
        self.write_file(
            "templates/doc.j2",
            """# Custom {{ project.name }}
Intro for {{ template.title }} mode {{ output.mode }}
{% for section in sections %}
{{ section.markdown }}
{% endfor %}
Footer custom
""",
        )
        self.write_file(
            "templates/index.j2",
            """# INDEX {{ project.name }}
{% for section in sections %}- [{{ section.label }}]({{ section.link }})
{% endfor %}
{% for doc in documents %}{{ doc.kind }}:{{ doc.path }};
{% endfor %}
""",
        )
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:engine "jinja2" ; tmpl:templateFile "doc.j2" ; tmpl:title "Base Title" ; tmpl:splitMode "single" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "templates/single-jinja.ttl",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("# Custom Template Project", text)
        self.assertIn("Intro for Base Title mode single", text)
        self.assertIn("## Requirements", text)
        self.assertIn("Footer custom", text)

        # Split mode uses the same Jinja document template for the index.
        split_template = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:engine "jinja2" ; tmpl:templateFile "index.j2" ; tmpl:outputName "my-index.md" ; tmpl:splitMode "split" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "templates/split-jinja.ttl",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(split_template), "--json"
        )
        self.assertEqual(code, 0, err)
        design = self.project / "design"
        index = (design / "my-index.md").read_text(encoding="utf-8")
        self.assertIn("# INDEX Template Project", index)
        self.assertIn("[Requirements](sections/01-requirements.md)", index)
        self.assertIn("index:my-index.md;", index)
        self.assertIn("section:sections/01-requirements.md;", index)

    def test_document_title_header_footer_and_metadata_placement(self):
        self.import_payload(self.sample_payload(1))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:title "Reordered Specification" ; tmpl:header "Header text." ; tmpl:footer "Footer text." ; tmpl:section ex:Req, ex:ProjectSection .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 .
ex:ProjectSection a tmpl:SectionTemplate ; tmpl:appliesTo ps:Project ; tmpl:order 2 ; tmpl:description "" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        text = (self.project / "design" / "design-spec.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Reordered Specification"))
        self.assertIn("_Header text._", text)
        self.assertLess(text.index("## Requirements"), text.index("## Project Metadata"))
        self.assertTrue(text.rstrip().endswith("Footer text."))

    def test_output_name_validation_collisions_and_input_protection(self):
        invalid = {
            "unknown placeholder": 'tmpl:outputName "out/{bogus}.md"',
            "traversal": 'tmpl:outputName "../outside.md"',
            "absolute": 'tmpl:outputName "/tmp/outside.md"',
            "manifest": 'tmpl:outputName "manifest.json"',
            "bad format": 'tmpl:outputName "out/{order:zz}.md"',
            "backslash": 'tmpl:outputName "out\\\\spec.md"',
        }
        for label, prop in invalid.items():
            with self.subTest(label=label):
                path = self.write_template(
                    f"""ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; {prop} ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
                    f"templates/bad-{abs(hash(label))}.ttl",
                )
                with self.assertRaises(TemplateError):
                    load_template_set(path, self.schema, project_dir=self.project)

        # Two sections that resolve to the same output path fail before any write.
        self.import_payload(self.sample_payload(2))
        collision = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:splitMode "split" ; tmpl:section ex:Req, ex:Goals .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:outputName "same.md" .
ex:Goals a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals ; tmpl:outputName "same.md" .
""",
            "templates/collision.ttl",
        )
        baseline_code, _, _ = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(baseline_code, 0)
        before = self.design_files()
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(collision), "--json"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("collides", err)
        self.assertEqual(self.design_files(), before)

        # A template output cannot overwrite a template input inside designDir.
        protected = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:outputName "templates.ttl" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "design/templates.ttl",
        )
        self.set_config(template="design/templates.ttl")
        original_template = protected.read_bytes()
        code, out, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 2)
        self.assertIn("cannot overwrite", err)
        self.assertEqual(protected.read_bytes(), original_template)

    def test_warnings_strict_mode_and_manifest(self):
        self.import_payload(self.sample_payload(1))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
ex:Unused a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals .
ex:UnusedBlock a tmpl:BlockTemplate ; tmpl:slot "unused" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        self.assertIn("warning:", err)
        report = json.loads(out)
        self.assertEqual(len(report["warnings"]), 2)
        self.assertTrue(any("Unused" in w for w in report["warnings"]))
        self.assertTrue(any("UnusedBlock" in w for w in report["warnings"]))
        manifest = json.loads(
            (self.project / "design" / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["warnings"], report["warnings"])
        before = self.design_files()

        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path),
            "--strict-templates", "--json",
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("strict validation", err)
        self.assertEqual(self.design_files(), before)

        strict_set = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:strict true ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
ex:Unused a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals .
""",
            "templates/strict-set.ttl",
        )
        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(strict_set), "--json"
        )
        self.assertEqual(code, 2)
        self.assertIn("strict validation", err)

        self.set_config(strictTemplates=True)
        code, _, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 2)
        self.assertIn("strict validation", err)
        self.assertEqual(self.design_files(), before)

    def test_template_file_digests_include_transitive_jinja_files(self):
        self.import_payload(self.sample_payload(1))
        self.write_file("templates/partial.j2", "PARTIAL {{ project.name }}\n")
        self.write_file(
            "templates/section.j2",
            "SECTION\n{% include 'partial.j2' %}\n",
        )
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "section.j2" .
""",
        )
        code, out, err = run_cli(
            "build", "--project", str(self.project), "--template", str(template_path), "--json"
        )
        self.assertEqual(code, 0, err)
        manifest = json.loads(
            (self.project / "design" / "manifest.json").read_text(encoding="utf-8")
        )
        digests = manifest["template"]["digests"]
        self.assertIn("section.j2", digests)
        self.assertIn("partial.j2", digests)
        self.assertEqual(
            digests["partial.j2"],
            hashlib.sha256((self.project / "templates" / "partial.j2").read_bytes()).hexdigest(),
        )
        files = {item["path"]: item["digest"] for item in manifest["template"]["files"]}
        self.assertEqual(files, digests)

    def test_stale_cleanup_only_removes_manifest_outputs_and_skips_inputs(self):
        self.import_payload(self.sample_payload(1))
        template_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:outputName "spec-a.md" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "design/templates.ttl",
        )
        self.set_config(template="design/templates.ttl")
        template_bytes = template_path.read_bytes()
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        design = self.project / "design"
        self.assertTrue((design / "spec-a.md").is_file())
        # Tamper the manifest to include a template input and an outside source file.
        manifest_path = design / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["documents"] = ["templates.ttl", "../instances.ttl", "spec-a.md"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        instances_before = (self.project / "instances.ttl").read_bytes()
        code, _, err = run_cli("build", "--project", str(self.project), "--json")
        self.assertEqual(code, 0, err)
        self.assertEqual(template_path.read_bytes(), template_bytes)
        self.assertEqual((self.project / "instances.ttl").read_bytes(), instances_before)
        # Output not present in the new build is removed; the new output exists.
        self.assertTrue((design / "spec-a.md").is_file())

    def test_packaging_assets_and_optional_extra(self):
        for name in ("template-vocabulary.ttl", "template-shapes.ttl", "default-templates.ttl"):
            source = ROOT / "skos" / name
            packaged = ROOT / "se_design" / "data" / name
            self.assertEqual(packaged.read_bytes(), source.read_bytes(), name)
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn("Jinja2", " ".join(config["project"]["optional-dependencies"]["templates"]))
        self.assertIn("data/*.ttl", config["tool"]["setuptools"]["package-data"]["se_design"])


if __name__ == "__main__":
    unittest.main()
