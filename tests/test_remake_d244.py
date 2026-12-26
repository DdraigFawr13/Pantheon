"""D-244: a new character can be rerolled until the opening begins, from a batch the page already holds."""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.rng import reroll_seeds
from pantheon.ui.cli.remake import BATCH
from tests.test_past_games import created_with, listed, retired_save
from tests.test_session import Game
from tests.test_table_page import TABLE_PAGE, _create, _page_function, _screen

FATED = ("--ruleset", "affinity", "--rite", "twin", "--fate", "fated", "--violence", "low", "--voice", "new")


@pytest.fixture
def game(tmp_path: Path, capsys: Any) -> Game:
    return Game(tmp_path, capsys)


def test_eng_03_the_reroll_taken_is_the_one_the_page_showed(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    before = game.state()[0]
    assert len(first["rerolls"]) == BATCH
    assert len({str(r["affinities"]) for r in first["rerolls"]}) > BATCH // 2  # They differ.
    shown = first["rerolls"][6]
    code, out = game("remake", "7", first["timeline"], "--talents", "0")
    assert code == 0, out
    after, now = _screen(game, tmp_path), game.state()[0]
    assert after["timeline"] != first["timeline"] and after["version"] != first["version"]
    for key in ("mix", "affinities", "grows"):
        assert after["rolled"][key] == shown[key]
    assert after["rolled"]["stats"] == first["rolled"]["stats"]
    for key in ("name", "people", "origin", "age", "flaw", "debt", "stats", "fated", "voice", "violence"):
        assert getattr(now, key) == getattr(before, key)
    assert now.permadeath == before.permadeath and now.voice == "new" and now.violence == "low"
    assert after["rerolls"] and after["rerolls"] != first["rerolls"]  # The next batch is a new one.


def test_d244_a_message_read_twice_rerolls_once(game: Game, tmp_path: Path) -> None:
    first = _create(game, tmp_path, *FATED)
    assert game("remake", "2", first["timeline"])[0] == 0
    kept = _screen(game, tmp_path)
    code, out = game("remake", "2", first["timeline"])
    assert code == 1 and "Nothing was rerolled" in " ".join(out.split())
    assert _screen(game, tmp_path)["timeline"] == kept["timeline"]
    for wrong in ("0", str(BATCH + 1)):
        assert game("remake", wrong, kept["timeline"])[0] == 1


def test_d244_no_reroll_once_the_opening_begins(game: Game, tmp_path: Path) -> None:
    screen = _create(game, tmp_path)
    game.choose_start()
    assert _screen(game, tmp_path)["rerolls"]  # Picks made do not end it.
    assert game("begin")[0] == 0
    assert _screen(game, tmp_path)["rerolls"] == []
    code, out = game("remake", "1", screen["timeline"])
    assert code == 1 and "can't be rerolled" in " ".join(out.split())


def test_d244_a_quick_start_has_no_rerolls(game: Game, tmp_path: Path) -> None:
    assert game("create", "--name", "Wren", "--quick", "vigor")[0] == 0
    assert _screen(game, tmp_path)["rerolls"] == []


def test_eng_03_reroll_seeds_are_settled_by_the_first_seed() -> None:
    assert reroll_seeds(5, 20)[:7] == reroll_seeds(5, 7)
    assert not set(reroll_seeds(5, 20)) & set(reroll_seeds(6, 20))


def test_d244_the_page_looks_through_rerolls_itself_and_sends_the_one_taken() -> None:
    page = TABLE_PAGE.read_text(encoding="utf-8")
    assert (
        '`Pantheon remake: ${n} of ${s.timeline}${talentHands(s).length ? `; talents ${rollAt.t}` : ""}`'
        in page
    )
    assert "remakeMsg(s, " in _page_function(page, "rollsFirst")
    assert "send(" not in _page_function(page, "rerollButton") + _page_function(page, "turnRow")
    skill = (TABLE_PAGE.parents[2] / ".claude/skills/play/SKILL.md").read_text(encoding="utf-8")
    assert "`Pantheon remake: <n> of <id>; talents <t>` (→ `session remake <n> <id> --talents <t>`" in skill


def test_d244_someone_who_came_before_stays_through_a_reroll(tmp_path: Path, capsys: Any) -> None:
    old = retired_save(tmp_path / "old", capsys)
    new = Game(tmp_path, capsys)
    listed(new, main=old.db)
    assert created_with(new, "--past", "main")[0] == 0
    before = new.state()[0].past
    assert before is not None
    assert new("remake", "1", _screen(new, tmp_path)["timeline"])[0] == 0
    assert new.state()[0].past == before
