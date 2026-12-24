"""D-158: the session, page, lore and wording defects the 2026-12-22 audit found, one test each."""

import json
from pathlib import Path
from typing import Any

import pytest
from rich.console import Console
from rich.text import Text

from pantheon.config import Config
from pantheon.engine.state import GameState, Npc
from pantheon.memory import lore
from pantheon.memory.budget import estimate
from pantheon.narrator.loop import SCRIBE_TOOLS, numbers_in
from pantheon.narrator.validators import prose_problems
from pantheon.storage.db import Database, Summary
from pantheon.ui.cli.app import ledger_lines, sheet
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD
from tests.test_session import CLIMB, SUGGEST, Game, game  # noqa: F401

INDEX = lore.index_for(WORLD)
NEW = ("create", "--fresh", "--name", "Ash", "--people", "saltborn", "--origin")


def _screen(game: Game, tmp_path: Path) -> dict[str, Any]:  # noqa: F811
    page = tmp_path / "screen.json"
    assert game("screen", str(page))[0] == 0
    return dict(json.loads(page.read_text(encoding="utf-8")))


# The session.


def test_d082_the_page_unlocks_after_a_preview_a_go_and_a_back_off(game: Game, tmp_path: Path) -> None:  # noqa: F811
    """The page keeps its buttons as "Sent" until `version` changes; none of these three saves an event."""
    game.started()
    seen = [_screen(game, tmp_path)["version"]]
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    seen.append(_screen(game, tmp_path)["version"])
    assert _screen(game, tmp_path)["version"] == seen[-1]  # Nothing moved: the same version.
    game("abandon")
    seen.append(_screen(game, tmp_path)["version"])
    assert seen[1] != seen[0] and seen[2] != seen[1]
    game("begin", "I climb the slick wall")
    game("tool", "request_check", CLIMB)
    waiting = _screen(game, tmp_path)["version"]
    game("go")
    assert _screen(game, tmp_path)["version"] != waiting


def test_d082_the_page_unlocks_when_a_turn_is_dropped_with_no_preview(game: Game, tmp_path: Path) -> None:  # noqa: F811
    """A fight shows no preview, so a refused move was dropped at the version it was sent from: the page said
    "Sent" for 10 minutes with the answer above it (blind playtest, 2026-12-24)."""
    game.started()
    seen = [_screen(game, tmp_path)["version"]]
    for _ in range(2):  # The same move, refused twice, unlocks the page both times.
        assert game("begin", "I call the ability that is spent")[0] == 0
        assert game("abandon")[0] == 0
        seen.append(_screen(game, tmp_path)["version"])
    assert len(set(seen)) == 3
    assert _screen(game, tmp_path)["version"] == seen[-1]  # Nothing moved: the same version.


def test_ops03_a_refused_fresh_character_leaves_the_live_game_alone(game: Game) -> None:  # noqa: F811
    game.create()
    assert game(*NEW, "nowhere")[0] == 1
    state, _ = game.state()
    assert state.created and state.name == "Wren"
    assert game(*NEW, "toll_ferry_orphan")[0] == 0
    assert game.state()[0].name == "Ash"


def test_eng12_a_final_death_ends_the_timeline_in_session_play(game: Game) -> None:  # noqa: F811
    game.opening()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        db.commit_events(tid, 2, [("died", {"final": True})], db.rng_state(tid))
    assert game.state()[0].dead
    for step in (["begin", "I get up"], ["choose", "point", "vigor"], ["trial"], ["use", "healing_tonic"]):
        code, out = game(*step)
        assert code == 1 and "session fork N" in " ".join(out.split()), step
    assert game("fork", "1")[0] == 0
    assert not game.state()[0].dead


def test_nar06_a_dropped_request_check_still_leads_to_the_prose(game: Game) -> None:  # noqa: F811
    game.aftermath()
    game("begin", "I look at the wall")
    for _ in range(3):
        code, out = game("tool", "request_check", "{not json")
    code, out = game("status")
    assert code == 0 and "Turn 3 is in progress" in out


def test_a_missing_file_is_one_plain_line(game: Game) -> None:  # noqa: F811
    game.create()
    game.choose_start()
    game("begin")
    code, out = game("narrate", "no-such-file.md")
    assert code == 1 and "cannot be read" in out


