"""MF9.S1: a foe's blow is sized by its tier, not by the character's max HP (docs/specs/growth.md, D-222)."""

import re
from typing import Any

import pytest

from pantheon.engine import rare_story
from pantheon.engine.combat import blow_percent
from pantheon.engine.own import adapted_s2, adapted_s8
from pantheon.engine.progression import level_up, plain_strike, renown_up
from pantheon.engine.state import xp_to_next
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.cards import blow_hp, hp
from pantheon.world.schemas import Combat
from tests.engine import test_magic as magic
from tests.engine.test_magic import DATA, HOUND, character, damage, fight, move
from tests.engine.test_unwritten import unwritten

force = magic.force
FAILURE = magic.Outcome.FAILURE
COMBAT = DATA.combat


def at(level: int) -> Any:
    """A Warden with nothing on, at full HP."""
    sim = character()
    sim.state.level = level
    sim.state.stats["vigor"] = 25 + level
    sim.state.equipped = {}
    return sim


def foe(tier: int, threat: str = "standard") -> dict[str, Any]:
    return {**HOUND, "tier": tier, "threat": threat}


def taken(sim: Any, intent: str, tier: int, threat: str = "standard") -> int:
    """What one shown blow costs a character who swings at the foe and misses."""
    return damage(move(fight(sim, intent, foes=(foe(tier, threat),)), move="attack", target="f1")["events"])


def points(level: int, tier: int, threat: str, intent: str) -> int:
    sim = fight(at(level), intent, foes=(foe(tier, threat),))
    assert sim.state.fight is not None
    return blow_percent(sim.state, DATA, sim.state.fight.foes[0])


@pytest.mark.parametrize("level", [1, 5, 10])
def test_a_blow_costs_the_same_hp_at_every_level(force: Any, level: int) -> None:
    force(FAILURE)
    assert taken(at(level), "strike", 1) == 9


def test_a_same_tier_blow_keeps_its_points() -> None:
    for level, tier in ((1, 1), (10, 1), (11, 2), (25, 3)):
        found = [
            points(level, tier, threat, i) for threat in ("minion", "standard") for i in ("strike", "heavy")
        ]
        assert found == [7, 15, 15, 30]


def test_a_blow_from_another_tier_is_sized_by_its_own() -> None:
    assert points(10, 2, "standard", "strike") == 40  # 24 of 60 HP.
    assert points(11, 1, "standard", "strike") == 6  # 9 of 160 HP is 5.6 points.
    assert points(21, 0, "minion", "strike") == 1  # 1.4 points of 260 HP.


@pytest.mark.parametrize("tier", [2, 3])
def test_a_blow_from_a_tier_above_leaves_a_fresh_character_standing(force: Any, tier: int) -> None:
    force(FAILURE)
    sim = at(1)
    lost = taken(sim, "heavy", tier, "elite")
    assert 0 < lost <= sim.state.max_hp * COMBAT.blow_cap_percent // 100 and not sim.state.downed
    assert lost < COMBAT.blow_cost(tier, 30)  # The cap is what held it.


def test_the_cap_is_for_a_foe_above_alone(force: Any) -> None:
    force(FAILURE)
    sim = at(1)
    sim.state.stats["vigor"] = 0
    assert sim.state.max_hp == 10
    assert taken(sim, "heavy", 1) == 10 and sim.state.downed


def test_blow_hp_goes_on_past_its_last_tier() -> None:
    assert [COMBAT.hp_at(t) for t in range(6)] == [50, 60, 160, 260, 360, 460]


@pytest.mark.parametrize("table", [{}, {1: 60}, {0: 50, 2: 160}, {0: 0, 1: 60}])
def test_blow_hp_must_name_every_tier(table: dict[int, int]) -> None:
    with pytest.raises(ValueError, match="blow_hp names every tier"):
        Combat.model_validate(COMBAT.model_dump() | {"blow_hp": table})


def test_a_card_quotes_a_cut_in_the_hp_a_blow_costs() -> None:
    low, high = at(1).state, at(10).state
    assert blow_hp(low, DATA, 10) == blow_hp(high, DATA, 10) == 6
    assert hp(high, 10) > hp(low, 10)  # What the character heals or pays still grows with them.


def test_kin_are_spared_by_what_the_blow_costs_now() -> None:
    state = at(10).state
    state.wonders.kin = "tam"
    state.wounds = state.max_hp - 10
    assert rare_story.takes_for_kin(state, DATA, "tam", 30)  # Half of 18 HP.
    assert not rare_story.takes_for_kin(state, DATA, "tam", 34)  # Half of 20.4 HP would bring them down.


@pytest.mark.parametrize("hits_hard", [adapted_s2._hits_hard, adapted_s8._hits_hard])
def test_the_foe_that_hits_hardest_counts_its_tier(hits_hard: Any) -> None:
    sim = fight(at(5), "heavy", "strike", foes=(foe(1), foe(2)))
    assert sim.state.fight is not None
    weak, strong = sim.state.fight.foes
    assert hits_hard(sim.state, DATA, strong) > hits_hard(sim.state, DATA, weak) > 0
    strong.intent = "guard"
    assert hits_hard(sim.state, DATA, strong) == 0


# The line a level shows -------------------------------------------------------------------------------------


def said(sim: Any, kind: str) -> str:
    (event,) = [e for e in sim.events if e[0] == kind][-1:]
    return " ".join(ledger_lines([event], DATA))


def test_a_level_shows_hp_before_and_after_and_what_a_strike_takes(force: Any) -> None:
    sim = at(1)
    before = sim.state.max_hp
    sim.emit("xp_gained", {"amount": xp_to_next(1) - sim.state.xp, "kind": "milestone", "reason": "setup"})
    assert apply_tool(sim, "grant_xp", {"kind": "minor", "reason": "a deed"}).accepted
    assert sim.state.level == 2 and sim.state.max_hp > before
    line = said(sim, "level_up")
    assert f"Max HP {before} to {sim.state.max_hp}. A plain strike from a Tier 1 foe takes 9." in line
    force(FAILURE)
    sim.state.wounds = 0
    assert taken(sim, "strike", 1) == 9  # As the line says.


def test_the_line_counts_the_armour_worn_and_the_next_tier() -> None:
    sim = at(10)
    worn = next(i for i in DATA.items if i.kind == "armour" and 0 < i.block_percent < 15)
    sim.state.equipped = {"armour": worn.id}
    level_up(sim)
    less = COMBAT.blow_cost(2, 15 - worn.block_percent)
    assert f"A plain strike from a Tier 2 foe takes {less} through your armour." in said(sim, "level_up")
    assert plain_strike(sim.state, DATA, 2) == {"tier": 2, "hp": less, "armour": True}


def test_a_renown_step_and_a_crossing_show_it_too() -> None:
    sim = unwritten()
    before = sim.state.max_hp
    renown_up(sim)
    assert f"Max HP {before} to {before + 10}. A plain strike from a Tier 0 foe takes 8." in said(
        sim, "renown_gained"
    )
    crossed = ("crossed", {"tier": 1, "strike": plain_strike(sim.state, DATA, 1)})
    assert "Tier 1" in (line := " ".join(ledger_lines([crossed], DATA))) and "Max HP" not in line
    assert re.search(r"A plain strike from a Tier 1 foe takes \d+", line)


def test_a_level_from_an_older_save_shows_no_such_line() -> None:
    old = ("level_up", {"level": 2, "xp_spent": 100, "gains": {"vigor": 1}, "free_points": 1})
    assert "strike" not in " ".join(ledger_lines([old, ("crossed", {"tier": 2})], DATA))
