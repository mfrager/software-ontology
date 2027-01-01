"""Small safe expression, path, sorting, and grouping helpers for templates."""
from __future__ import annotations

import re
from dataclasses import dataclass

_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
_INDEX_RE = re.compile(r"\[(\d+)\]")
_NUMBER_RE = re.compile(r"-?(?:\d+\.\d+|\d+)")
_STRING_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'"}


class ExpressionError(ValueError):
    """Raised for invalid template expressions."""


def parse_path(value, where: str = "binding") -> tuple[str | int, ...]:
    if not isinstance(value, str) or not value.strip():
        raise ExpressionError(f"{where}: {value!r} is not a non-empty path")
    text = value.strip()
    if text.startswith(("/", "\\")) or "\\" in text or ".." in text or "\x00" in text:
        raise ExpressionError(f"{where}: unsafe path {value!r}")
    tokens: list[str | int] = []
    i = 0
    length = len(text)
    expect_segment = True
    while i < length:
        ch = text[i]
        if ch in "./":
            if expect_segment:
                raise ExpressionError(f"{where}: empty path segment in {value!r}")
            i += 1
            expect_segment = True
            continue
        match = _KEY_RE.match(text, i)
        if match:
            key = match.group(0)
            if key.startswith("__"):
                raise ExpressionError(f"{where}: unsafe path key {key!r}")
            tokens.append(key)
            i = match.end()
            expect_segment = False
            while i < length and text[i] == "[":
                idx_match = _INDEX_RE.match(text, i)
                if not idx_match:
                    raise ExpressionError(f"{where}: invalid array index in {value!r}")
                tokens.append(int(idx_match.group(1)))
                i = idx_match.end()
            continue
        raise ExpressionError(f"{where}: invalid path {value!r}")
    if expect_segment or not tokens:
        raise ExpressionError(f"{where}: invalid path {value!r}")
    return tuple(tokens)


def resolve_path(base, tokens: tuple[str | int, ...] | None):
    if tokens is None:
        return False, None
    current = base
    for token in tokens:
        if isinstance(token, int):
            if not isinstance(current, list) or token >= len(current):
                return False, None
            current = current[token]
        else:
            if not isinstance(current, dict) or token not in current:
                return False, None
            current = current[token]
        if current is None:
            return False, None
    return True, current


