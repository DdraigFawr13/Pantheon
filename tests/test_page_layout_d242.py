"""MF14.S4 (D-242), the game's side of the new page: a skill offer that waits, and the quick start."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import quick
from pantheon.engine.commands import create_character
from pantheon.engine.progression import can_decline, open_offer, pick_skill
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS, GameState
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.weeks import refusal
from pantheon.storage.db import Database
from pantheon.ui.cli import quick_start
from pantheon.world.loader import World
from tests.engine.test_weeks import ready
from tests.test_session import SUGGEST, Game
from tests.test_table_page import TABLE_PAGE, _page_function


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def _rules(world: World) -> Rules:
    assert world.data is not None
    return Rules(world.data, {})


def _offer(game: Game, **more: Any) -> None:
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        offer = {"level": 3, "options": ["spark_bolt", "mending_tide"], **more}
        db.append_event(tid, db.last_turn(tid), "skill_offered", offer)


def _screen(game: Game, tmp_path: Path) -> Any:
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    return json.loads(page.read_text(encoding="utf-8"))


def test_d242_a_skill_offer_waits_while_the_player_moves(game: Game, tmp_path: Path) -> None:
    game.started()
    _offer(game)
    screen = _screen(game, tmp_path)
    group = next(g for g in screen["choice_groups"] if g["kind"] == "skill")
    assert group["waits"] is True and screen["choices_due"] == []
    assert "Can wait: skill: spark_bolt (common), mending_tide (common) (" in game("status")[1]
    code, out = game("begin", "I look around the yard.")
    assert code == 0, out
    assert game("abandon")[0] == 0
    code, out = game("choose", "skill", "spark_bolt")
    assert code == 0 and "Still to choose" not in out, out
    assert "spark_bolt" in game.state()[0].skills


def test_d242_the_first_picks_of_a_new_character_still_come_first(game: Game, tmp_path: Path) -> None:
    game.create()
    assert game("choose", "class", "wayfinder")[0] == 0
    assert game.state()[0].skill_offers
    screen = _screen(game, tmp_path)
    group = next(g for g in screen["choice_groups"] if g["kind"] == "skill")
    assert "waits" not in group and any(d.startswith("skill: ") for d in screen["choices_due"])
    code, out = game("begin")
    assert code == 1 and "skill: " in out


def test_d242_a_waiting_offer_leaves_out_what_was_learned_meanwhile(world: World) -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(1), _rules(world), 5)
    create_character(sim, quick.roll(sim, "Wren", "vigor"))
    sim.emit("skill_offers_cleared", {})
    sim.emit("skill_offered", {"level": 3, "options": ["spark_bolt", "mending_tide"]})
    assert not can_decline(sim.state)  # A level's offer is only turned down when nothing in it is new.
    sim.emit("skill_gained", {"skill": "spark_bolt", "rank": 3, "rarity": "common"})  # From a shard.
    assert open_offer(sim.state) == ["mending_tide"]
    with pytest.raises(Rejected):
        pick_skill(sim, "spark_bolt")  # It would fall back to rank 1.
    sim.emit("skill_gained", {"skill": "mending_tide", "rank": 1, "rarity": "common"})
    assert can_decline(sim.state)
    pick_skill(sim, "decline")
    assert not sim.state.skill_offers and sim.state.skills["spark_bolt"] == 3


def test_d242_a_waiting_offer_holds_up_no_week() -> None:
    sim = ready()
    sim.emit("skill_offered", {"level": 3, "options": ["spark_bolt", "mending_tide"]})
    assert refusal(sim.state, sim.rules.data, sim.turn) == ""
    assert "choice" in refusal(sim.state, sim.rules.data, 1)  # A first pick still blocks.


@pytest.mark.parametrize("stat", STATS)
def test_d242_a_quick_start_rolls_a_whole_character_with_that_stat_highest(world: World, stat: str) -> None:
    seen: dict[str, set[Any]] = {"people": set(), "origin": set(), "profession": set(), "talent_ids": set()}
    for seed in range(1, 26):
        sim = Simulation(GameState(), RngStreams.from_seed(seed), _rules(world), 0)
        create_character(sim, quick.roll(sim, "Wren", stat))
        quick.settle(sim)
        state = sim.state
        assert all(state.stats[s] < state.stats[stat] for s in STATS if s != stat)
        assert state.quick and state.ruleset == "affinity" and not state.fated and 16 <= state.age <= 30
        assert state.talents and state.profession and not state.skill_offers and not state.talent_offers
        assert not (state.discovery_offer or state.lesson_offer or state.rare_offer or state.free_points)
        for key, values in seen.items():
            values.add(str(getattr(state, key)))
    assert all(len(values) > 2 for values in seen.values())


def test_d242_the_same_dice_give_the_same_quick_start(world: World) -> None:
    def made(seed: int) -> dict[str, Any]:
        sim = Simulation(GameState(), RngStreams.from_seed(seed), _rules(world), 0)
        create_character(sim, quick.roll(sim, "Wren", "agility"))
        quick.settle(sim)
        return sim.state.model_dump()

    assert made(4) == made(4) != made(5)


def test_d242_a_quick_start_goes_straight_to_the_opening_and_says_who_you_are(
    game: Game, tmp_path: Path
) -> None:
    setup = _screen(game, tmp_path)["setup"]["quick"]
    assert [k for k, _, _ in setup["kinds"]] == [k for k, _, _ in quick_start.KINDS]
    assert {k for k, _, _ in setup["kinds"]} == set(STATS)
    code, out = game("create", "--name", "Wren", "--quick", "presence", "--seed", "7")
    assert code == 0, out
    state, _ = game.state()
    assert state.permadeath is False and state.violence == "moderate"
    assert _screen(game, tmp_path)["choices_due"] == []
    code, out = game("begin")
    assert code == 0, out
    assert game.narrate("The mill had been shut for the winter.")[0] == 0
    assert game("tool", "suggest_actions", SUGGEST)[0] == 0 and game("commit")[0] == 0
    rows = dict(_screen(game, tmp_path)["who_you_are"])
    assert list(rows)[:4] == ["People", "Before this", "Best at", "Affinities"]
    assert rows["Best at"].startswith(f"Presence {state.stats['presence']}, ")
    assert rows["Debt"] in quick.DEBTS and rows["Work"].lower() == state.profession
    assert game("begin", "I look around.")[0] == 0 and game.narrate("Snow lay on the sill.")[0] == 0
    told = json.dumps({**json.loads(SUGGEST), "fall": "told"})
    assert game("tool", "suggest_actions", told)[0] == 0 and game("commit")[0] == 0
    assert _screen(game, tmp_path)["who_you_are"] is None  # It goes with the first move.


def test_d242_a_quick_start_takes_no_other_choice(game: Game) -> None:
    code, out = game("create", "--name", "Wren", "--quick", "vigor", "--people", "saltborn", "--rite", "wild")
    assert code == 1 and "leave out --people, --rite" in " ".join(out.split())
    code, out = game("create", "--name", "Wren")
    assert code == 1 and "--quick" in out
    code, out = game("create", "--name", " ", "--quick", "vigor")
    assert code == 1 and "needs a name" in out
    assert "No character yet" in game("status")[1]


def test_d242_the_full_form_gets_no_who_you_are_card(game: Game, tmp_path: Path) -> None:
    game.create()
    assert _screen(game, tmp_path)["who_you_are"] is None


def test_d242_the_top_of_the_page_is_one_row_that_opens_the_bars() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    box = html[html.index('<div id="barsBox" hidden>') : html.index('id="tabs"')]
    for part in ('id="meta"', 'id="bars"', 'id="runBtn"', 'id="freshBtn"', 'id="themeBtn"', 'id="fsBtn"'):
        assert part in box, part
    top = _page_function(html, "renderTop")
    assert '!on ? "Menu" : held ? "Bars" : `HP ${s.hp}/${s.max_hp}`' in top  # A new Level's HP waits (D-240).
    assert (
        _page_function(html, "status").count("st.append(refreshHere())") == 2
    )  # Its button is out of sight.


def test_d242_a_fight_choice_is_a_row_that_opens_and_only_do_this_sends_it() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "(s.fight ? foldRow : choiceRow)(o, `Pantheon move: ${o.n}. ${o.label}`)" in _page_function(
        html, "render"
    )
    row = _page_function(html, "foldRow")
    head, act = (
        row.split('head.addEventListener("click"')[1].split("\n")[0],
        row.split('act.addEventListener("click"')[1],
    )
    assert "send(" not in head and "foldOpen = open ? null : key" in head
    assert act.split("\n")[0].startswith(", () => send(message, act, o.label)")


def test_d242_the_page_sends_a_quick_start_as_a_stat_and_a_name() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert "`Pantheon create: quick=${kinds.dataset.value} | name=${name.value.trim()}`" in _page_function(
        html, "quickStart"
    )
    assert "setup.quick ? quickStart(" in _page_function(
        html, "renderCreate"
    )  # An older screen has only the form.
    assert '"whoyou"' in _page_function(html, "clearCharacter")
