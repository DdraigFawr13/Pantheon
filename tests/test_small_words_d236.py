"""MF11.S5d (D-236): the price of a spell on its fight choice, and the small faults of the page that the
second playtest of the slow mystery found."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.loot import victory_loot
from pantheon.engine.state import Action
from pantheon.engine.timeline import Simulation
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines, menu_tag, move_price
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.test_promises import DATA, awake, draw, facing, rest
from tests.test_session import WORLD, Game, _affinity_fight
from tests.test_table_page import TABLE_PAGE, _page_function

DOUSE = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "y_douse"}
PLAIN = {"move": "attack", "stat": "vigor", "target": "f1"}


def in_fight(tmp_path: Path) -> Any:
    _, db_path = _affinity_fight(tmp_path)
    with Database.open(db_path) as db:
        return db.load_state(db.latest_timeline() or "")


def test_d236_a_spell_move_in_a_fight_names_its_mana(tmp_path: Path) -> None:
    state = in_fight(tmp_path)
    spell = Action(label="Douse the hound", tag="Douse", check=DOUSE)
    price = move_price(state, WORLD, spell)
    assert price.endswith(" mana") and price.startswith(" · ")
    assert f"{price}]" in menu_tag(state, WORLD, spell)


@pytest.mark.parametrize(
    "check", [None, PLAIN, {**DOUSE, "weave": ["tide_undertow"]}, {**DOUSE, "skill": "gone"}, {"skill": "x"}]
)
def test_d236_a_move_without_a_price_of_its_own_names_none(tmp_path: Path, check: Any) -> None:
    assert move_price(in_fight(tmp_path), WORLD, Action(label="Go", check=check)) == ""


def test_d236_a_glance_ahead_says_where_it_is_used_up() -> None:
    skill, used_up = "x_seer_glimpse_ahead", "Ready in fights, used up outside them"

    def says(sim: Simulation) -> bool:
        card = skill_card(sim.state, DATA, skill)
        assert card is not None
        return used_up in json.dumps(card["facts"])

    sim = awake(skill)
    assert not says(sim)
    draw(sim, skill)
    assert says(sim)
    rest(sim)
    assert not says(sim)


@pytest.mark.parametrize(("who", "where"), [({"creature": "bear"}, "on or near"), ({"person": True}, "from")])
def test_d236_what_a_beast_leaves_lay_near_it(who: dict[str, Any], where: str) -> None:
    sim = facing("x_seer_glimpse_ahead", foes=({"name": "Old Tusk", "tier": 1, "threat": "standard", **who},))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hp = 0
    victory_loot(sim)
    said = "\n".join(ledger_lines(sim.events, DATA))
    assert f"[bold]Loot[/bold] {where} Old Tusk:" in said


def test_d236_rule_news_is_told_with_the_scene_not_before_it_too(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.aftermath()

    def told() -> int:
        code, out = game("screen", str(tmp_path / "s.json"))
        assert code == 0, out
        lines = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))["ledger"]
        return sum("New prices" in line for line in lines)

    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        news = [("prices_changed", {"text": "Prices are twice as high."})]
        db.commit_events(tid, db.last_turn(tid) + 1, news, db.rng_state(tid))
    assert told() == 1  # Between turns the player reads it at once.
    code, out = game("begin", "I look around")
    assert code == 0, out
    assert told() == 0  # The scene on its way will tell it.


def test_d236_the_page_draws_a_facts_word_and_sends_picks_with_a_story() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert 'd.append(rich("div", null, k), rich("div", null, v))' in _page_function(html, "about")
    send = html[html.index("async function send(message") :]
    assert "/^Pantheon (move:|choose: offer story:yes$)/.test(message) ? alongItems(screen)" in send