def value_present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def _truthy(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return bool(value)


@dataclass
class Token:
    kind: str
    value: object
    pos: int


@dataclass
class PathNode:
    tokens: tuple[str | int, ...]
    raw: str


@dataclass
class LiteralNode:
    value: object


@dataclass
class CallNode:
    name: str
    argument: object


@dataclass
class UnaryNode:
    op: str
    operand: object


@dataclass
class BinaryNode:
    op: str
    left: object
    right: object


def _tokenize(text: str, where: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "()":
            tokens.append(Token(ch, ch, i))
            i += 1
            continue
        if text.startswith(("==", "!=", "<=", ">=", "&&", "||"), i):
            piece = text[i : i + 2]
            op = {"&&": "and", "||": "or"}.get(piece, piece)
            tokens.append(Token("OP", op, i))
            i += 2
            continue
        if ch in "<>!":
            if ch == "!":
                tokens.append(Token("OP", "not", i))
            else:
                tokens.append(Token("OP", ch, i))
            i += 1
            continue
        if ch in "\"'":
            quote = ch
            i += 1
            chars: list[str] = []
            while i < n and text[i] != quote:
                if text[i] == "\\":
                    i += 1
                    if i >= n:
                        raise ExpressionError(f"{where}: unterminated string literal")
                    chars.append(_STRING_ESCAPES.get(text[i], text[i]))
                else:
                    chars.append(text[i])
                i += 1
            if i >= n:
                raise ExpressionError(f"{where}: unterminated string literal")
            i += 1
            tokens.append(Token("LITERAL", "".join(chars), i))
            continue
        number = _NUMBER_RE.match(text, i)
        if number:
            raw = number.group(0)
            value = float(raw) if "." in raw else int(raw)
            tokens.append(Token("LITERAL", value, i))
            i = number.end()
            continue
        # Words, dotted paths, optional array indexes.
        if _KEY_RE.match(text, i):
            start = i
            match = _KEY_RE.match(text, i)
            assert match is not None
            word = match.group(0)
            if word.startswith("__"):
                raise ExpressionError(f"{where}: unsafe expression identifier {word!r}")
            i = match.end()
            if word in ("and", "or", "not"):
                tokens.append(Token("OP", word, start))
                continue
            if word in ("true", "True"):
                tokens.append(Token("LITERAL", True, start))
                continue
            if word in ("false", "False"):
                tokens.append(Token("LITERAL", False, start))
                continue
            if word in ("null", "None", "none"):
                tokens.append(Token("LITERAL", None, start))
                continue
            # Function call?
            save = i
            while i < n and text[i].isspace():
                i += 1
            if i < n and text[i] == "(":
                if word not in ("present", "missing", "exists", "empty"):
                    raise ExpressionError(f"{where}: unknown expression function {word!r}")
                tokens.append(Token("FUNC", word, start))
                continue
            i = save
            path_text = text[start:i]
            # Continue dotted path and indexes.
            while i < n:
                if text[i] == ".":
                    key_match = _KEY_RE.match(text, i + 1)
                    if not key_match:
                        raise ExpressionError(f"{where}: invalid path in expression")
                    key = key_match.group(0)
                    if key.startswith("__"):
                        raise ExpressionError(f"{where}: unsafe expression path {path_text}")
                    i = key_match.end()
                    continue
                if text[i] == "[":
                    idx_match = _INDEX_RE.match(text, i)
                    if not idx_match:
                        raise ExpressionError(f"{where}: invalid array index in expression")
                    i = idx_match.end()
                    continue
                break
            raw_path = text[start:i]
            try:
                parsed = parse_path(raw_path, where)
            except ExpressionError as exc:
                raise ExpressionError(f"{where}: {exc}") from exc
            tokens.append(Token("PATH", PathNode(parsed, raw_path), start))
            continue
        raise ExpressionError(f"{where}: unexpected character {ch!r}")
    tokens.append(Token("EOF", None, n))
    return tokens


class _Parser:
    def __init__(self, tokens: list[Token], where: str):
        self.tokens = tokens
        self.pos = 0
        self.where = where

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def take(self) -> Token:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def parse(self):
        node = self.parse_or()
        if self.peek().kind != "EOF":
            raise ExpressionError(
                f"{self.where}: unexpected token {self.peek().value!r}"
            )
        return node

    def parse_or(self):
        node = self.parse_and()
        while self.peek().kind == "OP" and self.peek().value == "or":
            self.take()
            node = BinaryNode("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.peek().kind == "OP" and self.peek().value == "and":
            self.take()
            node = BinaryNode("and", node, self.parse_not())
        return node

    def parse_not(self):
        if self.peek().kind == "OP" and self.peek().value == "not":
            self.take()
            return UnaryNode("not", self.parse_not())
        return self.parse_compare()

    def parse_compare(self):
        node = self.parse_primary()
        if self.peek().kind == "OP" and self.peek().value in ("==", "!=", "<", "<=", ">", ">="):
            op = self.take().value
            right = self.parse_primary()
            return BinaryNode(op, node, right)
        return node

    def parse_primary(self):
        token = self.peek()
        if token.kind == "LITERAL":
            self.take()
            return LiteralNode(token.value)
        if token.kind == "PATH":
            self.take()
            return token.value
        if token.kind == "FUNC":
            name = self.take().value
            if self.peek().kind != "(":
                raise ExpressionError(f"{self.where}: expected '(' after {name}")
            self.take()
            argument = self.parse_or()
            if self.peek().kind != ")":
                raise ExpressionError(f"{self.where}: expected ')' after {name} argument")
            self.take()
            return CallNode(name, argument)
        if token.kind == "(":
            self.take()
            node = self.parse_or()
            if self.peek().kind != ")":
                raise ExpressionError(f"{self.where}: expected ')'")
            self.take()
            return node
        raise ExpressionError(f"{self.where}: expected expression")

    def parse_function_argument(self):
        # The function parser uses parse_or; path arguments arrive as PathNode.
        return self.parse_or()


@dataclass
class Expression:
    source: str
    ast: object


def parse_expression(value, where: str = "condition") -> Expression:
    if not isinstance(value, str) or not value.strip():
        raise ExpressionError(f"{where}: expression must be a non-empty string")
    tokens = _tokenize(value, where)
    parser = _Parser(tokens, where)
    ast = parser.parse()
    # Validate function arity by AST shape (all functions take one primary arg).
    return Expression(source=value, ast=ast)


def _eval(node, base):
    if isinstance(node, LiteralNode):
        return node.value
    if isinstance(node, PathNode):
        _, value = resolve_path(base, node.tokens)
        return value
    if isinstance(node, CallNode):
        if node.name in ("present", "exists"):
            if isinstance(node.argument, PathNode):
                found, value = resolve_path(base, node.argument.tokens)
            elif isinstance(node.argument, LiteralNode):
                found, value = True, node.argument.value
            else:
                value = _eval(node.argument, base)
                found = value is not None
            return bool(found and value_present(value))
        if node.name == "missing":
            if isinstance(node.argument, PathNode):
                found, value = resolve_path(base, node.argument.tokens)
            elif isinstance(node.argument, LiteralNode):
                found, value = True, node.argument.value
            else:
                value = _eval(node.argument, base)
                found = value is not None
            return not bool(found and value_present(value))
        if node.name == "empty":
            if isinstance(node.argument, PathNode):
                found, value = resolve_path(base, node.argument.tokens)
            else:
                value = _eval(node.argument, base)
                found = value is not None
            return not bool(found and value_present(value))
        raise ExpressionError(f"unknown expression function {node.name!r}")
    if isinstance(node, UnaryNode):
        if node.op == "not":
            return not _truthy(_eval(node.operand, base))
        raise ExpressionError(f"unknown unary operator {node.op!r}")
    if isinstance(node, BinaryNode):
        if node.op == "and":
            left = _eval(node.left, base)
            return _eval(node.right, base) if _truthy(left) else left
        if node.op == "or":
            left = _eval(node.left, base)
            return left if _truthy(left) else _eval(node.right, base)
        left = _eval(node.left, base)
        right = _eval(node.right, base)
        if node.op == "==":
            return left == right
        if node.op == "!=":
            return left != right
        if left is None or right is None:
            return False
        if isinstance(left, bool) or isinstance(right, bool):
            return False
        if isinstance(left, (int, float)) and isinstance(right, (int, float)):
            pass
        elif isinstance(left, str) and isinstance(right, str):
            pass
        else:
            return False
        if node.op == "<":
            return left < right
        if node.op == "<=":
            return left <= right
        if node.op == ">":
            return left > right
        if node.op == ">=":
            return left >= right
        raise ExpressionError(f"unknown comparison operator {node.op!r}")
    raise ExpressionError("invalid expression node")


def evaluate_condition(expression: Expression, base) -> bool:
    return _truthy(_eval(expression.ast, base))


def parse_sort_spec(value, where: str = "sortBy") -> tuple[tuple[str | int, ...], bool]:
    if not isinstance(value, str) or not value.strip():
        raise ExpressionError(f"{where}: sort expression must be a non-empty path")
    text = value.strip()
    descending = False
    if text.startswith("-"):
        descending = True
        text = text[1:].strip()
    upper = text.upper()
    if upper.endswith(" DESC"):
        descending = True
        text = text[:-5].strip()
    elif upper.endswith(" ASC"):
        text = text[:-4].strip()
    return parse_path(text, where), descending


def parse_path_only(value, where: str) -> tuple[str | int, ...]:
    if not isinstance(value, str) or not value.strip():
        raise ExpressionError(f"{where}: expression must be a non-empty path")
    return parse_path(value.strip(), where)


def _sort_key_value(value):
    if value is None:
        return (3, "")
    if isinstance(value, bool):
        return (0, int(value))
    if isinstance(value, (int, float)):
        return (1, float(value))
    if isinstance(value, str):
        return (2, value)
    return (4, str(value))


def sort_entries(entries: list, tokens: tuple[str | int, ...], descending: bool = False):
    """Return (entry, original_index) pairs sorted stably by a safe path."""
    indexed = list(enumerate(entries))
    if descending:
        # Stable sort by reversed primary key while keeping original order for ties.
        ranked = sorted(
            indexed,
            key=lambda pair: _sort_key_value(resolve_path(pair[1], tokens)[1]),
            reverse=True,
        )
        # Python reverse reverses equal-key groups; restore original order within equals.
        out: list[tuple[int, object]] = []
        i = 0
        while i < len(ranked):
            j = i + 1
            key = _sort_key_value(resolve_path(ranked[i][1], tokens)[1])
            while j < len(ranked) and _sort_key_value(resolve_path(ranked[j][1], tokens)[1]) == key:
                j += 1
            group = sorted(ranked[i:j], key=lambda pair: pair[0])
            out.extend(group)
            i = j
        return out
    return sorted(
        indexed,
        key=lambda pair: (
            _sort_key_value(resolve_path(pair[1], tokens)[1]),
            pair[0],
        ),
    )


def group_entries(entries: list, tokens: tuple[str | int, ...]):
    """Return stable list of (group_value, [(original_index, entry), ...])."""
    groups: dict[tuple, tuple[object, list]] = {}
    for idx, entry in enumerate(entries):
        _, value = resolve_path(entry, tokens)
        marker = _sort_key_value(value)
        if marker not in groups:
            groups[marker] = (value, [])
        groups[marker][1].append((idx, entry))
    return [
        (groups[marker][0], groups[marker][1])
        for marker in sorted(groups, key=lambda m: m)
    ]
