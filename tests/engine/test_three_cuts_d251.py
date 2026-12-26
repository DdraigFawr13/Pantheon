"""MF16.S19 (D-251): three older hands that won too often when played cleverly, turned down. What Forge Armour
and Hold Firm do now is in `own/test_iron.py` and `own/test_stone.py`; `tests/test_balance_kits.py` holds the
fights."""

from typing import Any

import pytest

from pantheon.engine import changes
from pantheon.engine.checks import Outcome
from pantheon.engine.progression import offer_missed_picks
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_flame import THREE
from tests.engine.test_magic import DATA, damage, force, move
from tests.engine.test_own import awake, facing
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.


@pytest.mark.parametrize(("skill", "how"), [("stone_golem", "guard"), ("everywhere_at_once", "flee")])
def test_eng01_each_waits_four_turns_as_its_card_says(force: Any, skill: str, how: str) -> None:
    force(Outcome.SUCCESS)
    sim = facing(skill, hits=30)
    move(armed(sim), move=how, skill=skill)
    if how == "flee":
        move(sim, move="guard")  # The second move of the same turn.
    for _ in range(4):
        armed(sim)
        assert "cooling down" in no(sim, "fight_move", move=how, skill=skill, stat="vigor")
        sim.state.wounds = 0
        move(sim, move="guard")
    move(armed(sim), move=how, skill=skill)
    card = skill_card(sim.state, DATA, skill)
    assert card is not None and "on turn 1, you can use it again on turn 6" in as_text(card)


@pytest.mark.parametrize("skill", ["stone_golem", "everywhere_at_once", "forge_armour", "hold_firm"])
def test_eng01_a_holder_from_before_is_told_once(skill: str) -> None:
    sim = awake(skill)
    sim.state.changes_known.clear()  # As a save has it from before.
    begun = len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    said = [line for line in ledger_lines(sim.events[begun:], DATA) if "new way" in line]
    name = next(s.name for s in DATA.skills if s.id == skill)
    assert len(said) == 1 and said[0].startswith(f"[bold]{name}[/bold] works in a new way now: ")
    assert skill in sim.state.skills and not changes.due(sim.state, DATA)


def test_eng01_armour_forged_before_the_change_stays_as_thick(force: Any) -> None:
    """A fight saved with 16 defence forged at 8 a metal goes on with it, and new metal adds 5 each."""
    force(Outcome.SUCCESS)
    sim = facing("forge_armour", foes=THREE)
    assert sim.state.fight is not None
    sim.state.fight.own["plate"] = 16
    sim.emit("count_changed", {"count": "metal", "to": 1, "tag": "set by the test"})
    done = move(armed(sim, "heavy"), move="guard", skill="forge_armour")
    assert sim.state.fight.own["plate"] == 21 and damage(done["events"]) == 0
