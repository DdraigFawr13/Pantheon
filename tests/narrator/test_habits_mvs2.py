"""Worn habits, how choices are offered, fight length and a line for each person (D-235, MV.S2).

The real scenes are the narrator test scenes kept in `docs/playtests/`, all in the voice before the skill, and
one fight played in the skill's voice before and after this slice (`tests/fixtures/voice/fight.json`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.state import GameState, replay
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import (
    FIGHT_AIM,
    FIGHT_LENGTH,
    VOICED_AIM,
    VOICED_LENGTH,
    people_talk,
    reminder,
)
from pantheon.narrator.habits import (
    Given,
    borrowed,
    choices_line,
    counts,
    ending,
    endings_line,
    given,
    habit_line,
)
from pantheon.narrator.voice import load_voice
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_story_tools import TAM, next_turn, reason, sworn, with_tam
from tests.narrator.test_loop import WORLD
from tests.narrator.test_voice_d235 import switch_on
from tests.test_session import SUGGEST, Game

ROOT = Path(__file__).parents[2]
VOICE = load_voice()
FIGHT = json.loads((ROOT / "tests/fixtures/voice/fight.json").read_text(encoding="utf-8"))
_SCENE = re.compile(r"\*\*Player:\*\*[^\n]*\n\n(.*?)(?=\n#|\n- |\n\n- |\nScene:|\Z)", re.S)


def saved(report: str) -> list[str]:
    scenes = _SCENE.findall((ROOT / "docs/playtests" / report).read_text(encoding="utf-8"))
    assert scenes, report
    return scenes


# Counting ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("habit", "scene", "times"),
    [
        ("italic", "He stopped. *Not again,* he thought. _Not here either._", 2),
        ("italic", "He *knew* that rope.", 0),
        ("comparison", "It hit him like a cart. He sat as if he had been told to, as still as a post.", 3),
        ("comparison", "It was as big as a loaf, and as long as his arm. He would like a drink.", 0),
        ("comparison", '"You look like a drowned cat," she said.', 0),
        ("feeling", "He was very afraid. She felt suddenly relieved.", 2),
        ("feeling", "He checked the bolt twice and talked too much.", 0),
        ("aside", "It was a good plan. He felt well, considering.", 2),
        ("aside", "It was a good deal heavier than it looked.", 0),
        ("mind", "The door waited. The step thought again.", 2),
        ("mind", "The guard waited by the door.", 0),
        ("quip", "He threw the brick as hard as he could at the lamp above the gate. It missed.", 1),
        ("quip", 'He threw the brick at the lamp above the gate. "Missed," said Tam.', 0),
        ("stat", "He pulled with all his Vigor, and it held.", 1),
        ("stat", "Resolve was one thing he had, and the rope held (Vigor fair 60%).", 0),
    ],
)
def test_mvs2_each_habit_is_counted_in_the_telling_alone(habit: str, scene: str, times: int) -> None:
    assert counts(scene)[habit] == times


def test_mvs2_curly_quotes_and_dice_lines_count_as_the_plain_ones() -> None:
    assert counts("\u201cIt went like a cart,\u201d he said.")["comparison"] == 0
    assert counts("***Vigor check: fair 64%, triumph***\n\nHe pulled.") == counts("He pulled.")


def test_mvs2_the_habits_are_found_in_real_scenes_and_not_everywhere() -> None:
    scenes = saved("eval-2026-12-23.md")
    found = [counts(scene) for scene in scenes]
    assert len(scenes) == 60
    for habit in ("comparison", "aside", "italic", "stat", "quip"):
        hits = sum(1 for c in found if c[habit])
        assert 0 < hits < len(scenes) * 0.7, habit
    # A narrator that wears nothing out is told nothing: most real runs of three draw no line at all.
    told = [habit_line(scenes[i : i + 3]) for i in range(0, 60, 5)]
    assert 0 < sum(map(bool, told)) < len(told)


@pytest.mark.parametrize(
    ("last", "stops"),
    [
        ('"Well?" she said. "Are you coming?"', "a question"),
        ("Somebody knocked.", "a noise"),
        ("She held out the other end and waited.", "somebody waiting or looking"),
        ('He sat down. "That was mine."', "a line of talk"),
        ("The cart turned north.", ""),
    ],
)
def test_mvs2_how_a_scene_stops(last: str, stops: str) -> None:
    assert ending(f"He went in.\n\n{last}") == stops


# The one line -----------------------------------------------------------------------------------------------

WORN = "The door waited. The step thought again. The rope decided to hold for the rest of that long day."
PLAIN = "He tied the rope to the ring and pulled until the knot was tight against the iron."


def test_mvs2_one_line_for_the_worst_habit_and_none_once_it_is_dropped() -> None:
    line = habit_line([WORN, WORN, WORN + " It hurt like a burn."])
    assert line.count("[") == 1 and "gave things a mind" in line and "say what the thing did" in line
    assert habit_line([WORN, WORN, PLAIN]) == ""
    assert habit_line([PLAIN] * 3) == "" and habit_line([]) == ""
    assert "italics" in habit_line(["*Not here again,* he thought."])  # One is already too many.


def test_mvs2_only_the_last_three_scenes_count() -> None:
    once = "The door waited until he had gone past it with the lamp and both of the sacks."
    assert habit_line([once] * 3) != ""
    assert habit_line([once, once, PLAIN, PLAIN, once]) == ""


def test_mvs2_the_same_ending_three_times_running_is_named() -> None:
    knocks = [
        f"{PLAIN} {n} men went by with a load of hay.\n\nSomebody knocked." for n in ("Two", "Six", "Ten")
    ]
    assert "ended on a noise" in habit_line(knocks)
    assert habit_line([knocks[0], PLAIN, knocks[2]]) == ""


def test_mvs2_words_taken_from_the_samples_are_named() -> None:
    taken = "He put it down beside her and held the corner flat, since it rolled up again."
    assert borrowed(taken, VOICE.text) and "from the samples" in habit_line([PLAIN, taken], VOICE.text)
    assert borrowed(PLAIN, VOICE.text) == ""
    assert [s for s in FIGHT["after"] if borrowed(s, VOICE.text)] == []


# Choices ----------------------------------------------------------------------------------------------------


def test_mvs2_the_list_near_the_end_is_seen_in_the_real_scenes_that_had_it() -> None:
    """Every scene of this report kept its choices together near the end; the reader's eye says the same."""
    shapes = [given(scene) for scene in saved("eval-2026-12-25-g.md")]
    assert len(shapes) == 15 and all(g is not None and g.late and g.together for g in shapes)
    assert all(given(s) is not None for s in FIGHT["before"])
    after = [given(s) for s in FIGHT["after"]]
    assert after[1] is None and after[2] is None  # In the middle of the fight the game lists the moves.
    assert [g is not None and not g.late for g in after] == [True, False, False, False, True]


