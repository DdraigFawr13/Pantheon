"""Reveal-gate grammar (architecture section 7). Parsed to a tree and evaluated; never passed to eval.

    expr       := or_expr
    or_expr    := and_expr ("or" and_expr)*
    and_expr   := not_expr ("and" not_expr)*
    not_expr   := "not" not_expr | atom
    atom       := "(" expr ")" | value (OP value)?
    value      := path | number | string | "true" | "false"
    OP         := >= <= > < == !=

A bare path is true when its value is set and truthy. A missing path compares as false. A path segment after a
dot may start with a digit (`hook.3.resolved`, M4.S1).
"""

from __future__ import annotations

import operator
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

_TOKEN = re.compile(
    r"\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<str>\"[^\"]*\")|(?P<op>>=|<=|==|!=|>|<)"
    r"|(?P<paren>[()])|(?P<name>[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*))"
)
_KEYWORDS = {"and", "or", "not", "true", "false"}


class GateError(ValueError):
    """A reveal gate that does not parse."""


@dataclass(frozen=True)
class Node:
    kind: str  # "or", "and", "not", "cmp", "path", "lit"
    children: tuple[Node, ...] = ()
    value: Any = None

    def paths(self) -> set[str]:
        found = {self.value} if self.kind == "path" else set()
        for child in self.children:
            found |= child.paths()
        return found


def _tokenize(text: str) -> list[tuple[str, str]]:
    tokens, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise GateError(f"unexpected text at {pos}: {text[pos : pos + 12]!r}")
        kind = m.lastgroup or ""
        tokens.append((kind, m.group(kind)))
        pos = m.end()
    if not tokens:
        raise GateError("empty gate")
    return tokens


class _Parser:
    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens, self.i = tokens, 0

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        tok = self.peek()
        if tok is None:
            raise GateError("gate ends too early")
        self.i += 1
        return tok

    def keyword(self, word: str) -> bool:
        tok = self.peek()
        if tok == ("name", word):
            self.i += 1
            return True
        return False

    def expr(self) -> Node:
        node = self.and_expr()
        while self.keyword("or"):
            node = Node("or", (node, self.and_expr()))
        return node

    def and_expr(self) -> Node:
        node = self.not_expr()
        while self.keyword("and"):
            node = Node("and", (node, self.not_expr()))
        return node

    def not_expr(self) -> Node:
        if self.keyword("not"):
            return Node("not", (self.not_expr(),))
        return self.atom()

    def atom(self) -> Node:
        if self.peek() == ("paren", "("):
            self.take()
            node = self.expr()
            if self.take() != ("paren", ")"):
                raise GateError("missing closing parenthesis")
            return node
        left = self.value()
        tok = self.peek()
        if tok is not None and tok[0] == "op":
            self.take()
            return Node("cmp", (left, self.value()), tok[1])
        return left

    def value(self) -> Node:
        kind, text = self.take()
        if kind == "num":
            return Node("lit", value=float(text) if "." in text else int(text))
        if kind == "str":
            return Node("lit", value=text[1:-1])
        if kind == "name" and text in ("true", "false"):
            return Node("lit", value=text == "true")
        if kind == "name" and text not in _KEYWORDS:
            return Node("path", value=text)
        raise GateError(f"expected a value, got {text!r}")


def parse(text: str) -> Node:
    parser = _Parser(_tokenize(text))
    node = parser.expr()
    if parser.peek() is not None:
        raise GateError(f"unexpected {parser.peek()[1]!r} after a complete gate")  # type: ignore[index]
    return node


type _Read = Callable[[dict[str, Any]], Any]


def _reader(node: Node) -> _Read:
    """Reads a path's value, or gives the literal."""
    if node.kind != "path":
        return lambda state: node.value
    parts = tuple(node.value.split("."))

    def read(state: dict[str, Any]) -> Any:
        current: Any = state
        for part in parts:
            if not isinstance(current, dict) or part not in current:
                return None
            current = current[part]
        return current

    return read


_COMPARE = {
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
    "==": operator.eq,
    "!=": operator.ne,
}


def compiled(node: Node) -> Callable[[dict[str, Any]], bool]:
    """The gate as one function of the state, for a gate that is asked many times: each event of a fight is
    held against every hidden title it could earn."""
    if node.kind in ("or", "and"):
        tests, stops = tuple(compiled(c) for c in node.children), node.kind == "or"

        def either(state: dict[str, Any]) -> bool:
            for test in tests:
                if test(state) is stops:  # A true one settles an "or", a false one an "and".
                    return stops
            return not stops

        return either
    if node.kind == "not":
        inner = compiled(node.children[0])
        return lambda state: not inner(state)
    if node.kind == "cmp":
        (left, right), compare = (_reader(c) for c in node.children), _COMPARE[node.value]

        def holds(state: dict[str, Any]) -> bool:
            a, b = left(state), right(state)
            if a is None or b is None:
                return False
            try:
                return bool(compare(a, b))
            except TypeError:
                return False

        return holds
    read = _reader(node)
    return lambda state: bool(read(state))


def evaluate(node: Node, state: dict[str, Any]) -> bool:
    return compiled(node)(state)
