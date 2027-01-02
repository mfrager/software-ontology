"""Validation, feature detection, and canonical digests for portable planning models."""
from __future__ import annotations

import copy
import re
from typing import Any

from rdflib import Literal, Namespace, RDF, URIRef, XSD

from ..digest import canonical_json, digest_hex, normalize_text
from .errors import PlanningError

PLAN = Namespace("https://schema.example.org/se/plan#")
CORE = Namespace("https://schema.example.org/se/core#")

ALLOWED_FORMATS = {"pddl", "web-pddl", "anml", "hddl", "native"}
ALLOWED_RUN_STATUS = {"solved", "unsolvable", "timeout", "invalid", "failed"}
ALLOWED_RESULT_STATUS = {"solved", "unsolvable", "timeout", "invalid", "failed"}
ALLOWED_RESULT_KIND = {"sequential", "time-triggered", "hierarchical"}
ALLOWED_FLUENT_KIND = {"boolean", "numeric", "resource", "temporal"}
NUMERIC_OPS = {"+", "-", "*", "/", "=", "<", ">", "<=", ">="}
EXPRESSION_KEYWORDS = {
    "and",
    "or",
    "not",
    "imply",
    "if",
    "iff",
    "forall",
    "exists",
    "when",
    "increase",
    "decrease",
    "assign",
    "scale-up",
    "scale-down",
}

# Split a reference token while keeping simple atom strings intact.
_TOKEN_RE = re.compile(r"\(|\)|[^\s()]+")


