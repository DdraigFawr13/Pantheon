"""MF17.S4 (D-252): in a fight the page shows what a move did before the story of it is written."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from pantheon.ui.cli import blows
from tests.test_second_move_d237 import BOTH, SPRING, STRIKE, _knows_and_fights
from tests.test_session import CLIMB, FIGHT_SUGGEST, SUGGEST, Game, _start_a_fight
from tests.test_session_tricks import GUARD, OFFER, TALK, Table, scene
from tests.test_table_page import TABLE_PAGE, _page_function
from tests.test_tap_d252 import feed

READY = "shows what the move did"


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_d252_a_picked_move_reaches_the_page_before_its_brief(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    was = json.loads(json.dumps(feed(game)))
    code, out = game("begin", "--option", "1")
    assert code == 0 and out.count(READY) == 1
    assert out.index(READY) < out.index("Character sheet")  # The page goes out while the rest is read.
    now = feed(game)
    engine = json.loads(out.split("Engine check: ")[1].split("\n")[0])
    assert now["blows"]["turn"] == now["turn"] + 1 and now["in_progress"]
    assert now["blows"]["lines"][0].startswith("Vigor check: ") and engine["stat"] == "vigor"
    assert now["version"] != was["version"] and now["prose"] == was["prose"]  # The old scene stays.
    foe, before = now["fight"]["foes"][0], was["fight"]["foes"][0]
    assert foe["hp"] == before["hp"] - foe["lost"] and foe["lost"] > 0
    assert f"{foe['lost']} HP" in " ".join(now["blows"]["lines"])


def test_d252_the_story_brings_the_same_numbers_and_no_blows(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    assert game("begin", "I drive it back")[0] == 0
    assert "blows" not in feed(game)  # Nothing has rolled yet.
    move = {"move": "attack", "stat": "vigor", "target": "f1"}
    code, out = game("tool", "fight_move", json.dumps(move))
    assert code == 0 and out.count(READY) == 1
    first = feed(game)
    assert game.narrate("Wren swung.\n<<CHECK>>\nThe hound reeled.")[0] == 0
    options = FIGHT_SUGGEST if first["fight"] else SUGGEST
    assert "Rejected" not in game("tool", "suggest_actions", options)[1]
    assert game("commit")[0] == 0
    last = feed(game)
    assert "blows" not in last and not last["in_progress"] and last["version"] != first["version"]
    assert last["turn"] == first["blows"]["turn"]
    assert [last[k] for k in ("hp", "stamina", "mana", "fight")] == [
        first[k] for k in ("hp", "stamina", "mana", "fight")
    ]


def test_d252_only_a_move_in_a_fight_comes_first(game: Game) -> None:
    game.started()
    assert game("begin", "I climb the broken stair")[0] == 0
    game("tool", "request_check", CLIMB)
    code, out = game("go")
    assert code == 0 and READY not in out and "blows" not in feed(game)


def test_d252_a_move_that_leaves_a_second_waits_for_it(game: Game) -> None:
    game.started()
    _knows_and_fights(game.db)
    assert game("begin", BOTH)[0] == 0
    code, out = game("tool", "fight_move", json.dumps(SPRING))
    assert code == 0 and "second_move" in out and READY not in out and "blows" not in feed(game)
    code, out = game("tool", "fight_move", json.dumps(STRIKE))
    assert code == 0 and READY in out and feed(game)["blows"]["lines"]


@pytest.mark.parametrize("still_open", ["rerollable", "tollable", "passable", "keepable"])
def test_d252_a_roll_the_player_may_still_change_waits(
    game: Game, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, still_open: str
) -> None:
    _start_a_fight(game, tmp_path)
    monkeypatch.setattr(blows, still_open, lambda sim: "check")
    code, out = game("begin", "--option", "1")
    assert code == 0 and READY not in out and "blows" not in feed(game)


@pytest.mark.parametrize("picked", [True, False])
def test_d252_a_tricks_result_comes_first_once_it_rolls(tmp_path: Path, capsys: Any, picked: bool) -> None:
    table = Table(tmp_path, capsys)
    table.turn(scene(), OFFER, GUARD, TALK)
    if picked:
        said = table("begin", "--option", "1")
    else:
        table("begin", "I cut the chain of the chandelier over it")
        assert READY not in table.trick() and "blows" not in table.screen()  # Its card waits for a go.
        said = table("go")
    assert said.count(READY) == 1
    lines = table.screen()["blows"]["lines"]
    assert lines[0].startswith("Agility check: ") and not any(line.startswith("New: ") for line in lines)


def test_d252_the_foes_blows_on_a_downed_character_come_first_too(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        hurt = {"kind": "damage", "amount": db.load_state(tid).hp, "source": "exchange", "reason": "x"}
        fell: list[tuple[str, dict[str, Any]]] = [("effect_applied", hurt), ("downed", {"reason": "x"})]
        fell.append(("actions_suggested", {"actions": []}))  # The Downed cannot act.
        db.commit_events(tid, db.last_turn(tid) + 1, fell, db.rng_state(tid))
    code, out = game("begin", "I try to crawl away")
    assert code == 0 and READY in out
    assert feed(game)["blows"]["you"].startswith("Your HP: 0 of ")


def test_d252_the_message_names_the_runs_own_page(game: Game, tmp_path: Path) -> None:
    _start_a_fight(game, tmp_path)
    code, out = game("tap", "Pantheon move: 1. Drive the hound back; run: main")
    assert code == 0 and f"{READY}. Send it to game/main now" in out.replace("\n", " ")
    assert "is ready to send" not in out and "blows" in feed(game)


def test_d252_the_page_stays_locked_until_the_story_comes() -> None:
    html = TABLE_PAGE.read_text(encoding="utf-8")
    assert html.index('id="story"') < html.index('id="blows"') < html.index('id="fight"')
    assert '"blows"' in _page_function(html, "clearCharacter")
    render = _page_function(html, "render")
    assert "(!s.in_progress || s.preview)) endSent();" in render  # The blows alone don't end the wait.
    assert "|| !!s.blows ||" in render  # The moves it was picked from are spent.
    assert "!blowsLate(screen)" in _page_function(html, "busy")  # And yet never locked for good.
    assert "openBlows();" in _page_function(html, "showTab")
