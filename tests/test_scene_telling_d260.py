"""MV.S5c (D-260): a scene that reaches a floor or a foe is told by a narrator who has read what it is like,
and each scene is asked for the length its moment is worth."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.state import GameState
from pantheon.narrator import arrivals, lengths
from pantheon.narrator.assemble import _PROMPT, reminder
from pantheon.storage.db import Database
from tests.engine.test_rest_skills_regions import call, turn
from tests.narrator.test_places_and_monsters_d260 import BELOW, PACK, STAIR, TOP, codex, fighting, inside
from tests.test_finish_d160 import SUGGESTED, finish, turn_file
from tests.test_session import Game

PROSE = "The steps went down into the dark, and the water ran beside them."
GO_IN = {"name": "enter_rift", "args": {"rift": STAIR.id, "reason": "down the steps"}}
RATS = {
    "name": "start_fight",
    "args": {
        "foes": [
            {"name": f"Rat {n}", "tier": 1, "threat": "minion", "kind": k} for n, k in enumerate(PACK, 1)
        ],
        "reason": "they come",
    },
}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    """A game at the mill, one step above the Sunken Stair, with a turn begun."""
    game = Game(tmp_path, capsys)
    game.started()
    code, out = game("begin", "I walk to the mill")
    assert code == 0, out
    there = {"name": "travel_to", "args": {"place": STAIR.place, "reason": "the mill"}}
    if game.state()[0].place != STAIR.place:
        code, out = finish(
            game, "She came to the mill and stopped at the top of the steps.", [there, SUGGESTED]
        )
        assert code == 0, out
        assert game("begin", "I go down the steps")[0] == 0
    return game


def look(game: Game, *calls: dict[str, Any]) -> tuple[int, str]:
    path = game.db.with_name("calls.json")
    path.write_text(json.dumps(calls), encoding="utf-8")
    code, out = game("look", str(path))
    return code, " ".join(out.split())


def test_d260_look_describes_the_floor_the_calls_reach_and_records_nothing(game: Game) -> None:
    before = game.state()
    code, out = look(game, GO_IN)
    assert code == 0 and TOP.text in out and BELOW.text not in out
    assert game.state() == before and turn_file(game)["calls"] == [] and not turn_file(game)["rejections"]
    code, out = finish(game, PROSE, [GO_IN, SUGGESTED])
    assert code == 0, out  # Seen first, so nothing stops it.
    assert "(300 to 400 words asked)" in out


def test_d260_look_describes_the_foes_of_the_fight_the_calls_start(game: Game) -> None:
    code, out = look(game, GO_IN, RATS)
    assert code == 0 and out.count(codex("mill_rats")) == 1 and TOP.text in out


def test_d260_look_tells_nothing_of_a_floor_that_cannot_be_reached_now(game: Game) -> None:
    down = {"name": "descend", "args": {"reason": "further"}}
    for calls in ((down,), (GO_IN, down)):  # Not inside; then not clear.
        code, out = look(game, *calls)
        assert code == 1 and "would be refused" in out
        assert not [f.n for f in STAIR.floors if f.text in out]
    assert not turn_file(game)["rejections"]


def test_d260_finish_stops_once_when_the_scene_was_written_unseen(game: Game) -> None:
    code, out = finish(game, PROSE, [GO_IN, SUGGESTED])
    assert code == 1 and TOP.text in " ".join(out.split()) and "no try was used" in out
    held = turn_file(game)
    assert held["calls"] == [] and held["narration"] is None and not held["rejections"]
    code, out = finish(game, PROSE + " They were slick.", [GO_IN, SUGGESTED])
    assert code == 0, out


def test_d260_what_look_described_is_where_the_scene_goes(game: Game) -> None:
    assert look(game, GO_IN)[0] == 0
    code, out = finish(game, PROSE, [SUGGESTED])
    assert code == 1 and "no longer lead there" in out
    assert game("abandon")[0] == 0  # The player can still turn back.


SWIM = {"stat": "agility", "difficulty": "heroic", "challenge_tier": 1, "stakes": "a cold bath"}
STAYED = "She let go of the rail.\n\n<<CHECK>>\n\nShe hauled herself back onto the top step, soaked."


def looked_then_failed(game: Game) -> None:
    """The floor was looked at before the roll that keeps the character from it."""
    assert look(game, GO_IN)[0] == 0
    code, out = game("tool", "request_check", json.dumps(SWIM))
    assert code == 0, out
    code, out = game("go")
    assert code == 0, out


def test_d315_after_a_failed_roll_the_scene_may_stay_behind(game: Game) -> None:
    looked_then_failed(game)
    code, out = finish(game, STAYED, [SUGGESTED])
    words = " ".join(out.split())  # Asked once, since the calls may also have been forgotten.
    assert code == 1 and "no try was used" in words and "run the same `session finish` again" in words
    assert turn_file(game)["narration"] is None and not turn_file(game)["rejections"]
    turn_before = game.state()[1]
    code, out = finish(game, STAYED, [SUGGESTED])
    assert code == 0, out
    state, now = game.state()
    assert now == turn_before + 1 and state.rift is None and state.place == STAIR.place
    with Database.open(game.db) as db:
        rolled = [
            e["payload"] for e in db.events(db.latest_timeline() or "") if e["type"] == "check_resolved"
        ]
    assert rolled[-1]["outcome"] == "failure"


def test_d315_after_a_roll_the_scene_may_still_go_where_it_looked(game: Game) -> None:
    looked_then_failed(game)
    assert finish(game, STAYED, [SUGGESTED])[0] == 1  # The calls were forgotten.
    code, out = finish(game, STAYED, [GO_IN, SUGGESTED])
    assert code == 0, out
    run = game.state()[0].rift
    assert run is not None and run.rift == STAIR.id


def test_d315_looking_again_after_the_roll_asks_again(game: Game) -> None:
    looked_then_failed(game)
    assert finish(game, STAYED, [SUGGESTED])[0] == 1
    assert look(game, GO_IN)[0] == 0
    assert finish(game, STAYED, [SUGGESTED])[0] == 1
    assert finish(game, STAYED, [SUGGESTED])[0] == 0


def test_d315_with_no_roll_the_scene_goes_where_it_looked_however_often_it_is_sent(game: Game) -> None:
    assert look(game, GO_IN)[0] == 0
    for _ in range(3):
        code, out = finish(game, PROSE, [SUGGESTED])
        assert code == 1 and "no longer lead there" in out
    assert finish(game, PROSE, [GO_IN, SUGGESTED])[0] == 0


def test_d315_a_look_along_a_road_binds_nothing(game: Game) -> None:
    far = {"name": "travel_to", "args": {"place": "cinder_ford", "reason": "back"}}
    code, out = look(game, far)
    assert code == 0 and "Nothing there has a description" in out, out
    assert not turn_file(game)["looked"]
    assert finish(game, PROSE, [SUGGESTED])[0] == 0


def test_d260_the_brief_points_at_look_only_near_a_rift(tmp_path: Path, capsys: Any, game: Game) -> None:
    game("abandon")
    assert "session look" in game("begin", "I go down the steps")[1]
    far = Game(tmp_path / "far", capsys)
    far.db.parent.mkdir()
    far.started()
    if far.state()[0].place != STAIR.place and far.state()[0].rift is None:
        assert "session look" not in far("begin", "I wait")[1]


def test_d260_a_fight_is_long_when_it_starts_turns_or_ends_and_short_between() -> None:
    quiet, fight = inside().state, fighting(*PACK).state
    asked = lengths.of_turn
    assert asked(quiet, quiet, []) is lengths.EITHER
    assert asked(quiet, fight, ["fight_started"]) is lengths.LONG
    assert asked(fight, fight, ["check_resolved"]) is lengths.SHORT
    assert asked(fight, quiet, ["fight_ended"]) is lengths.LONG
    fell = fight.model_copy(update={"downed": True})
    assert asked(fight, fell, []) is lengths.LONG and "turns the fight" in lengths.outcome_note(
        fight, fell, []
    )
    assert "ends the fight" in lengths.outcome_note(fight, quiet, ["fight_ended"])
    assert (
        lengths.outcome_note(fight, fight, []) == "" == lengths.outcome_note(quiet, fight, ["fight_started"])
    )


def test_d260_a_fight_turns_when_its_strongest_foe_falls_and_weaker_ones_stay() -> None:
    def left(before: GameState, down: int) -> GameState:
        after = before.model_copy(deep=True)
        assert after.fight is not None
        after.fight.foes[down].hp = 0
        return after

    pack = fighting(*PACK).state
    assert not lengths.turned(pack, left(pack, 0))  # One rat of a pack is no turn.
    mixed = pack.model_copy(deep=True)
    assert mixed.fight is not None
    mixed.fight.foes[0].max_hp *= 3
    assert lengths.turned(mixed, left(mixed, 0)) and not lengths.turned(mixed, left(mixed, 1))
    weakened = pack.model_copy(deep=True)  # The eel left stranded by a plan is still the bigger foe.
    assert weakened.fight is not None
    foe = weakened.fight.foes[0]
    foe.was = "standard" if foe.threat == "minion" else "elite"
    assert lengths.turned(weakened, left(weakened, 0)) and not lengths.turned(weakened, left(weakened, 1))


def test_d260_the_brief_asks_for_the_short_length_in_a_fight_and_both_outside() -> None:
    assert lengths.LONG.words not in reminder(fighting(*PACK).state, [])
    outside = reminder(inside().state, [])
    assert lengths.SHORT.words in outside and lengths.LONG.words in outside and "When in doubt" in outside


def test_mf21_after_a_long_scene_the_next_three_are_short() -> None:
    """Given the choice, narrators took the long length for 26 scenes of 39."""
    state, long, short = inside().state, "word " * lengths.LONG.low, "word " * lengths.SHORT.high
    for past, rests in (([long, short, short], True), ([long, short, short, short], False), ([], False)):
        brief = reminder(state, [], scenes=past)
        assert ("a long scene was told a short while ago" in brief) is rests
        assert (f"so aim for about {lengths.LONG.aim}" in brief) is not rests
        asked = lengths.of_turn(state, state, [], scenes=past)
        assert asked is (lengths.SHORT if rests else lengths.EITHER)
    fight = fighting(*PACK).state
    assert lengths.of_turn(state, fight, ["fight_started"], scenes=[long]) is lengths.LONG


def test_d260_a_floor_reached_through_the_engine_is_found_from_its_events() -> None:
    sim = inside()
    assert arrivals.reached(sim) == {}  # That was a turn ago.
    call(sim, "leave_rift", reason="up")
    sim = turn(sim)
    call(sim, "enter_rift", rift=STAIR.id, reason="down")
    assert list(arrivals.reached(sim)) == [f"floor:{STAIR.id}:{TOP.n}"]


def test_d260_the_prompt_holds_the_design() -> None:
    text = _PROMPT.read_text(encoding="utf-8")
    for words in (
        "## How a scene is told",
        "This is no list to work through",
        "never by a clumsy character",
        "They never hurt or hinder a foe",
        "wants something from it",
        "mostly things to say to that person",
        "never as a grade, a number, a comparison or advice",
        "once for the foe and not once for each move",
        "Never a lecture",
    ):
        assert words in text


def test_d260_a_saved_turn_is_graded_by_its_own_length(game: Game) -> None:
    from pantheon.evals.grade import _asked, read

    look(game, GO_IN)
    assert finish(game, PROSE, [GO_IN, SUGGESTED])[0] == 0
    with Database.open(game.db) as db:
        asked = _asked(read(db, db.latest_timeline() or ""))
    assert asked[max(asked)] is lengths.LONG
