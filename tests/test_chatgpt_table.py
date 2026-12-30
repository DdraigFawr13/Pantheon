"""The ChatGPT bridge sends only the player's screen, for the move that made it."""

import json
from pathlib import Path

import pytest

from scripts.chatgpt_table import receive, reply
from tests.test_finish_d160 import SUGGESTED, finish
from tests.test_session import Game


def test_table_delivery(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    game = Game(tmp_path, capsys)
    move = {"id": "test", "revision": 7, "message": "Pantheon create: quick=vigor | name=Tam Reed"}
    assert receive(game.db, move) == 0
    with pytest.raises(ValueError, match="Finish narration"):
        reply(game.db, move)
    assert finish(game, "The ferryman closed his book.", [SUGGESTED])[0] == 0
    screen = json.loads((tmp_path / "screen.json").read_text())
    assert screen["turn"] == 1
    assert reply(game.db, move) == {"id": "test", "revision": 7, "screen": screen}
    with pytest.raises(ValueError, match="Already received"):
        receive(game.db, move)
    with pytest.raises(ValueError, match="own"):
        reply(game.db, dict(move, revision=6))
    assert reply(game.db, move)["screen"] == screen


@pytest.mark.parametrize("message", ["Pantheon delete run: main", "Pantheon run: main", "hello"])
def test_table_cannot_manage_saves(tmp_path: Path, message: str) -> None:
    with pytest.raises(ValueError):
        receive(tmp_path / "game.db", {"id": "test", "revision": 1, "message": message})
    assert not list(tmp_path.iterdir())
