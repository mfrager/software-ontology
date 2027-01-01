#!/usr/bin/env python3
"""Measure load, edit, validate, and build time for a synthetic large project."""
from __future__ import annotations

import argparse
import json
import resource
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from se_design.ids import new_ulid
from se_design.project import (
    assign_missing_ids,
    init_project,
    inspect_hierarchy,
    list_elements,
    load_project,
    save_project_data,
    update_element,
)
from se_design.render import render_build, render_documents, render_markdown
from se_design.schema import load_scheme, validate_value
from se_design.templates import load_default_template_set, load_template_set


def build_payload(requirements: int, depth: int, modules: int) -> dict:
    module_ids = [new_ulid() for _ in range(modules)]
    module_items = [
        {
            "id": ident,
            "name": f"Module {i}",
            "dependsOn": [module_ids[i - 1]] if i else [],
        }
        for i, ident in enumerate(module_ids)
    ]
    root = {"name": "L1"}
    current = root
    for i in range(2, depth + 1):
        child = {"name": f"L{i}"}
        current["children"] = [child]
        current = child
    return {
        "project": {"name": "Scale benchmark"},
        "requirements": [{"title": f"Requirement {i}"} for i in range(requirements)],
        "modules": module_items,
        "elements": [root],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requirements", type=int, default=250)
    parser.add_argument("--depth", type=int, default=60)
    parser.add_argument("--modules", type=int, default=50)
    args = parser.parse_args()

    schema = load_scheme()
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "project"
        init_project(str(project), name="Scale benchmark")
        data = build_payload(args.requirements, args.depth, args.modules)
        assign_missing_ids(schema.root, data, "project")
        validate_value(schema.root, data, "project", require_required=True)
        _, config, _, _, _ = load_project(str(project), schema)
        started = time.perf_counter()
        save_project_data(project, config, schema, data)
        import_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        project_dir, config, schema, _, loaded = load_project(str(project), schema)
        load_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        list_elements(schema, loaded, "requirements", offset=245, limit=50)
        list_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        inspect_hierarchy(loaded)
        validate_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        req_id = loaded["requirements"][0]["id"]
        update_element(schema, loaded, f"requirements/{req_id}", {"title": "Changed"})
        validate_value(schema.root, loaded, "project", require_required=True)
        save_project_data(project_dir, config, schema, loaded)
        edit_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        mode, files, stats = render_documents(loaded, schema.root, config, split=None)
        build_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        default_templates = load_default_template_set(schema)
        template_load_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        render_markdown(
            loaded, schema.root, config, templates=default_templates
        )
        template_render_ms = (time.perf_counter() - started) * 1000

        template_dir = project_dir / "templates"
        template_dir.mkdir(parents=True, exist_ok=True)
        composition_path = template_dir / "composition.ttl"
        composition_path.write_text(
            """@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ex: <https://example.org/bench#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .
ex:Set a tmpl:TemplateSet ; tmpl:document ex:ChildDoc .
ex:BaseDoc a tmpl:DocumentTemplate ; tmpl:section ex:Req ; tmpl:block ex:FooterSlot .
ex:FooterSlot a tmpl:Slot ; tmpl:slot "footer" ; tmpl:order 99 .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:include ex:Partial .
ex:Partial a tmpl:PartialTemplate ; tmpl:block ex:FieldBlock .
ex:FieldBlock a tmpl:BlockTemplate ; tmpl:slot "fields" .
ex:ChildDoc a tmpl:DocumentTemplate ; tmpl:extends ex:BaseDoc ; tmpl:block ex:FooterFill .
ex:FooterFill a tmpl:BlockTemplate ; tmpl:slot "footer" ; tmpl:order 99 .
""",
            encoding="utf-8",
        )
        started = time.perf_counter()
        composition_templates = load_template_set(
            composition_path, schema, project_dir=project_dir
        )
        template_composition_ms = (time.perf_counter() - started) * 1000
        started = time.perf_counter()
        render_build(
            loaded, schema.root, config, templates=composition_templates
        )
        template_validation_overhead_ms = (time.perf_counter() - started) * 1000

        jinja_ms = None
        try:
            import jinja2  # noqa: F401
        except Exception:
            pass
        else:
            (template_dir / "requirements.j2").write_text(
                "{% for item in items %}- {{ item.title }}\n{% endfor %}",
                encoding="utf-8",
            )
            jinja_path = template_dir / "jinja.ttl"
            jinja_path.write_text(
                """@prefix tmpl: <https://schema.example.org/se/template#> .
@prefix ex: <https://example.org/jinja#> .
@prefix ps: <https://schema.example.org/se/project-spec#> .
ex:Set a tmpl:TemplateSet ; tmpl:document ex:Doc .
ex:Doc a tmpl:DocumentTemplate ; tmpl:splitMode "split" ; tmpl:section ex:Req .
ex:Req a tmpl:SectionTemplate ; tmpl:appliesTo ps:Requirements ; tmpl:engine "jinja2" ; tmpl:templateFile "requirements.j2" .
""",
                encoding="utf-8",
            )
            jinja_templates = load_template_set(
                jinja_path, schema, project_dir=project_dir
            )
            started = time.perf_counter()
            render_build(loaded, schema.root, config, templates=jinja_templates)
            jinja_ms = (time.perf_counter() - started) * 1000

        started = time.perf_counter()
        json.dumps(loaded, ensure_ascii=False)
        export_ms = (time.perf_counter() - started) * 1000

        body = project_dir / config["rdfFile"]
        report = {
            "inputs": {
                "requirements": args.requirements,
                "elementDepth": args.depth,
                "modules": args.modules,
            },
            "singleRdfBytes": body.stat().st_size,
            "importMs": round(import_ms, 2),
            "loadMs": round(load_ms, 2),
            "validateMs": round(validate_ms, 2),
            "listMs": round(list_ms, 2),
            "editMs": round(edit_ms, 2),
            "exportMs": round(export_ms, 2),
            "buildMs": round(build_ms, 2),
            "templateLoadMs": round(template_load_ms, 2),
            "templateRenderMs": round(template_render_ms, 2),
            "templateCompositionMs": round(template_composition_ms, 2),
            "templateValidationOverheadMs": round(template_validation_overhead_ms, 2),
            "jinjaRenderMs": round(jinja_ms, 2) if jinja_ms is not None else None,
            "templateGraphDigest": default_templates.graph_digest,
            "templateFiles": sorted(default_templates.template_digests),
            "templateWarnings": default_templates.warnings,
            "peakMemoryKib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "buildMode": mode,
            "documents": len(files),
            "stats": stats,
        }
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
