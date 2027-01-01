import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from se_design.cli import main
from se_design.expressions import (
    ExpressionError,
    evaluate_condition,
    group_entries,
    parse_expression,
    parse_path,
    sort_entries,
)
from se_design.ids import new_ulid
from se_design.jinja_engine import JinjaError
from se_design.render import render_documents, render_markdown
from se_design.schema import load_scheme
from se_design.templates import TemplateError, load_default_template_set, load_template_set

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


class TemplatePhase2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_scheme()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write_template(self, body, name="template.ttl", extra_ttl=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(BASE_TTL + extra_ttl + body, encoding="utf-8")
        return path

    def write_file(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def sample_data(self):
        return {
            "project": {"name": "Template Project", "label": "Template Project"},
            "requirements": [
                {"id": new_ulid(), "title": "Beta", "priority": "low"},
                {
                    "id": new_ulid(),
                    "title": "Alpha",
                    "priority": "high",
                    "description": "First *task*",
                },
                {"id": new_ulid(), "title": "Gamma", "priority": "high"},
            ],
        }

    def test_safe_expressions_and_invalid_syntax(self):
        base = {
            "title": "Hi",
            "count": 3,
            "flag": True,
            "zero": 0,
            "nested": {"items": [{"name": "one"}]},
        }
        true_cases = [
            "present(title)",
            "missing(nested.none)",
            "title == \"Hi\"",
            "count >= 3 and flag",
            "not missing(title)",
            "nested.items[0].name == 'one'",
            "present(zero)",
            "!missing(title)",
            "count > 5 || true",
        ]
        false_cases = [
            "missing(title)",
            "count < 3",
            "title != \"Hi\"",
            "present(nested.none)",
            "not present(title)",
        ]
        for text in true_cases:
            with self.subTest(text=text):
                self.assertTrue(evaluate_condition(parse_expression(text), base))
        for text in false_cases:
            with self.subTest(text=text):
                self.assertFalse(evaluate_condition(parse_expression(text), base))
        for bad in (
            "bogus(title)",
            "title.upper()",
            "present(__class__)",
            "present(../secret)",
            "title ==",
            "'unterminated",
            "import os",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ExpressionError):
                    parse_expression(bad)

    def test_conditions_filters_sorting_and_grouping(self):
        ttl = """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req, ex:Glossary .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 1 ; tmpl:sortBy "title" ; tmpl:field ex:FTitle, ex:FDescription .
ex:FTitle a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 ; tmpl:condition ex:PriorityCond ; tmpl:filter ex:Escape .
ex:FDescription a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementDescription ; tmpl:order 2 ; tmpl:condition "priority == 'high'" ; tmpl:filter ex:Escape .
ex:PriorityCond a tmpl:Expression ; tmpl:binding "present(priority)" .
ex:Escape a tmpl:Filter ; rdfs:label "md_escape" .
ex:Glossary a tmpl:SectionTemplate ; tmpl:appliesTo ps:Glossary ; tmpl:order 2 ; tmpl:condition "false" .
"""
        path = self.write_template(ttl)
        templates = load_template_set(path, self.schema)
        data = self.sample_data()
        data["requirements"].append({"id": new_ulid(), "description": "No title or priority"})
        text = render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
        self.assertNotIn("## Glossary", text)
        positions = [text.index(title) for title in ("Alpha", "Beta", "Gamma")]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("- **Title:** Alpha", text)
        self.assertIn("First \\*task\\*", text)
        # Condition filters out the no-priority item's title field; description still renders.
        self.assertNotIn("No title or priority", text)

        grouped_ttl = ttl.replace(
            'tmpl:sortBy "title" ; tmpl:field',
            'tmpl:sortBy "title" ; tmpl:groupBy "priority" ; tmpl:field',
        )
        grouped = load_template_set(self.write_template(grouped_ttl, "grouped.ttl"), self.schema)
        grouped_text = render_markdown(data, self.schema.root, {"name": "P"}, templates=grouped)
        self.assertIn("### high", grouped_text)
        self.assertIn("### low", grouped_text)
        self.assertLess(grouped_text.index("### high"), grouped_text.index("### low"))
        self.assertIn("#### Alpha", grouped_text)
        self.assertIn("#### Gamma", grouped_text)
        self.assertIn("#### Beta", grouped_text)
        # A low-priority item without title is omitted entirely from rendering.
        self.assertNotIn("No title or priority", grouped_text)

        desc_ttl = ttl.replace('tmpl:sortBy "title"', 'tmpl:sortBy "title desc"')
        descending = load_template_set(self.write_template(desc_ttl, "desc.ttl"), self.schema)
        desc_text = render_markdown(data, self.schema.root, {"name": "P"}, templates=descending)
        self.assertLess(desc_text.index("Gamma"), desc_text.index("Beta"))
        self.assertLess(desc_text.index("Beta"), desc_text.index("Alpha"))

    def test_item_condition_and_filter_errors(self):
        ttl = """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
ex:Item a tmpl:ItemTemplate ; tmpl:appliesTo ps:RequirementItem ; tmpl:condition "priority == 'high'" .
"""
        path = self.write_template(ttl)
        templates = load_template_set(path, self.schema)
        data = self.sample_data()
        text = render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("### Alpha", text)
        self.assertIn("### Gamma", text)
        self.assertNotIn("### Beta", text)

        unknown_filter = self.write_template(
            """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:F .
ex:F a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:filter "does_not_exist" .
""",
            "bad-filter.ttl",
        )
        with self.assertRaises(TemplateError) as caught:
            load_template_set(unknown_filter, self.schema)
        self.assertIn("unknown template filter", str(caught.exception))

    def test_composition_inheritance_slots_and_includes(self):
        ttl = """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:ChildDoc .
ex:BaseDoc a tmpl:DocumentTemplate ; tmpl:section ex:GoalsSec, ex:ReqSec ; tmpl:block ex:FooterSlot .
ex:FooterSlot a tmpl:Slot ; tmpl:slot "footer" ; tmpl:order 99 .
ex:GoalsSec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals ; tmpl:order 1 .
ex:ReqSec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 2 ; tmpl:include ex:ReqPartial ; tmpl:block ex:ReqBlock .
ex:ReqPartial a tmpl:PartialTemplate ; tmpl:include ex:InnerPartial .
ex:InnerPartial a tmpl:PartialTemplate ; tmpl:field ex:FTitle .
ex:FTitle a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 .
ex:ReqBlock a tmpl:BlockTemplate ; tmpl:slot "body" ; tmpl:order 3 .
ex:ChildDoc a tmpl:DocumentTemplate ; tmpl:extends ex:BaseDoc ; tmpl:block ex:FooterReal .
ex:FooterReal a tmpl:BlockTemplate ; tmpl:slot "footer" ; tmpl:order 99 ; tmpl:section ex:GlossarySec .
ex:GlossarySec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Glossary ; tmpl:order 98 .
"""
        path = self.write_template(ttl)
        templates = load_template_set(path, self.schema)
        doc_sections = [section.schema_node.key for section in templates.ordered_sections()]
        self.assertEqual(doc_sections, ["goals", "requirements", "glossary"])
        req_section = next(
            t for t in templates.templates.values()
            if t.kind == "section" and t.schema_node is not None and t.schema_node.key == "requirements"
        )
        self.assertEqual(len(req_section.fields), 1)
        data = self.sample_data()
        data["glossary"] = [{"id": new_ulid(), "term": "Task", "definition": "Work unit"}]
        text = render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("## Requirements", text)
        self.assertIn("- **Title:** Alpha", text)
        self.assertNotIn("- **Priority:**", text)
        self.assertIn("## Glossary", text)
        self.assertIn("### Task", text)

        # A section extends a base section, inherits fields/description, adds a field.
        section_ttl = """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:ChildSec .
ex:BaseSec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:label "Base Requirements" ; tmpl:description "Base description." ; tmpl:field ex:FTitle .
ex:FTitle a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 .
ex:FPriority a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementPriority ; tmpl:order 2 .
ex:ChildSec a tmpl:SectionTemplate ; tmpl:extends ex:BaseSec ; tmpl:label "Needs" ; tmpl:headingLevel 3 ; tmpl:field ex:FPriority .
"""
        child = load_template_set(self.write_template(section_ttl, "section-ext.ttl"), self.schema)
        text = render_markdown(self.sample_data(), self.schema.root, {"name": "P"}, templates=child)
        self.assertIn("### Needs", text)
        self.assertIn("_Base description._", text)
        self.assertIn("- **Title:** Alpha", text)
        self.assertIn("- **Priority:** high", text)

        # Empty override block suppresses inherited content.
        suppress_ttl = """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:block ex:Content .
ex:Content a tmpl:BlockTemplate ; tmpl:slot "content" ; tmpl:field ex:FTitle .
ex:FTitle a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 .
ex:EmptyContent a tmpl:BlockTemplate ; tmpl:slot "content" .
ex:ChildSec a tmpl:SectionTemplate ; tmpl:extends ex:Sec ; tmpl:block ex:EmptyContent .
ex:Doc2 a tmpl:DocumentTemplate ; tmpl:section ex:ChildSec .
"""
        # The root set still links ex:Doc; load a set linked to Doc2 separately.
        suppress2 = load_template_set(
            self.write_template(suppress_ttl.replace("tmpl:document ex:Doc", "tmpl:document ex:Doc2"), "suppress2.ttl"),
            self.schema,
        )
        text = render_markdown(self.sample_data(), self.schema.root, {"name": "P"}, templates=suppress2)
        self.assertNotIn("## Requirements", text)
        self.assertNotIn("- **Title:**", text)

    def test_composition_validation_errors(self):
        cases = {
            "missing extends": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:extends ex:Missing .
""",
            "extends cycle": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:A .
ex:A a tmpl:DocumentTemplate ; tmpl:extends ex:B .
ex:B a tmpl:DocumentTemplate ; tmpl:extends ex:A .
""",
            "include cycle": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:include ex:P1 .
ex:P1 a tmpl:PartialTemplate ; tmpl:include ex:P2 .
ex:P2 a tmpl:PartialTemplate ; tmpl:include ex:P1 .
""",
            "missing include": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:include ex:Missing .
""",
            "wrong include kind": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:include ex:Other .
ex:Other a tmpl:SectionTemplate ; tmpl:appliesTo ps:Glossary .
""",
            "missing block": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec ; tmpl:block ex:Missing .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
""",
            "missing macro": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:usesMacro ex:Missing .
""",
            "kind mismatch": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:extends ex:Doc .
""",
            "duplicate slot fill": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:block ex:B1, ex:B2 .
ex:B1 a tmpl:BlockTemplate ; tmpl:slot "body" .
ex:B2 a tmpl:BlockTemplate ; tmpl:slot "body" .
""",
            "invalid sort": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:sortBy "../bad" .
""",
            "invalid group": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:groupBy "__class__" .
""",
            "invalid filter": """
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:F .
ex:F a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:filter "nope" .
""",
        }
        expected = {
            "missing extends": "extends target",
            "extends cycle": "cycle",
            "include cycle": "cycle",
            "missing include": "include target",
            "wrong include kind": "must be a partial",
            "missing block": "block target",
            "missing macro": "usesMacro target",
            "kind mismatch": "cannot extend",
            "duplicate slot fill": "duplicate fill for slot",
            "invalid sort": "unsafe",
            "invalid group": "unsafe",
            "invalid filter": "unknown template filter",
        }
        for label, body in cases.items():
            with self.subTest(label=label):
                path = self.write_template(body, f"invalid-{abs(hash(label))}.ttl")
                with self.assertRaises(TemplateError) as caught:
                    load_template_set(path, self.schema)
                self.assertIn(expected[label], str(caught.exception))

    def test_jinja_section_item_and_context(self):
        self.write_file(
            "templates/req.j2",
            """## Requirements for {{ project.name }}
{{ schema.label }}|{{ template.label }}|{{ output.role }}
{% for item in items %}- {{ loop.index }}: {{ item.title }}{% if item.get('priority') %} ({{ item.priority }}){% endif %}
{% endfor %}
{% for field in fields %}field {{ field.key }}
{% endfor %}
present={{ present(project.name) }} missing={{ missing(scope.nope) }}
sorted={% for key in project %}{{ key }},{% endfor %}
""",
        )
        path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:label "Jinja Requirements" ; tmpl:sortBy "title" ; tmpl:engine "jinja2" ; tmpl:templateFile "req.j2" .
""",
            "templates/templates.ttl",
        )
        templates = load_template_set(path, self.schema, project_dir=self.root)
        self.assertEqual(templates.template_digests["req.j2"], hashlib.sha256((self.root / "templates" / "req.j2").read_bytes()).hexdigest())
        data = self.sample_data()
        data["project"] = {"name": "P", "summary": "S", "description": "D", "version": "1"}
        text = render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("## Jinja Requirements", text)
        self.assertIn("## Requirements for P", text)
        self.assertIn("Requirements|Jinja Requirements|section", text)
        self.assertIn("- 1: Alpha (high)", text)
        self.assertIn("present=True missing=True", text)
        # Project keys iterate in sorted order, regardless of input dictionary order.
        self.assertIn("sorted=description,name,summary,version,", text)
        self.assertNotIn("_Not specified._", text)

        # Item template body with heading supplied by RDF.
        self.write_file(
            "templates/item.j2",
            "- **Need:** {{ item.title }}\n{% if scope.priority is defined %}- **Priority:** {{ scope.priority }}\n{% endif %}",
        )
        item_path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements .
ex:Item a tmpl:ItemTemplate ; tmpl:appliesTo ps:RequirementItem ; tmpl:engine "jinja2" ; tmpl:templateFile "item.j2" .
""",
            "templates/item.ttl",
        )
        item_templates = load_template_set(item_path, self.schema, project_dir=self.root)
        item_text = render_markdown(data, self.schema.root, {"name": "P"}, templates=item_templates)
        self.assertIn("### Alpha", item_text)
        self.assertIn("- **Need:** Alpha", item_text)
        self.assertIn("- **Priority:** high", item_text)
        self.assertIn("- **Priority:** low", item_text)

    def test_jinja_inheritance_include_partials_and_macros(self):
        self.write_file(
            "templates/base.j2",
            "BASE-START\n{% block body %}default{% endblock %}\nBASE-END\n",
        )
        self.write_file(
            "templates/piece.j2",
            "PIECE={{ project.name }}\n",
        )
        self.write_file(
            "templates/macros.j2",
            "{% macro badge(text) %}[{{ text | upper }}]{% endmacro %}\n",
        )
        self.write_file(
            "templates/extra.j2",
            "EXTRA-PARTIAL\n",
        )
        self.write_file(
            "templates/page.j2",
            "{% extends 'base.j2' %}\n{% block body %}PAGE {% include 'piece.j2' %}{{ macros.Mac.badge(project.name) }}\n{% endblock %}",
        )
        path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "page.j2" ; tmpl:usesMacro ex:Mac ; tmpl:include ex:Extra .
ex:Mac a tmpl:MacroTemplate ; tmpl:engine "jinja2" ; tmpl:templateFile "macros.j2" .
ex:Extra a tmpl:PartialTemplate ; tmpl:engine "jinja2" ; tmpl:templateFile "extra.j2" .
""",
            "templates/templates.ttl",
        )
        templates = load_template_set(path, self.schema, project_dir=self.root)
        text = render_markdown(self.sample_data(), self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("BASE-START", text)
        self.assertIn("BASE-END", text)
        self.assertIn("PIECE=Template Project", text)
        self.assertIn("[TEMPLATE PROJECT]", text)
        self.assertIn("EXTRA-PARTIAL", text)

    def test_jinja_omission_strict_undefined_limits_and_previous_output(self):
        project = self.root / "project"
        code, _, err = run_cli("init", str(project), "--name", "Jinja Project")
        self.assertEqual(code, 0, err)
        self.write_file(
            "project/templates/requirements.j2",
            """{% for item in items %}### Jinja {{ item.title }}
{% endfor %}""",
        )
        template_path = self.root / "project" / "templates" / "templates.ttl"
        template_path.parent.mkdir(parents=True, exist_ok=True)
        template_path.write_text(
            BASE_TTL
            + """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "requirements.j2" .
""",
            encoding="utf-8",
        )
        config_path = project / "project.json"
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        cfg["template"] = "templates/templates.ttl"
        config_path.write_text(json.dumps(cfg), encoding="utf-8")
        payload = {"project": {"name": "Jinja Project"}, "requirements": [{"title": "A"}]}
        code, _, err = run_cli(
            "import", "--project", str(project), "--json", json.dumps(payload)
        )
        self.assertEqual(code, 0, err)
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        design = project / "design"
        before = {p.relative_to(design).as_posix(): p.read_bytes() for p in design.rglob("*") if p.is_file()}
        text = (design / "design-spec.md").read_text(encoding="utf-8")
        self.assertIn("## Requirements", text)
        self.assertIn("### Jinja A", text)

        # Whitespace-only template output omits the entire section.
        self.write_file("project/templates/requirements.j2", "   \n\t\n")
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        text = (design / "design-spec.md").read_text(encoding="utf-8")
        self.assertNotIn("## Requirements", text)
        self.assertNotIn("_Not specified._", text)

        # Missing data stays omitted even when the Jinja file has static text.
        self.write_file("project/templates/requirements.j2", "STATIC TEXT\n")
        code, _, err = run_cli(
            "import", "--project", str(project), "--json",
            json.dumps({"project": {"name": "Jinja Project"}, "requirements": []}),
        )
        self.assertEqual(code, 0, err)
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        self.assertNotIn("STATIC TEXT", (design / "design-spec.md").read_text(encoding="utf-8"))

        # Strict undefined access fails and leaves previous output unchanged.
        self.write_file("project/templates/requirements.j2", "{{ scope.missing_field }}\n")
        code, _, err = run_cli(
            "import", "--project", str(project), "--json",
            json.dumps({"project": {"name": "Jinja Project"}, "requirements": [{"title": "A"}]}),
        )
        self.assertEqual(code, 0, err)
        # Baseline output with valid template changed below; restore valid template to snapshot.
        self.write_file("project/templates/requirements.j2", "VALID\n")
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 0, err)
        before = {p.relative_to(design).as_posix(): p.read_bytes() for p in design.rglob("*") if p.is_file()}
        self.write_file("project/templates/requirements.j2", "{{ scope.missing_field }}\n")
        code, out, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("Jinja2 template", err)
        after = {p.relative_to(design).as_posix(): p.read_bytes() for p in design.rglob("*") if p.is_file()}
        self.assertEqual(after, before)

        # Invalid syntax fails at load, missing include fails at render, before any write.
        self.write_file("project/templates/requirements.j2", "{% if %}\n")
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 2)
        self.assertIn("invalid Jinja2 template", err)
        self.write_file("project/templates/requirements.j2", "{% include 'missing.j2' %}\n")
        code, _, err = run_cli("build", "--project", str(project), "--json")
        self.assertEqual(code, 2)
        self.assertEqual(
            {p.relative_to(design).as_posix(): p.read_bytes() for p in design.rglob("*") if p.is_file()},
            before,
        )

        # Output limit and safe range limits fail cleanly.
        self.write_file("project/templates/requirements.j2", "{{ 'x' * 100 }}\n")
        templates = load_template_set(template_path, self.schema, project_dir=project)
        templates.jinja_engine.max_output_bytes = 20
        with self.assertRaises(TemplateError) as caught:
            render_markdown(
                {"project": {"name": "P"}, "requirements": [{"title": "A"}]},
                self.schema.root,
                {"name": "P"},
                templates=templates,
            )
        self.assertIn("output exceeds", str(caught.exception))
        self.write_file("project/templates/requirements.j2", "{{ range(10001) }}\n")
        templates = load_template_set(template_path, self.schema, project_dir=project)
        with self.assertRaises(TemplateError) as caught:
            render_markdown(
                {"project": {"name": "P"}, "requirements": [{"title": "A"}]},
                self.schema.root,
                {"name": "P"},
                templates=templates,
            )
        self.assertIn("range exceeds", str(caught.exception))

    def test_missing_jinja_package_and_declarative_build(self):
        with mock.patch(
            "se_design.jinja_engine._require_jinja",
            side_effect=JinjaError("Jinja2 is required for tmpl:engine \"jinja2\""),
        ):
            # Declarative default template set does not need Jinja2.
            templates = load_default_template_set(self.schema)
            self.assertIsNone(templates.jinja_engine)
            text = render_markdown(
                {"project": {"name": "P"}, "requirements": [{"title": "A"}]},
                self.schema.root,
                {"name": "P"},
            )
            self.assertIn("## Requirements", text)

            self.write_file("templates/x.j2", "{{ project.name }}\n")
            path = self.write_template(
                """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "x.j2" .
""",
                "templates/jinja.ttl",
            )
            with self.assertRaises(TemplateError) as caught:
                load_template_set(path, self.schema, project_dir=self.root)
            self.assertIn("Jinja2 is required", str(caught.exception))

    def test_jinja_sandbox_and_file_safety(self):
        unsafe_bodies = {
            "class": "{{ ''.__class__ }}",
            "import": "{% import os %}",
            "environment": "{{ environ }}",
            "lipsum": "{{ lipsum() }}",
            "cycler": "{{ cycler }}",
            "random filter": "{{ 'x' | random }}",
            "traversal include": "{% include '../secret.j2' %}",
            "absolute include": "{% include '/etc/passwd' %}",
        }
        data = {"project": {"name": "P"}, "requirements": [{"title": "A"}]}
        for label, body in unsafe_bodies.items():
            with self.subTest(label=label):
                case_root = self.root / f"case-{abs(hash(label))}"
                if case_root.exists():
                    for path in sorted(case_root.rglob("*"), reverse=True):
                        if path.is_file():
                            path.unlink()
                        else:
                            path.rmdir()
                case_root.mkdir(parents=True, exist_ok=True)
                (case_root / "t.j2").write_text(body, encoding="utf-8")
                (case_root / "templates.ttl").write_text(
                    BASE_TTL
                    + """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "t.j2" .
""",
                    encoding="utf-8",
                )
                try:
                    templates = load_template_set(case_root / "templates.ttl", self.schema)
                    render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
                except TemplateError as exc:
                    self.assertTrue(
                        any(
                            word in str(exc).lower()
                            for word in ("unsafe", "invalid", "undefined", "not found", "escapes", "unknown")
                        ),
                        str(exc),
                    )
                else:
                    self.fail(f"{label} did not fail")

        # Direct templateFile traversal and absolute paths fail validation.
        for bad_file in ("../outside.j2", "/etc/passwd"):
            with self.subTest(template_file=bad_file):
                path = self.write_template(
                    f"""ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "{bad_file}" .
""",
                    f"bad-file-{abs(hash(bad_file))}.ttl",
                )
                with self.assertRaises(TemplateError):
                    load_template_set(path, self.schema)

        # Symlink escaping the allowed root fails validation.
        outside = self.root / "outside.j2"
        outside.write_text("OUTSIDE\n", encoding="utf-8")
        templates_dir = self.root / "symlink-templates"
        templates_dir.mkdir()
        link = templates_dir / "link.j2"
        try:
            os.symlink(outside, link)
        except OSError:
            self.skipTest("symlink creation is not available")
        path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Sec .
