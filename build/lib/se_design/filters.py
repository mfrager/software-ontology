"""Bounded deterministic value filters for RDF templates and Jinja2."""
from __future__ import annotations

import ast
import inspect
import re

def _scalar(value) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if value is None:
        return ""
    return str(value)


def _one_line(value) -> str:
    return " ".join(_scalar(value).split())


def _join_lines(value, separator: str = "\n") -> str:
    if isinstance(value, (list, tuple)):
        return separator.join(_one_line(item) for item in value)
    return _scalar(value)


def _md_escape(value) -> str:
    text = _one_line(value)
    for ch in ("\\", "`", "*", "_", "[", "]"):
        text = text.replace(ch, "\\" + ch)
    text = text.replace("#", "\\#")
    return text


def _md_heading(value) -> str:
    return _md_escape(value)


def _md_list(value) -> str:
    text = _scalar(value)
    lines = text.splitlines() or [""]
    if len(lines) == 1:
        return _one_line(lines[0])
    return "\n  ".join(_one_line(line) if line else "" for line in lines)


def _md_code(value, language: str = "") -> str:
    text = _scalar(value).strip("\n")
    fence = "```"
    while fence in text:
        fence += "`"
    return f"{fence}{language}\n{text}\n{fence}"


def _normalize_lines(value) -> str:
    return "\n".join(line.rstrip() for line in _scalar(value).replace("\r\n", "\n").splitlines())


def _md_table_cell(value) -> str:
    text = _md_escape(value)
    return text.replace("|", "\\|").replace("\n", " ")


FILTERS = {
    "scalar": _scalar,
    "format_scalar": _scalar,
    "one_line": _one_line,
    "join_lines": _join_lines,
    "md_escape": _md_escape,
    "markdown_escape": _md_escape,
    "md_heading": _md_heading,
    "md_list": _md_list,
    "markdown_list": _md_list,
    "md_list_escape": _md_escape,
    "md_table": _md_table_cell,
    "md_table_cell": _md_table_cell,
    "table_cell": _md_table_cell,
    "md_code": _md_code,
    "code_fence": _md_code,
    "fenced_code": _md_code,
    "normalize_lines": _normalize_lines,
}


def filter_name(value) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower().replace("-", "_")
    return text or None


def resolve_filter(name: str):
    key = filter_name(name)
    if key not in FILTERS:
        raise ValueError(f"unknown template filter {name!r}")
    return FILTERS[key]


_FILTER_CALL_RE = re.compile(r"^\s*([A-Za-z_][\w-]*)\s*\((.*)\)\s*$", re.S)


def parse_filter_call(spec: str) -> tuple[str, tuple]:
    if not isinstance(spec, str) or not spec.strip():
        raise ValueError(f"unknown template filter {spec!r}")
    text = spec.strip()
    match = _FILTER_CALL_RE.match(text)
    if not match:
        return filter_name(text) or text, ()
    name = filter_name(match.group(1)) or match.group(1)
    arguments_text = match.group(2).strip()
    if not arguments_text:
        return name, ()
    try:
        parsed = ast.literal_eval("(" + arguments_text + ",)")
    except Exception as exc:
        raise ValueError(f"filter {name!r} has invalid arguments") from exc
    if not isinstance(parsed, tuple):
        parsed = (parsed,)
    for arg in parsed:
        if arg is not None and not isinstance(arg, (str, int, float, bool)):
            raise ValueError(f"filter {name!r} arguments must be simple literals")
    if len(parsed) > 4:
        raise ValueError(f"filter {name!r} has too many arguments")
    return name, tuple(parsed)


def validate_filter_spec(spec: str) -> str:
    name, args = parse_filter_call(spec)
    func = resolve_filter(name)
    try:
        inspect.signature(func).bind(None, *args)
    except TypeError as exc:
        raise ValueError(f"filter {name!r} has invalid arguments") from exc
    if not args:
        return name
    rendered = ", ".join(repr(arg) for arg in args)
    return f"{name}({rendered})"


def apply_filter(name: str, value):
    called_name, args = parse_filter_call(name)
    func = resolve_filter(called_name)
    try:
        inspect.signature(func).bind(None, *args)
        return func(value, *args)
    except Exception as exc:
        raise ValueError(f"template filter {called_name!r} failed: {exc}") from exc
