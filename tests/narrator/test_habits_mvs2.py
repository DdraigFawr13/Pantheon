"""How the last scenes closed, and a line for each person on how they talk (D-235, MV.S2 and MV.S3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import people_talk, reminder
from pantheon.narrator.habits import endings_line
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_story_tools import TAM, next_turn, reason, sworn, with_tam
from tests.narrator.test_loop import WORLD
from tests.test_session import SUGGEST, Game

# Endings ----------------------------------------------------------------------------------------------------


def test_d235_the_endings_line_quotes_each_last_sentence_without_its_odds() -> None:
    scenes = [f"He ran.\n\nIt fell. Something {word} below (no roll)." for word in ("knocked", "bit", "sang")]
    line = endings_line(["Too old to count.", *scenes])
    assert "Something knocked below" in line and "Something bit below" in line
    assert "sang" not in line  # D-252: the scene just written is not read back.
    assert "Too old" not in line and "It fell" not in line and "no roll" not in line


def test_d235_the_reminder_says_how_scenes_closed_once_there_are_three() -> None:
    told = [("I wait.", "He tied the rope.")] * 3
    assert "before the last one closed on: " in reminder(GameState(), told)
    assert "closed on" not in reminder(GameState(), told[:2])


# People -----------------------------------------------------------------------------------------------------

SLOW = "Slow and careful, and answers a question with the price of something."


def people(sim: Any, said: str, last: str = "") -> str:
    assert WORLD.data is not None
    return people_talk(sim.state, WORLD.data, said, [("I wait.", last)], sim.turn)


def test_mvs2_somebody_new_brings_how_they_talk_and_it_comes_back_with_them() -> None:
    sim = sworn()
    assert apply_tool(sim, "introduce_npc", {**TAM, "talks": f"  {SLOW}  "}).accepted
    assert sim.state.npcs[-1].talks == SLOW
    assert replay(sim.events).npcs == sim.state.npcs
    sim = next_turn(sim)
    assert f"Tam: {SLOW}" in people(sim, "I ask Tam about the rope.")
    assert f"Tam: {SLOW}" in people(sim, "I wait.", "Tam put down the rope.")
    assert people(sim, "I look at the tamarisk.") == ""


def test_mvs2_somebody_met_again_without_a_line_is_asked_for_once() -> None:
    sim = with_tam()
    before = sim.state.model_copy(deep=True)
    assert "Tam is back and has no line" in people(sim, "I ask Tam.")
    assert apply_tool(sim, "introduce_npc", {**TAM, "talks": SLOW}).accepted
    assert sim.events[-1] == ("person_talks", {"id": "tam", "talks": SLOW})
    assert len([n for n in sim.state.npcs if n.name == "Tam"]) == 1
    assert "has no line" not in people(sim, "I ask Tam.")
    assert reason(sim, "introduce_npc", {**TAM, "talks": "Loud."}) == "Tam is already known"
    assert sim.state.npcs[-1].talks == SLOW
    assert replay(sim.events, before).npcs == sim.state.npcs
    assert not [line for line in ledger_lines(sim.events) if "price of something" in line]  # Never shown.


def test_mvs2_the_turn_somebody_is_met_does_not_ask_for_their_line() -> None:
    sim = sworn()
    assert apply_tool(sim, "introduce_npc", TAM).accepted
    assert people(sim, "I ask Tam.") == ""


def test_mvs2_somebody_written_in_advance_keeps_the_voice_they_came_with() -> None:
    sim = with_tam()
    sim.state.npcs[-1].written = "somebody"
    assert people(sim, "I ask Tam.") == ""
    assert reason(sim, "introduce_npc", {**TAM, "talks": SLOW}) == "Tam is already known"


# Through the game -------------------------------------------------------------------------------------------


def test_mvs2_session_play_looks_at_three_scenes_though_it_shows_two(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.opening()
    scenes = (
        "She carried the lamp and both of the sacks up from the landing before it was light.",
        "Out on the landing a carter was mending his cart, and he asked her for a hand with the wheel.",
        "Wren ate her bread on the wall and watched the carter drive off along the river.",
    )
    for n, scene in enumerate(scenes):
        assert game("begin", f"[Narrate scene {n}.]")[0] == 0
        code, text = game.narrate(scene)
        assert code == 0 and "Not accepted" not in text, text
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        code, text = game("commit")
        assert code == 0, text
    code, brief = game("begin", "I go on.")
    assert code == 0, brief
    flat = " ".join(brief.split())
    assert f"closed on: {scenes[0]} / {scenes[1]} Vary the phrasing" in flat


def test_repeated_rescue_endings_do_not_require_a_new_subject() -> None:
    scenes = ["She caught the rope.", "He took the strain.", "The knot came free."]
    line = reminder(GameState(), [], scenes=scenes)
    assert "Vary the phrasing" in line
    assert "The same problem can carry several turns" in line
    assert "another kind of thing" not in line


def test_d277_danger_cue_starts_and_ends_with_the_pressure() -> None:
    state = GameState()
    cue = "Give the player a way to deal with the immediate danger"
    assert cue not in reminder(state, [])
    state.pressed = 1
    assert cue in reminder(state, [])
    state.pressed = 0
    assert cue not in reminder(state, [])