def test_mvs2_where_the_marks_stand() -> None:
    way = "He could go round (no roll)."
    text = "One two three four five six seven eight nine ten."
    assert given(f"{text}\n\n{way}") is None
    assert given(f"{text}\n\n{text}\n\n{way} {way}") == Given(late=True, together=True, said=False)
    assert given(f"{way}\n\n{text}\n\n{text}\n\n{way}") == Given(late=False, together=False, said=False)
    said = '"Go round (no roll), or through (Vigor fair 60%)," said Tam.'
    assert given(f"{said}\n\n{text}\n\n{text}") == Given(late=False, together=True, said=True)
    after = '"Go round," said Tam (no roll). "Or go through." (Vigor fair 60%)'  # The mark behind the speech.
    assert given(f"{after}\n\n{text}\n\n{text}") == Given(late=False, together=True, said=True)
    told = '"No," said Tam. He could go round (no roll). He could go through (no roll).'
    assert given(f"{told}\n\n{text}\n\n{text}") == Given(late=False, together=True, said=False)


def test_mvs3_the_brief_asks_for_the_choices_together_near_the_end() -> None:
    """Blind readers marked the voice less clear while its choices were spread out or had their price on a
    tail (MV.S3, long test); the owner put them back together (2026-12-25)."""
    for line in (choices_line([], 0), choices_line([PLAIN], 1, fight=True)):
        assert "together in one paragraph near the end" in line and "naming who loses what" in line
    assert choices_line([], 0) != choices_line([], 1)  # Scenes don't all close alike.