ex:Sec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "link.j2" .
""",
            "symlink-templates/templates.ttl",
        )
        with self.assertRaises(TemplateError) as caught:
            load_template_set(path, self.schema)
        self.assertIn("escapes", str(caught.exception))

    def test_filter_arguments_and_static_jinja_reference_validation(self):
        ttl = """
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:field ex:FDesc, ex:FTitle .
ex:FDesc a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementDescription ; tmpl:order 2 ; tmpl:filter ex:Code .
ex:Code a tmpl:Filter ; rdfs:label "md_code" ; tmpl:argument "json" .
ex:FTitle a tmpl:FieldTemplate ; tmpl:appliesTo ps:RequirementTitle ; tmpl:order 1 ; tmpl:filter "md_table_cell" .
"""
        templates = load_template_set(self.write_template(ttl, "filter-args.ttl"), self.schema)
        data = {
            "project": {"name": "P", "label": "P"},
            "requirements": [{"title": "A|B", "description": "{}"}],
        }
        text = render_markdown(data, self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("A\\|B", text)
        self.assertIn("```json\n  {}\n  ```", text)

        cases = {
            "missing": "{% include 'missing.j2' %}",
            "cycle": "{% include 'loop.j2' %}",
            "dynamic": "{% include name %}",
        }
        for label, body in cases.items():
            with self.subTest(label=label):
                case_dir = self.root / f"static-{label}"
                case_dir.mkdir(parents=True, exist_ok=True)
                (case_dir / "main.j2").write_text(body, encoding="utf-8")
                (case_dir / "loop.j2").write_text("{% include 'main.j2' %}", encoding="utf-8")
                path = case_dir / "templates.ttl"
                path.write_text(
                    BASE_TTL
                    + """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "main.j2" .
""",
                    encoding="utf-8",
                )
                with self.assertRaises(TemplateError):
                    load_template_set(path, self.schema)

    def test_jinja_document_template(self):
        self.write_file(
            "templates/doc.j2",
            "# {{ project.name }} custom\n{% for section in sections %}SECTION {{ section.key }}\n{% endfor %}",
        )
        path = self.write_template(
            """ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:engine "jinja2" ; tmpl:templateFile "doc.j2" ; tmpl:section ex:GoalsSec, ex:Req .
ex:GoalsSec a tmpl:SectionTemplate ; tmpl:appliesTo ps:Goals ; tmpl:order 1 .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:order 2 .
""",
            "templates/templates.ttl",
        )
        templates = load_template_set(path, self.schema, project_dir=self.root)
        text = render_markdown(self.sample_data(), self.schema.root, {"name": "P"}, templates=templates)
        self.assertIn("# Template Project custom", text)
        self.assertIn("SECTION requirements", text)
        self.assertNotIn("SECTION goals", text)


if __name__ == "__main__":
    unittest.main()
