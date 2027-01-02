"""Cross-plan dependency, ordering, and lifecycle semantics for delivery plans."""
from __future__ import annotations

from typing import Any

from .errors import PlanningError

PLAN_STATUSES = (
    "draft",
    "proposed",
    "accepted",
    "active",
    "blocked",
    "done",
    "rejected",
)
PLAN_TRANSITIONS = {
    "draft": {"proposed", "blocked"},
    "proposed": {"accepted", "rejected", "blocked", "draft"},
    "accepted": {"active", "blocked", "proposed"},
    "active": {"done", "blocked"},
    "blocked": {"draft", "proposed", "accepted", "active"},
    "done": set(),
    "rejected": {"draft", "proposed"},
}
MAX_PLAN_NODES_PER_PROJECT = 20_000
MAX_PLAN_DEPTH = 32


def _plans(data: dict) -> list[dict]:
    plans = data.get("plans") if isinstance(data, dict) else None
    if plans is None:
        return []
    if not isinstance(plans, list):
        raise PlanningError("plans must be a JSON array")
    result = []
    for index, plan in enumerate(plans):
        if not isinstance(plan, dict):
            raise PlanningError(f"plans[{index}] must be an object")
        result.append(plan)
    return result


def _walk_nodes(items: list[dict]):
    stack = [(item, 1) for item in reversed(items or [])]
    order = 0
    while stack:
        node, depth = stack.pop()
        if not isinstance(node, dict):
            raise PlanningError("plan node must be an object")
        order += 1
        yield node, depth, order
        for child in reversed(node.get("children") or []):
            stack.append((child, depth + 1))


def validate_plan_dependencies(data: dict) -> dict:
    """Validate plan trees, cross-plan dependencies, and dependency cycles.

    Returns per-plan node order and cross-plan edges. Unresolved references are
    reported, not rejected, so imported plans can keep free-text dependencies.
    """
    plans = _plans(data)
    plan_index: dict[str, dict] = {}
    node_index: dict[str, dict] = {}
    plan_meta: dict[str, dict] = {}
    unresolved: list[dict] = []
    total = 0

    for plan_pos, plan in enumerate(plans):
        plan_id = plan.get("id")
        if not isinstance(plan_id, str) or not plan_id:
            raise PlanningError(f"plans[{plan_pos}] needs an id")
        if plan_id in plan_index:
            raise PlanningError(f"duplicate plan id {plan_id!r}")
        plan_index[plan_id] = plan
        nodes: dict[str, dict] = {}
        preorder: list[str] = []
        for node, depth, order in _walk_nodes(plan.get("items") or []):
            total += 1
            if total > MAX_PLAN_NODES_PER_PROJECT:
                raise PlanningError(
                    f"project has too many plan nodes (maximum {MAX_PLAN_NODES_PER_PROJECT})"
                )
            if depth > MAX_PLAN_DEPTH:
                raise PlanningError(
                    f"plan {plan_id!r} nesting is too deep (maximum {MAX_PLAN_DEPTH} levels)"
                )
            node_id = node.get("id")
            if not isinstance(node_id, str) or not node_id:
                raise PlanningError(f"plan {plan_id!r} has a node without an id")
            if node_id in node_index:
                raise PlanningError(
                    f"duplicate plan node id {node_id!r} across plans "
                    f"{node_index[node_id]['planId']!r} and {plan_id!r}"
                )
            entry = {
                "id": node_id,
                "title": node.get("title"),
                "kind": node.get("kind"),
                "planId": plan_id,
                "planPosition": plan_pos,
                "order": order,
                "dependsOn": list(node.get("dependsOn") or []),
            }
            node_index[node_id] = entry
            nodes[node_id] = entry
            preorder.append(node_id)
        plan_meta[plan_id] = {
            "nodes": nodes,
            "preorder": preorder,
            "planPosition": plan_pos,
        }

    def title_index(entries, key_name: str) -> dict[str, list[str]]:
        index: dict[str, list[str]] = {}
        for ident, entry in entries.items():
            title = entry.get(key_name)
            if isinstance(title, str) and title.strip():
                index.setdefault(title, []).append(ident)
        return index

    node_titles = title_index(node_index, "title")
    plan_titles: dict[str, list[str]] = {}
    for plan_id, plan in plan_index.items():
        title = plan.get("title")
        if isinstance(title, str) and title.strip():
            plan_titles.setdefault(title, []).append(plan_id)

    node_edges: dict[str, list[str]] = {node_id: [] for node_id in node_index}
    plan_edges: dict[str, set[str]] = {plan_id: set() for plan_id in plan_index}
    cross_plan_nodes: list[dict] = []
    for node_id, entry in node_index.items():
        plan_id = entry["planId"]
        for raw_ref in entry["dependsOn"]:
            ref = str(raw_ref)
            target_id = None
            if ref in node_index:
                target_id = ref
            elif ref.startswith("plans/"):
                parts = ref.split("/")
                path_ids = [part for index, part in enumerate(parts) if index % 2 == 1]
                for candidate in reversed(path_ids):
                    if candidate in node_index:
                        target_id = candidate
                        break
                if target_id is None and len(parts) >= 2 and parts[1] in plan_index:
                    plan_target = parts[1]
                    if plan_target == plan_id:
                        raise PlanningError(
                            f"plan {plan_id!r} cannot depend on itself"
                        )
                    plan_edges[plan_id].add(plan_target)
                    continue
            else:
                candidates = node_titles.get(ref) or []
                if len(candidates) == 1:
                    target_id = candidates[0]
            if target_id is not None:
                target = node_index[target_id]
                if target_id == node_id:
                    raise PlanningError(
                        f"plan node {node_id!r} cannot depend on itself"
                    )
                node_edges[node_id].append(target_id)
                if target["planId"] != plan_id:
                    cross_plan_nodes.append(
                        {
                            "fromNode": node_id,
                            "fromPlan": plan_id,
                            "toNode": target_id,
                            "toPlan": target["planId"],
                        }
                    )
                continue
            plan_target = None
            if ref in plan_index:
                plan_target = ref
            else:
                candidates = plan_titles.get(ref) or []
                if len(candidates) == 1:
                    plan_target = candidates[0]
            if plan_target is not None:
                if plan_target == plan_id:
                    raise PlanningError(f"plan {plan_id!r} cannot depend on itself")
                plan_edges[plan_id].add(plan_target)
                continue
            unresolved.append(
                {"plan": plan_id, "node": node_id, "reference": ref}
            )

    _raise_on_cycle(node_edges, "plan node")
    _raise_on_cycle(
        {key: sorted(value) for key, value in plan_edges.items()}, "plan"
    )

    report_plans: dict[str, dict] = {}
    for plan_id, meta in plan_meta.items():
        nodes = meta["nodes"]
        allowed_edges = {
            node_id: [ref for ref in node_edges[node_id] if ref in nodes]
            for node_id in nodes
        }
        order = _topological_order(meta["preorder"], allowed_edges, meta["planPosition"])
        report_plans[plan_id] = {
            "nodeCount": len(nodes),
            "order": order,
            "crossPlanDependencies": [
                edge for edge in cross_plan_nodes if edge["fromPlan"] == plan_id
            ],
        }
    return {
        "plans": report_plans,
        "crossPlanNodeDependencies": cross_plan_nodes,
        "crossPlanDependencies": [
            {"fromPlan": source, "toPlan": target}
            for source in sorted(plan_edges)
            for target in sorted(plan_edges[source])
        ],
        "unresolved": unresolved,
    }


