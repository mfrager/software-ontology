"""Optional sandboxed Jinja2 rendering for external template files."""
from __future__ import annotations

import hashlib
from pathlib import Path

from .filters import FILTERS
from .expressions import value_present

MAX_OUTPUT_BYTES = 5_000_000
MAX_RANGE = 10_000


class JinjaError(ValueError):
    """Raised when Jinja2 is missing, unsafe, invalid, or fails at render time."""


def _require_jinja():
    try:
        import jinja2
        from jinja2 import sandbox
    except Exception as exc:  # pragma: no cover - depends on optional package
        raise JinjaError(
            "Jinja2 is required for tmpl:engine \"jinja2\"; install se-design[templates] or Jinja2"
        ) from exc
    return jinja2, sandbox


def validate_template_file_name(raw, where: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise JinjaError(f"{where}: templateFile must be a non-empty relative path")
    text = raw.strip().replace("\\", "/")
    if text.startswith("/") or "\x00" in text:
        raise JinjaError(f"{where}: unsafe template file path {raw!r}")
    parts = [part for part in text.split("/") if part not in ("",)]
    if not parts or any(part in (".", "..") for part in parts):
        raise JinjaError(f"{where}: unsafe template file path {raw!r}")
    return "/".join(parts)


def resolve_template_file(
    raw: str | Path, roots: list[Path], where: str
) -> tuple[str, Path]:
    """Resolve one templateFile reference inside the declared allowed roots."""
    name = validate_template_file_name(str(raw), where)
    resolved_roots = [root.resolve() for root in roots]
    escaped = False
    for root in resolved_roots:
        candidate = root / name
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            continue
        if not resolved.is_relative_to(root):
            if candidate.exists() or candidate.is_symlink():
                escaped = True
            continue
        if resolved.is_file():
            return name, resolved
    if escaped:
        raise JinjaError(
            f"{where}: template file {name!r} escapes the allowed template roots"
        )
    raise JinjaError(f"{where}: template file {name!r} not found in allowed template roots")


def file_digest(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest()


def _safe_range(*args):
    if len(args) == 1:
        start, stop, step = 0, args[0], 1
    elif len(args) == 2:
        start, stop, step = args[0], args[1], 1
    elif len(args) == 3:
        start, stop, step = args
    else:
        raise JinjaError("range expects 1 to 3 arguments")
    try:
        result = range(int(start), int(stop), int(step))
    except (TypeError, ValueError) as exc:
        raise JinjaError(f"invalid range arguments: {exc}") from exc
    if len(result) > MAX_RANGE:
        raise JinjaError(f"range exceeds the deterministic limit of {MAX_RANGE} items")
    return result


def _safe_present(value) -> bool:
    return value_present(value)


def _safe_missing(value) -> bool:
    return not value_present(value)


_SAFE_JINJA_FILTERS = {
    "abs",
    "batch",
    "capitalize",
    "center",
    "count",
    "d",
    "default",
    "dictsort",
    "first",
    "float",
    "indent",
    "int",
    "join",
    "last",
    "length",
    "list",
    "lower",
    "map",
    "max",
    "min",
    "reject",
    "replace",
    "reverse",
    "round",
    "select",
    "slice",
    "sort",
    "string",
    "sum",
    "title",
    "tojson",
    "trim",
    "truncate",
    "unique",
    "upper",
    "wordcount",
    "wordwrap",
}


def _build_environment(roots: list[Path]):
    jinja2, sandbox = _require_jinja()
    resolved_roots = [root.resolve() for root in roots]

    class SecureFileLoader(jinja2.BaseLoader):
        def __init__(self, search_roots: list[Path]):
            self.search_roots = search_roots

        def get_source(self, environment, template):
            if not isinstance(template, str) or not template:
                raise jinja2.TemplateNotFound(str(template))
            normalized = template.replace("\\", "/")
            if normalized.startswith("/") or "\x00" in normalized:
                raise JinjaError(f"unsafe Jinja2 template path {template!r}")
            parts = [part for part in normalized.split("/") if part != ""]
            if not parts or any(part in (".", "..") for part in parts):
                raise JinjaError(f"unsafe Jinja2 template path {template!r}")
            escaped = False
            for root in self.search_roots:
                candidate = root / "/".join(parts)
                try:
                    resolved = candidate.resolve(strict=False)
                except OSError:
                    continue
                if not resolved.is_relative_to(root):
                    if candidate.exists() or candidate.is_symlink():
                        escaped = True
                    continue
                if resolved.is_file():
                    try:
                        text = resolved.read_text(encoding="utf-8")
                    except OSError as exc:
                        raise JinjaError(f"cannot read template file {template!r}: {exc}") from exc
                    return text, str(resolved), lambda: True
            if escaped:
                raise JinjaError(
                    f"template file {template!r} escapes the allowed template roots"
                )
            raise jinja2.TemplateNotFound(template)

        def list_templates(self):
            names = set()
            for root in self.search_roots:
                if root.is_dir():
                    for path in root.rglob("*"):
                        if path.is_file() and path.resolve().is_relative_to(root):
                            names.add(path.relative_to(root).as_posix())
            return sorted(names)

    env = sandbox.SandboxedEnvironment(
        loader=SecureFileLoader(resolved_roots),
        autoescape=False,
        trim_blocks=False,
        lstrip_blocks=False,
        keep_trailing_newline=False,
        undefined=jinja2.StrictUndefined,
        extensions=[],
    )
    # Restrict globals to documented deterministic helpers.
    def safe_present(value):
        return not isinstance(value, jinja2.Undefined) and value_present(value)

    def safe_missing(value):
        return isinstance(value, jinja2.Undefined) or not value_present(value)

    env.globals.clear()
    env.globals.update(
        {
            "range": _safe_range,
            "dict": dict,
            "present": safe_present,
            "missing": safe_missing,
        }
    )
    # Restrict filters to a bounded whitelist, plus Markdown helpers.
    available = env.filters
    env.filters = {}
    for name in sorted(_SAFE_JINJA_FILTERS):
        if name in available:
            env.filters[name] = available[name]
    for name, func in FILTERS.items():
        env.filters[name] = func
    # Keep safe built-in tests; disallow arbitrary attribute/format helpers.
    env.tests = {
        name: test
        for name, test in env.tests.items()
        if name in ("defined", "undefined", "none", "boolean", "false", "true", "number", "string", "mapping", "sequence", "iterable", "even", "odd", "in")
    }
    return env


class JinjaEngine:
    def __init__(self, roots: list[Path]):
        self.roots = [root.resolve() for root in roots]
        self.env = _build_environment(self.roots)
        self.max_output_bytes = MAX_OUTPUT_BYTES

    def validate_template(self, name: str, where: str) -> set[str]:
        try:
            from jinja2 import meta
        except Exception as exc:  # pragma: no cover - optional dependency
            raise JinjaError(str(exc)) from exc

        done: set[str] = set()

        def check(current: str, stack: list[str]) -> None:
            if current in done:
                return
            if current in stack:
                chain = " -> ".join(stack + [current])
                raise JinjaError(f"{where}: Jinja2 template cycle: {chain}")
            try:
                source, _, _ = self.env.loader.get_source(self.env, current)
            except JinjaError:
                raise
            except Exception as exc:
                raise JinjaError(
                    f"{where}: Jinja2 template file {current!r} not found in allowed template roots"
                ) from exc
            try:
                self.env.get_template(current)
            except JinjaError:
                raise
            except Exception as exc:
                raise JinjaError(
                    f"{where}: invalid Jinja2 template {current!r}: {exc}"
                ) from exc
            try:
                ast = self.env.parse(source)
                refs = list(meta.find_referenced_templates(ast))
            except Exception as exc:
                raise JinjaError(
                    f"{where}: invalid Jinja2 template {current!r}: {exc}"
                ) from exc
            for ref in refs:
                if ref is None:
                    raise JinjaError(
                        f"{where}: dynamic Jinja2 template references are not allowed"
                    )
                check(str(ref), stack + [current])
            done.add(current)

        check(name, [])
        return done

    def render(self, name: str, context: dict, where: str) -> str:
        try:
            template = self.env.get_template(name)
            output = template.render(**context)
        except JinjaError:
            raise
        except Exception as exc:
            raise JinjaError(f"{where}: Jinja2 template {name!r} failed: {exc}") from exc
        if not isinstance(output, str):
            output = str(output)
        if len(output.encode("utf-8")) > self.max_output_bytes:
            raise JinjaError(
                f"{where}: Jinja2 template {name!r} output exceeds {self.max_output_bytes} bytes"
            )
        return output

    def module(self, name: str, where: str):
        try:
            template = self.env.get_template(name)
            return template.make_module()
        except JinjaError:
            raise
        except Exception as exc:
            raise JinjaError(f"{where}: Jinja2 macro template {name!r} failed: {exc}") from exc
