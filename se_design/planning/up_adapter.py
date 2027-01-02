"""Lazy Unified Planning adapter.

Unified Planning is an optional dependency. This module imports it only inside
functions that need it, so the core CLI and deterministic build stay free of
the ``planning`` extra.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from .errors import PlanningError
from .model import parse_expression

INSTALL_HINT = (
    "the optional 'planning' extra is required for PDDL, HDDL, ANML, solving, "
    "and validation; install unified-planning (for example: pip install 'se-design[planning]')"
)


def is_available() -> bool:
    try:
        import unified_planning  # noqa: F401
    except Exception:
        return False
    return True


def require_unified_planning():
    try:
        import unified_planning  # noqa: F401
        from unified_planning import shortcuts  # noqa: F401
    except Exception as exc:
        raise PlanningError(INSTALL_HINT) from exc
    return unified_planning


def up_version() -> str | None:
    try:
        import unified_planning

        return str(getattr(unified_planning, "__version__", "unknown"))
    except Exception:
        return None


def _param_parts(param: str) -> tuple[str, str | None]:
    text = " ".join(str(param).split())
    if " - " in text:
        name, type_name = text.split(" - ", 1)
        return name.strip(), type_name.strip() or None
    return text.strip(), None


def _split_expr(tree: Any) -> tuple[str | None, list]:
    if isinstance(tree, list):
        if tree and isinstance(tree[0], str):
            return tree[0], tree[1:]
        return None, list(tree)
    if isinstance(tree, str):
        return tree, []
    return None, []


def _expr_to_up(tree: Any, *, parameters: dict[str, Any], fluents: dict[str, Any], env: dict[str, Any]):
    import unified_planning.model as up_model

    if isinstance(tree, str):
        if tree in parameters:
            return parameters[tree]
        if tree in env:
            return env[tree]
        lowered = tree.lower()
        if lowered in ("true", "false"):
            return up_model.BoolConstant(lowered == "true") if hasattr(up_model, "BoolConstant") else (
                env["TRUE"] if lowered == "true" else env["FALSE"]
            )
        try:
            number = int(tree)
            return env["Int"](number)
        except ValueError:
            pass
        try:
            number = float(tree)
            return env["Real"](number)
        except ValueError:
            pass
        if tree in fluents:
            fluent = fluents[tree]
            try:
                return fluent()
            except Exception as exc:
                raise PlanningError(f"fluent {tree!r} needs arguments") from exc
        raise PlanningError(f"unsupported planning expression atom {tree!r}")
    if not isinstance(tree, list) or not tree:
        raise PlanningError("empty planning expression")
    op, args = _split_expr(tree)
    if op is None:
        return _expr_to_up(args[0] if args else "", parameters=parameters, fluents=fluents, env=env)
    lowered = op.lower()
    compiled = [
        _expr_to_up(arg, parameters=parameters, fluents=fluents, env=env) for arg in args
    ]
    simple = {
        "and": lambda: env["And"](*compiled),
        "or": lambda: env["Or"](*compiled),
        "not": lambda: env["Not"](compiled[0]),
        "imply": lambda: env["Implies"](compiled[0], compiled[1]),
        "iff": lambda: up_model.Iff(compiled[0], compiled[1]),
        "=": lambda: env["Equals"](compiled[0], compiled[1]),
        "<": lambda: env["LT"](compiled[0], compiled[1]),
        "<=": lambda: env["LE"](compiled[0], compiled[1]),
        ">": lambda: env["GT"](compiled[0], compiled[1]),
        ">=": lambda: env["GE"](compiled[0], compiled[1]),
        "+": lambda: env["Plus"](*compiled),
        "-": lambda: env["Minus"](*compiled) if len(compiled) > 1 else env["Minus"](compiled[0]),
        "*": lambda: env["Times"](*compiled),
        "/": lambda: env["Div"](compiled[0], compiled[1]),
    }
    if lowered in simple:
        return simple[lowered]()
    if lowered in {"forall", "exists"}:
        # Quantified expressions are kept for the portable model; the UP
        # conversion needs a typed variable list, which callers provide as
        # ((?x - type) body).
        raise PlanningError(f"quantified expression {lowered!r} is not supported by this adapter")
    if lowered not in fluents:
        raise PlanningError(f"unknown planning predicate or function {op!r}")
    fluent = fluents[lowered]
    return fluent(*compiled) if compiled else fluent()


def to_up_problem(domain: dict, problem: dict | None = None):
    require_unified_planning()
    from unified_planning.shortcuts import (
        BoolType,
        IntType,
        RealType,
        UserType,
        InstantaneousAction,
        DurativeAction,
        Problem,
    )
    from unified_planning.model.htn import HierarchicalProblem, Task, Method

    hierarchical = bool(domain.get("tasks") or domain.get("methods") or (problem or {}).get("taskNetwork"))
    kind_cls = HierarchicalProblem if hierarchical else Problem
    name = (problem or {}).get("name") or domain.get("name") or "problem"
    up_problem = kind_cls(name)
    types: dict[str, Any] = {}
    for type_item in domain.get("types") or []:
        if not isinstance(type_item, dict):
            continue
        tname = type_item.get("name") or type_item.get("symbol")
        if not tname:
            continue
        supers = [str(v) for v in type_item.get("superTypes") or [] if str(v).strip()]
        father = types.get(supers[0]) if supers else None
        types[tname] = UserType(tname, father)
    for alias, target in list(types.items()):
        pass
    fluents: dict[str, Any] = {}
    for item in domain.get("fluents") or []:
        if not isinstance(item, dict):
            continue
        fname = str(item.get("symbol") or item.get("name") or "")
        if not fname:
            continue
        fkind = str(item.get("fluentKind") or "boolean").lower()
        value_type_name = item.get("valueType")
        if fkind == "numeric" and value_type_name and value_type_name in types:
            ftype = types[value_type_name]
        elif fkind == "numeric":
            ftype = IntType() if value_type_name in (None, "integer", "int", "number") else RealType()
        else:
            ftype = BoolType()
        signature = []
        for param in item.get("parameters") or []:
            _pname, ptype = _param_parts(param)
            if ptype and ptype in types:
                signature.append(types[ptype])
            elif ptype and ptype in {"int", "integer", "number"}:
                signature.append(IntType())
            elif ptype:
                signature.append(UserType(ptype))
            else:
                signature.append(UserType("object"))
        fluent = up_model_fluent(fname, ftype, signature)
        up_problem.add_fluent(fluent, default_initial_value=False if fkind == "boolean" else 0)
        fluents[fname] = fluent
        if item.get("symbol"):
            fluents[str(item["symbol"])] = fluent
    # Domain constants become objects in UP.
    env = {
        "And": __import__("unified_planning.model", fromlist=["And"]).And,
        "Or": __import__("unified_planning.model", fromlist=["Or"]).Or,
        "Not": __import__("unified_planning.model", fromlist=["Not"]).Not,
        "Implies": __import__("unified_planning.model", fromlist=["Implies"]).Implies,
        "Equals": __import__("unified_planning.model", fromlist=["Equals"]).Equals,
        "LT": __import__("unified_planning.model", fromlist=["LT"]).LT,
        "LE": __import__("unified_planning.model", fromlist=["LE"]).LE,
        "GT": __import__("unified_planning.model", fromlist=["GT"]).GT,
        "GE": __import__("unified_planning.model", fromlist=["GE"]).GE,
        "Plus": __import__("unified_planning.model", fromlist=["Plus"]).Plus,
        "Minus": __import__("unified_planning.model", fromlist=["Minus"]).Minus,
        "Times": __import__("unified_planning.model", fromlist=["Times"]).Times,
        "Div": __import__("unified_planning.model", fromlist=["Div"]).Div,
        "Int": __import__("unified_planning.model", fromlist=["IntConstant"]).IntConstant,
        "Real": __import__("unified_planning.model", fromlist=["RealConstant"]).RealConstant,
        "TRUE": __import__("unified_planning.model", fromlist=["TRUE"]).TRUE(),
        "FALSE": __import__("unified_planning.model", fromlist=["FALSE"]).FALSE(),
    }
    for action in domain.get("actions") or []:
        if not isinstance(action, dict):
            continue
        aname = str(action.get("name") or action.get("symbol") or "")
        if not aname:
            continue
        params = []
        param_env: dict[str, Any] = {}
        for param in action.get("parameters") or []:
            pname, ptype = _param_parts(param)
            if not pname:
                continue
            ptype_obj = types.get(ptype) if ptype else None
            if ptype_obj is None:
                ptype_obj = UserType(ptype or "object")
            params.append((pname, ptype_obj))
        duration = action.get("duration")
        if isinstance(duration, str) and duration.strip():
            up_action = DurativeAction(aname)
            for pname, ptype_obj in params:
                up_action.add_parameter(pname, ptype_obj)
                param_env[pname.lstrip("?")] = up_action.parameter(pname)
                param_env[pname] = up_action.parameter(pname)
            try:
                duration_expr = _expr_to_up(
                    parse_expression(duration, f"action {aname} duration"),
                    parameters=param_env, fluents=fluents, env=env,
                )
                up_action.set_duration(0, 1, duration_expr) if hasattr(up_action, "set_duration") else None
            except PlanningError:
                pass
            pre = action.get("precondition")
            if isinstance(pre, str) and pre.strip():
                try:
                    expr = _expr_to_up(
                        parse_expression(pre, f"action {aname} precondition"),
                        parameters=param_env, fluents=fluents, env=env,
                    )
                    up_action.add_condition(0, 1, expr)
                except PlanningError:
                    pass
        else:
            up_action = InstantaneousAction(aname)
            for pname, ptype_obj in params:
                up_action.add_parameter(pname, ptype_obj)
                param_env[pname.lstrip("?")] = up_action.parameter(pname)
                param_env[pname] = up_action.parameter(pname)
            pre = action.get("precondition")
            if isinstance(pre, str) and pre.strip():
                try:
                    expr = _expr_to_up(
                        parse_expression(pre, f"action {aname} precondition"),
                        parameters=param_env, fluents=fluents, env=env,
                    )
                    up_action.add_precondition(expr)
                except PlanningError:
                    pass
            eff = action.get("effect")
            if isinstance(eff, str) and eff.strip():
                try:
                    _add_effect(up_action, parse_expression(eff, f"action {aname} effect"), param_env, fluents, env)
                except PlanningError:
                    pass
        up_problem.add_action(up_action)
    if problem is not None:
        for item in problem.get("initial") or []:
            if not isinstance(item, str) or not item.strip():
                continue
            try:
                expr = _expr_to_up(
                    parse_expression(item, "initial value"), parameters={}, fluents=fluents, env=env
                )
                if isinstance(expr, bool):
                    continue
                if hasattr(expr, "args") and len(getattr(expr, "args", [])) == 0:
                    up_problem.set_initial_value(expr, True)
                else:
                    up_problem.set_initial_value(expr, True)
            except PlanningError:
                continue
        for item in problem.get("goals") or []:
            if not isinstance(item, str) or not item.strip():
                continue
            try:
                up_problem.add_goal(
                    _expr_to_up(
                        parse_expression(item, "goal"), parameters={}, fluents=fluents, env=env
                    )
                )
            except PlanningError:
                continue
    return up_problem


def up_model_fluent(name, ftype, signature):
    import unified_planning.model as up_model

    return up_model.Fluent(name, ftype, signature)


def _add_effect(action, tree, parameters, fluents, env) -> None:
    op, args = _split_expr(tree)
    if op is None:
        raise PlanningError("effect must be a list")
    lowered = op.lower()
    if lowered == "and":
        for arg in args:
            _add_effect(action, arg, parameters, fluents, env)
        return
    if lowered == "not":
        fluent_expr = _expr_to_up(args[0], parameters=parameters, fluents=fluents, env=env)
        action.add_effect(fluent_expr, False)
        return
    fluent_expr = _expr_to_up(tree, parameters=parameters, fluents=fluents, env=env)
    action.add_effect(fluent_expr, True)


def _render_up_expr(value) -> str:
    if value is None:
        return ""
    text = str(value)
    return " ".join(text.split())


def problem_to_portable(up_problem, fmt: str, name: str | None = None) -> dict:
    """Convert a Unified Planning problem object to the portable JSON model."""
    from ..ids import new_ulid

    domain_name = str(getattr(up_problem, "name", None) or name or "domain")
    domain = {
        "id": new_ulid(),
        "name": domain_name,
        "sourceFormat": fmt,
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
    type_by_name: dict[str, dict] = {}
    try:
        user_types = list(up_problem.user_types)
    except Exception:
        user_types = []
    for utype in user_types:
        tname = str(utype.name)
        item = {"id": new_ulid(), "name": tname, "symbol": tname}
        father = getattr(utype, "father", None)
        if father is not None and str(father.name) not in ("", "object"):
            item["superTypes"] = [str(father.name)]
        type_by_name[tname] = item
        domain["types"].append(item)
    for fluent in list(getattr(up_problem, "fluents", []) or []):
        fname = str(fluent.name)
        try:
            signature = list(fluent.signature)
        except Exception:
            signature = []
        ftype = str(fluent.type)
        kind = "boolean" if "bool" in ftype.lower() else "numeric"
        item = {
            "id": new_ulid(),
            "name": fname,
            "symbol": fname,
            "fluentKind": kind,
            "parameters": [
                f"?p{idx + 1} - {getattr(param_type, 'name', str(param_type))}"
                for idx, param_type in enumerate(signature)
            ],
        }
        domain["fluents"].append(item)
    for action in list(getattr(up_problem, "actions", []) or []):
        try:
            parameters = list(action.parameters)
        except Exception:
            parameters = []
        item = {
            "id": new_ulid(),
            "name": str(action.name),
            "symbol": str(action.name),
            "parameters": [
                f"{param.name} - {getattr(param.type, 'name', str(param.type))}"
                for param in parameters
            ],
        }
        preconditions = getattr(action, "preconditions", None)
        if preconditions:
            try:
                item["precondition"] = " ".join(str(cond.condition) for cond in preconditions)
            except Exception:
                item["precondition"] = " ".join(str(p) for p in preconditions)
        try:
            effects = list(action.effects)
        except Exception:
            effects = []
        if effects:
            item["effect"] = " ".join(_render_up_expr(effect) for effect in effects)
        duration = getattr(action, "duration", None)
        if duration is not None:
            try:
                item["duration"] = _render_up_expr(duration)
            except Exception:
                pass
        domain["actions"].append(item)

    problem = {
        "id": new_ulid(),
        "name": str(getattr(up_problem, "name", None) or name or "problem"),
        "domain": domain["id"],
        "objects": [],
        "initial": [],
        "goals": [],
        "constraints": [],
        "queries": [],
    }
    try:
        objects = list(up_problem.all_objects)
    except Exception:
        objects = []
    for obj in objects:
        otype = getattr(obj, "type", None)
        tname = getattr(otype, "name", None)
        problem["objects"].append(f"{obj.name} - {tname}" if tname else str(obj.name))
    try:
        initial_values = list(up_problem.initial_values.items())
    except Exception:
        initial_values = []
    for fluent_expr, value in initial_values:
        problem["initial"].append(_render_up_expr(fluent_expr) if value else f"(not {_render_up_expr(fluent_expr)})")
    for goal in list(getattr(up_problem, "goals", []) or []):
        problem["goals"].append(_render_up_expr(goal))
    try:
        metrics = list(up_problem.quality_metrics)
    except Exception:
        metrics = []
    if metrics:
        problem["metric"] = _render_up_expr(metrics[0])
    return {"domain": domain, "problem": problem}


def _write_temp(text: str, directory: str, name: str) -> str:
    path = Path(directory) / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def import_portable(
    fmt: str,
    *,
    domain_text: str | None = None,
    problem_text: str | None = None,
    name: str | None = None,
) -> dict:
    require_unified_planning()
    fmt = fmt.lower()
    if not domain_text and not problem_text:
        raise PlanningError(f"{fmt} import needs a domain file, a problem file, or both")
    with tempfile.TemporaryDirectory() as tmp:
        if fmt in ("pddl", "hddl"):
            try:
                from unified_planning.io import PDDLReader
            except Exception as exc:
                raise PlanningError(INSTALL_HINT) from exc
            reader = PDDLReader()
            if domain_text and problem_text:
                domain_path = _write_temp(domain_text, tmp, "domain.pddl")
                problem_path = _write_temp(problem_text, tmp, "problem.pddl")
                up_problem = reader.parse_problem(domain_path, problem_path)
            elif domain_text:
                domain_path = _write_temp(domain_text, tmp, "domain.pddl")
                up_problem = reader.parse_problem(domain_path)
            else:
                problem_path = _write_temp(problem_text or "", tmp, "problem.pddl")
                up_problem = reader.parse_problem(problem_path)
        elif fmt == "anml":
            try:
                from unified_planning.io import ANMLReader
            except Exception as exc:
                raise PlanningError(INSTALL_HINT) from exc
            reader = ANMLReader()
            source = problem_text or domain_text or ""
            path = _write_temp(source, tmp, "problem.anml")
            up_problem = reader.parse_problem(path)
        else:
            raise PlanningError(f"unsupported import format {fmt!r}")
        return problem_to_portable(up_problem, fmt, name)


def _check_format_features(domain: dict, problem: dict | None, fmt: str) -> None:
    hierarchical = bool(
        domain.get("tasks") or domain.get("methods") or (problem or {}).get("taskNetwork")
    )
    if fmt == "hddl":
        if not hierarchical:
            raise PlanningError(
                "HDDL export requires a hierarchical task model; convert the problem explicitly first"
            )
        return
    if hierarchical and fmt in ("pddl", "anml"):
        raise PlanningError(
            f"{fmt.upper()} export cannot represent hierarchical tasks/methods"
        )


def export_portable(
    domain: dict,
    problem: dict | None,
    fmt: str,
    *,
    ontology_only: bool = False,
) -> tuple[str, list[str]]:
    fmt = fmt.lower()
    _check_format_features(domain, problem, fmt)
    require_unified_planning()
    up_problem = to_up_problem(domain, problem)
    with tempfile.TemporaryDirectory() as tmp:
        if fmt in ("pddl", "hddl"):
            try:
                from unified_planning.io import PDDLWriter
            except Exception as exc:
                raise PlanningError(INSTALL_HINT) from exc
            writer = PDDLWriter(up_problem)
            domain_path = Path(tmp) / "domain.pddl"
            problem_path = Path(tmp) / "problem.pddl"
            writer.write_domain(str(domain_path))
            writer.write_problem(str(problem_path))
            text = (
                domain_path.read_text(encoding="utf-8")
                + "\n"
                + problem_path.read_text(encoding="utf-8")
            )
            return text, []
        if fmt == "anml":
            try:
                from unified_planning.io import ANMLWriter
            except Exception as exc:
                raise PlanningError(INSTALL_HINT) from exc
            writer = ANMLWriter(up_problem)
            output = Path(tmp) / "problem.anml"
            writer.write_problem(str(output))
            return output.read_text(encoding="utf-8"), []
        raise PlanningError(f"unsupported export format {fmt!r}")


# -- Solving and validation --------------------------------------------------


def _status_name(value) -> str:
    text = str(getattr(value, "name", value)).lower()
    mapping = {
        "solved": "solved",
        "unsolvable": "unsolvable",
        "timeout": "timeout",
        "invalid": "invalid",
        "failed": "failed",
        "unknown": "failed",
        "valid": "solved",
    }
    return mapping.get(text, "failed")


def _plan_actions(plan, domain: dict, problem: dict) -> tuple[str, list[dict]]:
    from ..ids import new_ulid
    from unified_planning.plans import TimeTriggeredPlan, HierarchicalPlan

    actions_by_name: dict[str, dict] = {}
    for action in domain.get("actions") or []:
        if not isinstance(action, dict):
            continue
        for key in ("id", "name", "symbol"):
            if isinstance(action.get(key), str):
                actions_by_name[action[key]] = action
    out: list[dict] = []
    if isinstance(plan, TimeTriggeredPlan):
        for action, start, _duration in plan.timed_actions:
            aname = str(action.action.name) if hasattr(action, "action") else str(action.name)
            schema = actions_by_name.get(aname)
            params = [str(param) for param in getattr(action, "actual_parameters", [])]
            out.append(
                {
                    "id": new_ulid(),
                    "action": schema.get("id") if schema else aname,
                    "parameters": params,
                    "startTime": str(start),
                }
            )
        return "time-triggered", out
    if isinstance(plan, HierarchicalPlan):
        # Hierarchical plans expose timed or sequential subplans.
        try:
            subplan = plan.action_plan
            kind, out = _plan_actions(subplan, domain, problem)
            return (kind, out)
        except Exception:
            pass
    for idx, action in enumerate(getattr(plan, "actions", []) or []):
        aname = str(getattr(action, "action", action).name) if hasattr(action, "action") else str(getattr(action, "name", action))
        schema = actions_by_name.get(aname)
        params = [str(param) for param in getattr(action, "actual_parameters", [])]
        out.append(
            {
                "id": new_ulid(),
                "action": schema.get("id") if schema else aname,
                "parameters": params,
                "startTime": str(idx),
            }
        )
    return "sequential", out


def solve_with_up(
    domain: dict,
    problem: dict,
    *,
    engine: str | None = None,
    anytime: bool = False,
    timeout: float | None = None,
) -> dict:
    require_unified_planning()
    try:
        from unified_planning.shortcuts import (
            OneshotPlanner,
            AnytimePlanner,
        )
    except Exception as exc:
        raise PlanningError(INSTALL_HINT) from exc
    up_problem = to_up_problem(domain, problem)
    kind = up_problem.kind
    kwargs: dict[str, Any] = {"problem_kind": kind}
    if engine:
        kwargs["names"] = [engine]
    if timeout is not None:
        kwargs["timeout"] = timeout
    try:
        if anytime:
            with AnytimePlanner(**kwargs) as planner:
                best = None
                for result in planner.get_solutions(up_problem):
                    best = result
                if best is None:
                    raise PlanningError("anytime solver returned no solutions")
                result = best
        else:
            with OneshotPlanner(**kwargs) as planner:
                result = planner.solve(up_problem)
    except PlanningError:
        raise
    except Exception as exc:
        message = str(exc)
        features = sorted(
            str(feature.name).lower()
            for feature in getattr(kind, "features", []) or []
        )
        if "engine" in message.lower() or "suitable" in message.lower():
            suffix = f"; missing features: {', '.join(features)}" if features else ""
            raise PlanningError(
                f"no planning engine supports this problem kind{suffix}: {message}"
            ) from exc
        raise PlanningError(f"planning solver failed: {message}") from exc
    status = _status_name(getattr(result, "status", None))
    engine_name = str(getattr(engine, "__name__", None) or engine or "unified-planning")
    info = {
        "status": status,
        "engine": engine_name,
        "engineVersion": up_version() or "unknown",
        "upVersion": up_version() or "unknown",
        "resultKind": None,
        "actions": [],
        "metricValue": None,
        "message": None,
    }
    plan = getattr(result, "plan", None)
    if status == "solved" and plan is not None:
        result_kind, actions = _plan_actions(plan, domain, problem)
        info["resultKind"] = result_kind
        info["actions"] = actions
        try:
            metric_value = result.metric_value
            if metric_value is not None:
                info["metricValue"] = float(metric_value)
        except Exception:
            pass
    elif status != "solved":
        try:
            log = result.log_messages
            if log:
                info["message"] = "; ".join(str(item) for item in log)
        except Exception:
            pass
    return info


def validate_with_up(
    domain: dict,
    problem: dict,
    result: dict,
    *,
    engine: str | None = None,
) -> dict:
    require_unified_planning()
    try:
        from unified_planning.shortcuts import PlanValidator
        from unified_planning.plans import SequentialPlan
    except Exception as exc:
        raise PlanningError(INSTALL_HINT) from exc
    up_problem = to_up_problem(domain, problem)
    # Build a simple sequential plan from stored PlanAction entries for validation.
    action_schemas: dict[str, Any] = {}
    for action in up_problem.actions:
        action_schemas[str(action.name)] = action
        try:
            for getter in ("name", "symbol"):
                pass
        except Exception:
            pass
    objects_by_name: dict[str, Any] = {}
    try:
        for obj in up_problem.all_objects:
            objects_by_name[str(obj.name)] = obj
    except Exception:
        pass
    plan_actions = []
    for entry in result.get("actions") or []:
        action_ref = entry.get("action")
        schema = action_schemas.get(str(action_ref))
        if schema is None:
            raise PlanningError(f"result references unknown action {action_ref!r}")
        params = []
        for param in entry.get("parameters") or []:
            obj = objects_by_name.get(str(param))
            if obj is None:
                raise PlanningError(f"result parameter {param!r} is not a known object")
            params.append(obj)
        try:
            plan_actions.append(schema(*params))
        except Exception as exc:
            raise PlanningError(f"cannot build action {action_ref!r}: {exc}") from exc
    plan = SequentialPlan(plan_actions)
    kwargs = {"problem_kind": up_problem.kind}
    if engine:
        kwargs["names"] = [engine]
    try:
        with PlanValidator(**kwargs) as validator:
            validation = validator.validate(up_problem, plan)
    except Exception as exc:
        raise PlanningError(f"plan validation failed: {exc}") from exc
    valid = bool(getattr(validation, "status", None) and _status_name(validation.status) == "solved")
    return {
        "status": "solved" if valid else "invalid",
        "valid": valid,
        "message": str(getattr(validation, "log_messages", "") or ""),
        "engine": engine or "unified-planning",
    }
