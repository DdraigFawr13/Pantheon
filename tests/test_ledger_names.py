"""Ledger lines name skills as the sheet does, never by their ids (owner's runs, 2026-12-15)."""

from rich.text import Text

from pantheon.ui.cli.app import ledger_lines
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
