"""MF20.S4 (D-266 (5)): choices wait until the danger is over, and an Epic that was not picked stays away."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import quiet, rare, rare_finds
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import level_page
from tests.engine.test_magic import force
from tests.engine.test_rare_finds_d208 import DATA, EMBERS, check, later, ready
from tests.test_level_page_d256 import beats, happens, screen
from tests.test_session import SUGGEST, Game

_ = force  # The fixture, re-exported for pytest.
PAGE = Path("docs/play/pantheon-table.html").read_text(encoding="utf-8")
FOE = {"id": "f1", "name": "Big Foe", "tier": 1, "threat": "elite", "hits_left": 1, "intent": "strike"}


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def a_race(sim: Simulation) -> None:
    """The playtest's own case: a level and a find, on a scene that ends in a race."""
    beats(6)(sim)
    sim.emit("rare_offered", {"skills": [EMBERS], "source": "elite"})
    sim.pressing = True
    quiet.settle(sim)


def calm(sim: Simulation) -> None:
    quiet.settle(sim)


def test_d266_in_a_race_no_choice_is_shown_and_none_holds_up_a_move(game: Game) -> None:
    game.aftermath()
    happens(game, a_race)
    shown = screen(game)
    assert shown["choice_groups"] == [] and shown["choices_due"] == []
    assert shown["level_page"]["kinds"] == [] and shown["level_page"]["ups"]  # What went up is no choice.
    line = shown["choices_wait"]
    assert line.startswith("To choose once the danger is over: ") and "a rarer ability" in line
    assert "a free point" in line and "a Talent or a feat" in line
    code, out = game("begin", "I run for the far door.")
    assert code == 0, out


def test_d266_the_same_offers_come_with_the_first_quiet_scene(game: Game) -> None:
    game.aftermath()
    happens(game, a_race)
    screen(game)
    before = game.state()[0]
    happens(game, calm, later=1)
    shown, after = screen(game), game.state()[0]
    assert (after.rare_offer, after.talent_offers) == (before.rare_offer, before.talent_offers)
    kinds = [g["kind"] for g in shown["choice_groups"]]
    assert {"rare", "talent", "point"} <= set(kinds) and shown["choices_wait"] == ""
    assert "rare: pocket_embers, decline" in shown["choices_due"]
    code, out = game("begin", "I run for the far door.")
    assert code != 0 and "must choose first" in out


def test_d266_a_fight_holds_them_too_and_the_player_can_still_play(game: Game) -> None:
    game.aftermath()
    happens(game, beats(1))
    happens(game, lambda sim: sim.emit("fight_started", {"foes": [FOE]}))
    shown = screen(game)
    assert shown["choice_groups"] == [] and "a free point" in shown["choices_wait"]
    assert "Can wait: point" not in game("start")[1]


def test_d266_a_new_character_chooses_whatever_the_state_says(game: Game) -> None:
    game.create()
    happens(game, lambda sim: sim.emit("scene_pressed", {"count": 1}))
    shown = screen(game)
    assert shown["choice_groups"] and shown["choices_wait"] == ""


def test_d266_what_counts_as_danger() -> None:
    assert not quiet.danger(GameState())
    assert quiet.danger(GameState(downed=True))
    counts = [quiet.danger(GameState(pressed=n)) for n in range(quiet.MOST + 2)]
    assert counts == [False, True, True, True, False]  # The narrator's word alone never holds for good.


def test_d266_scenes_in_danger_are_counted_in_a_row_and_a_quiet_one_ends_it() -> None:
    sim = ready()
    for n in (1, 2):
        sim = later(sim, 1)
        sim.pressing = True
        quiet.settle(sim)
        assert sim.state.pressed == n
    sim = later(sim, 1)  # The narrator said nothing, or the engine wrote the scene.
    quiet.settle(sim)
    assert sim.state.pressed == 0
    sim = later(sim, 1)
    quiet.settle(sim)
    assert not sim.events


