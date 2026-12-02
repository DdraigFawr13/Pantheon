"""M3 Memory S5: the Story so far card on the Table page's Journal tab (D-086 (5))."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.storage.db import Database, Summary
from pantheon.ui.cli.phone import story_so_far
from tests.test_session import Game


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_mem_s5_card_shows_chapters_then_the_open_scenes_in_story_order() -> None:
    summaries = [
        Summary("scene", 12, 14, "Turns 12 to 14: reached Halewick; met Senna Brask."),
        Summary("scene", 1, 5, "Wren crossed at Cinder Ford."),
        Summary("chapter", 1, 11, "Wren came to the Ford Reaches."),
        Summary("scene", 6, 11, "Covered by the chapter."),
        Summary("scene", 15, 18, "Marrow owes Wren a crossing."),
    ]
    card = story_so_far(summaries, [])
    assert card["entries"] == [
        {"label": "Chapter 1 · turns 1 to 11", "text": "Wren came to the Ford Reaches."},
        {
            "label": "Turns 12 to 14",
            "text": "Reached Halewick; met Senna Brask.",
        },  # The template's head goes.
        {"label": "Turns 15 to 18", "text": "Marrow owes Wren a crossing."},
    ]
    assert card["waiting"] == ""


def test_mem_s5_card_names_the_scenes_not_written_up_yet() -> None:
    card = story_so_far([Summary("scene", 1, 4, "Wren crossed.")], [(5, 9), (10, 12)])
    assert card["waiting"] == "Turns 5 to 12 are not written up yet; the narrator does it in a coming turn."
    assert story_so_far([], []) == {"entries": [], "waiting": ""}
    owed_only = story_so_far([], [(1, 13)])  # An old save before its backfill: no summary, one owed.
    assert owed_only == {
        "entries": [],
        "waiting": "Turns 1 to 13 are not written up yet; the narrator does it in a coming turn.",
    }


def test_mem_s5_screen_carries_the_story_so_far(game: Game, tmp_path: Path) -> None:
    game.create()
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    assert json.loads(page.read_text(encoding="utf-8"))["story"] == {"entries": [], "waiting": ""}
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.add_summary(tid, Summary("scene", 1, 1, "Wren woke on the ferry."))
    assert game("screen", str(page))[0] == 0
    story = json.loads(page.read_text(encoding="utf-8"))["story"]
    assert story["entries"] == [{"label": "Turn 1", "text": "Wren woke on the ferry."}]
