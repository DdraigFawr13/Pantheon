"""MF20.S7 (D-266): the last hour a scene told goes to the narrator, and a night inside a rift is known to
give no rest before it is slept."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import pointers, rifts, told_time
from pantheon.engine.combat import downed_exchange
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.llm.client import LLMReply
from pantheon.llm.mock import MockClient
from pantheon.narrator.assemble import due_lines, latest_rest
from pantheon.narrator.loop import take_turn
from tests import test_strange_rift_d264 as strange
from tests.engine.test_combat import COMBAT, downed, fighting
from tests.engine.test_lessons_d214 import WORLD, begun
from tests.narrator.test_loop import NONE, PROSE, RULES, sworn_state
from tests.narrator.test_loop import SUGGEST as MENU
from tests.narrator.test_loop import WORLD as NARRATED
from tests.test_pointers_d266 import later, told
from tests.test_session import SUGGEST, Game

RECEIPT = "“Mister Venn gave his word at twenty past ten that not a copper of it was paid,” Pell read."
SLEEP = "I lie down across the gate and sleep until morning."


def do(sim: Simulation, tool: str, **args: Any) -> None:
    done = apply_tool(sim, tool, {"reason": "r", **args})
    assert done.accepted, done.reason


def refused(sim: Simulation, tool: str, **args: Any) -> str:
    done = apply_tool(sim, tool, {"reason": "r", **args})
    assert not done.accepted
    return done.reason


def inside() -> Simulation:
    """A character on the first floor of the Sunken Stair."""
    sim = later(begun(), 3)
    sim.state.pointed.append(pointers.TEACHERS)
    do(sim, "travel_to", place="sunken_stair")
    do(sim, "enter_rift", rift="sunken_stair")
    return later(sim)


# The last hour told -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("scene", "found"),
    [
        (RECEIPT, "twenty past ten"),
        ("“Nine o'clock and a quarter,” said Pell.", "Nine o'clock"),
        ("“Two o\u2019clock, less ten minutes,” said Pell.", "Two o\u2019clock"),
        ("It was nearly noon when they came up. The rain had stopped.", "nearly noon"),
        ("The bell struck midnight.", "struck midnight"),
        ("“Six in the morning. Millrace, first floor. Water to the knee,” she read.", "Six in the morning"),
        ("“Two in the afternoon,” she said. “You woke by yourself.”", "Two in the afternoon"),
        ("The clock on the boards showed four in the early morning.", "four in the early morning"),
        ("It was eleven at night, and nobody was about.", "eleven at night"),
        ("It was one o'clock. Later it was half past two.", "half past two"),
    ],
)
def test_d266_an_hour_the_scene_names_is_found(scene: str, found: str) -> None:
    assert found in told_time.hour_in(scene)


@pytest.mark.parametrize(
    "scene",
    [
        "She brings the noon boat over, and I shall simply ask her.",
        "He'll not see Brannock before noon.",
        "“He signed it at ten o'clock yesterday.”",
        "“Come at six o'clock tomorrow.”",
        "“We came down yesterday, at about six in the morning.”",
        "He'll go at six in the morning.",
        "Every evening at five in the evening they change the guard.",
        "It's a four o'clock start, but it's warm.",
        "She worked that day and the two after it, from four in the morning.",
        "He came five past the gate, and ten past the mill.",
        "",
    ],
)
def test_d266_another_day_or_a_plan_is_no_hour_of_the_scene(scene: str) -> None:
    assert told_time.hour_in(scene) == ""


LOOKS_BACK = (
    "“It's twenty-five past two,” she said. “My first line in here has six in the morning beside it.”"
)


def test_d266_an_hour_that_the_scene_only_looks_back_at_is_not_the_last_one() -> None:
    afternoon, morning = 8 * 60 + 25, 10
    assert "twenty-five past two" in told_time.hour_in(LOOKS_BACK, afternoon)
    assert told_time.hour_in("“I wrote six in the morning.”", afternoon) == ""
    assert told_time.hour_in("It was noon when they came up.", afternoon + 60) == ""
    for kept in ("It was six in the morning.", "It was nearly noon.", "“Two in the afternoon,” she said."):
        assert told_time.hour_in(kept, morning)  # The calendar may lag behind the story.
    for kept in (
        "It was three o'clock.",
        "The bell struck midnight.",
        "It was eleven at night.",
        "It was half past two.",
    ):
        assert told_time.hour_in(kept, afternoon)


def test_d266_a_long_sentence_is_cut_around_its_hour() -> None:
    said = told_time.hour_in(f"{'and so ' * 40}it was half past two {'and on ' * 40}")
    assert "half past two" in said and len(said.split()) == told_time.MOST_WORDS


def test_nar08_the_playtests_clock_no_longer_runs_backwards() -> None:
    sim = later(begun(), 56)
    sim.emit("time_advanced", {"minutes": 225, "span": "minutes", "reason": "the reading"})
    told_time.settle(sim, RECEIPT)
    sim = later(sim)
    told_time.settle(sim, "Pell wrote it down.")  # A scene with no hour leaves the last one standing.
    [line] = told_time.lines(sim.state)
    assert "twenty past ten" in line and "when the sheet said about nine in the morning" in line
    assert "Since then a few minutes at most has passed" in line and "later than that one" in line
    assert line in due_lines(sim.state, WORLD, 57)
    sim.emit("time_advanced", {"minutes": 130, "span": "minutes", "reason": "soup"})
    assert "about two hours has passed" in told_time.lines(sim.state)[0]
    do(sim, "advance_time", span="rest")
    assert not any("last hour" in line for line in told_time.lines(sim.state))  # Another day.


def test_nar08_two_days_ago_is_counted_by_the_game() -> None:
    sim = later(begun(), 3)
    do(sim, "travel_to", place="haverstoke")
    assert told_time.lines(sim.state) == []  # All of it today.
    do(sim, "advance_time", span="rest")
    sim = later(sim)
    do(sim, "travel_to", place="tallyhouse_of_brannock")
    sim = later(sim)
    do(sim, "travel_to", place="cinder_ford")
    do(sim, "advance_time", span="rest")
    [line] = told_time.lines(sim.state)
    assert "Haverstoke, two days ago; The Tallyhouse of Brannock, yesterday; Cinder Ford, yesterday" in line
    sim = later(sim)
    do(sim, "advance_time", span="days", count=40)
    assert told_time.lines(sim.state) == []


def test_eng08_the_hour_told_replays_and_an_older_save_has_none() -> None:
    assert GameState().hour_told is None and GameState().reached == []
    after = replay([("hour_told", {"said": "It was nearly noon.", "minutes": 5})], GameState())
    assert after.hour_told is not None and after.hour_told.minutes == 5


def test_d266_no_hour_is_taken_through_a_rifts_door() -> None:
    sim = later(begun(), 3)
    do(sim, "travel_to", place="sunken_stair")
    do(sim, "enter_rift", rift="sunken_stair")
    told_time.settle(sim, RECEIPT)
    assert sim.state.hour_told is None


def test_nar08_after_a_reckoning_the_narrator_hears_the_hour_and_that_it_did_not_move() -> None:
    sim = fighting()
    sim.emit("time_advanced", {"minutes": 11 * 60, "span": "hours", "reason": "the road"})
    downed(sim)
    for _ in range(COMBAT.last_breath_marks):
        summary = downed_exchange(sim)["summary"]
    assert (
        "`hour` is still about five in the afternoon" in summary
        and "how long the character was gone" in summary
    )
    told_time.settle(sim, "She came back lying on stone.")
    [line] = told_time.lines(sim.state)
    assert "woke again when the sheet's `hour` was about five in the afternoon" in line
    sim.emit("time_advanced", {"minutes": 120, "span": "hours", "reason": "the waking"})
    assert "about two hours has passed" in told_time.lines(sim.state)[0]
    told_time.settle(sim, "“Seven in the evening,” said Maud.")
    [line] = told_time.lines(sim.state)
    assert "Seven in the evening" in line and "woke" not in line
    assert replay([("reckoning", {"count": 1})], GameState(minutes=5)).woke_at == 5


def test_d264_a_storys_last_scene_waits_for_the_fight() -> None:
    sim = strange.scenes(strange.inside(), 5)
    assert strange.count(sim)[1] == 1 and "after this scene it is over" in strange.told(sim)
    assert strange.fight(sim, strange.person("Test Baker")) == ""
    brief = strange.told(sim)
    assert "after this scene" not in brief and "this scene is its last" not in brief
    assert "1 scene of it is left after it" in brief and "while the fight runs" in brief
    strange.win(sim, "Test Baker")
    sim = strange.turn(sim)
    assert strange.count(sim)[1] == 1 and "after this scene it is over" in strange.told(sim)


# A night that gives no rest ---------------------------------------------------------------------------------


@pytest.mark.parametrize("span", ["rest", "short_rest", "day"])
def test_eng02_no_rest_inside_a_rift_says_to_tell_the_player_first(span: str) -> None:
    sim = inside()
    why = refused(sim, "advance_time", span=span, count=1)
    assert "before the night, not after" in why and "leave_rift" in why
    do(sim, "advance_time", span="hours", count=8)  # Told as hours, which give nothing back.


def test_eng02_the_other_door_to_a_rest_is_shut_in_a_rift_too() -> None:
    sim = inside()
    do(sim, "apply_effect", kind="damage", source="hazard:a fall")
    hp, minutes = sim.state.hp, sim.state.minutes
    assert "inside a rift" in refused(sim, "apply_effect", kind="heal", source="rest")
    assert (sim.state.hp, sim.state.minutes) == (hp, minutes)
    do(sim, "leave_rift")
    do(sim, "apply_effect", kind="heal", source="rest")
    assert sim.state.hp == sim.state.max_hp


def test_nar08_the_ledger_says_it_once_a_rift_when_a_rest_is_wanted() -> None:
    sim = inside()
    assert told(sim) == []  # Nothing to rest for yet.
    sim.state.mana_spent = sim.state.max_mana // 2 + 1
    [line] = told(sim)
    assert "No night's rest in" in line and "To rest, leave first" in line
    assert told(later(sim)) == []


def test_nar08_a_rare_ability_used_up_is_reason_enough_and_danger_is_not_the_time() -> None:
    sim = inside()
    sim.state.rare_uses = {"fall_upward": 1}
    sim.state.pressed = 1
    assert told(sim) == []
    sim.state.pressed = 0
    assert len(told(sim)) == 1


@pytest.mark.parametrize("said", [SLEEP, "I make camp here.", "I rest until dawn.", "We spend the night."])
def test_nar08_a_night_typed_in_a_rift_is_answered_before_it_is_slept(said: str) -> None:
    sim = inside()
    assert "before the night, not after" in rifts.night_line(sim.state, said)
    assert "before the night, not after" in latest_rest(sim.state, WORLD, said)
    do(sim, "leave_rift")
    assert rifts.night_line(sim.state, said) == ""


def test_nar08_other_moves_in_a_rift_carry_no_word_of_the_night() -> None:
    sim = inside()
    assert rifts.night_line(sim.state, "I look through the rest of the room.") == ""
    assert "gets a rest inside a rift" not in latest_rest(sim.state, WORLD, "I open the door.")


# In play ----------------------------------------------------------------------------------------------------


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_d266_session_play_keeps_the_hour_and_the_next_brief_has_it(game: Game) -> None:
    game.started()
    assert game("begin", "I ask Pell to read it out.")[0] == 0
    assert game.narrate(RECEIPT.replace("Venn", "Orl"))[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0
    code, out = game("commit")
    assert code == 0, out
    code, out = game("begin", "I look down the lane.")
    assert code == 0 and "The last hour a scene told today" in out and "twenty past ten" in out


def test_d266_the_api_loop_keeps_the_hour_too() -> None:
    state, rng = sworn_state()
    client = MockClient([NONE, LLMReply(text=f"{PROSE} It was half past two."), MENU])
    done = take_turn(client, NARRATED, RULES, state, rng, [], "I look down the lane.", 3)
    assert [p["said"] for t, p in done.events if t == "hour_told"] == ["It was half past two."]
