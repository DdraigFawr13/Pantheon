"""MF.S11 (D-179): retiring on both play paths, ended characters read from other saves without touching them,
the new-character form, and the Table page's data."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import past
from pantheon.storage.db import Database, TurnRecord
from pantheon.ui.cli import past_games
from pantheon.ui.cli.session import export_db
from tests.conftest import WORLD
from tests.engine.test_past import someone
from tests.test_play import play, started_game, talk
from tests.test_session import Game, _story
from tests.test_table_page import game  # noqa: F401

assert WORLD.data is not None
DATA = WORLD.data


def retired_save(where: Path, capsys: Any, level: int = 1) -> Game:
    """A finished game of its own, retired at this Level."""
    where.mkdir()
    old = Game(where, capsys)
    old.create()
    with Database.open(old.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        ups: list[Any] = [
            ("level_up", {"level": n, "xp_spent": 0, "free_points": 0, "gains": {}})
            for n in range(2, level + 1)
        ]
        db.commit_events(tid, 1, ups, db.rng_state(tid))
    code, out = old("retire", "yes")
    assert code == 0, out
    return old


def listed(new: Game, **saves: Path) -> str:
    """`scripts/saves.sh pull` of a new run: the other saves as text, then `session ended`."""
    folder = new.db.parent / "copies"
    folder.mkdir(exist_ok=True)
    for run, path in saves.items():
        export_db(path, folder / f"{run}.sql")
    code, out = new("ended", str(folder))
    assert code == 0, out
    return out


def created_with(new: Game, *more: str) -> tuple[int, str]:
    who = ("--name", "Wren", "--people", "saltborn", "--origin", "toll_ferry_orphan")
    return new("create", *who, *more)


def screen(of: Game) -> Any:
    page = of.db.parent / "page.json"
    assert of("screen", str(page))[0] == 0
    return json.loads(page.read_text(encoding="utf-8"))


# Retiring.


def test_retired_refuses_turns_until_undone(game: Game) -> None:  # noqa: F811
    game.create()
    game.choose_start()
    code, out = game("retire")
    assert code == 0 and "Below Level 5" in out and "session retire yes" in out
    assert not game.state()[0].retired  # Saying what it means does nothing.
    assert game("retire", "yes")[0] == 0 and game.state()[0].retired
    for step in (
        ("begin", "I walk on."),
        ("set", "violence", "low"),
        ("home", "buy"),
        ("trial",),
        ("retire",),
    ):
        code, out = game(*step)
        assert code == 1 and "session retire undo" in " ".join(out.split()), step
    assert "is retired" in game("status")[1]
    assert screen(game)["retired"] and "confirm" not in screen(game)["retire"]
    code, out = game("retire", "undo")
    assert code == 0 and "back in play" in out
    assert game("begin")[0] == 0
    code, out = game("retire", "yes")
    assert code == 1 and "turn is in progress" in out.lower()


def test_retire_takes_only_yes_or_undo(game: Game) -> None:  # noqa: F811
    game.create()
    assert game("retire", "undo")[0] == 1
    code, out = game("retire", "now")
    assert code == 1 and "session retire undo" in out
    card = screen(game)["retire"]
    assert card["confirm"].startswith("Retire Wren at Level 1?") and card["off"] == ""


def test_pantheon_play_retires_and_asks_before_going_on(tmp_path: Path, capsys: Any) -> None:
    _, state, _ = play(tmp_path, [*started_game(), "/retire", "/retire yes"], talk())
    assert state.retired
    assert "Below Level 5" in capsys.readouterr().out
    _, state, _ = play(tmp_path, ["n"], [])
    assert state.retired
    _, state, _ = play(tmp_path, ["y", "/quit"], [])
    assert not state.retired


# Reading other saves.


def test_the_old_save_is_byte_identical_after_a_new_game_reads_it(tmp_path: Path, capsys: Any) -> None:
    old = retired_save(tmp_path / "old", capsys, level=8)
    before = old.db.read_bytes()
    new = Game(tmp_path, capsys)
    assert "found: 1" in listed(new, main=old.db)
    text = (tmp_path / "copies" / "main.sql").read_bytes()
    code, out = created_with(new, "--past", "main")
    assert code == 0, out
    assert old.db.read_bytes() == before and (tmp_path / "copies" / "main.sql").read_bytes() == text
    state, _ = new.state()
    assert state.past is not None and state.past.name == "Wren" and state.past.level == 8


def test_a_later_turn_in_the_old_game_changes_nothing_in_the_new_one(tmp_path: Path, capsys: Any) -> None:
    old = retired_save(tmp_path / "old", capsys, level=8)
    new = Game(tmp_path, capsys)
    listed(new, main=old.db)
    assert created_with(new, "--past", "main")[0] == 0
    before = new.state()[0]
    assert old("retire", "undo")[0] == 0
    with Database.open(old.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, 2, [("died", {"death": 1})], db.rng_state(tid))
    (tmp_path / past_games.FILE).unlink()
    assert new.state()[0] == before


def test_a_game_still_going_is_never_offered(tmp_path: Path, capsys: Any) -> None:
    going = Game(tmp_path, capsys)
    going.create()
    old = retired_save(tmp_path / "old", capsys)
    (tmp_path / "new").mkdir()
    new = Game(tmp_path / "new", capsys)
    listed(new, main=going.db, ashes=old.db)
    assert screen_setup(new)["past"]["rows"] == [
        ["ashes", "Wren", "Saltborn adventurer, Level 1. Retired. Leaves a name and a story."]
    ]
    assert "Wren isn't listed: that game is still going." in screen_setup(new)["past"]["hint"]
    code, out = created_with(new, "--past", "main")
    assert code == 1 and "No ended character" in out
    assert "ashes: Wren" in new("setup")[1]


def screen_setup(new: Game) -> Any:
    return screen(new)["setup"]


def test_a_fork_of_an_ended_game_is_in_play_again(tmp_path: Path, capsys: Any) -> None:
    old = retired_save(tmp_path / "old", capsys)
    with Database.open(old.db) as db:
        assert [s.retired for s in past_games.characters(db)] == [True]
    assert old("fork", "0")[0] == 0
    with Database.open(old.db) as db:
        assert [s.retired for s in past_games.characters(db)] == [False]


def test_every_character_of_one_save_counts(tmp_path: Path, capsys: Any) -> None:
    """`create --fresh` starts another beside a retired one, once the player was told what that means."""
    old = retired_save(tmp_path / "old", capsys)
    code, out = created_with(old, "--fresh")
    assert code == 1 and "could not be picked up again" in " ".join(out.split())
    assert created_with(old, "--fresh", "--leave-retired")[0] == 0
    assert old("retire", "yes")[0] == 0
    export_db(old.db, tmp_path / "two.sql")
    found = past_games.gather(tmp_path, DATA)
    assert list(found.ended) == ["two", "two.2"] and found.going == [] and found.unread == []


def test_an_older_or_broken_save_never_stops_a_new_game(tmp_path: Path, capsys: Any) -> None:
    new = Game(tmp_path, capsys)
    folder = tmp_path / "copies"
    folder.mkdir()
    (folder / "broken.sql").write_text("not a save", encoding="utf-8")
    assert "Not read" in listed(new)
    assert "past" not in screen_setup(new)
    newer = retired_save(tmp_path / "newer", capsys)  # Holds an event this build doesn't know.
    with Database.open(newer.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.conn.execute("UPDATE event SET type = 'from_the_future' WHERE type = 'retired'")
        db.conn.commit()
    out = listed(new, ashes=newer.db, main=retired_save(tmp_path / "old", capsys).db)
    assert "cannot be read by this build" in out
    assert [row[0] for row in screen_setup(new)["past"]["rows"]] == ["main"]
    (tmp_path / past_games.FILE).write_text("[1]", encoding="utf-8")
    assert "past" not in screen_setup(new)
    assert created_with(new)[0] == 0


def test_nobody_makes_the_same_game_as_before(tmp_path: Path, capsys: Any) -> None:
    """The list being there changes nothing unless someone is picked."""
    old = retired_save(tmp_path / "old", capsys)
    logs = []
    for name in ("without", "with"):
        (tmp_path / name).mkdir()
        new = Game(tmp_path / name, capsys)
        if name == "with":
            listed(new, main=old.db)
        new.create()
        with closing(sqlite3.connect(new.db)) as conn:
            logs.append(conn.execute("SELECT turn, type, payload_json FROM event ORDER BY seq").fetchall())
    assert logs[0] == logs[1] and logs[0]


# The page.


def test_the_people_card_says_who_was_once_yours(tmp_path: Path, capsys: Any) -> None:
    new = Game(tmp_path, capsys)
    past_games.write(past_games.Found({"main": someone()}, [], []), tmp_path / past_games.FILE)
    assert created_with(new, "--past", "main")[0] == 0
    with Database.open(new.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        npc = {"id": "past_x", "name": "Ddraig Fawr", "role": "retired Elementalist", "tier": 1, "turn": 1}
        db.commit_events(
            tid,
            1,
            [
                ("npc_introduced", {**npc, "disposition": "neutral"}),
                (
                    "past_visited",
                    {"name": "x", "ended": "retired", "set": {"visited": True, "npc": "past_x"}},
                ),
            ],
            db.rng_state(tid),
        )
    [person] = screen(new)["cast"]
    assert person["past"] == "Lived about 20 years before you. Can teach you one lesson in Lore."


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({}, "Human Elementalist, Level 8. Retired. Can teach one lesson in Lore."),
        ({"ended": "dead"}, "Human Elementalist, Level 8. Died. Their grave holds a charm for Lore."),
        ({"level": 4}, "Human Elementalist, Level 4. Retired. Leaves a name and a story."),
    ],
)
def test_the_form_says_what_each_one_leaves(changes: dict[str, Any], says: str) -> None:
    assert past.summary(someone(**changes), DATA) == says


# A whole game, through the commands the play skill uses.


def test_word_the_meeting_and_the_lesson_in_play(tmp_path: Path, capsys: Any) -> None:
    new = Game(tmp_path, capsys)
    past_games.write(past_games.Found({"main": someone()}, [], []), tmp_path / past_games.FILE)
    assert created_with(new, "--past", "main")[0] == 0
    new.choose_start()
    new.opening(create=False)
    with Database.open(new.db) as db:  # Eight quiet turns, so the next commit is turn 10.
        tid = db.latest_timeline()
        assert tid is not None
        for n in range(2, 10):
            quiet = TurnRecord(n, "I wait.", f"Quiet hour {n} went by.")
            db.commit_turn(tid, quiet, [], db.rng_state(tid), db.load_state(tid), [])
    wait = {"span": "hours", "count": 1, "reason": "waiting"}
    out = _story(new, "I sit by the fire", "The fire burned low and nobody spoke.", "advance_time", wait)
    assert "Ddraig Fawr, a retired Elementalist, lives in Cinder Ford" in " ".join(out.split())
    assert any("Ddraig Fawr" in w["who"] for w in screen(new)["left_off"]["waiting"])
    code, out = new("begin", "I knock at the old one's door")
    assert code == 0 and "Past character: Ddraig Fawr" in " ".join(out.split())
    assert new("abandon")[0] == 0
    out = _story(
        new,
        "I knock at the old one's door",
        "The door opened a hand's width, and an old face looked out.",
        "meet_past_character",
        {"reason": "The character knocked."},
    )
    assert "one lesson from Ddraig Fawr" in " ".join(out.split())
    page = screen(new)
    [person] = [n for n in page["cast"] if n["name"] == "Ddraig Fawr"]
    assert person["past"].endswith("Taught you one lesson in Lore.")
    assert not any("Ddraig Fawr" in h for h in page["hooks"])
    assert new.state()[0].skills["lore"] == 1
