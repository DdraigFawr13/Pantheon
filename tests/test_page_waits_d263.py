"""MF11.S17 (D-263): what the page says about waiting. A week in town waits for a quiet moment, and the page
says when a block took a whole attack, when a foe's countdown stands still and what the last mark brings."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import foe_hp, own, quiet, weeks
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _die, last_breath_brings
from pantheon.engine.state import GameState, Moment
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_magic import DATA, HOUND, RULES, character, fight, force, move, of
from tests.engine.test_own import facing
from tests.engine.test_weeks import ready, thread
from tests.test_level_page_d256 import happens, screen
from tests.test_session import SUGGEST, Game

_ = force  # The fixture, re-exported for pytest.
PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
HIT, TRIUMPH, MISS = Outcome.SUCCESS, Outcome.TRIUMPH, Outcome.FAILURE
FOE = {"id": "f1", "name": "Big Foe", "tier": 1, "threat": "elite", "hits_left": 1, "intent": "strike"}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


# A week in town ---------------------------------------------------------------------------------------------


def held(sim: Simulation, after: int = 1) -> bool:
    return weeks.offer(sim.state, DATA, sim.turn + after) is None


def test_d263_a_week_waits_after_a_fight_and_after_a_thread_that_opened_and_closed() -> None:
    sim = ready()
    assert not held(sim)
    sim.emit("fight_over", {"turn": sim.turn})
    assert held(sim) and held(sim, weeks.SCENE_TURNS + 1) and not held(sim, weeks.SCENE_TURNS + 2)
    sim = ready()
    sim.emit("hook_closed", {"hook_id": thread(sim), "reason": "told in one breath"})
    assert held(sim) and not held(sim, weeks.SCENE_TURNS + 2)


def test_d263_a_week_waits_while_a_written_story_asks_or_the_scene_ends_in_danger() -> None:
    sim = ready()
    sim.state.story_offer = "a_story"
    assert held(sim)
    sim.state.story_offer = None
    sim.emit("scene_pressed", {"count": 1})
    assert held(sim)


def test_d263_the_narrators_word_that_all_is_calm_holds_out_a_week_for_that_scene_alone() -> None:
    sim = ready()
    thread(sim)
    assert held(sim)
    sim.state.moment = Moment(turn=sim.turn, calm=True)
    assert not held(sim) and held(sim, 2)
    sim.emit("scene_pressed", {"count": 1})  # The word never outweighs danger.
    assert held(sim)


@pytest.mark.parametrize(("pressing", "calm"), [(False, True), (True, None)])
def test_d263_the_word_calm_is_kept_unless_the_scene_ends_in_danger(
    pressing: bool, calm: bool | None
) -> None:
    sim = ready()
    asked = {**json.loads(SUGGEST), "calm": True, "pressing": pressing}
    assert apply_tool(sim, "suggest_actions", asked).accepted
    told = of(sim.events, "moment_told")
    assert told[0].get("calm") is calm


def test_d263_the_turn_a_fight_ends_in_is_noted_at_the_end_of_that_turn() -> None:
    sim = ready()
    sim.emit("fight_started", {"foes": [FOE]})
    quiet.settle(sim)
    assert sim.state.fought is None
    sim.emit("fight_ended", {"result": "story"})
    quiet.settle(sim)
    assert sim.state.fought == sim.turn


# A block that takes the whole attack ------------------------------------------------------------------------


def blocked(sim: Simulation, **args: Any) -> list[str]:
    done = move(sim, move="attack", target="f1", **args)
    lines = ledger_lines(done["events"], DATA)
    return [x for x in lines if "blocks, so this attack takes no HP" in x]


@pytest.mark.parametrize(("outcome", "count"), [(HIT, 1), (TRIUMPH, 0), (MISS, 0)])
def test_d263_the_ledger_says_when_a_block_took_a_whole_attack(
    force: Any, outcome: Outcome, count: int
) -> None:
    force(outcome)
    assert len(blocked(fight(character(), "guard", "strike"))) == count


def test_d263_a_foe_that_does_not_block_and_a_strike_that_goes_through_get_no_such_line(force: Any) -> None:
    force(HIT)
    assert not blocked(fight(character(), "strike", "guard"))
    sim = fight(character("iron_strike"), "guard", "strike")
    whole = blocked(sim, skill="iron_strike")
    foe = sim.state.fight.foes[0]  # type: ignore[union-attr]
    assert not whole and foe.hp < foe.max_hp


def test_d263_a_foe_that_loses_nothing_for_another_reason_is_not_said_to_block(
    force: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    force(HIT)
    monkeypatch.setattr(foe_hp, "_can_lose", lambda sim, foe: 0)
    assert not blocked(fight(character(), "strike", "guard"))


# A countdown that stands still ------------------------------------------------------------------------------


def test_d263_a_foes_hour_stands_still_while_the_character_is_down_and_says_so() -> None:
    sim = facing("set_the_hour", foes=(HOUND,))
    foe = sim.state.fight.foes[0]  # type: ignore[union-attr]
    foe.own["hour"] = 2
    assert own.waiting_marks(sim.state, DATA) == set()
    sim.emit("downed", {"reason": "x"})
    marks = own.foe_marks(sim.state, DATA, foe)
    assert set(marks) & own.waiting_marks(sim.state, DATA) == {"its hour"}
    own.end(sim, "guard", 0)
    assert foe.own["hour"] == 2


# What the last mark brings ----------------------------------------------------------------------------------


def down(reckonings: int = 0, xp: int = 5) -> Simulation:
    sim = fight(character(), "strike")
    sim.emit("downed", {"reason": "x"})
    sim.state.reckonings, sim.state.xp, sim.state.level = reckonings, xp, 3
    return sim


@pytest.mark.parametrize("before", [0, 1, 2, 3])
def test_d263_what_the_last_mark_brings_is_what_it_then_does(before: int) -> None:
    sim = down(before)
    says = last_breath_brings(sim.state, RULES)
    start = len(sim.events)
    _die(sim)
    done = {type_ for type_, _ in sim.events[start:]}
    assert ("this death is final" in says) is ("died" in done)
    assert ("the XP" in says) is ("xp_lost" in done)
    assert ("a Level" in says) is ("level_lost" in done)
    assert ("an Injury" in says) is ("injury_gained" in done)
    assert ("don't wear" in says) is (before in (1, 2))


def test_d263_it_is_said_only_while_down_and_never_in_a_trial() -> None:
    assert last_breath_brings(GameState(), RULES) == ""
    sim = down()
    sim.state.permadeath = True
    assert last_breath_brings(sim.state, RULES) == "At Last Breath 3 you die, and this death is final."


def test_d263_the_page_gets_the_line_with_the_fight(game: Game) -> None:
    game.aftermath()
    happens(game, lambda sim: sim.emit("fight_started", {"foes": [FOE]}))
    assert "last_breath_says" not in screen(game)["fight"]
    happens(game, lambda sim: sim.emit("downed", {"reason": "x"}), later=1)
    assert screen(game)["fight"]["last_breath_says"].startswith("At Last Breath 3 you die and wake at ")
    assert "f.last_breath_says" in PAGE


# The Sent card ----------------------------------------------------------------------------------------------


def test_d263_the_page_says_after_a_minute_that_the_story_is_still_being_written() -> None:
    assert "const LONG_MS = 60000;" in PAGE
    assert "The story is still being written." in PAGE
    assert "sentSince = kept.at" in PAGE  # A reload counts from the send, not from the reload.