def _as_list(value: Any, where: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        raise PlanningError(f"{where} must be an array")
    return value


def _as_str(value: Any, where: str, *, required: bool = False) -> str | None:
    if value is None:
        if required:
            raise PlanningError(f"{where} is required")
        return None
    if not isinstance(value, str):
        raise PlanningError(f"{where} must be a string")
    text = value.strip()
    if required and not text:
        raise PlanningError(f"{where} must not be empty")
    return text


def _normalize_expression(value: str) -> str:
    text = re.sub(r"\s+", " ", normalize_text(value)).strip()
    text = re.sub(r"\(\s+", "(", text)
    text = re.sub(r"\s+\)", ")", text)
    return text


def parse_expression(text: str, where: str) -> list:
    """Parse an S-expression or flat atom expression and return its tree.

    The portable JSON store keeps compact expression text. This parser validates
    balanced expressions, rejects empty operand lists, and returns a normalized
    nested list for feature checks and digesting.
    """
    if not isinstance(text, str):
        raise PlanningError(f"{where} must be a string expression")
    value = normalize_text(text).strip()
    if not value:
        raise PlanningError(f"{where} must not be empty")
    tokens = _TOKEN_RE.findall(value)
    if not tokens:
        raise PlanningError(f"{where} must not be empty")
    roots: list = []
    top_atoms: list[str] = []
    stack: list[list] = []
    current: list | None = None
    for token in tokens:
        if token == "(":
            child: list = []
            if current is not None:
                current.append(child)
            else:
                roots.append(child)
            stack.append(current)  # type: ignore[arg-type]
            current = child
        elif token == ")":
            if current is None:
                raise PlanningError(f"{where}: unexpected ')'")
            if not current:
                raise PlanningError(f"{where}: empty expression list")
            current = stack.pop()
        else:
            if current is None:
                top_atoms.append(token)
            else:
                current.append(token)
    if stack or current is not None:
        raise PlanningError(f"{where}: missing ')'")
    if not roots and not top_atoms:
        raise PlanningError(f"{where} must not be empty")
    if roots and not top_atoms:
        return roots[0] if len(roots) == 1 else roots
    if not roots:
        return top_atoms
    return roots + top_atoms  # flat atoms next to lists stay readable


def _flat_tokens(tree: Any) -> list[str]:
    if isinstance(tree, str):
        return [tree]
    if isinstance(tree, list):
        out: list[str] = []
        for item in tree:
            out.extend(_flat_tokens(item))
        return out
    return []


def _has_numeric(tree: Any) -> bool:
    for token in _flat_tokens(tree):
        if token in NUMERIC_OPS:
            return True
        try:
            float(token)
        except ValueError:
            continue
        return True
    return False


def _has_temporal(tree: Any) -> bool:
    tokens = [token.lower() for token in _flat_tokens(tree)]
    for index, token in enumerate(tokens):
        if token in {"over", "at"} and index + 1 < len(tokens):
            return True
        if token in {"#t", "start", "end"} and token in {"#t"}:
            return True
    return False


def _resolve(items: list[dict], ref: Any, where: str) -> dict:
    if not isinstance(ref, str) or not ref.strip():
        raise PlanningError(f"{where}: reference must be a non-empty string")
    text = ref.strip()
    for item in items:
        if not isinstance(item, dict):
            continue
        for key in ("id", "name", "symbol"):
            if isinstance(item.get(key), str) and item[key] == text:
                return item
    raise PlanningError(f"{where}: unknown reference {text!r}")


def _resolved_name(item: dict, fallback: str) -> str:
    for key in ("name", "symbol", "id"):
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return fallback


def _expression_sources(domain: dict, problem: dict | None = None) -> list[tuple[str, str]]:
    sources: list[tuple[str, str]] = []
    for action in _safe_dicts(domain.get("actions")):
        label = f"domain action {action.get('name') or action.get('id')}"
        for key in ("precondition", "effect", "duration"):
            value = action.get(key)
            if isinstance(value, str) and value.strip():
                sources.append((f"{label} {key}", value))
    for constraint in _safe_list(domain.get("constraints")):
        if isinstance(constraint, str) and constraint.strip():
            sources.append(("domain constraint", constraint))
    for query in _safe_list(domain.get("queries")):
        if isinstance(query, str) and query.strip():
            sources.append(("domain query", query))
    if problem is not None:
        label = f"problem {problem.get('name') or problem.get('id')}"
        for key in ("initial", "goals", "constraints"):
            for entry in _safe_list(problem.get(key)):
                if isinstance(entry, str) and entry.strip():
                    sources.append((f"{label} {key}", entry))
        for key in ("metric",):
            value = problem.get(key)
            if isinstance(value, str) and value.strip():
                sources.append((f"{label} {key}", value))
        for entry in _safe_list(problem.get("queries")):
            if isinstance(entry, str) and entry.strip():
                sources.append((f"{label} queries", entry))
    return sources


def _safe_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _safe_dicts(value: Any) -> list[dict]:
    return [item for item in _safe_list(value) if isinstance(item, dict)]


def _compute_domain_features(domain: dict) -> list[str]:
    features: set[str] = set()
    if any(
        _safe_list(domain.get(key))
        for key in ("types", "fluents", "actions", "tasks", "methods", "constraints")
    ):
        features.add("classical")
    for fluent in _safe_dicts(domain.get("fluents")):
        kind = (fluent.get("fluentKind") or "").strip().lower()
        if kind in {"numeric", "resource"}:
            features.add("numeric")
        elif kind == "temporal":
            features.add("temporal")
    for _where, text in _expression_sources(domain):
        tree = parse_expression(text, "expression")
        if _has_numeric(tree):
            features.add("numeric")
        if _has_temporal(tree):
            features.add("temporal")
    for action in _safe_dicts(domain.get("actions")):
        if isinstance(action.get("duration"), str) and action["duration"].strip():
            features.add("temporal")
    if _safe_list(domain.get("tasks")) or _safe_list(domain.get("methods")):
        features.add("hierarchical")
    if not features:
        features.add("classical")
    return sorted(features)


def compute_features(domain: dict, problem: dict | None = None) -> list[str]:
    features = set(_compute_domain_features(domain))
    if problem is not None:
        if isinstance(problem.get("metric"), str) and problem["metric"].strip():
            features.add("numeric")
        if isinstance(problem.get("taskNetwork"), str) and problem["taskNetwork"].strip():
            features.add("hierarchical")
    return sorted(features)


def _transition_closure(edges: dict[str, list[str]]) -> dict[str, str]:
    parent = {node: node for node in edges}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: str, right: str) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    return {node: find(node) for node in edges}