def test_d266_the_fights_own_scenes_do_not_use_up_the_count() -> None:
    sim = ready()
    sim.emit("fight_started", {"foes": [FOE]})
    sim.pressing = True
    quiet.settle(sim)
    assert sim.state.pressed == 0 and quiet.danger(sim.state)


def test_d266_the_narrator_says_it_with_the_choices(game: Game) -> None:
    game.started()
    scenes = ("The man with the basket broke into a run.", "He sat down on a step, out of breath.")
    for pressing, scene in zip((True, False), scenes, strict=True):
        assert game("begin", "I look down the lane.")[0] == 0
        assert game.narrate(scene)[0] == 0
        said = json.dumps({**json.loads(SUGGEST), "pressing": pressing})
        assert game("tool", "suggest_actions", said)[0] == 0 and game("commit")[0] == 0
        assert game.state()[0].pressed == pressing


def test_d266_the_level_page_never_says_that_a_held_growth_can_not_happen(game: Game) -> None:
    game.aftermath()
    happens(game, beats(6))
    state = game.state()[0]
    state.pressed = 1
    assert level_page._cannot_grow(state, DATA, []) == ""


def test_d266_the_page_shows_the_line_with_nothing_to_tap() -> None:
    assert 'own.push(el("div", "wline", screen.choices_wait))' in PAGE
    assert "s.choices_wait ? s.choices_wait : open.length" in PAGE


# An Epic that was not picked.


def test_d266_the_playtests_epic_does_not_come_back_the_next_turn(force: Any) -> None:
    """One fight both found an Epic by luck and did that Epic's own deed."""
    sim = ready(flame=30, growth=30)
    rare.offer(sim, rare.fits(sim.state, DATA, "epic"), "elite")
    force(Outcome.SUCCESS)
    check(sim)
    rare_finds.settle(sim)
    sim = later(sim, 1)
    rare.choose(sim, "tree_road")
    rare_finds.settle(sim)
    assert not sim.state.rare_offer and sim.state.rare_waiting == [EMBERS]
    sim = later(sim, rare.PASSED_TURNS - 1)
    rare_finds.settle(sim)
    assert not sim.state.rare_offer
    sim = later(sim, 1)  # It was earned, so it is not lost.
    rare_finds.settle(sim)
    assert sim.state.rare_offer == [EMBERS] and not sim.state.rare_waiting


def test_d266_luck_does_not_bring_back_what_was_turned_down(monkeypatch: Any) -> None:
    sim = ready(flame=30, growth=30)
    monkeypatch.setattr(type(sim.rng), "roll", lambda self, stream, sides: 1)
    rare.find(sim, "elite")
    assert set(sim.state.rare_offer) == {EMBERS, "tree_road"}
    rare.choose(sim, rare.DECLINE)
    sim = later(sim, 1)
    rare.find(sim, "elite")
    assert not sim.state.rare_offer
    sim = later(sim, rare.PASSED_TURNS - 1)
    rare.find(sim, "elite")
    assert sim.state.rare_offer


def test_d266_a_deeds_offer_leaves_out_what_was_just_turned_down(force: Any) -> None:
    sim = ready(flame=30, growth=30)
    sim.emit("rare_offered", {"skills": ["tree_road"], "source": "elite"})
    rare.choose(sim, rare.DECLINE)
    sim = later(sim, 1)
    force(Outcome.SUCCESS)
    check(sim)
    rare_finds.settle(sim)
    assert sim.state.rare_offer == [EMBERS]


def test_d266_an_older_game_loads_and_forgets_nothing() -> None:
    events: list[tuple[str, dict[str, Any]]] = [
        ("rare_offered", {"skills": [EMBERS, "tree_road"], "source": "core"}),
        ("rare_declined", {"skills": [EMBERS, "tree_road"]}),
    ]
    state = replay(events)
    assert not state.rare_offer and not state.rare_passed and not state.pressed
