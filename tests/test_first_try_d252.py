"""Saves that go through at the first try (MF17.S5, D-252): who is there as one line, and a tool list that is
read whole."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.leftoff import listed
from pantheon.engine.tools import apply_tool, tool_definition
from pantheon.narrator.loop import SCRIBE_TOOLS
from tests.test_session import Game
from tests.test_story_keeps_its_word_d242 import DATA, NOW, WAYS, sworn

SCREEN = 30_000  # Characters of a long output that a narrator sees at once.


@pytest.mark.parametrize(
    ("line", "entries"),
    [
        ("Sorrel Calloway", ["Sorrel Calloway"]),
        ("Osk, the miller's boy", ["Osk, the miller's boy"]),
        ("the woman with the rope, a carter", ["the woman with the rope, a carter"]),
        # Both were written by narrators whose list was cut (2026-12-26).
        (
            "Sorrel Calloway on the next slab; Edric Pell at the gap above",
            ["Sorrel Calloway on the next slab", "Edric Pell at the gap above"],
        ),
        (
            "Sorrel Calloway, pinned beside Rook; Edric Pell, at the top of the hole",
            ["Sorrel Calloway, pinned beside Rook", "Edric Pell, at the top of the hole"],
        ),
        ("", []),
    ],
)
def test_d252_people_on_one_line_are_the_list_they_plainly_are(line: str, entries: list[str]) -> None:
    assert listed(line) == entries


@pytest.mark.parametrize(
    "line",
    [
        "Sorrel Calloway, Edric Pell",  # Two people, or one called "Edric Pell" by trade?
        "Sorrel and Edric",
        "Sorrel, the cook, Edric",
        "Osk, the miller's boy; Sorrel and Edric",
        "Sorrel\nEdric",
        "nobody",
        "No one but Rook",
    ],
)
def test_d252_a_line_that_reads_two_ways_is_refused_and_says_what_to_write(line: str) -> None:
    sim = sworn()
    before = len(sim.events)
    refused = apply_tool(sim, "suggest_actions", {**WAYS, "now": NOW, "here": line})
    assert not refused.accepted and len(sim.events) == before
    assert refused.reason == 'here: write a list, one entry each, such as ["one", "two"]'


def test_d252_a_line_of_people_is_kept_as_two_people() -> None:
    sim = sworn()
    line = "Tam Reed, a porter; Osk, the miller's boy"
    assert apply_tool(sim, "suggest_actions", {**WAYS, "now": NOW, "here": line}).accepted
    assert sim.state.moment is not None
    assert [(p.name, p.role) for p in sim.state.moment.here][1] == ("Osk", "the miller's boy")


def test_d252_an_odd_gift_is_offered_with_no_check() -> None:
    gift = {
        "label": "Step through shadow to the far side",
        "purpose": "cross",
        "target": "the pit",
        "check": {"stat": "agility", "difficulty": "routine", "challenge_tier": 1, "skill": "gift"},
    }
    call = {**WAYS, "actions": [*WAYS["actions"][:2], gift]}
    refused = apply_tool(sworn(), "suggest_actions", call)
    assert not refused.accepted and "leave out check and purpose" in refused.reason


@pytest.fixture
def printed(tmp_path: Path, capsys: Any) -> str:
    game = Game(tmp_path, capsys)
    game.started()
    return game("tools")[1]


def test_d252_what_most_turns_need_is_on_the_first_screen(printed: str) -> None:
    seen = [json.loads(line)["name"] for line in printed[:SCREEN].splitlines()[:-1]]
    assert seen[:2] == ["request_check", "suggest_actions"]
    for name in ("introduce_npc", "register_hook", "remember_deed", "start_fight", "cast"):
        assert name in seen


def test_d252_the_short_list_leaves_no_tool_field_or_word_out(printed: str) -> None:
    lines = {d["name"]: d for d in map(json.loads, printed.splitlines())}
    assert set(SCRIBE_TOOLS) <= set(lines)
    for name, shown in lines.items():
        full = tool_definition(name, DATA)
        assert shown["description"] == full["description"]
        schema, whole = shown["input_schema"], full["input_schema"]
        assert schema.get("required") == whole.get("required")
        assert schema.get("properties", {}).keys() == whole.get("properties", {}).keys()
        for field, told in whole.get("properties", {}).items():
            assert schema["properties"][field].get("description") == told.get("description")
            assert schema["properties"][field].get("enum") == told.get("enum") or "anyOf" in told
    action = lines["suggest_actions"]["input_schema"]["properties"]["actions"]["items"]
    assert "request_check's" in action["properties"]["check"]["description"]
    assert "fight_move's" in action["properties"]["fight"]["description"]
    assert action["required"] == ["label"]