def _canonical_domain(domain: dict, type_names: dict[str, str]) -> dict:
    def clean(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items() if key != "id"}
        if isinstance(value, list):
            return [clean(item) for item in value]
        return value

    out = clean(copy.deepcopy(domain))
    for type_item in out.get("types") or []:
        if not isinstance(type_item, dict):
            continue
        for key in ("superTypes", "sameAsType", "disjointType"):
            raw = type_item.get(key)
            if isinstance(raw, list):
                type_item[key] = [type_names.get(item, item) for item in raw]
            elif isinstance(raw, str):
                type_item[key] = type_names.get(raw, raw)
    for method in out.get("methods") or []:
        if not isinstance(method, dict):
            continue
        task_ref = method.get("task")
        if isinstance(task_ref, str):
            method["task"] = type_names.get(task_ref, task_ref)
    # Normalize expression text so whitespace differences do not change digests.
    for action in out.get("actions") or []:
        if not isinstance(action, dict):
            continue
        for key in ("precondition", "effect", "duration"):
            if isinstance(action.get(key), str) and action[key].strip():
                action[key] = _normalize_expression(action[key])
    return out


def _canonical_problem(problem: dict, domain_name: str, type_names: dict[str, str]) -> dict:
    out: dict[str, Any] = {}
    for key, value in problem.items():
        if key in ("id", "domain"):
            continue
        if key in ("initial", "goals", "constraints"):
            out[key] = [
                _normalize_expression(item) if isinstance(item, str) else item
                for item in _safe_list(value)
            ]
        elif key == "queries":
            out[key] = [
                _normalize_expression(item) if isinstance(item, str) else item
                for item in _safe_list(value)
            ]
        elif key == "metric" and isinstance(value, str) and value.strip():
            out[key] = _normalize_expression(value)
        elif key == "action" and isinstance(value, str):
            out[key] = type_names.get(value, value)
        else:
            out[key] = copy.deepcopy(value)
    out["domainName"] = domain_name
    return out


def _validate_types(domain: dict, where: str) -> dict[str, dict]:
    types = _safe_dicts(domain.get("types"))
    by_ref: dict[str, dict] = {}
    for idx, item in enumerate(types):
        label = f"{where}.types[{idx}]"
        name = _as_str(item.get("name"), f"{label}.name")
        symbol = _as_str(item.get("symbol"), f"{label}.symbol")
        if not name and not symbol:
            raise PlanningError(f"{label}: type needs a name or symbol")
        for key in (item.get("id"), name, symbol):
            if isinstance(key, str) and key:
                by_ref[key] = item
    return by_ref


