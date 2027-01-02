"""Portable planning codec helpers and the solved-result delivery plan converter."""
from __future__ import annotations

from ..ids import new_ulid
from .errors import PlanningError
from .model import (
    compute_features,
    enrich_planning_graph,
    find_domain,
    find_problem,
    parse_expression,
    problem_digest,
    validate_portable_model,
)

__all__ = [
    "compute_features",
    "enrich_planning_graph",
    "find_domain",
    "find_problem",
    "parse_expression",
    "problem_digest",
    "validate_portable_model",
    "result_to_delivery_plan",
]


def _action_lookup(domain: dict) -> dict[str, dict]:
    lookup: dict[str, dict] = {}
    for action in domain.get("actions") or []:
        if not isinstance(action, dict):
            continue
        for key in ("id", "name", "symbol"):
            if isinstance(action.get(key), str):
                lookup.setdefault(action[key], action)
    return lookup


def result_to_delivery_plan(
    data: dict,
    problem_id: str,
    result_id: str,
    *,
    plan_id: str | None = None,
    title: str | None = None,
    scope: dict | None = None,
) -> dict:
    """Convert a solved PlanResult into a read-only delivery plan tree.

    The converter is deterministic: the plan uses the result and PlanAction IDs
    from stored RDF, and action order follows the stored action list.
    """
    validate_portable_model(data)
    planning = data.get("planning") if isinstance(data.get("planning"), dict) else {}
    problem = find_problem(data, problem_id)
    domain = find_domain(data, problem.get("domain"))
    results = [
        item
        for item in planning.get("results") or []
        if isinstance(item, dict) and item.get("id") == result_id
    ]
    if not results:
        raise PlanningError(f"unknown planning result {result_id!r}")
    result = results[0]
    if result.get("problem") != problem_id:
        raise PlanningError(
            f"planning result {result_id!r} does not belong to problem {problem_id!r}"
        )
    if result.get("status") != "solved":
        raise PlanningError(
            f"cannot convert planning result {result_id!r} with status {result.get('status')!r}; "
            "only solved results convert to a delivery plan"
        )
    actions_by_ref = _action_lookup(domain)
    steps: list[dict] = []
    by_id: dict[str, dict] = {}
    for index, entry in enumerate(result.get("actions") or []):
        if not isinstance(entry, dict):
            continue
        action_ref = str(entry.get("action") or "")
        schema = actions_by_ref.get(action_ref)
        action_name = (schema or {}).get("name") or (schema or {}).get("symbol") or action_ref
        params = [str(value) for value in entry.get("parameters") or []]
        step: dict = {
            "id": entry.get("id") or new_ulid(),
            "kind": "step",
            "title": str(action_name),
            "purpose": "Execute grounded planning action.",
            "description": "Parameters: "
            + (", ".join(params) if params else "none")
            + "; start time: "
            + str(entry.get("startTime") if entry.get("startTime") is not None else index),
            "status": "proposed",
        }
        if schema and schema.get("id"):
            step["mapsTo"] = schema["id"]
        elif action_ref:
            step["mapsTo"] = action_ref
        parent_ref = entry.get("parentSubtask")
        if isinstance(parent_ref, str) and parent_ref in by_id:
            parent = by_id[parent_ref]
            parent.setdefault("children", []).append(step)
        else:
            steps.append(step)
        by_id[str(step["id"])] = step
    problem_name = str(problem.get("name") or problem_id)
    return {
        "id": plan_id or result_id,
        "title": title or f"{problem_name} Plan",
        "summary": f"Read-only delivery plan converted from solved result {result_id}.",
        "goal": str(problem.get("description") or f"Satisfy planning problem {problem_name}."),
        "status": "proposed",
        "scope": scope or {"kind": "project"},
        "realizes": problem_id,
        "result": result_id,
        "items": steps,
    }
