"""Replay the same Table move across five interruption points on disposable saves."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database
from pantheon.ui.cli.session import Session
from tests.test_session import CLIMB, SUGGEST, Game, played_once
from tests.test_tap_d252 import feed, saved


def prepare(game: Game, case: str) -> None:
    game.started()
    assert game("begin", "I climb the wall")[0] == 0
    assert game("tool", "request_check", CLIMB)[0] == 0
    assert game("go")[0] == 0
    assert game.narrate("Wren reached for a crack in the wall.\n\n<<CHECK>>\n\nLoose grit fell.")[0] == 0
    if case == "reward":
        assert game("tool", "grant_xp", json.dumps(dict(kind="minor", reason="the climb")))[0] == 0
    if case == "wound":
        damage = dict(kind="damage", source="hazard:rocks", reason="rocks")
        assert game("tool", "apply_effect", json.dumps(damage))[0] == 0
    if case == "rejection":
        assert (
            "Rejected" in game("tool", "grant_xp", json.dumps(dict(kind="enormous", reason="the climb")))[1]
        )


def snapshot(game: Game) -> tuple[Any, ...]:
    screen = feed(game)
    assert screen["turn"] == 2 and not screen["in_progress"]
    with Database.open(game.db) as db:
        tid = db.latest_timeline() or ""
        events = [(e["type"], e["payload"]) for e in db.events(tid) if e["turn"] == 2]
        assert sum(t == "check_resolved" for t, _ in events) == 1
        text = db.turns(tid)[-1].narration
    return saved(game), events, text, screen["options"], screen["prose"], screen["odds"]


@pytest.mark.parametrize("case", ["roll", "reward", "wound", "rejection"])
@pytest.mark.parametrize("point", ["save_pending", "commit_turn", "_write_events", "clean_up", "wrote"])
def test_recovery(
    tmp_path: Path, capsys: Any, monkeypatch: pytest.MonkeyPatch, case: str, point: str
) -> None:
    (tmp_path / "clean").mkdir()
    clean, cut = (Game(tmp_path / folder, capsys) for folder in ("clean", "cut"))
    played_once(clean.db.parent, ("recovery", case), lambda: prepare(clean, case))
    # The session is closed. Branch the same pending command before either path commits it.
    shutil.copytree(clean.db.parent, cut.db.parent)
    menu = ("tool", "suggest_actions", SUGGEST)
    assert clean(*menu)[0] == 0
    assert clean("commit")[0] == 0
    expected = snapshot(clean)
    if point != "save_pending":
        assert cut(*menu)[0] == 0
    owner = Database if point in {"commit_turn", "_write_events"} else Session
    original = getattr(owner, point)

    def stop(*args: Any, **kwargs: Any) -> None:
        if point in {"_write_events", "wrote"}:
            original(*args, **kwargs)
        raise InterruptedError

    with monkeypatch.context() as patch:
        patch.setattr(owner, point, stop)
        with pytest.raises(InterruptedError):
            cut(*(menu if point == "save_pending" else ("commit",)))
    if point == "save_pending":
        assert cut(*menu)[0] == 0
    assert cut("commit")[0] == 0
    assert snapshot(cut) == expected
    assert cut("status")[0] == 0
    assert snapshot(cut) == expected


def test_restored_backup_plays_the_same_next_move(tmp_path: Path, capsys: Any) -> None:
    (tmp_path / "original").mkdir()
    (tmp_path / "restored").mkdir()
    clean, restored = (Game(tmp_path / folder, capsys) for folder in ("original", "restored"))
    clean.started()
    with Database.open(clean.db) as db:
        Database._backup(db.conn, clean.db, 1)
    backup = clean.db.with_name("game.db.schema1.bak")
    before = saved(clean)
    for game in (clean, restored):
        if game is restored:
            shutil.copyfile(backup, restored.db)
            assert saved(restored) == before
        assert game("begin", "I climb the wall")[0] == 0
        assert game("tool", "request_check", CLIMB)[0] == 0
        assert game("go")[0] == 0
        assert game.narrate("Wren reached up.\n\n<<CHECK>>\n\nLoose grit fell.")[0] == 0
        assert game("tool", "suggest_actions", SUGGEST)[0] == 0
        assert game("commit")[0] == 0
    assert snapshot(restored) == snapshot(clean)
