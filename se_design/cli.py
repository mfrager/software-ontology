"""Command-line interface for se-design."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from rdflib import Graph, URIRef

from .digest import DigestError
from .ids import IdError
from .llm.errors import LLMError
from .planning.errors import PlanningError
from .planning.markdown import PlanMarkdownError
from .search.errors import SearchError
from .llm.intake import add_requirement_inputs
from .llm.provenance import ProvenanceError, generated_by_map
from .llm.trace import format_trace_text, trace_project
from .rdflist import RdfListError
from .scope import ScopeError
from .project import (
    PROJECT_FILE,
    ProjectError,
    add_element,
    assign_missing_ids,
    disable_sharding,
    enable_sharding,
    init_project,
    inspect_hierarchy,
    list_elements,
    load_project,
    migrate_project,
    remove_element,
    resolve_project_dir,
    save_project_data,
    update_element,
)
from .rdfjson import graph_to_json, json_to_graph, parse_turtle, serialize_turtle
from .render import render_build
from .schema import SchemaError, load_scheme, node_at_schema_path, node_to_dict, validate_value
from .templates import TemplateError

DEFAULT_BASE = "https://schema.example.org/projects/project#"


def _print_json(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _load_json_payload(raw: str):
    if raw in ("-", "@-"):
        text = sys.stdin.read()
    elif raw.startswith("@"):
        text = Path(raw[1:]).read_text(encoding="utf-8")
    elif Path(raw).exists() and not raw.lstrip().startswith(("{", "[")):
        text = Path(raw).read_text(encoding="utf-8")
    else:
        text = raw
    try:
        return json.loads(text)
    except Exception as exc:
        raise ProjectError(f"invalid JSON: {exc}") from exc


def _read_text_file(raw: str | None) -> str:
    if raw is None or raw == "-":
        return sys.stdin.read()
    return Path(raw).read_text(encoding="utf-8")


def _write_output(text: str, output: str | None) -> None:
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _schema_tree_text(node, indent: int = 0, stack: frozenset = frozenset()) -> list[str]:
    pad = "  " * indent
    key = f" key={node.key}" if node.key else ""
    mark = {"dictionary": "{}", "array": "[]", "value": "()"}.get(node.kind, "?")
    if node.iri in stack:
        return [f"{pad}- {node.label} [{mark} {node.kind}]{key} (recursive reference)"]
    lines = [f"{pad}- {node.label} [{mark} {node.kind}]{key}"]
    next_stack = stack | {node.iri}
    for child in node.children:
        lines.extend(_schema_tree_text(child, indent + 1, next_stack))
    if node.item is not None:
        lines.append(f"{pad}  item:")
        lines.extend(_schema_tree_text(node.item, indent + 2, next_stack))
    return lines


def _list_text(result: dict) -> list[str]:
    if "children" in result:
        lines = ["Project sections:"]
        for child in result["children"]:
            state = "present" if child["present"] else "-"
            extra = f", {child['count']} items" if "count" in child else ""
            lines.append(f"  {child['key']} ({child['nodeKind']}, {state}{extra})")
        return lines
    if result.get("nodeKind") == "array":
        lines = [f"{result['path']} ({result['count']} items, showing {result.get('returned', result['count'])})"]
        for item in result["items"]:
            ident = item.get("id") or item.get("name") or item.get("title") or ""
            preview = item.get("preview") or _preview(item.get("value"))
            lines.append(f"  [{item['index']}] {ident} {preview}".rstrip())
        return lines
    if result.get("nodeKind") == "dictionary":
        lines = [f"{result['path']} fields:"]
        for field in result["fields"]:
            state = "present" if field["present"] else "-"
            extra = f", {field['count']} items" if "count" in field else ""
            lines.append(f"  {field['key']} ({field['nodeKind']}, {state}{extra})")
        return lines
    return [f"{result['path']} = {result.get('value')}"]


def _preview(value, limit: int = 90) -> str:
    if isinstance(value, str):
        text = " ".join(value.split())
    elif isinstance(value, dict):
        text = " ".join(str(value.get(k, "")) for k in ("title", "name", "description") if value.get(k))
    else:
        text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _project_config_or_default(project: str | None) -> dict:
    directory = resolve_project_dir(project)
    path = directory / PROJECT_FILE
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    slug = "project"
    return {
        "name": "Project",
        "slug": slug,
        "baseIri": DEFAULT_BASE,
        "projectIri": DEFAULT_BASE + "project",
        "rdfFile": "instances.ttl",
        "designDir": "design",
    }


def cmd_init(args) -> int:
    result = init_project(args.directory, name=args.name, slug=args.slug, label=args.label)
    _print_json(result)
    return 0


def cmd_tree(args) -> int:
    schema = load_scheme()
    node = node_at_schema_path(schema, args.path or "")
    if args.json:
        _print_json(node_to_dict(node))
    else:
        print("\n".join(_schema_tree_text(node)))
    return 0


def cmd_add(args) -> int:
    payload = _load_json_payload(args.json)
    project_dir, config, schema, graph, data = load_project(args.project)
    result = add_element(schema, data, args.path, payload, replace=args.replace)
    validate_value(schema.root, data, "project", require_required=True)
    save_project_data(project_dir, config, schema, data)
    result["ok"] = True
    result["rdfFile"] = str(project_dir / config["rdfFile"])
    _print_json(result)
    return 0


def cmd_update(args) -> int:
    payload = _load_json_payload(args.json)
    project_dir, config, schema, graph, data = load_project(args.project)
    result = update_element(schema, data, args.path, payload, replace=args.replace)
    validate_value(schema.root, data, "project", require_required=True)
    save_project_data(project_dir, config, schema, data)
    result["ok"] = True
    result["rdfFile"] = str(project_dir / config["rdfFile"])
    _print_json(result)
    return 0


def cmd_remove(args) -> int:
    project_dir, config, schema, graph, data = load_project(args.project)
    result = remove_element(schema, data, args.path)
    validate_value(schema.root, data, "project", require_required=True)
    save_project_data(project_dir, config, schema, data)
    result["ok"] = True
    result["rdfFile"] = str(project_dir / config["rdfFile"])
    _print_json(result)
    return 0


def cmd_list(args) -> int:
    if args.offset < 0:
        raise ProjectError("--offset must be zero or greater")
    if args.limit is not None and args.limit < 1:
        raise ProjectError("--limit must be at least 1")
    project_dir, config, schema, graph, data = load_project(args.project)
    result = list_elements(
        schema, data, args.path, offset=args.offset, limit=args.limit,
        include_values=args.values,
    )
    if args.json:
        _print_json(result)
    else:
        print("\n".join(_list_text(result)))
    return 0


def cmd_import(args) -> int:
    payload = _load_json_payload(args.json)
    if not isinstance(payload, dict) or "project" not in payload:
        raise ProjectError("import JSON must be an object with a 'project' field")
    project_dir, config, schema, graph, data = load_project(args.project)
    assign_missing_ids(schema.root, payload, "project")
    validate_value(schema.root, payload, "project", require_required=True)
    from .planning.semantics import validate_plan_dependencies

    validate_plan_dependencies(payload)
    save_project_data(project_dir, config, schema, payload)
    _print_json(
        {
            "action": "import",
            "ok": True,
            "projectDir": str(project_dir),
            "rdfFile": str(project_dir / config["rdfFile"]),
            "sections": [c.key for c in schema.root.children if c.key in payload],
        }
    )
    return 0


def cmd_export(args) -> int:
    project_dir, config, schema, graph, data = load_project(args.project)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def cmd_require(args) -> int:
    report = add_requirement_inputs(
        args.project,
        text=args.text,
        file=args.file,
        scope=args.scope,
        title=args.title,
        language=args.language,
        split=args.split,
        author=os.environ.get("SE_DESIGN_AUTHOR") or None,
    )
    _print_json(report)
    return 0


def cmd_llm_trace(args) -> int:
    report = trace_project(args.project, resource=args.resource)
    if args.json:
        _print_json(report)
    else:
        sys.stdout.write(format_trace_text(report))
    return 0


def cmd_llm_analyze(args) -> int:
    from .llm.analysis import analyze_project

    report = analyze_project(
        args.project,
        scope=args.scope,
        output=args.output,
    )
    _print_json(report)
    return 0


def cmd_llm_extract(args) -> int:
    from .llm.analysis import extract_project

    report = extract_project(
        args.project,
        analysis=args.analysis,
        scope=args.scope,
        replace_proposals=args.replace_proposals,
    )
    for warning in report.get("warnings") or []:
        print(f"warning: {warning}", file=sys.stderr)
    _print_json(report)
    return 0


def cmd_plan_import(args) -> int:
    from .planning.operations import import_planning

    report = import_planning(
        args.project,
        format=args.format,
        domain_file=args.domain,
        problem_file=args.problem,
        input_files=args.input or [],
        name=args.name,
    )
    _print_json(report)
    return 0


def cmd_plan_export(args) -> int:
    from .planning.operations import export_planning

    report = export_planning(
        args.project,
        problem_id=args.problem,
        format=args.format,
        output=args.output,
        ontology_only=args.ontology_only,
    )
    for item in report.get("omitted") or []:
        print(f"warning: omitted Web-PDDL feature: {item}", file=sys.stderr)
    _print_json(report)
    return 0


def cmd_plan_solve(args) -> int:
    from .planning.operations import solve_planning

    report = solve_planning(
        args.project,
        problem_id=args.problem,
        engine=args.engine,
        anytime=args.anytime,
        output=args.output,
        timeout=args.timeout,
    )
    if report.get("message"):
        print(f"warning: {report['message']}", file=sys.stderr)
    _print_json(report)
    return 0


def cmd_plan_validate(args) -> int:
    from .planning.operations import validate_planning

    report = validate_planning(
        args.project,
        problem_id=args.problem,
        result_id=args.result,
        engine=args.engine,
    )
    if report.get("message"):
        print(f"warning: {report['message']}", file=sys.stderr)
    _print_json(report)
    return 0


def cmd_plan_generate(args) -> int:
    from .planning.operations import generate_plan

    report = generate_plan(
        args.project,
        scope=args.scope,
        goal=args.goal,
        output=args.output,
        title=args.title,
        constraints=args.constraints,
        depth=args.depth,
        revise=args.revise,
    )
    _print_json(report)
    return 0


def cmd_plan_decode(args) -> int:
    from .planning.operations import decode_plan

    report = decode_plan(
        args.project,
        input=args.input,
        replace=args.replace,
        associate=args.associate,
    )
    for warning in report.get("warnings") or []:
        print(f"warning: {warning}", file=sys.stderr)
    _print_json(report)
    return 0


def cmd_ontology_index(args) -> int:
    from .search.operations import index_ontology

    report = index_ontology(
        args.project,
        rebuild=args.rebuild,
        index=args.index,
    )
    _print_json(report)
    return 0


def cmd_ontology_search(args) -> int:
    from .search.operations import search_ontology

    report = search_ontology(
        args.project,
        query=args.query,
        sections=args.section or [],
        section_paths=args.section_path or [],
        modules=args.module or [],
        kinds=args.kind or [],
        limit=args.limit,
        index=args.index,
    )
    if args.json:
        _print_json(report)
    else:
        if not report["results"]:
            print("No results.")
        for item in report["results"]:
            section = ",".join(item.get("sectionPath") or [])
            print(
                f"{item['score']:.6f} {item['termKind']} {item['iri']} "
                f"{item.get('label') or ''} [{section}]"
            )
    return 0


def cmd_llm_associate(args) -> int:
    from .search.operations import associate_text

    report = associate_text(
        args.project,
        input=args.input,
        scope=args.scope,
        sections=args.section or [],
        section_paths=args.section_path or [],
        index=args.index,
    )
    if args.json:
        _print_json(report)
    else:
        print(f"Association run: {report['runIri']}")
        print(
            f"Mode: {report['mode']}; units: {report['units']}; "
            f"matched: {report['matched']}; ambiguous: {report['ambiguous']}; "
            f"unmatched: {report['unmatched']}"
        )
        for record in report.get("candidates") or []:
            matched = record.get("matchedTerm")
            term = matched["iri"] if matched else "-"
            print(
                f"{record['matchStatus']} {record.get('label') or ''} -> {term}"
            )
    return 0


def cmd_plan_render(args) -> int:
    from .planning.operations import render_plan

    report = render_plan(args.project, plan_id=args.plan, output=args.output)
    if args.output:
        _print_json(report)
    else:
        sys.stdout.write(report["markdown"])
    return 0


def cmd_migrate(args) -> int:
    report = migrate_project(args.project)
    _print_json(report)
    return 0


def cmd_shard(args) -> int:
    report = enable_sharding(args.project)
    _print_json(report)
    return 0


def cmd_unshard(args) -> int:
    report = disable_sharding(args.project)
    _print_json(report)
    return 0


def cmd_convert(args) -> int:
    if args.from_ == args.to:
        raise ProjectError("--from and --to must differ (json or rdf)")
    config = _project_config_or_default(args.project)
    schema = load_scheme()
    raw = _read_text_file(args.input)

    if args.from_ == "json" and args.to == "rdf":
        try:
            payload = json.loads(raw)
        except Exception as exc:
            raise ProjectError(f"invalid JSON: {exc}") from exc
        assign_missing_ids(schema.root, payload, "project")
        validate_value(schema.root, payload, "project", require_required=True)
        graph = json_to_graph(payload, schema.root, URIRef(config["projectIri"]), config["baseIri"])
        _write_output(serialize_turtle(graph), args.output)
        return 0

    if args.from_ == "rdf" and args.to == "json":
        graph = Graph()
        try:
            graph.parse(data=raw, format="turtle")
        except Exception as exc:
            raise ProjectError(f"invalid RDF Turtle: {exc}") from exc
        data = graph_to_json(graph, schema.root, URIRef(config["projectIri"]))
        validate_value(schema.root, data, "project", require_required=True)
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        _write_output(text, args.output)
        return 0

    raise ProjectError("supported conversions are json -> rdf and rdf -> json")


def _clean_previous_outputs(design_dir: Path, protected: set[Path] | None = None) -> None:
    manifest_path = design_dir / "manifest.json"
    if not manifest_path.exists():
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return
    root = design_dir.resolve()
    protected = protected or set()
    for rel in manifest.get("documents") or []:
        if not isinstance(rel, str):
            continue
        target = (design_dir / rel).resolve()
        if target == manifest_path.resolve() or target in protected:
            continue
        if root in target.parents and target.is_file():
            target.unlink()
    for directory in sorted(design_dir.rglob("*"), reverse=True):
        if directory.is_dir() and root in directory.resolve().parents:
            try:
                directory.rmdir()
            except OSError:
                pass
    if manifest_path.exists():
        manifest_path.unlink()


def _protected_build_inputs(
    project_dir: Path,
    config: dict,
    template_arg: str | None,
) -> set[Path]:
    protected: set[Path] = set()
    for candidate in (
        project_dir / PROJECT_FILE,
        project_dir / config["rdfFile"],
        project_dir / config.get("shardDir", "shards"),
        project_dir / "templates",
        project_dir / "design" / "manifest.json",
    ):
        try:
            protected.add(candidate.resolve())
        except OSError:
            protected.add(candidate.absolute())
    for raw in (config.get("template"), config.get("templateSet"), template_arg):
        if isinstance(raw, str) and raw.strip():
            path = Path(raw)
            if not path.is_absolute():
                path = project_dir / path
            try:
                protected.add(path.resolve())
            except OSError:
                protected.add(path.absolute())
    return protected


def _validate_output_targets(
    design_dir: Path,
    files: dict,
    protected: set[Path],
) -> None:
    root = design_dir.resolve()
    manifest_path = (design_dir / "manifest.json").resolve()
    for rel in files:
        target = (design_dir / rel).resolve()
        if target == manifest_path or root not in target.parents:
            raise TemplateError(
                f"generated output {rel!r} must stay inside the design directory"
            )
        for item in protected:
            if item.is_dir():
                if target == item or item in target.parents:
                    raise TemplateError(
                        f"generated output {rel!r} cannot overwrite project or template inputs"
                    )
            elif target == item:
                raise TemplateError(
                    f"generated output {rel!r} cannot overwrite project or template inputs"
                )


def cmd_build(args) -> int:
    if args.chunk_size is not None and args.chunk_size < 1:
        raise ProjectError("--chunk-size must be at least 1")
    project_dir, config, schema, graph, data = load_project(args.project)
    validate_value(schema.root, data, "project", require_required=True)
    force_split = True if args.split else False if args.single else None
    build = render_build(
        data,
        schema.root,
        config,
        split=force_split,
        chunk_size=args.chunk_size,
        template_path=args.template,
        project_dir=project_dir,
        strict=True if args.strict_templates else None,
        provenance=generated_by_map(graph),
    )
    mode = build["mode"]
    files = build["files"]
    stats = build["stats"]
    design_dir = project_dir / config["designDir"]
    protected = _protected_build_inputs(project_dir, config, args.template)
    _validate_output_targets(design_dir, files, protected)
    design_dir.mkdir(parents=True, exist_ok=True)
    _clean_previous_outputs(design_dir, protected)
    for rel, text in files.items():
        path = design_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    template_meta = build["template"]
    manifest = {
        "schemaVersion": schema.version,
        "mode": mode,
        "documents": list(files.keys()),
        "outputs": build["outputs"],
        "stats": stats,
        "template": template_meta,
        "templateSet": template_meta,
        "templateSetId": template_meta["iri"],
        "templateVersion": template_meta["version"],
        "templateGraphDigest": template_meta["graphDigest"],
        "templateFiles": template_meta["files"],
        "warnings": build["warnings"],
    }
    (design_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    for warning in build["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    main_rel = build["main"]
    output_path = design_dir / main_rel
    sections = [
        c.key for c in schema.root.children
        if c.key != "project" and data.get(c.key) not in (None, {}, [])
    ]
    report = {
        "action": "build",
        "ok": True,
        "projectDir": str(project_dir),
        "mode": mode,
        "output": str(output_path),
        "relativeOutput": str(output_path.relative_to(project_dir)),
        "documents": [str(design_dir / rel) for rel in files],
        "relativeDocuments": list(files.keys()),
        "outputs": build["outputs"],
        "sections": sections,
        "stats": stats,
        "template": template_meta,
        "templateSet": template_meta,
        "templateSetId": template_meta["iri"],
        "templateVersion": template_meta["version"],
        "templateGraphDigest": template_meta["graphDigest"],
        "templateFiles": template_meta["files"],
        "warnings": build["warnings"],
        "schemaVersion": schema.version,
    }
    if args.json:
        _print_json(report)
    else:
        print(f"Generated {output_path}")
        print(f"Mode: {mode}; documents: {len(files)}")
        print(f"Populated sections: {', '.join(sections) if sections else '(none)'}")
        print(
            f"Scale: {stats['modules']} modules (depth {stats['maxModuleDepth']}), "
            f"{stats['elements']} design elements (depth {stats['maxElementDepth']}), "
            f"{stats['moduleDependencies']} module dependencies"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="se-design",
        description="Create, manage, and render RDF-backed project design specifications.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Create a new project directory with RDF instance data.")
    p.add_argument("directory")
    p.add_argument("--name")
    p.add_argument("--label")
    p.add_argument("--slug")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("tree", help="Show the SKOS project-spec tree structure.")
    p.add_argument("--project", default=".")
    p.add_argument("--path", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_tree)

    p = sub.add_parser("add", help="Add an element or value at a tree path from JSON.")
    p.add_argument("path")
    p.add_argument("--project", default=".")
    p.add_argument("--json", required=True, help="JSON payload, @file, or - for stdin.")
    p.add_argument("--replace", action="store_true")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("update", help="Update an element or value at a tree path from JSON.")
    p.add_argument("path")
    p.add_argument("--project", default=".")
    p.add_argument("--json", required=True, help="JSON payload, @file, or - for stdin.")
    p.add_argument("--replace", action="store_true", help="Replace the object instead of deep merging.")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("remove", help="Remove an element or value at a tree path.")
    p.add_argument("path")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("list", help="List project sections or elements at a tree path.")
    p.add_argument("path", nargs="?", default="")
    p.add_argument("--project", default=".")
    p.add_argument("--offset", type=int, default=0, help="First array item index to return.")
    p.add_argument("--limit", type=int, default=None, help="Maximum number of array items to return.")
    p.add_argument("--values", action="store_true", help="Include full item values in array listings.")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("import", help="Replace project data from a JSON document.")
    p.add_argument("--project", default=".")
    p.add_argument("--json", required=True, help="JSON payload, @file, or - for stdin.")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("export", help="Export project RDF instance data as JSON.")
    p.add_argument("--project", default=".")
    p.add_argument("--output", help="Write JSON to this file instead of stdout.")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("convert", help="Convert project JSON to RDF or RDF to JSON.")
    p.add_argument("--from", dest="from_", choices=("json", "rdf"), required=True)
    p.add_argument("--to", choices=("json", "rdf"), required=True)
    p.add_argument("--input", help="Input file, or - / omitted for stdin.")
    p.add_argument("--output", help="Output file; default stdout.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_convert)

    p = sub.add_parser(
        "require",
        help="Store one or more verbatim natural-language requirement inputs.",
    )
    p.add_argument("--project", default=".")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--text", help="Requirement text to store verbatim.")
    source.add_argument("--file", help="UTF-8 text file with requirement text.")
    p.add_argument("--scope", default="project", help="Project, or a part path or project instance ID.")
    p.add_argument("--title", help="Optional short label for the requirement input.")
    p.add_argument("--language", default="en", help="BCP 47 language tag; defaults to en.")
    p.add_argument("--split", choices=("paragraphs",), help="Split into one input per paragraph or bullet.")
    p.set_defaults(func=cmd_require)

    p = sub.add_parser("llm", help="LLM provenance commands.")
    llm_sub = p.add_subparsers(dest="llm_command", required=True)
    trace_parser = llm_sub.add_parser("trace", help="Inspect stored LLM provenance.")
    trace_parser.add_argument("--project", default=".")
    trace_parser.add_argument("--resource", help="Resource IRI to inspect.")
    trace_parser.add_argument("--json", action="store_true")
    trace_parser.set_defaults(func=cmd_llm_trace)

    analyze_parser = llm_sub.add_parser(
        "analyze", help="Build an analysis packet and generate analysis Markdown."
    )
    analyze_parser.add_argument("--project", default=".")
    analyze_parser.add_argument("--scope", default="project", help="Project or a part path or project instance ID.")
    analyze_parser.add_argument("--output", help="Markdown output path inside <project>/llm/analysis/.")
    analyze_parser.set_defaults(func=cmd_llm_analyze)

    extract_parser = llm_sub.add_parser(
        "extract", help="Extract proposed candidate RDF from analysis Markdown."
    )
    extract_parser.add_argument("--project", default=".")
    extract_parser.add_argument("--analysis", required=True, help="Analysis Markdown file.")
    extract_parser.add_argument("--scope", default="project", help="Project or a part path or project instance ID.")
    extract_parser.add_argument(
        "--replace-proposals",
        action="store_true",
        help="Replace existing llm-origin proposed candidates before adding new ones.",
    )
    extract_parser.set_defaults(func=cmd_llm_extract)

    associate_parser = llm_sub.add_parser(
        "associate", help="Associate free-form LLM output with ontology terms by search."
    )
    associate_parser.add_argument("--project", default=".")
    associate_parser.add_argument("--input", required=True, help="Free-form Markdown or text file.")
    associate_parser.add_argument("--scope", default="project", help="Project, section path, or project instance ID.")
    associate_parser.add_argument(
        "--section", action="append", default=[], help="Filter by top-level schema section key; repeat to combine with AND."
    )
    associate_parser.add_argument(
        "--section-path", action="append", default=[], help="Filter by dotted schema path; repeat to combine with AND."
    )
    associate_parser.add_argument("--index", help="Path to a custom Laurus index directory.")
    associate_parser.add_argument("--json", action="store_true")
    associate_parser.set_defaults(func=cmd_llm_associate)

    ontology_parser = sub.add_parser("ontology", help="Ontology search index and hybrid search.")
    ontology_sub = ontology_parser.add_subparsers(dest="ontology_command", required=True)

    p = ontology_sub.add_parser("index", help="Build or refresh the Laurus ontology index.")
    p.add_argument("--project", default=".")
    p.add_argument("--rebuild", action="store_true", help="Force a full rebuild of the index.")
    p.add_argument("--index", help="Path to a custom Laurus index directory.")
    p.set_defaults(func=cmd_ontology_index)

    p = ontology_sub.add_parser("search", help="Run hybrid ontology search.")
    p.add_argument("--project", default=".")
    p.add_argument("query", help="Search query text.")
    p.add_argument(
        "--section", action="append", default=[], help="Filter by top-level schema section key; repeat to combine with AND."
    )
    p.add_argument(
        "--section-path", action="append", default=[], help="Filter by dotted schema path; repeat to combine with AND."
    )
    p.add_argument("--module", action="append", default=[], help="Filter by ontology module.")
    p.add_argument("--kind", action="append", default=[], help="Filter by termKind.")
    p.add_argument("--limit", type=int, default=10, help="Maximum number of results (default 10, maximum 100).")
    p.add_argument("--index", help="Path to a custom Laurus index directory.")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_ontology_search)

    plan_parser = sub.add_parser("plan", help="Planning models and delivery plans.")
    plan_sub = plan_parser.add_subparsers(dest="plan_command", required=True)

    p = plan_sub.add_parser("import", help="Import a planning model into portable plan: RDF.")
    p.add_argument("--project", default=".")
    p.add_argument("--format", required=True, help="pddl, web-pddl, anml, or hddl.")
    p.add_argument("--domain", help="Domain source file.")
    p.add_argument("--problem", help="Problem source file.")
    p.add_argument("--input", action="append", default=[], help="Source file; repeat for multiple files.")
    p.add_argument("--name", help="Override the model name.")
    p.set_defaults(func=cmd_plan_import)

    p = plan_sub.add_parser("export", help="Export a portable planning problem to a source format.")
    p.add_argument("--project", default=".")
    p.add_argument("--problem", required=True, help="Planning problem ULID.")
    p.add_argument("--format", required=True, help="pddl, web-pddl, anml, or hddl.")
    p.add_argument("--output", required=True, help="Output file under <project>/planning/plans/.")
    p.add_argument("--ontology-only", action="store_true", help="Export the Web-PDDL ontology subset and record omitted features.")
    p.set_defaults(func=cmd_plan_export)

    p = plan_sub.add_parser("solve", help="Solve a planning problem with Unified Planning.")
    p.add_argument("--project", default=".")
    p.add_argument("--problem", required=True, help="Planning problem ULID.")
    p.add_argument("--engine", help="Force a named planning engine.")
    p.add_argument("--anytime", action="store_true", help="Use AnytimePlanner.")
    p.add_argument("--output", help="Write the converted delivery plan Markdown under <project>/planning/plans/.")
    p.add_argument("--timeout", type=float, help="Optional solver timeout in seconds.")
    p.set_defaults(func=cmd_plan_solve)

    p = plan_sub.add_parser("validate", help="Validate a stored plan with Unified Planning PlanValidator.")
    p.add_argument("--project", default=".")
    p.add_argument("--problem", required=True, help="Planning problem ULID.")
    p.add_argument("--result", required=True, help="Stored planning result ULID.")
    p.add_argument("--engine", help="Force a named validator.")
    p.set_defaults(func=cmd_plan_validate)

    p = plan_sub.add_parser("generate", help="Generate delivery plan Markdown with Agno generate_text.")
    p.add_argument("--project", default=".")
    p.add_argument("--scope", default="project", help="Project or a part path or project instance ID.")
    p.add_argument("--goal", required=True, help="Planning goal text.")
    p.add_argument("--output", help="Markdown output path inside <project>/llm/plans/.")
    p.add_argument("--title", help="Plan title.")
    p.add_argument("--constraints", help="Plan constraints.")
    p.add_argument("--depth", help="Requested plan depth.")
    p.add_argument("--revise", help="Prior plan Markdown file to revise.")
    p.set_defaults(func=cmd_plan_generate)

    p = plan_sub.add_parser("decode", help="Decode delivery plan Markdown into plan:Plan RDF.")
    p.add_argument("--project", default=".")
    p.add_argument("--input", required=True, help="Plan Markdown file.")
    p.add_argument("--replace", action="store_true", help="Replace a matching stored plan.")
    p.add_argument("--associate", action="store_true", help="Add ontology-search associations.")
    p.set_defaults(func=cmd_plan_decode)

    p = plan_sub.add_parser("render", help="Render a stored delivery plan as canonical Markdown.")
    p.add_argument("--project", default=".")
    p.add_argument("--plan", required=True, help="Plan ULID.")
    p.add_argument("--output", help="Write Markdown to a file under <project>/planning/plans/.")
    p.set_defaults(func=cmd_plan_render)

    p = sub.add_parser("migrate", help="Replace old readable instance IDs with lowercase ULIDs and rewrite references.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_migrate)

    p = sub.add_parser("shard", help="Convert the project to section-sharded RDF storage.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_shard)

    p = sub.add_parser("unshard", help="Convert a sharded project back to one instances.ttl file.")
    p.add_argument("--project", default=".")
    p.set_defaults(func=cmd_unshard)

    p = sub.add_parser("build", help="Render the Markdown design specification into the project design directory.")
    p.add_argument("--project", default=".")
    p.add_argument("--split", action="store_true", help="Force multi-document output with an index and section files.")
    p.add_argument("--single", action="store_true", help="Force one design-spec.md file even for a large project.")
    p.add_argument("--chunk-size", type=int, default=None, help="Maximum top-level array items per section document in split mode; defaults to the template setting.")
    p.add_argument("--strict-templates", "--strict", dest="strict_templates", action="store_true", help="Treat template validation warnings as errors.")
    p.add_argument(
        "--template",
        "--template-set",
        dest="template",
        help="Path to an RDF template set file. Defaults to project config or the packaged default set.",
    )
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_build)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (
        ProjectError,
        SchemaError,
        TemplateError,
        IdError,
        LLMError,
        PlanningError,
        PlanMarkdownError,
        SearchError,
        ProvenanceError,
        ScopeError,
        DigestError,
        RdfListError,
        OSError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
