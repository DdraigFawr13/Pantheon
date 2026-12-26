"""MF16.S17 (D-251): six skills or pairs that won too often against two elites, turned down. Their rules
stay and only numbers changed; `tests/test_balance_kits.py` holds the fights."""

from typing import Any

import pytest

from pantheon.engine import changes
from pantheon.engine.checks import Outcome
from pantheon.engine.progression import offer_missed_picks
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import as_text
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.test_magic import DATA, fight, force, move, of
from tests.engine.test_own import awake
from tests.engine.test_play_types import TITAN
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

# What each waits now, in turns, and what its card says of its new number.
WAITS = {"call_a_wolf": 7, "lightning_rod": 4, "heavy_parry": 2, "perfect_parry": 4, "bank_the_fire": 2}
CUT = (*WAITS, "wickskin", "t2_warden_dig_in")


def in_fight(*skills: str, intent: str = "strike", foes: int = 1) -> Any:
    sim = fight(awake(*skills), *[intent] * foes, foes=(TITAN,) * foes)
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 30
    return sim


def use(sim: Any, skill: str, intent: str = "strike") -> dict[str, Any]:
    sim.state.wounds = 0
    return move(armed(sim, intent), move="guard", skill=skill)


@pytest.mark.parametrize(("skill", "turns"), WAITS.items())
def test_eng01_each_waits_as_long_as_its_card_says(force: Any, skill: str, turns: int) -> None:
    force(Outcome.SUCCESS)
    sim = in_fight(skill)
    use(sim, skill)
    for _ in range(turns):
        armed(sim)
        assert "cooling down" in no(sim, "fight_move", move="guard", skill=skill, stat="vigor")
        sim.state.wounds = 0
        move(sim, move="guard")
    use(sim, skill)
    card = skill_card(sim.state, DATA, skill)
    assert card is not None and f"on turn 1, you can use it again on turn {turns + 2}" in as_text(card)


@pytest.mark.parametrize(
    ("skill", "intent", "hits"),
    [("heavy_parry", "heavy", 2), ("heavy_parry", "strike", 0), ("perfect_parry", "heavy", 1),
     ("perfect_parry", "strike", 1)],
)  # fmt: skip
def test_eng01_what_a_parried_foe_loses(force: Any, skill: str, intent: str, hits: int) -> None:
    force(Outcome.FAILURE)
    done = use(in_fight(skill), skill, intent)
    assert sum(p["hits"] for p in of(done["events"], "foe_hit")) == hits


def test_eng01_a_living_torch_costs_seven_percent_a_turn(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = in_fight("wickskin")
    before = sim.state.hp
    use(sim, "wickskin")
    assert before - sim.state.hp == -(-sim.state.max_hp * 7 // 100)


def test_the_wolfs_card_says_when_it_bites() -> None:
    card = skill_card(awake("call_a_wolf").state, DATA, "call_a_wolf")
    assert card is not None and "every third turn, counting this one" in as_text(card)


@pytest.mark.parametrize("skill", CUT)
def test_eng01_a_holder_from_before_is_told_once(skill: str) -> None:
    """Set Your Feet had changed in MF16.S14b too, so one who was told of that is told again."""
    sim = awake(skill)
    sim.state.changes_known[:] = ["t2_warden_dig_in"]
    begun = len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    said = [line for line in ledger_lines(sim.events[begun:], DATA) if "new way" in line]
    name = next(s.name for s in DATA.skills if s.id == skill)
    assert len(said) == 1 and said[0].startswith(f"[bold]{name}[/bold] works in a new way now: Block")
    assert skill in sim.state.skills and not changes.due(sim.state, DATA)


@pytest.mark.parametrize(("every", "bites"), [(2, [True, False]), (3, [False, True])])
def test_a_wolf_called_before_the_change_bites_as_it_did(force: Any, every: int, bites: list[bool]) -> None:
    """A fight saved with a wolf in it goes on: that wolf keeps its own number, so it bites a turn earlier."""
    force(Outcome.FAILURE)
    sim = in_fight("call_a_wolf")
    use(sim, "call_a_wolf", "guard")
    assert sim.state.fight is not None and sim.state.fight.body is not None
    assert sim.state.fight.body.every == 3
    sim.state.fight.body.every = every
    turns = [bool(of(move(armed(sim, "guard"), move="guard")["events"], "foe_hit")) for _ in range(2)]
    assert turns == bites