def test_mem_a_chapters_refusals_do_not_count_its_first_scenes(game: Game, capsys: Any) -> None:  # noqa: F811
    from pantheon.memory.scenes import Owed

    game.opening()
    with Database.open(game.db) as db:
        tid = db.latest_timeline()
        assert tid is not None
        session = Session(db, game.db, WORLD, Config(), Console())
        scene, chapter = (Owed(k, 1, 1, (), (), frozenset(), "t", ()) for k in ("scene", "chapter"))
        for _ in range(2):
            session.backfill_one(tid, scene, "{}")
        session.backfill_one(tid, chapter, "{}")
        side = session._side(session.backfill_path, tid, 1)
    assert side["refused"] == 1 and side["level"] == "chapter"


# Words with square brackets are the player's, never markup.


def test_a_bracketed_debt_and_name_print_as_typed(game: Game) -> None:  # noqa: F811
    debt = "a favour [/owed] to the reeve"
    assert game(*NEW, "toll_ferry_orphan", "--debt", debt)[0] == 0
    assert debt in " ".join(game("hooks")[1].split())
    lines = ledger_lines([("hook_registered", {"description": debt})], WORLD.data)
    for line in lines:
        Text.from_markup(line)
    state = game.state()[0].model_copy(update={"name": "Wren [/x]", "titles": ["Stair [b]"]})
    console = Console(width=200, record=True)
    console.print(sheet(state, WORLD))
    text = console.export_text()
    assert "Wren [/x]" in text and "Stair [b]" in text


def test_the_screen_survives_a_bracketed_debt(game: Game, tmp_path: Path) -> None:  # noqa: F811
    assert game(*NEW, "toll_ferry_orphan", "--debt", "a favour [/owed]")[0] == 0
    assert _screen(game, tmp_path)["created"]


# The prose checks (NAR-04).


@pytest.mark.parametrize(
    "text",
    [
        "Marrow cast a look back at the ferry and began to train the lantern on the water.",
        "They rolled the barrel aside and began to descend.",
        "He handed over a roll of bandage as a roll of thunder crossed the ford.",
        "You take fifty-eight damage.",
        "Two voices spoke at once.",
    ],
)
def test_nar04_plain_words_are_not_tools_dice_or_numbers(text: str) -> None:
    assert prose_problems(text, {58}) == []


@pytest.mark.parametrize(
    "text",
    [
        "The blow lands for sixty damage.",
        "You take fifty-nine damage.",
        "It costs one hundred and five HP.",
        "The narrator calls request_check now.",
        "You rolled a seven.",
        "It came down to a roll of the dice.",
    ],
)
def test_nar04_an_invented_number_a_tool_or_dice_are_still_refused(text: str) -> None:
    assert prose_problems(text, {58, 7}) != []


def test_nar04_numbers_the_engine_wrote_in_words_may_be_told() -> None:
    told = numbers_in({"summary": "Mends 3 HP, to 41.", "id": "f7", "rows": ["+10 on guard"]})
    assert {3, 41, 10} <= told and 7 not in told


def test_nar05_the_scribe_can_close_a_hook() -> None:
    assert "resolve_hook" in SCRIBE_TOOLS


# Lore (MEM-03).


def _people(*names: str) -> GameState:
    return GameState(
        npcs=[
            Npc(id=n.lower().replace(" ", "_"), name=n, role="smith", tier=1, disposition="wary", turn=n_ + 1)
            for n_, n in enumerate(names)
        ]
    )


@pytest.mark.parametrize("said", ["I take Ilse Varrow's hammer.", "I ask Ilse.", "I take Ilse’s hammer."])  # noqa: RUF001
def test_mem03_a_person_is_known_by_first_name_and_by_a_possessive(said: str) -> None:
    rows = [Summary("scene", 1, 2, "Ilse showed Wren the forge.")]
    found = INDEX.retrieve(_people("Ilse Varrow"), rows, said)
    assert "Dossier: Ilse Varrow" in found and "showed Wren the forge" in found


def test_mem03_a_shared_or_common_first_word_names_nobody() -> None:
    assert "Dossier" not in INDEX.retrieve(_people("Ilse Varrow", "Ilse Hale"), [], "I ask Ilse.")
    assert "Dossier" not in INDEX.retrieve(_people("Reed Hale"), [], "I cut a reed.")
    assert "Dossier" not in INDEX.retrieve(_people("Old Marrow"), [], "The old road.")


def test_mem03_a_long_dossier_keeps_the_person_and_the_newest_scenes() -> None:
    rows = [
        Summary("scene", n, n, f"Marrow spoke, scene {n}. " + "He told a long tale. " * 40)
        for n in range(1, 60)
    ]
    found = INDEX.retrieve(_people("Marrow"), rows, "I ask Marrow.")
    assert "Dossier: Marrow, smith" in found and "scene 59." in found and "scene 1." not in found
    assert estimate(found) <= lore.LORE_CAP