def _validate_domain(domain: dict, where: str, domain_ids: set[str], domain_names: set[str]) -> dict:
    if not isinstance(domain, dict):
        raise PlanningError(f"{where} must be an object")
    ident = domain.get("id")
    if not isinstance(ident, str) or not ident:
        raise PlanningError(f"{where}.id is required")
    if ident in domain_ids:
        raise PlanningError(f"{where}: duplicate domain id {ident!r}")
    domain_ids.add(ident)
    name = _as_str(domain.get("name"), f"{where}.name")
    if name:
        if name in domain_names:
            raise PlanningError(f"{where}: duplicate domain name {name!r}")
        domain_names.add(name)
    source_format = _as_str(domain.get("sourceFormat"), f"{where}.sourceFormat")
    if source_format and source_format not in ALLOWED_FORMATS:
        raise PlanningError(
            f"{where}.sourceFormat {source_format!r} must be one of "
            + ", ".join(sorted(ALLOWED_FORMATS))
        )
    for key in ("imports", "constraints", "queries"):
        for idx, value in enumerate(_as_list(domain.get(key), f"{where}.{key}")):
            _as_str(value, f"{where}.{key}[{idx}]", required=True)

    types = _validate_types(domain, where)
    if not types and domain.get("types"):
        raise PlanningError(f"{where}.types must be an array of objects")

    # Type hierarchy must be acyclic and every supertype must resolve.
    super_edges: dict[str, list[str]] = {}
    for idx, item in enumerate(_safe_dicts(domain.get("types"))):
        label = f"{where}.types[{idx}]"
        key = _resolved_name(item, str(idx))
        super_edges[key] = []
        for super_ref in _as_list(item.get("superTypes"), f"{label}.superTypes"):
            if not isinstance(super_ref, str) or not super_ref.strip():
                raise PlanningError(f"{label}.superTypes must contain non-empty strings")
            target = types.get(super_ref.strip())
            if target is None:
                raise PlanningError(f"{label}: unknown supertype {super_ref!r}")
            target_key = _resolved_name(target, "")
            if target_key == key:
                raise PlanningError(f"{label}: type {key!r} cannot be its own supertype")
            super_edges[key].append(target_key)
        for field in ("sameAsType", "disjointType"):
            raw = item.get(field)
            if isinstance(raw, str) and raw.strip():
                if raw.strip() not in types:
                    raise PlanningError(f"{label}: unknown {field} {raw!r}")
                if field == "disjointType" and _resolved_name(types[raw.strip()], "") == key:
                    raise PlanningError(f"{label}: type cannot be disjoint with itself")
        same = item.get("sameAsType")
        if isinstance(same, str) and same.strip():
            super_edges.setdefault("__same__:" + key, []).append(
                "__same__:" + _resolved_name(types[same.strip()], "")
            )

    # Kahn cycle check over supertype edges.
    nodes = set(super_edges) | {"__same__:" + node for node in super_edges if not node.startswith("__")}
    edges = {node: [] for node in super_edges}
    for node, targets in super_edges.items():
        if node.startswith("__"):
            continue
        edges[node] = [target for target in targets if not target.startswith("__")]
    incoming = {node: 0 for node in edges}
    for source, targets in edges.items():
        for target in targets:
            if target in incoming:
                incoming[target] += 1
    queue = [node for node, degree in incoming.items() if degree == 0]
    visited = 0
    while queue:
        node = queue.pop()
        visited += 1
        for target in edges[node]:
            if target in incoming:
                incoming[target] -= 1
                if incoming[target] == 0:
                    queue.append(target)
    if visited != len(edges):
        raise PlanningError(f"{where}.types: supertype cycle detected")

    # Type equality groups must not contain disjoint pairs.
    parent = {node: node for node in edges}

    def find(node: str) -> str:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for idx, item in enumerate(_safe_dicts(domain.get("types"))):
        same = item.get("sameAsType")
        if isinstance(same, str) and same.strip():
            left = _resolved_name(item, str(idx))
            right = _resolved_name(types[same.strip()], "")
            root_left, root_right = find(left), find(right)
            if root_left != root_right:
                parent[max(root_left, root_right)] = min(root_left, root_right)
    for idx, item in enumerate(_safe_dicts(domain.get("types"))):
        disjoint = item.get("disjointType")
        if isinstance(disjoint, str) and disjoint.strip():
            left = _resolved_name(item, str(idx))
            right = _resolved_name(types[disjoint.strip()], "")
            if find(left) == find(right):
                raise PlanningError(
                    f"{where}.types: types {left!r} and {right!r} are both equal and disjoint"
                )

    # Duplicate local symbols in one namespace.
    seen_symbols: dict[tuple[str, str], str] = {}
    for collection in ("types", "fluents", "actions", "tasks", "methods"):
        for idx, item in enumerate(_safe_dicts(domain.get(collection))):
            if not isinstance(item, dict):
                continue
            symbol = _as_str(item.get("symbol"), f"{where}.{collection}[{idx}].symbol")
            name_value = _as_str(item.get("name"), f"{where}.{collection}[{idx}].name")
            local = symbol or name_value
            if not local:
                raise PlanningError(f"{where}.{collection}[{idx}]: missing name or symbol")
            namespace = _as_str(item.get("namespacePrefix"), f"{where}.{collection}[{idx}].namespacePrefix") or ""
            marker = (namespace, local)
            if marker in seen_symbols:
                raise PlanningError(
                    f"{where}: duplicate symbol {local!r} in namespace {namespace!r} "
                    f"({seen_symbols[marker]} and {collection}[{idx}])"
                )
            seen_symbols[marker] = f"{collection}[{idx}]"
            namespace_iri = item.get("namespaceIri")
            if namespace_iri is not None and not isinstance(namespace_iri, str):
                raise PlanningError(f"{where}.{collection}[{idx}].namespaceIri must be a string")
        # Non-dict entries in object-like arrays are invalid.
        for idx, entry in enumerate(_as_list(domain.get(collection), f"{where}.{collection}")):
            if not isinstance(entry, dict):
                raise PlanningError(f"{where}.{collection}[{idx}] must be an object")

    fluents = _safe_dicts(domain.get("fluents"))
    for idx, fluent in enumerate(fluents):
        label = f"{where}.fluents[{idx}]"
        kind = _as_str(fluent.get("fluentKind"), f"{label}.fluentKind")
        if kind and kind not in ALLOWED_FLUENT_KIND:
            raise PlanningError(
                f"{label}.fluentKind {kind!r} must be one of "
                + ", ".join(sorted(ALLOWED_FLUENT_KIND))
            )
        if fluent.get("valueType") is not None and not isinstance(fluent.get("valueType"), str):
            raise PlanningError(f"{label}.valueType must be a string")
        for pidx, param in enumerate(_as_list(fluent.get("parameters"), f"{label}.parameters")):
            _as_str(param, f"{label}.parameters[{pidx}]", required=True)

    actions = _safe_dicts(domain.get("actions"))
    for idx, action in enumerate(actions):
        label = f"{where}.actions[{idx}]"
        for pidx, param in enumerate(_as_list(action.get("parameters"), f"{label}.parameters")):
            _as_str(param, f"{label}.parameters[{pidx}]", required=True)
        for field in ("precondition", "effect", "duration"):
            expression = action.get(field)
            if expression is not None:
                if not isinstance(expression, str):
                    raise PlanningError(f"{label}.{field} must be an expression string")
                if expression.strip():
                    parse_expression(expression, f"{label}.{field}")

    tasks = _safe_dicts(domain.get("tasks"))
    for idx, task in enumerate(tasks):
        label = f"{where}.tasks[{idx}]"
        for pidx, param in enumerate(_as_list(task.get("parameters"), f"{label}.parameters")):
            _as_str(param, f"{label}.parameters[{pidx}]", required=True)

    methods = _safe_dicts(domain.get("methods"))
    task_refs = []
    for task in tasks:
        for key in ("id", "name", "symbol"):
            if isinstance(task.get(key), str):
                task_refs.append(task[key])
    action_refs = []
    for action in actions:
        for key in ("id", "name", "symbol"):
            if isinstance(action.get(key), str):
                action_refs.append(action[key])
    for idx, method in enumerate(methods):
        label = f"{where}.methods[{idx}]"
        task_ref = method.get("task")
        if not isinstance(task_ref, str) or not task_ref.strip():
            raise PlanningError(f"{label}.task is required")
        if task_ref.strip() not in task_refs:
            raise PlanningError(f"{label}: unknown task {task_ref!r}")
        subtasks = _as_list(method.get("subtasks"), f"{label}.subtasks")
        for sidx, subtask in enumerate(subtasks):
            if not isinstance(subtask, str) or not subtask.strip():
                raise PlanningError(f"{label}.subtasks[{sidx}] must be a non-empty reference")
            if subtask.strip() not in task_refs and subtask.strip() not in action_refs:
                raise PlanningError(f"{label}: unknown subtask reference {subtask!r}")
        ordering = method.get("ordering")
        if ordering is not None and not isinstance(ordering, str):
            raise PlanningError(f"{label}.ordering must be a string")
        decomposition = method.get("decomposition")
        if decomposition is not None:
            if not isinstance(decomposition, str):
                raise PlanningError(f"{label}.decomposition must be a string")
            if decomposition.strip() and decomposition.strip() not in {
                m.get("id") for m in methods if isinstance(m.get("id"), str)
            }:
                # A decomposition may also name a task network on the task.
                if decomposition.strip() not in task_refs and decomposition.strip() != "root":
                    raise PlanningError(f"{label}: unknown decomposition {decomposition!r}")

    return {
        "id": ident,
        "name": name,
        "types": types,
        "domains": _safe_dicts(domain.get("types")),
        "actions": actions,
        "tasks": tasks,
        "methods": methods,
        "features": compute_features(domain),
        "domain": domain,
    }


