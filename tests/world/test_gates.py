"""Reveal-gate grammar (architecture section 7): comparisons, and/or/not, parentheses, paths. No eval."""

import pytest

from pantheon.world.gates import GateError, compiled, evaluate, parse

STATE = {
    "tier": 3,
    "standing": {"ilvane": 45},
    "flags": {"rifts_closed": 1, "met": True, "unwritten_path": False},
}


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("tier >= 3", True),
        ("tier > 3", False),
        ("tier >= 3 and standing.ilvane >= 40 and flags.rifts_closed >= 1", True),
        ("flags.met", True),
        ("flags.unwritten_path", False),
        ("flags.missing", False),
        ("not flags.missing", True),
        ("flags.met and (tier >= 5 or flags.unwritten_path)", False),
        ("flags.met and (tier >= 2 or flags.unwritten_path)", True),
        ("standing.missing >= 0", False),
        ("tier == 3", True),
        ("tier != 3", False),
        ('location.region == "ford_reaches"', False),
        ("flags.met == true", True),
        ("flags.unwritten_path == false", True),
        ("flags.met == false", False),
        ('tier >= "x"', False),
        ('"x" < tier', False),
    ],
)
def test_gate_evaluation(expr: str, expected: bool) -> None:
    assert evaluate(parse(expr), STATE) is expected


@pytest.mark.parametrize(
    "expr",
    ["__import__('os')", "tier >=", "tier >= 3 and", "(tier >= 3", "(tier >= 3 and flags.met", "tier >= 3)", "tier; drop", "a.b()", ""],
)
def test_gate_rejects_bad_input(expr: str) -> None:
    with pytest.raises(GateError):
        parse(expr)


def test_gate_missing_close_paren_is_named() -> None:
    with pytest.raises(GateError, match="missing closing parenthesis"):
        parse("flags.met and (tier >= 2 flags.met")


def test_gate_paths_lists_every_path() -> None:
    assert parse("flags.a and (tier >= 2 or not standing.x > 1)").paths() == {"flags.a", "tier", "standing.x"}


def test_a_compiled_gate_reads_each_state_it_is_given() -> None:
    """D-219: a gate is built once and asked of many states, so nothing of one may stay for the next."""
    gate = compiled(parse("flags.met and (tier >= 5 or not flags.unwritten_path)"))
    assert gate(STATE) is True
    assert gate({**STATE, "flags": {"met": True, "unwritten_path": True}}) is False
    assert gate({"tier": 5, "flags": {"met": 1, "unwritten_path": True}}) is True
    assert gate({}) is False
    assert gate(STATE) is True
