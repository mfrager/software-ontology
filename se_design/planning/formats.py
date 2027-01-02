"""Format import and export for portable planning models.

PDDL, HDDL, and ANML go through the optional Unified Planning adapter. The
Web-PDDL ontology, dataset, and query bridge is deterministic and needs no
optional package.
"""
from __future__ import annotations

import re
from typing import Any

from ..ids import new_ulid
from .errors import PlanningError
from . import up_adapter

FORMATS = ("pddl", "web-pddl", "anml", "hddl")
WEB_PDDL_UNSUPPORTED = (
    "actions",
    "effects",
    "goals",
    "metrics",
    "hierarchical tasks/methods",
    "task networks",
    "problem constraints",
)


def _strip_comments(text: str) -> str:
    lines = []
    in_string = False
    for line in text.splitlines():
        out = []
        escaped = False
        for ch in line:
            if ch == '"' and not escaped:
                in_string = not in_string
            if ch == ";" and not in_string:
                break
            out.append(ch)
            escaped = ch == "\\" and not escaped
        lines.append("".join(out))
    return "\n".join(lines)


def parse_sexpressions(text: str) -> list:
    """Parse Lisp-like source text into nested lists and string atoms."""
    source = _strip_comments(text)
    tokens: list[str] = []
    i = 0
    while i < len(source):
        ch = source[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "()":
            tokens.append(ch)
            i += 1
            continue
        if ch == '"':
            j = i + 1
            buf = ["\""]
            escaped = False
            while j < len(source):
                c = source[j]
                buf.append(c)
                if c == '"' and not escaped:
                    j += 1
                    break
                escaped = c == "\\" and not escaped
                j += 1
            tokens.append("".join(buf))
            i = j
            continue
        j = i
        while j < len(source) and not source[j].isspace() and source[j] not in "()":
            j += 1
        tokens.append(source[i:j])
        i = j
    roots: list = []
    stack: list[list] = []
    for token in tokens:
        if token == "(":
            node: list = []
            if stack:
                stack[-1].append(node)
            else:
                roots.append(node)
            stack.append(node)
        elif token == ")":
            if not stack:
                raise PlanningError("Web-PDDL: unexpected ')'")
            stack.pop()
        else:
            if not stack:
                raise PlanningError("Web-PDDL: atom outside a list")
            stack[-1].append(token)
    if stack:
        raise PlanningError("Web-PDDL: missing ')'")
    return roots


def _render_sexpr(node: Any) -> str:
    if isinstance(node, list):
        return "(" + " ".join(_render_sexpr(item) for item in node) + ")"
    return str(node)


def _render_expr_text(text: str) -> str:
    value = str(text).strip()
    if not value:
        return ""
    if value.startswith("("):
        roots = parse_sexpressions(value)
        if len(roots) == 1:
            return _render_sexpr(roots[0])
    return " ".join(value.split())


def _split_typed(tokens: list) -> list[tuple[str, str | None]]:
    result: list[tuple[str, str | None]] = []
    pending: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if not isinstance(token, str):
            raise PlanningError("Web-PDDL: nested declaration list is not valid here")
        if token == "-":
            if not pending:
                raise PlanningError("Web-PDDL: ' - ' needs a name before it")
            i += 1
            if i >= len(tokens) or not isinstance(tokens[i], str):
                raise PlanningError("Web-PDDL: ' - ' needs a type after it")
            type_name = tokens[i]
            for name in pending:
                result.append((name, type_name))
            pending = []
        else:
            pending.append(token)
        i += 1
    for name in pending:
        result.append((name, None))
    return result


def _parameters_from_tokens(tokens: list) -> list[str]:
    params: list[str] = []
    pending: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if not isinstance(token, str):
            raise PlanningError("Web-PDDL: parameter declarations cannot be nested lists")
        if token == "-":
            if not pending:
                raise PlanningError("Web-PDDL: parameter type needs a parameter name")
            i += 1
            if i >= len(tokens) or not isinstance(tokens[i], str):
                raise PlanningError("Web-PDDL: parameter type is missing")
            type_name = tokens[i]
            for name in pending:
                params.append(f"{name} - {type_name}")
            pending = []
        else:
            pending.append(token)
        i += 1
    params.extend(pending)
    return params


def _new_domain(name: str, source_format: str = "web-pddl") -> dict:
    return {
        "id": new_ulid(),
        "name": name,
        "sourceFormat": source_format,
        "types": [],
        "fluents": [],
        "actions": [],
        "tasks": [],
        "methods": [],
        "imports": [],
        "constants": [],
        "constraints": [],
        "queries": [],
    }


def _new_problem(name: str, domain_id: str) -> dict:
    return {
        "id": new_ulid(),
        "name": name,
        "domain": domain_id,
        "objects": [],
        "initial": [],
        "goals": [],
        "constraints": [],
        "queries": [],
    }


def _find_type(types: list[dict], name: str) -> dict | None:
    for item in types:
        if item.get("name") == name or item.get("symbol") == name:
            return item
    return None


def _ensure_type(types: list[dict], name: str, *, create: bool = True) -> dict | None:
    existing = _find_type(types, name)
    if existing is not None:
        return existing
    if not create:
        return None
    item = {"id": new_ulid(), "name": name, "symbol": name}
    types.append(item)
    return item


def _add_supertype(type_item: dict, super_name: str) -> None:
    supers = type_item.setdefault("superTypes", [])
    if super_name not in supers:
        supers.append(super_name)
    _ensure_type(type_item["__owner__"], super_name) if "__owner__" in type_item else None


def parse_web_pddl_domain(text: str, name: str | None = None) -> dict:
    roots = parse_sexpressions(text)
    if len(roots) != 1:
        raise PlanningError("Web-PDDL domain file must contain one (define ...) form")
    root = roots[0]
    if not isinstance(root, list) or len(root) < 2 or str(root[0]).lower() != "define":
        raise PlanningError("Web-PDDL domain must start with (define (domain NAME) ...)")
    header = root[1]
    if not isinstance(header, list) or len(header) < 2 or str(header[0]).lower() != "domain":
        raise PlanningError("Web-PDDL domain header must be (domain NAME)")
    domain_name = name or str(header[1])
    domain = _new_domain(domain_name)
    types: list[dict] = []
    domain["types"] = types
    for form in root[2:]:
        if not isinstance(form, list) or not form:
            raise PlanningError("Web-PDDL domain contains a non-list form")
        keyword = str(form[0]).lower()
        args = form[1:]
        if keyword == ":extends":
            for item in args:
                if not isinstance(item, str):
                    raise PlanningError("Web-PDDL :extends needs domain names")
                if item not in domain["imports"]:
                    domain["imports"].append(item)
        elif keyword == ":types":
            token_run: list[str] = []
            for item in args:
                if isinstance(item, list):
                    if token_run:
                        _apply_typed_types(types, token_run)
                        token_run = []
                    if item and str(item[0]) == "T->":
                        names = [str(v) for v in item[1:]]
                        if len(names) < 2:
                            raise PlanningError("Web-PDDL (T-> ...) needs at least two type names")
                        first = _ensure_type(types, names[0])
                        first["sameAsType"] = names[1]
                        for other in names[1:]:
                            _ensure_type(types, other)
                    else:
                        _apply_typed_types(types, item)
                elif isinstance(item, str):
                    token_run.append(item)
                else:
                    raise PlanningError("Web-PDDL :types contains an invalid item")
            if token_run:
                _apply_typed_types(types, token_run)
        elif keyword == ":constants":
            for const, typ in _split_typed(args):
                domain["constants"].append(f"{const} - {typ}" if typ else const)
        elif keyword == ":predicates":
            for item in args:
                if not isinstance(item, list) or not item:
                    raise PlanningError("Web-PDDL :predicates entries must be lists")
                pred_name = str(item[0])
                params = _parameters_from_tokens(item[1:])
                domain["fluents"].append(
                    {
                        "id": new_ulid(),
                        "name": pred_name,
                        "symbol": pred_name,
                        "fluentKind": "boolean",
                        "parameters": params,
                    }
                )
        elif keyword == ":functions":
            pending_value_type = None
            for item in args:
                if isinstance(item, list):
                    if not item:
                        raise PlanningError("Web-PDDL :functions entries must be lists")
                    fn_name = str(item[0])
                    params = _parameters_from_tokens(item[1:])
                    fluent = {
                        "id": new_ulid(),
                        "name": fn_name,
                        "symbol": fn_name,
                        "fluentKind": "numeric",
                        "parameters": params,
                    }
                    if pending_value_type:
                        fluent["valueType"] = pending_value_type
                        pending_value_type = None
                    domain["fluents"].append(fluent)
                elif isinstance(item, str) and item == "-":
                    pending_value_type = "number"
                elif isinstance(item, str):
                    if pending_value_type == "number":
                        for fluent in reversed(domain["fluents"]):
                            if fluent.get("fluentKind") == "numeric" and "valueType" not in fluent:
                                fluent["valueType"] = item
                                break
                        pending_value_type = None
                    else:
                        raise PlanningError(f"Web-PDDL :functions has an unexpected token {item!r}")
        elif keyword == ":axioms":
            for item in args:
                domain["constraints"].append(_render_sexpr(item))
        elif keyword == ":query":
            for item in args:
                domain["queries"].append(_render_sexpr(item))
        elif keyword == ":facts":
            raise PlanningError("Web-PDDL domain :facts is not supported; put facts in the problem")
        else:
            raise PlanningError(f"Web-PDDL domain form {keyword!r} is not supported")
    return domain


def _apply_typed_types(types: list[dict], tokens: list) -> None:
    for type_name, super_name in _split_typed(tokens):
        item = _ensure_type(types, type_name)
        if super_name:
            supers = item.setdefault("superTypes", [])
            if super_name not in supers:
                supers.append(super_name)
            _ensure_type(types, super_name)


def parse_web_pddl_problem(text: str, domain_id: str, name: str | None = None) -> dict:
    roots = parse_sexpressions(text)
    if len(roots) != 1:
        raise PlanningError("Web-PDDL problem file must contain one (define ...) form")
    root = roots[0]
    if not isinstance(root, list) or len(root) < 2 or str(root[0]).lower() != "define":
        raise PlanningError("Web-PDDL problem must start with (define (problem NAME) ...)")
    header = root[1]
    if not isinstance(header, list) or len(header) < 2 or str(header[0]).lower() != "problem":
        raise PlanningError("Web-PDDL problem header must be (problem NAME)")
    problem = _new_problem(name or str(header[1]), domain_id)
    for form in root[2:]:
        if not isinstance(form, list) or not form:
            raise PlanningError("Web-PDDL problem contains a non-list form")
        keyword = str(form[0]).lower()
        args = form[1:]
        if keyword == ":domain":
            if not args or not isinstance(args[0], str):
                raise PlanningError("Web-PDDL :domain needs a domain name")
            problem["domainName"] = args[0]
        elif keyword == ":objects":
            for obj, typ in _split_typed(args):
                problem["objects"].append(f"{obj} - {typ}" if typ else obj)
        elif keyword in (":init", ":facts"):
            for item in args:
                problem["initial"].append(_render_sexpr(item))
        elif keyword == ":goal":
            for item in args:
                problem["goals"].append(_render_sexpr(item))
        elif keyword == ":constraints":
            for item in args:
                problem["constraints"].append(_render_sexpr(item))
        elif keyword == ":metric":
            for item in args:
                problem["metric"] = _render_sexpr(item) if isinstance(item, list) else str(item)
        elif keyword == ":query":
            for item in args:
                problem["queries"].append(_render_sexpr(item))
        else:
            raise PlanningError(f"Web-PDDL problem form {keyword!r} is not supported")
    return problem


def _render_param(param: str) -> str:
    return " ".join(str(param).split())


def export_web_pddl(
    domain: dict,
    problem: dict | None = None,
    *,
    ontology_only: bool = False,
) -> tuple[str, list[str]]:
    unsupported: list[str] = []
    if domain.get("actions"):
        unsupported.append("actions")
    if any(
        isinstance(action, dict) and str(action.get("effect") or "").strip()
        for action in domain.get("actions", [])
    ) or any(
        isinstance(fluent, dict) and str(fluent.get("fluentKind") or "") not in ("boolean", "numeric")
        for fluent in domain.get("fluents", [])
    ):
        unsupported.append("effects")
    if domain.get("tasks") or domain.get("methods"):
        unsupported.append("hierarchical tasks/methods")
    if problem is not None:
        if problem.get("goals"):
            unsupported.append("goals")
        if problem.get("metric"):
            unsupported.append("metrics")
        if problem.get("taskNetwork"):
            unsupported.append("task networks")
        if problem.get("constraints"):
            unsupported.append("problem constraints")
    unsupported = sorted(set(unsupported))
    if unsupported and not ontology_only:
        raise PlanningError(
            "Web-PDDL export cannot represent: " + ", ".join(unsupported)
            + "; use --ontology-only to export the supported ontology subset"
        )
    omitted = unsupported if ontology_only else []

    domain_name = str(domain.get("name") or domain.get("id") or "domain")
    lines: list[str] = [f"(define (domain {domain_name})"]
    imports = [str(v) for v in domain.get("imports") or [] if str(v).strip()]
    if imports:
        lines.append("  (:extends " + " ".join(imports) + ")")
    types = [item for item in domain.get("types") or [] if isinstance(item, dict)]
    if types:
        lines.append("  (:types")
        for item in types:
            name = str(item.get("name") or item.get("symbol") or "")
            if not name:
                continue
            supers = [str(v) for v in item.get("superTypes") or [] if str(v).strip()]
            if not supers and not item.get("sameAsType"):
                lines.append(f"    ({name})")
            for super_name in supers:
                lines.append(f"    ({name} - {super_name})")
            same = item.get("sameAsType")
            if isinstance(same, str) and same.strip():
                lines.append(f"    (T-> {name} {same})")
        lines.append("  )")
    constants = [str(v) for v in domain.get("constants") or [] if str(v).strip()]
    if constants:
        lines.append("  (:constants " + " ".join(constants) + ")")
    predicates = [
        item
        for item in domain.get("fluents") or []
        if isinstance(item, dict)
        and str(item.get("fluentKind") or "boolean").lower() == "boolean"
    ]
    if predicates:
        lines.append("  (:predicates")
        for item in predicates:
            name = str(item.get("symbol") or item.get("name") or "")
            params = " ".join(_render_param(p) for p in item.get("parameters") or [])
            lines.append(f"    ({name}{(' ' + params) if params else ''})")
        lines.append("  )")
    functions = [
        item
        for item in domain.get("fluents") or []
        if isinstance(item, dict) and str(item.get("fluentKind") or "").lower() == "numeric"
    ]
    if functions:
        lines.append("  (:functions")
        for item in functions:
            name = str(item.get("symbol") or item.get("name") or "")
            params = " ".join(_render_param(p) for p in item.get("parameters") or [])
            value_type = str(item.get("valueType") or "number")
            lines.append(f"    ({name}{(' ' + params) if params else ''}) - {value_type}")
        lines.append("  )")
    constraints = [str(v) for v in domain.get("constraints") or [] if str(v).strip()]
    if constraints:
        lines.append("  (:axioms")
        for item in constraints:
            lines.append(f"    {_render_expr_text(item)}")
        lines.append("  )")
    queries = [str(v) for v in domain.get("queries") or [] if str(v).strip()]
    if queries:
        lines.append("  (:query")
        for item in queries:
            lines.append(f"    {_render_expr_text(item)}")
        lines.append("  )")
    lines.append(")")

    if problem is not None:
        problem_name = str(problem.get("name") or problem.get("id") or "problem")
        domain_ref = str(problem.get("domainName") or problem_name)
        if isinstance(problem.get("domain"), str) and problem["domain"] != domain.get("id"):
            domain_ref = str(problem["domain"])
        if domain.get("name"):
            domain_ref = str(domain["name"])
        lines.extend(["", f"(define (problem {problem_name})", f"  (:domain {domain_ref})"])
        objects = [str(v) for v in problem.get("objects") or [] if str(v).strip()]
        if objects:
            lines.append("  (:objects")
            for item in objects:
                lines.append(f"    {item}")
            lines.append("  )")
        facts = [str(v) for v in problem.get("initial") or [] if str(v).strip()]
        if facts:
            lines.append("  (:facts")
            for item in facts:
                lines.append(f"    {_render_expr_text(item)}")
            lines.append("  )")
        if problem.get("goals") and not ontology_only:
            lines.append("  (:goal")
            for item in problem.get("goals"):
                lines.append(f"    {_render_expr_text(item)}")
            lines.append("  )")
        problem_constraints = [
            str(v) for v in problem.get("constraints") or [] if str(v).strip()
        ]
        if problem_constraints and not ontology_only:
            lines.append("  (:constraints")
            for item in problem_constraints:
                lines.append(f"    {_render_expr_text(item)}")
            lines.append("  )")
        if problem.get("metric") and not ontology_only:
            metric = problem["metric"]
            lines.append(
                "  (:metric " + (_render_expr_text(metric) if isinstance(metric, str) else _render_sexpr(metric)) + ")"
            )
        problem_queries = [str(v) for v in problem.get("queries") or [] if str(v).strip()]
        if problem_queries:
            lines.append("  (:query")
            for item in problem_queries:
                lines.append(f"    {_render_expr_text(item)}")
            lines.append("  )")
        lines.append(")")
    return "\n".join(lines).rstrip() + "\n", omitted


def import_portable(
    fmt: str,
    *,
    domain_text: str | None = None,
    problem_text: str | None = None,
    name: str | None = None,
) -> dict:
    """Parse a source format into a portable domain/problem dictionary pair."""
    fmt = fmt.lower()
    if fmt not in FORMATS:
        raise PlanningError("format must be one of: " + ", ".join(FORMATS))
    if fmt == "web-pddl":
        domain = parse_web_pddl_domain(domain_text or "", name=name) if domain_text else None
        if problem_text:
            if domain is None:
                problem = parse_web_pddl_problem(problem_text, "", name=name)
            else:
                problem = parse_web_pddl_problem(
                    problem_text, domain["id"], name=name
                )
            if problem.get("domainName") and domain is not None:
                if domain.get("name") and problem["domainName"] != domain.get("name"):
                    raise PlanningError(
                        f"problem references domain {problem['domainName']!r}, "
                        f"but the imported domain is {domain.get('name')!r}"
                    )
                problem.pop("domainName", None)
            elif domain is not None:
                problem.pop("domainName", None)
        else:
            problem = None
        if domain is None and problem is None:
            raise PlanningError("Web-PDDL import needs a domain file, a problem file, or both")
        return {"domain": domain, "problem": problem}
    return up_adapter.import_portable(
        fmt, domain_text=domain_text, problem_text=problem_text, name=name
    )


def export_portable(
    domain: dict,
    problem: dict | None,
    fmt: str,
    *,
    ontology_only: bool = False,
) -> tuple[str, list[str]]:
    fmt = fmt.lower()
    if fmt not in FORMATS:
        raise PlanningError("format must be one of: " + ", ".join(FORMATS))
    if fmt == "web-pddl":
        return export_web_pddl(domain, problem, ontology_only=ontology_only)
    return up_adapter.export_portable(
        domain, problem, fmt, ontology_only=ontology_only
    )