def _validate_problem(problem: dict, where: str, domains: dict[str, dict], problem_ids: set[str]) -> dict:
    if not isinstance(problem, dict):
        raise PlanningError(f"{where} must be an object")
    ident = problem.get("id")
    if not isinstance(ident, str) or not ident:
        raise PlanningError(f"{where}.id is required")
    if ident in problem_ids:
        raise PlanningError(f"{where}: duplicate problem id {ident!r}")
    problem_ids.add(ident)
    domain_ref = problem.get("domain")
    if not isinstance(domain_ref, str) or not domain_ref.strip():
        raise PlanningError(f"{where}.domain is required")
    domain_entry = domains.get(domain_ref.strip())
    if domain_entry is None:
        raise PlanningError(f"{where}.domain references unknown domain {domain_ref!r}")
    domain = domain_entry["domain"]
    for key in ("objects", "initial", "goals", "constraints", "queries"):
        for idx, value in enumerate(_as_list(problem.get(key), f"{where}.{key}")):
            _as_str(value, f"{where}.{key}[{idx}]", required=True)
    objects_seen: set[str] = set()
    for idx, value in enumerate(_safe_list(problem.get("objects"))):
        label = value.split("-", 1)[0].strip() if isinstance(value, str) else str(value)
        if label in objects_seen:
            raise PlanningError(f"{where}.objects: duplicate object {label!r}")
        objects_seen.add(label)
    for key in ("initial", "goals", "constraints"):
        for idx, value in enumerate(_safe_list(problem.get(key))):
            if isinstance(value, str) and value.strip():
                parse_expression(value, f"{where}.{key}[{idx}]")
    for idx, value in enumerate(_safe_list(problem.get("queries"))):
        if isinstance(value, str) and value.strip():
            parse_expression(value, f"{where}.queries[{idx}]")
    if isinstance(problem.get("metric"), str) and problem["metric"].strip():
        parse_expression(problem["metric"], f"{where}.metric")
    task_network = problem.get("taskNetwork")
    if task_network is not None:
        if not isinstance(task_network, str):
            raise PlanningError(f"{where}.taskNetwork must be a string")
        if task_network.strip():
            allowed = {"root"}
            for task in domain_entry["tasks"]:
                for key in ("id", "name", "symbol"):
                    if isinstance(task.get(key), str):
                        allowed.add(task[key])
            for method in domain_entry["methods"]:
                for key in ("id", "name"):
                    if isinstance(method.get(key), str):
                        allowed.add(method[key])
            if task_network.strip() not in allowed:
                raise PlanningError(f"{where}.taskNetwork references unknown task or method {task_network!r}")
            if task_network.strip() != "root" and not domain_entry["tasks"] and not domain_entry["methods"]:
                raise PlanningError(f"{where}.taskNetwork requires tasks or methods in its domain")
    features = compute_features(domain, problem)
    entry = {
        "id": ident,
        "domain": domain_entry,
        "features": features,
        "domain_id": domain_ref.strip(),
        "problem": problem,
    }
    return entry


