"""How the last scenes closed, and a line for each person on how they talk (D-235, MV.S2 and MV.S3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import people_talk, reminder
from pantheon.narrator.habits import (
    bare_talk,
    bare_talk_line,
    endings_line,
    feelings_line,
    question_line,
    score_line,
)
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
    assert f"closed on: {scenes[0]} / {scenes[1]} End this one" in flat


# What the last scenes said was felt, and the question at the end (MF21.S5, D-309) --------------------------


def test_mf21_the_brief_lists_the_feelings_the_last_five_scenes_named() -> None:
    scenes = ["She was proud."] + ["He was so relieved that he sat down."] * 2
    scenes += [
        '"I am furious," said Osk.',
        "Wren was afraid of the step, and glad of the lamp.",
        "It rained.",
    ]
    line = feelings_line(scenes)
    assert "relief (2 times), fear, gladness" in line and "last 5 scenes" in line
    assert "pride" not in line and "anger" not in line  # Too old, and only said aloud.
    assert feelings_line(["It rained."]) == ""


def test_mf21_a_rivals_boast_rests_for_five_scenes() -> None:
    plain = '"Who was that?" said Osk. "The first boat leaves at noon."'  # A first that nobody claims.
    for boast in ("That's one to me!", "I was first out, ask anybody.", "So we call it even?", "I'd win."):
        line = score_line(["It rained.", f'"{boast}" said Osk.', plain])
        assert "in 1 of the last 3 scenes" in line, boast
    assert score_line([plain, "She was first at the door."]) == ""  # Only what is said aloud.
    old = ['"I was first," said Osk.', *[plain] * 5]
    assert score_line(old) == ""
    assert "kept score aloud" in reminder(GameState(), [("I wait.", old[0])])


def test_mf21_a_scene_that_closed_on_a_question_is_followed_by_one_that_does_not() -> None:
    asks = 'He tied the rope.\n\n"Will you hold it?" said Osk.\n\nWren could hold it, or go home (no roll).'
    early = '"Will you hold it?" said Osk.\n\nShe held it.\n\nThe rain stopped.'
    assert "without one" in question_line(["It rained.", asks])
    assert question_line([asks, early]) == question_line([]) == ""
    curly = "“Who's there?” said Osk."
    assert question_line([curly])


def test_mf21_both_reach_the_brief_of_either_way_to_play() -> None:
    told = [("I wait.", 'Wren was afraid.\n\n"Are you coming?" said Osk.')]
    brief = reminder(GameState(), told)
    assert "named outright: fear." in brief and "closed on a question" in brief


# Talk with something to see around it (D-313) -------------------------------------------------------------

BARE = '"Where is it?"\n\n"Down there," said Benn.\n\n"How far?"\n\nHe pointed. "Two flights. Mind the eels."'
SEEN = (
    '"Where is it?"\n\nBenn leaned off the step and felt about in the water. "Down there, two flights."\n\n'
    'Sorrel wiped her palm down his sleeve and left a black streak. "Then I go first."'
)


HOUND = {"name": "Test Hound", "threat": "minion", "tier": 0, "creature": "dog"}


def test_d313_bare_talk_counts_spoken_passages_with_nothing_around_them() -> None:
    assert bare_talk(BARE) == (4, 4) and bare_talk(SEEN) == (1, 3)
    assert bare_talk(BARE.replace('"', "\u201c", 1).replace('"', "\u201d", 1)) == (4, 4)
    assert bare_talk("He ran down to the water.") == (0, 0)


def test_d313_the_line_comes_after_a_bare_talk_only() -> None:
    assert "4 of 4 spoken passages" in bare_talk_line([SEEN, BARE])
    assert bare_talk_line([BARE, SEEN]) == bare_talk_line([]) == ""
    assert bare_talk_line(['"Up!"\n\n"Run!"']) == ""  # Two cries are no conversation.
    half = '"Where?"\n\n"There."\n\n' + SEEN.split("\n\n", 1)[1]
    assert bare_talk(half) == (2, 4) and bare_talk_line([half]) == ""


def test_d313_the_brief_says_it_outside_a_fight_only() -> None:
    told = [("I ask.", BARE)]
    assert "4 of 4 spoken passages" in reminder(GameState(), told)
    sim = sworn()
    assert apply_tool(sim, "start_fight", {"foes": [HOUND], "reason": "it comes"}).accepted
    assert sim.state.fight is not None and "spoken passages" not in reminder(sim.state, told)