def test_mvs3_the_brief_says_so_when_the_last_scene_put_its_choices_elsewhere() -> None:
    way = "He could go round (no roll)."
    spread = f"{way}\n\n{PLAIN}\n\n{PLAIN}\n\n{way}"
    assert "The last scene gave its choices from early on, spread out" in choices_line([spread], 4)
    kept = choices_line(saved("eval-2026-12-25-g.md")[:3], 4)
    assert kept.startswith("[Choices in this scene: ") and kept.count("[") == 1
    assert choices_line([], 0).startswith("[Choices in this scene: ")
    assert choices_line([PLAIN], 0, fight=True).startswith("[If this turn ended the fight")


# The reminder -----------------------------------------------------------------------------------------------


def in_fight(state: GameState) -> GameState:
    return state.model_copy(update={"fight": object()})


def test_mvs2_a_turn_of_a_fight_is_shorter_and_lists_no_moves() -> None:
    state = sworn().state
    recent = [("I wait.", PLAIN)]
    calm = reminder(recent, VOICE, state=state, turn=3)
    fight = reminder(recent, VOICE, state=in_fight(state), turn=3)
    assert VOICED_LENGTH in calm and FIGHT_LENGTH not in calm and f"near {VOICED_AIM}." in calm
    assert FIGHT_LENGTH in fight and VOICED_LENGTH not in fight and f"near {FIGHT_AIM}." in fight
    assert "so list none" in fight and "so list none" not in calm
    assert "Choices in this scene" in calm and "Choices in this scene" not in fight


def test_mvs2_a_trials_step_says_itself_how_the_scene_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    state = sworn().state
    monkeypatch.setattr(GameState, "in_trial", property(lambda _: True))
    assert "Choices in this scene" not in reminder([], VOICE, state=state, turn=3)


def test_d235_with_the_voice_off_people_and_endings_are_told_but_no_habit() -> None:
    """The owner's 12 scenes in today's voice closed on a noise or a threat, and everybody talked alike."""
    sim = with_tam()
    worn = [("I wait.", WORN)] * 3
    today = reminder(worn, None, state=sim.state, turn=3)
    assert "before the last one closed on: " in today and "Choices in this scene" not in today
    assert "closed on" not in reminder(worn[:2], None, state=sim.state, turn=3)
    assert "[The last three scenes" in reminder(worn, VOICE, state=sim.state, turn=3)
    assert people(sim, "I ask Tam.", voice=None) == people(sim, "I ask Tam.") != ""


def test_d235_the_endings_line_quotes_each_last_sentence_without_its_odds() -> None:
    scenes = [f"He ran.\n\nIt fell. Something {word} below (no roll)." for word in ("knocked", "bit", "sang")]
    line = endings_line(["Too old to count.", *scenes])
    assert "Something knocked below" in line and "Something bit below" in line
    assert "sang" not in line  # D-252: the scene just written is not read back.
    assert "Too old" not in line and "It fell" not in line and "no roll" not in line


# People -----------------------------------------------------------------------------------------------------

SLOW = "Slow and careful, and answers a question with the price of something."


def people(sim: Any, said: str, last: str = "", voice: Any = VOICE) -> str:
    assert WORLD.data is not None
    return people_talk(voice, sim.state, WORLD.data, said, [("I wait.", last)], sim.turn)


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
    switch_on(tmp_path)
    worn = (
        "The door waited until she had gone past it with the lamp and both of the sacks.",
        "Out on the landing a carter was mending his cart, and the river thought about coming up to help.",
        "Wren ate her bread on the wall, and the rope refused to dry in all that wind off the water.",
    )
    for n, scene in enumerate(worn):
        assert game("begin", f"[Narrate scene {n}.]")[0] == 0
        code, text = game.narrate(scene)
        assert code == 0 and "Not accepted" not in text, text
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        code, text = game("commit")
        assert code == 0, text
    code, brief = game("begin", "I go on.")
    assert code == 0, brief
    flat = " ".join(brief.split())
    assert "The last three scenes gave things a mind" in flat and "Choices in this scene" in flat