def _validate_runs_and_results(
    data: dict,
    where: str,
    domains: dict[str, dict],
    problems: dict[str, dict],
) -> None:
    runs: dict[str, dict] = {}
    planning = data.get("planning") if isinstance(data.get("planning"), dict) else {}
    for idx, run in enumerate(_safe_dicts(planning.get("runs"))):
        label = f"{where}.runs[{idx}]"
        if not isinstance(run, dict):
            raise PlanningError(f"{label} must be an object")
        ident = run.get("id")
        if not isinstance(ident, str) or not ident:
            raise PlanningError(f"{label}.id is required")
        if ident in runs:
            raise PlanningError(f"{label}: duplicate run id {ident!r}")
        problem_ref = run.get("problem")
        if not isinstance(problem_ref, str) or problem_ref.strip() not in problems:
            raise PlanningError(f"{label}.problem references unknown problem {problem_ref!r}")
        engine = _as_str(run.get("engine"), f"{label}.engine")
        status = _as_str(run.get("status"), f"{label}.status")
        if status is not None and status not in ALLOWED_RUN_STATUS:
            raise PlanningError(
                f"{label}.status {status!r} must be one of " + ", ".join(sorted(ALLOWED_RUN_STATUS))
            )
        if engine is not None and not engine.strip():
            raise PlanningError(f"{label}.engine must not be empty")
        runs[ident] = run
    for idx, result in enumerate(_safe_dicts(planning.get("results"))):
        label = f"{where}.results[{idx}]"
        if not isinstance(result, dict):
            raise PlanningError(f"{label} must be an object")
        ident = result.get("id")
        if not isinstance(ident, str) or not ident:
            raise PlanningError(f"{label}.id is required")
        problem_ref = result.get("problem")
        if not isinstance(problem_ref, str) or problem_ref.strip() not in problems:
            raise PlanningError(f"{label}.problem references unknown problem {problem_ref!r}")
        run_ref = result.get("run")
        if not isinstance(run_ref, str) or run_ref.strip() not in runs:
            raise PlanningError(f"{label}.run references unknown run {run_ref!r}")
        if runs[run_ref.strip()].get("problem") != problem_ref:
            raise PlanningError(f"{label}: run problem does not match result problem")
        status = _as_str(result.get("status"), f"{label}.status")
        if status is not None and status not in ALLOWED_RESULT_STATUS:
            raise PlanningError(
                f"{label}.status {status!r} must be one of "
                + ", ".join(sorted(ALLOWED_RESULT_STATUS))
            )
        kind = _as_str(result.get("resultKind"), f"{label}.resultKind")
        if kind is not None and kind not in ALLOWED_RESULT_KIND:
            raise PlanningError(
                f"{label}.resultKind {kind!r} must be one of "
                + ", ".join(sorted(ALLOWED_RESULT_KIND))
            )
        actions = _safe_list(result.get("actions"))
        if status is not None and status != "solved" and actions:
            raise PlanningError(
                f"{label}: a partial result with status {status!r} must not store plan actions"
            )
        domain_entry = problems[problem_ref.strip()]["domain"]
        schema_actions = domain_entry["actions"]
        parent_refs: set[str] = set()
        for method in domain_entry["methods"]:
            for key in ("id", "name", "task"):
                if isinstance(method.get(key), str):
                    parent_refs.add(method[key])
            for subtask in _safe_list(method.get("subtasks")):
                if isinstance(subtask, str):
                    parent_refs.add(subtask)
        for task in domain_entry["tasks"]:
            for key in ("id", "name", "symbol"):
                if isinstance(task.get(key), str):
                    parent_refs.add(task[key])
        for schema in schema_actions:
            for key in ("id", "name", "symbol"):
                if isinstance(schema.get(key), str):
                    parent_refs.add(schema[key])
        for entry in actions:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                parent_refs.add(entry["id"])
        for aidx, action in enumerate(actions):
            alabel = f"{label}.actions[{aidx}]"
            if not isinstance(action, dict):
                raise PlanningError(f"{alabel} must be an object")
            action_ref = action.get("action")
            if not isinstance(action_ref, str) or not action_ref.strip():
                raise PlanningError(f"{alabel}.action is required")
            matched = None
            for schema in schema_actions:
                for key in ("id", "name", "symbol"):
                    if schema.get(key) == action_ref.strip():
                        matched = schema
                        break
                if matched is not None:
                    break
            if matched is None:
                raise PlanningError(f"{alabel}: unknown action {action_ref!r}")
            params = _as_list(action.get("parameters"), f"{alabel}.parameters")
            schema_params = _as_list(matched.get("parameters"), f"{alabel}.schema parameters")
            if len(params) != len(schema_params):
                raise PlanningError(
                    f"{alabel}: action {action_ref!r} expects {len(schema_params)} parameters, got {len(params)}"
                )
            for pidx, param in enumerate(params):
                _as_str(param, f"{alabel}.parameters[{pidx}]", required=True)
            start_time = action.get("startTime")
            if start_time is not None and not isinstance(start_time, str):
                raise PlanningError(f"{alabel}.startTime must be a string")
            parent_ref = action.get("parentSubtask")
            if parent_ref is not None:
                if not isinstance(parent_ref, str) or not parent_ref.strip():
                    raise PlanningError(f"{alabel}.parentSubtask must be a non-empty string")
                if parent_ref.strip() not in parent_refs:
                    raise PlanningError(
                        f"{alabel}: unknown parentSubtask {parent_ref!r}"
                    )


