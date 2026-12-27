"""MF.S8 (D-176): the home's commands on both play paths, and its card on the Table page."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.llm.mock import MockClient
from pantheon.storage.db import Database
from pantheon.ui.cli.app import main
from tests.conftest import WORLD
from tests.test_play import play, scripted, started_game, talk
from tests.test_session import Game, _story
from tests.test_table_page import game  # noqa: F401

assert WORLD.data is not None and WORLD.data.home is not None
HOME = WORLD.data.home


def pay(db_path: Path, cp: int) -> None:
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        events: list[Any] = [("currency_changed", {"delta_cp": cp, "reason": "savings"})]
        db.commit_events(tid, db.last_turn(tid) + 1, events, db.rng_state(tid))


def record(db_path: Path, *events: Any) -> None:
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, db.last_turn(tid) + 1, list(events), db.rng_state(tid))


TAM = ("npc_introduced", {"id": "tam", "name": "Tam", "role": "rifter", "tier": 1, "disposition": "friendly",
                          "turn": 0})  # fmt: skip


def with_a_guest(db_path: Path) -> None:
    """Tam is known, and a home with a workshop and a guest room stands ready."""
    pay(db_path, 90_000)
    bought = {"town": "cinder_ford", "name": "Cinder Ford", "cost_cp": 0}
    built = [("home_built", {"room": r, "name": r, "cost_cp": 0}) for r in ("workshop", "guest_room")]
    record(db_path, TAM, ("home_bought", bought), *built)


def card(game: Game, tmp_path: Path) -> Any:  # noqa: F811
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    return json.loads(page.read_text(encoding="utf-8"))["home"]


def test_session_home_buys_builds_and_sells(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.create()
    code, out = game("home")
    assert code == 0 and "no home" in out and "Cinder Ford" in out
    code, out = game("home", "buy")
    assert code == 1 and "costs" in out
    pay(game.db, 50_000)
    assert game("home", "buy")[0] == 0
    code, out = game("home", "name", "The Dry Attic")
    assert code == 0 and "The Dry Attic" in out
    code, out = game("home", "build", "workshop")
    assert code == 0 and "Workshop" in out
    code, out = game("home")
    assert "The Dry Attic" in out and "Workshop" in out and "Herb bed" in out and "7 lsp" in out
    code, out = game("home", "sell")
    assert code == 0 and "home sell yes" in out and game.state()[0].home is not None
    code, out = game("home", "sell", "yes")
    assert code == 0 and game.state()[0].home is None


@pytest.mark.parametrize(
    "words", [["paint"], ["build"], ["name"], ["sell", "now"], ["buy", "two"], ["welcome"], ["part"]]
)
def test_session_home_refuses_what_it_does_not_know(game: Game, words: list[str]) -> None:  # noqa: F811
    game.create()
    pay(game.db, 50_000)
    code, _ = game("home", *words)
    assert code == 1 and game.state()[0].home is None


def test_session_home_waits_for_the_turn_to_end(game: Game) -> None:  # noqa: F811
    game.opening()
    pay(game.db, 50_000)
    assert game("begin", "I look around.")[0] == 0
    code, out = game("home", "buy")
    assert code == 1 and "in progress" in out
    assert game("home")[0] == 0  # Reading it is free.


def test_home_card(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.create()
    short = card(game, tmp_path)
    assert (
        set(short) == {"pitch", "buy", "off", "could"}
        and "short" in short["off"]
        and "Cinder Ford" in short["pitch"]
    )
    pay(game.db, HOME.place_cp + 7_000)
    assert card(game, tmp_path)["off"] == ""
    assert game("home", "buy")[0] == 0 and game("home", "build", "workshop")[0] == 0
    own = card(game, tmp_path)
    assert set(own) == {"name", "sub", "rooms", "next"}
    assert own["name"] == "Your home in Cinder Ford" and "You are here" in own["sub"]
    assert [r["name"] for r in own["rooms"]] == ["Your bed", "Workshop"]
    assert {r["id"] for r in own["next"]} == {"herb_bed", "yard", "sickroom", "guest_room"}
    assert all("short" in r["off"] and r["price"] and r["gives"] for r in own["next"])
    assert set(own["rooms"][0]) == {"name", "pill", "gives", "repair", "off"}


def test_home_card_away(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.create()
    pay(game.db, 90_000)
    game("home", "buy")
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        moved = {"place": "sunken_stair", "name": "The Sunken Stair", "region": "ford_reaches",
                 "region_name": "The Ford Reaches", "reason": "x"}  # fmt: skip
        db.commit_events(tid, db.last_turn(tid) + 1, [("arrived", moved)], db.rng_state(tid))
    own = card(game, tmp_path)
    assert "You are away" in own["sub"] and all("Cinder Ford" in r["off"] for r in own["next"])
    assert game("home", "sell", "yes")[0] == 0
    assert card(game, tmp_path) is None  # No home, and no town here to buy one in.


def test_a_housemate_moves_in_and_out_through_the_session(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.started()
    with_a_guest(game.db)
    asked = "Tam looked round the empty room and set the lamp down on the sill."
    offer = {"npc": "Tam", "room": "workshop"}
    out = _story(game, "I ask Tam to move in", asked, "offer_housemate", offer)
    assert "Tam would move into your home" in out and "`session home welcome yes`" in out
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    offers = json.loads(page.read_text(encoding="utf-8"))["offers"]
    assert [o["id"] for o in offers] == ["housemate:yes", "housemate:no"]
    code, out = game("home", "welcome", "yes")
    assert code == 0 and "Tam lives with you" in out and 'Next: `session begin "[Tam moves into' in out
    assert "Tam lives with you" in card(game, tmp_path)["sub"]
    assert "Tam runs it" in game("home")[1]
    code, out = game("home", "part")
    assert code == 0 and "Tam moves out" in out and "you asked them to go" in out
    home = game.state()[0].home
    assert home is not None and home.housemates == []


def test_an_offer_to_move_in_lapses_with_the_next_story_turn(game: Game) -> None:  # noqa: F811
    game.started()
    with_a_guest(game.db)
    asked = "Tam looked round the empty room and set the lamp down on the sill."
    _story(game, "I ask Tam to move in", asked, "offer_housemate", {"npc": "Tam", "room": "workshop"})
    on = "The lamp burned low while the two of them talked about the weather."
    out = _story(
        game, "I talk of the weather", on, "advance_time", {"span": "minutes", "count": 5, "reason": "x"}
    )
    assert "the offer lapsed" in out and game.state()[0].housemate_offer is None


def test_a_shut_room_is_repaired_from_the_card(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.create()
    with_a_guest(game.db)
    record(game.db, ("home_harmed", {"room": "workshop", "name": "Workshop", "cost_cp": 1750}))
    shut = next(r for r in card(game, tmp_path)["rooms"] if r["name"] == "Workshop")
    assert shut["pill"] == "shut" and shut["repair"] and shut["off"] == ""
    assert "session home repair" in game("home")[1]
    code, out = game("home", "repair")
    assert code == 0 and "Repaired at home" in out
    assert game("home", "repair")[0] == 1


def test_the_page_draws_the_home_card() -> None:
    root = Path(__file__).resolve().parents[1]
    page = (root / "docs/play/pantheon-table.html").read_text(encoding="utf-8")
    for part in (
        "const home = homeCard(s);",
        "box.append(...[purse, home, items",
        "off || s.in_progress || s.dead",
        '"Pantheon home: buy"',
        "`Pantheon home: build ${r.id}`",
        '"Pantheon home: repair"',
        "`Pantheon home: welcome ${o.id.slice(10)}`",
        "/^(companion|housemate|beast|story):/.test(o.id)",
    ):
        assert part in page
    skill = (root / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    for words in ("Pantheon home: buy", "Pantheon home: build <room>", "session home sell",
                  "Pantheon home: repair", "Pantheon home: welcome yes|no", "session home part"):  # fmt: skip
        assert words in skill


def test_play_home_commands_need_no_turn(tmp_path: Path, capsys: Any) -> None:
    _code, _state, tid = play(tmp_path, [*started_game(), "/quit"], talk())
    db_path = tmp_path / "game.db"
    pay(db_path, 50_000)
    capsys.readouterr()
    lines = [
        "home",
        "home buy",
        "home build workshop",
        "home Build ATTIC",
        "home name Dry Attic",
        "home",
        "/quit",
    ]
    code = main(
        ["play", "--db", str(db_path), "--config", str(tmp_path / "none.toml")],
        ask=scripted(lines),
        client=MockClient([]),
    )
    out = " ".join(capsys.readouterr().out.split())
    assert (
        code == 0
        and "To buy: home buy" in out
        and "no such room" in out
        and "Dry Attic. You are here." in out
    )
    with Database.open(db_path) as db:
        state = db.load_state(tid)
        assert state.home is not None and state.home.rooms == ["workshop"] and state.home.name == "Dry Attic"
        assert db.last_turn(tid) == 1


def test_play_answers_a_housemate_and_the_story_goes_on(tmp_path: Path, capsys: Any) -> None:
    _code, _state, tid = play(tmp_path, [*started_game(), "/quit"], talk())
    db_path = tmp_path / "game.db"
    with_a_guest(db_path)
    record(db_path, ("housemate_offered", {"npc": "tam", "name": "Tam", "room": "workshop",
                                           "room_name": "Workshop", "turn": 1}))  # fmt: skip
    capsys.readouterr()
    main(
        ["play", "--db", str(db_path), "--config", str(tmp_path / "none.toml")],
        ask=scripted(["home welcome yes", "/quit"]),
        client=MockClient(talk()),
    )
    out = " ".join(capsys.readouterr().out.split())
    assert "Let Tam move in" in out and "Tam lives with you" in out
    with Database.open(db_path) as db:
        home = db.load_state(tid).home
        assert home is not None and [h.npc for h in home.housemates] == ["tam"]
        assert db.last_turn(tid) == 2  # The narrator tells the moment.
