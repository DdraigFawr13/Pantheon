"""Ledger lines name skills as the sheet does, never by their ids (owner's runs, 2026-12-15)."""

from pathlib import Path

import pytest
from rich.console import Console
from rich.text import Text

from pantheon.config import load_config
from pantheon.storage.db import Database
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD

assert WORLD.data is not None
DATA = WORLD.data
NAME = {s.id: s.name for s in DATA.skills}


def _plain(events: list[tuple[str, dict[str, object]]]) -> str:
    return " | ".join(Text.from_markup(line).plain for line in ledger_lines(events, DATA))


def test_ledger_lines_name_skills_not_ids() -> None:
    sid = "y_quicken"
    text = _plain(
        [
            ("skill_gained", {"skill": sid, "rank": 1, "rarity": "common", "kit": "growth"}),
            ("trained", {"skill": sid, "days": 2}),
            ("discovery_declined", {"skill": sid}),
            ("skill_spent", {"skill": sid, "cost": 5, "pool": "mana"}),
        ]
    )
    assert NAME[sid] in text and sid not in text and "y quicken" not in text


@pytest.mark.parametrize("people", ["humans", "saltborn", "stonekin"])
def test_d194_a_rite_line_keeps_its_plain_words(people: str, tmp_path: Path) -> None:
    """The page's names pass left "a rift-touched stone" as "a rift-touched Stone"."""
    rite = next(p.rite for p in DATA.peoples if p.id == people)
    event = ("affinity_values_set", {"people": people, "awake": {"tide": 20, "stone": 12}})
    with Database.open(tmp_path / "g.db") as db:
        page = Session(db, tmp_path / "g.db", WORLD, load_config(tmp_path / "none.toml"), Console())
        assert page.pretty(_plain([event])) == f"{rite} The Ledger reads: Water 20, Stone 12."


def test_ledger_lines_name_elements_as_the_sheet_does() -> None:
    raised = _plain([("affinity_raised", {"affinity": "tide", "rank": 2})])
    lent = _plain([("element_lent", {"element": "tide"})])
    assert "water rank 2" in raised and lent.endswith("is water")
