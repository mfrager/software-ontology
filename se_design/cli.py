"""Command-line interface for se-design."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rdflib import Graph, URIRef

from .project import (
    PROJECT_FILE,
    ProjectError,
    add_element,
    init_project,
    inspect_hierarchy,
    list_elements,
    load_project,
    remove_element,
    resolve_project_dir,
    save_project_data,
    update_element,
)
from .rdfjson import graph_to_json, json_to_graph, parse_turtle, serialize_turtle
from .render import render_documents, render_markdown
from .schema import SchemaError, load_scheme, node_at_schema_path, node_to_dict, validate_value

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
    validate_value(schema.root, data, "project")
    save_project_data(project_dir, config, schema, data)
    result["ok"] = True
    result["rdfFile"] = str(project_dir / config["rdfFile"])
    _print_json(result)
    return 0


def cmd_update(args) -> int:
    payload = _load_json_payload(args.json)
    project_dir, config, schema, graph, data = load_project(args.project)
    result = update_element(schema, data, args.path, payload, replace=args.replace)
    validate_value(schema.root, data, "project")
    save_project_data(project_dir, config, schema, data)
    result["ok"] = True
    result["rdfFile"] = str(project_dir / config["rdfFile"])
    _print_json(result)
    return 0


def cmd_remove(args) -> int:
    project_dir, config, schema, graph, data = load_project(args.project)
    result = remove_element(schema, data, args.path)
    validate_value(schema.root, data, "project")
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
    result = list_elements(schema, data, args.path, offset=args.offset, limit=args.limit)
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
    validate_value(schema.root, payload, "project", require_required=True)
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


def _clean_previous_outputs(design_dir: Path) -> None:
    manifest_path = design_dir / "manifest.json"
    if not manifest_path.exists():
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return
    root = design_dir.resolve()
    for rel in manifest.get("documents") or []:
        target = (design_dir / rel).resolve()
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


def cmd_build(args) -> int:
    if args.chunk_size < 1:
        raise ProjectError("--chunk-size must be at least 1")
    project_dir, config, schema, graph, data = load_project(args.project)
    validate_value(schema.root, data, "project", require_required=True)
    force_split = True if args.split else False if args.single else None
    mode, files, stats = render_documents(
        data, schema.root, config, split=force_split, chunk_size=args.chunk_size
    )
    design_dir = project_dir / config["designDir"]
    design_dir.mkdir(parents=True, exist_ok=True)
    _clean_previous_outputs(design_dir)
    for rel, text in files.items():
        path = design_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    manifest = {
        "schemaVersion": schema.version,
        "mode": mode,
        "documents": list(files.keys()),
        "stats": stats,
    }
    (design_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    main_rel = "design-spec.md" if mode == "single" else "index.md"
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
        "sections": sections,
        "stats": stats,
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
            f"{stats['elements']} design elements (depth {stats['maxElementDepth']})"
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

    p = sub.add_parser("build", help="Render the Markdown design specification into the project design directory.")
    p.add_argument("--project", default=".")
    p.add_argument("--split", action="store_true", help="Force multi-document output with an index and section files.")
    p.add_argument("--single", action="store_true", help="Force one design-spec.md file even for a large project.")
    p.add_argument("--chunk-size", type=int, default=100, help="Maximum top-level array items per section document in split mode.")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_build)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ProjectError, SchemaError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
