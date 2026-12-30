"""MF.S10 (D-178): the week command on both play paths, and the card's data on the Table page."""

import json
from pathlib import Path
from typing import Any

from pantheon.storage.db import Database, TurnRecord
from tests.test_home_commands import record
from tests.test_play import narration, play, started_game, talk
from tests.test_session import Game
from tests.test_table_page import game  # noqa: F401


def pad(db_path: Path, turns: int = 9) -> None:
    """Empty turns, up to the one before the first turn a week is open."""
    with Database.open(db_path) as db:
        tid = db.latest_timeline()
        assert tid is not None
        for turn in range(db.last_turn(tid) + 1, turns + 1):
            entry = TurnRecord(turn, "I wait.", "Nothing much happened.", False, 0, 0, 0)
            db.commit_turn(tid, entry, [], db.rng_state(tid), db.load_state(tid))


def card(game: Game, tmp_path: Path) -> Any:  # noqa: F811
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    return json.loads(page.read_text(encoding="utf-8"))["week"]


def test_session_week_settles_saves_and_prints_the_begin_line(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.started()
    code, out = game("week", "train lore; work")
    assert code == 1 and "turns" in out and card(game, tmp_path) is None
    pad(game.db)
    shown = card(game, tmp_path)
    assert set(shown) == {"label", "hint", "title", "cost", "warns", "picks"}
    assert [p["id"] for p in shown["picks"]] == ["train", "work", "trade", "person", "thread", "heal"]
    code, out = game("week", "train lore")
    assert code == 1 and "two things" in out and game.state()[0].week is None
    code, out = game("week", "train lore; work")
    assert code == 0, out
    assert "Time passes (a week in Cinder Ford)" in out and "The week is spent: 7 days" in out
    assert 'Next: `session begin "[I spend a week in Cinder Ford.' in out
    state, _ = game.state()
    assert state.week is not None and state.week.turn == 10 and state.day == 7
    assert card(game, tmp_path) is None
    code, out = game("begin", "[I spend a week in Cinder Ford. Narrate it and what it brought.]")
    assert code == 0 and "Week: the character spent 7 days in Cinder Ford" in " ".join(out.split())
    code, out = game("week", "train lore; work")
    assert code == 1 and "in progress" in out


def test_session_week_stops_on_a_warning_until_go(game: Game, tmp_path: Path) -> None:  # noqa: F811
    game.started()
    pad(game.db)
    hook = {"id": 90, "turn": 4, "description": "the rope", "due_condition": "x", "who": "Tam",
            "promise": "bring the rope", "deadline_day": 3}  # fmt: skip
    record(game.db, ("hook_registered", hook))
    assert any("bring the rope" in line for line in card(game, tmp_path)["warns"])
    code, out = game("week", "train lore; work")
    assert code == 0 and "bring the rope" in out and "Nothing changed" in out and "--go" in out
    assert game.state()[0].week is None and game.state()[0].day == 0
    code, out = game("week", "train lore; work", "--go")
    assert code == 0 and "Next: `session begin" in out and game.state()[0].week is not None


def test_play_week_shows_the_card_asks_after_a_warning_and_tells_it(tmp_path: Path, capsys: Any) -> None:
    play(tmp_path, [*started_game(), "/quit"], talk())
    db_path = tmp_path / "game.db"
    pad(db_path)
    hook = {"id": 90, "turn": 9, "description": "the rope", "due_condition": "x", "who": "Tam",
            "promise": "bring the rope", "deadline_day": 3}  # fmt: skip
    record(db_path, ("hook_registered", hook))
    capsys.readouterr()
    lines = ["week", "week train lore; work", "n", "week train lore; work", "y", "/quit"]
    code, state, _ = play(tmp_path, lines, narration())
    out = " ".join(capsys.readouterr().out.split())
    assert code == 0 and state.week is not None and state.day == 7
    assert "A week in Cinder Ford" in out and "To take it: week" in out
    assert out.count("bring the rope") >= 2 and "Nothing changed" in out


def test_companion_search_and_promise_stay_visible_together(game: Game, tmp_path: Path) -> None:  # noqa: F811
    from tests.test_home_commands import TAM

    game.started()
    pad(game.db)
    record(
        game.db,
        TAM,
        (
            "hook_registered",
            {
                "id": 90,
                "turn": 4,
                "description": "private",
                "known": "Return the rope",
                "due_condition": "x",
                "who": "Tam",
                "promise": "return the rope",
                "deadline_day": 3,
            },
        ),
        (
            "companion_joined",
            {"npc": "tam", "name": "Tam", "style": "blade", "label": "Blade", "since_day": 0},
        ),
        ("companion_left_behind", {"name": "Tam", "npc": "tam", "until": 5}),
    )
    week = card(game, tmp_path)
    page = json.loads((tmp_path / "screen.json").read_text())
    assert page["deadlines"] == ["Return the rope (by 4 Seedtide)"]
    assert page["search_until"] == "6 Seedtide"
    person = next(n for n in page["cast"] if n["name"] == "Tam")
    assert person["commitments"] == page["deadlines"]
    assert any("6 Seedtide" in line for line in week["warns"])