def validate_portable_model(data: dict) -> dict:
    """Validate the project planning section and return computed features and digests."""
    if not isinstance(data, dict):
        raise PlanningError("project data must be an object")
    planning = data.get("planning")
    if planning is None:
        return {"domains": {}, "problems": {}, "runs": {}, "results": {}}
    if not isinstance(planning, dict):
        raise PlanningError("planning must be an object")
    where = "planning"
    domain_ids: set[str] = set()
    domain_names: set[str] = set()
    domains: dict[str, dict] = {}
    for idx, domain in enumerate(_as_list(planning.get("domains"), f"{where}.domains")):
        entry = _validate_domain(domain, f"{where}.domains[{idx}]", domain_ids, domain_names)
        domains[entry["id"]] = entry
    problem_ids: set[str] = set()
    problems: dict[str, dict] = {}
    for idx, problem in enumerate(_as_list(planning.get("problems"), f"{where}.problems")):
        entry = _validate_problem(problem, f"{where}.problems[{idx}]", domains, problem_ids)
        problems[entry["id"]] = entry
    _validate_runs_and_results(data, where, domains, problems)

    report: dict[str, dict] = {"domains": {}, "problems": {}, "runs": {}, "results": {}}
    for ident, entry in domains.items():
        report["domains"][ident] = {
            "name": entry["name"],
            "features": entry["features"],
        }
    for ident, entry in problems.items():
        report["problems"][ident] = {
            "domain": entry["domain_id"],
            "features": entry["features"],
            "digest": _problem_digest_from_entry(entry),
        }
    for idx, run in enumerate(_safe_dicts(planning.get("runs"))):
        report["runs"][run["id"]] = {
            "problem": run.get("problem"),
            "status": run.get("status"),
            "problemDigest": report["problems"].get(run.get("problem"), {}).get("digest")
            if isinstance(run.get("problem"), str)
            else None,
        }
    for result in _safe_dicts(planning.get("results")):
        report["results"][result["id"]] = {
            "problem": result.get("problem"),
            "status": result.get("status"),
            "problemDigest": report["problems"].get(result.get("problem"), {}).get("digest")
            if isinstance(result.get("problem"), str)
            else None,
        }
    return report