def _raise_on_cycle(edges: dict[str, list[str]], label: str) -> None:
    state: dict[str, int] = {}
    for start in sorted(edges):
        if state.get(start):
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        while stack:
            node, index = stack[-1]
            if index == 0:
                if state.get(node) == 2:
                    stack.pop()
                    continue
                if state.get(node) == 1:
                    raise PlanningError(
                        f"{label} dependency cycle detected at {node!r}"
                    )
                state[node] = 1
            targets = edges.get(node, [])
            if index < len(targets):
                stack[-1] = (node, index + 1)
                target = targets[index]
                if state.get(target) == 1:
                    raise PlanningError(
                        f"{label} dependency cycle detected at {target!r}"
                    )
                if state.get(target, 0) == 0:
                    stack.append((target, 0))
            else:
                state[node] = 2
                stack.pop()


def _topological_order(
    keys: list[str], edges: dict[str, list[str]], plan_position: int
) -> list[str]:
    position = {key: index for index, key in enumerate(keys)}
    indegree = {key: 0 for key in keys}
    dependents: dict[str, list[str]] = {key: [] for key in keys}
    for source, targets in edges.items():
        for target in targets:
            indegree[source] += 1
            dependents[target].append(source)
    ready = sorted((key for key in keys if indegree[key] == 0), key=position.get)
    order: list[str] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for dependent in dependents[current]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                ready.append(dependent)
        ready.sort(key=position.get)
    if len(order) != len(keys):
        raise PlanningError(
            f"plan at position {plan_position} has a dependency cycle"
        )
    return order


def transition_plan_status(data: dict, plan_id: str, new_status: str) -> dict:
    """Apply one validated plan lifecycle transition."""
    if new_status not in PLAN_STATUSES:
        raise PlanningError(
            f"unknown plan status {new_status!r}; allowed: "
            + ", ".join(PLAN_STATUSES)
        )
    plan = None
    for candidate in _plans(data):
        if candidate.get("id") == plan_id:
            plan = candidate
            break
    if plan is None:
        raise PlanningError(f"unknown plan ID {plan_id!r}")
    previous = str(plan.get("status") or "draft")
    if previous not in PLAN_STATUSES:
        raise PlanningError(
            f"plan {plan_id!r} has unknown status {previous!r}"
        )
    if new_status == previous:
        return {
            "planId": plan_id,
            "previousStatus": previous,
            "status": new_status,
            "changed": False,
        }
    allowed = PLAN_TRANSITIONS.get(previous, set())
    if new_status not in allowed:
        raise PlanningError(
            f"invalid plan status transition {previous!r} -> {new_status!r}"
        )
    plan["status"] = new_status
    return {
        "planId": plan_id,
        "previousStatus": previous,
        "status": new_status,
        "changed": True,
    }