def _problem_digest_from_entry(entry: dict) -> str:
    domain_entry = entry["domain"]
    domain = domain_entry["domain"]
    type_names: dict[str, str] = {}
    for type_item in domain_entry["types"].values():
        name = _resolved_name(type_item, "")
        for key in ("id", "name", "symbol"):
            if isinstance(type_item.get(key), str):
                type_names[type_item[key]] = name
    canonical_domain = _canonical_domain(domain, type_names)
    canonical_problem = _canonical_problem(entry["problem"], domain_entry["name"] or "", type_names)
    payload = {
        "domain": canonical_domain,
        "problem": canonical_problem,
        "features": sorted(entry["features"]),
    }
    return "sha256:" + digest_hex(canonical_json(payload))


def problem_digest(data: dict, problem_id: str) -> str:
    """Return the canonical problem digest for a stored problem ID."""
    report = validate_portable_model(data)
    entry = report["problems"].get(problem_id)
    if entry is None:
        raise PlanningError(f"unknown planning problem {problem_id!r}")
    return entry["digest"]


def find_domain(data: dict, domain_id: str) -> dict:
    planning = data.get("planning") if isinstance(data.get("planning"), dict) else {}
    for domain in _safe_dicts(planning.get("domains")):
        if domain.get("id") == domain_id:
            return domain
    raise PlanningError(f"unknown planning domain {domain_id!r}")


def find_problem(data: dict, problem_id: str) -> dict:
    planning = data.get("planning") if isinstance(data.get("planning"), dict) else {}
    for problem in _safe_dicts(planning.get("problems")):
        if problem.get("id") == problem_id:
            return problem
    raise PlanningError(f"unknown planning problem {problem_id!r}")


def enrich_planning_graph(graph, data: dict, base_iri: str, report: dict | None = None) -> None:
    """Add computed feature and digest triples for stored planning resources."""
    if report is None:
        report = validate_portable_model(data)
    core_knowledge = URIRef("https://schema.example.org/se/core#KnowledgeObject")
    features_by_name: dict[str, URIRef] = {}
    for ident, info in report.get("domains", {}).items():
        domain_iri = _find_resource(graph, PLAN.Domain, ident)
        if domain_iri is None:
            continue
        for feature in info.get("features", []):
            feature_iri = features_by_name.setdefault(
                feature, URIRef(str(PLAN) + feature.title())
            )
            graph.add((domain_iri, PLAN.usesFeature, feature_iri))
            graph.add((feature_iri, RDF.type, core_knowledge))
    for ident, info in report.get("problems", {}).items():
        problem_iri = _find_resource(graph, PLAN.PlanningProblem, ident)
        if problem_iri is None:
            continue
        for feature in info.get("features", []):
            feature_iri = features_by_name.setdefault(
                feature, URIRef(str(PLAN) + feature.title())
            )
            graph.add((problem_iri, PLAN.usesFeature, feature_iri))
            graph.add((feature_iri, RDF.type, core_knowledge))
        digest = info.get("digest")
        if digest:
            graph.add((problem_iri, PLAN.problemDigest, Literal(digest, datatype=XSD.string)))


def _find_resource(graph, rdf_type, ident: str):
    for subject in graph.subjects(RDF.type, rdf_type):
        if any(str(value) == ident for value in graph.objects(subject, CORE.id)):
            return subject
    return None
