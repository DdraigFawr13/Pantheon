"""The same item work on both rulesets, from committed events to combat and back."""

from typing import Any

import pytest

from pantheon.engine import equipment as eq
from pantheon.engine import foe_hp, gear, weapon_magic
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import roll_loot
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import equip_item, unequip_item
from pantheon.engine.traits import bonuses
from tests.engine.test_magic import DATA, fight, force, move
from tests.engine.test_own import awake

__all__ = ["force"]
EDGE, MADE = (next(s for s in DATA.skills if s.id == i) for i in ("mana_blade", "conjure_weapon"))


def kit() -> Simulation:
    sim = awake("mana_blade", "conjure_weapon")
    sim.state.level = 10  # Every star and rune is open (D-309).
    for key, count in (
        ("dagger", 2),
        ("chain_shirt", 1),
        ("silver_ring", 1),
        ("salvage", 500),
        ("stairglass", 100),
    ):
        sim.emit("item_changed", {"item": key, "quantity": count, "reason": "test"})
    for key in ("dagger", "chain_shirt", "silver_ring"):
        if key not in sim.state.equipped.values():
            equip_item(sim, key)
    return sim


def test_stars_scale_on_a_single_copy_and_stop_at_the_cap() -> None:
    sim = kit()
    state = sim.state
    state.level = 71
    before = state.model_copy(deep=True)
    at = len(sim.events)
    for _ in range(5):
        eq.tune(sim, "dagger:0:star")
    for _ in range(7):
        eq.tune(sim, "dagger:0:raise")
    assert foe_hp.weapon(state, DATA) == 5 + 40 + 42
    assert eq.copy_at(state, "dagger", 1) == eq.PLAIN
    for key in ("dagger:0:star", "dagger:0:raise", "dagger:999:mana", "salvage:0:star", "dagger:-1:star"):
        with pytest.raises(Rejected):
            eq.tune(sim, key)
    assert replay(sim.events[at:], before) == state
    assert GameState.model_validate_json(state.model_dump_json()) == state


def test_no_free_upgrades_or_charge_duplication() -> None:
    sim = kit()
    s = sim.state
    s.mana_spent = 8
    eq.tune(sim, "dagger:0:mana")
    eq.trigger(sim, "weapon")
    assert s.mana_spent == 5
    eq.tune(sim, "dagger:1:select")
    assert eq.active(s, "weapon") == eq.PLAIN
    eq.tune(sim, "dagger:1:select")
    assert eq.active(s, "weapon").remaining == 1
    unequip_item(sim, "weapon")
    equip_item(sim, "dagger")
    eq.trigger(sim, "weapon")
    eq.trigger(sim, "weapon")
    assert s.mana_spent == 2 and eq.active(s, "weapon").remaining == 0
    sim.emit("time_advanced", {"span": "hour", "minutes": 60})
    assert eq.active(s, "weapon").remaining == 0
    sim.emit("time_advanced", {"span": "rest", "minutes": 480})
    assert eq.active(s, "weapon").remaining == 2
    s.inventory.pop("stairglass")
    before = s.model_dump()
    with pytest.raises(Rejected):
        eq.tune(sim, "dagger:0:vigor")
    assert s.model_dump() == before


def test_physical_runes_and_edge_do_not_leak_into_a_conjuration() -> None:
    sim = kit()
    s = sim.state
    eq.tune(sim, "dagger:0:star")
    eq.tune(sim, "dagger:0:vigor")
    assert eq.stat_bonuses(s, DATA, "vigor", False)
    assert not eq.stat_bonuses(s, DATA, "vigor", True)
    weapon_magic.sharpen(sim, EDGE)
    assert foe_hp.weapon(s, DATA, edged=True) == 9
    weapon_magic.make(sim, MADE, "axe")
    weapon_magic.sharpen(sim, EDGE)
    assert foe_hp.weapon(s, DATA, edged=True) == 9 and not eq.stat_bonuses(s, DATA, "vigor", False)
    eq.tune(sim, "dagger:0:mana")
    s.mana_spent = 10
    eq.trigger(sim, "weapon")
    assert s.mana_spent == 10
    equip_item(sim, "dagger")
    assert foe_hp.weapon(s, DATA, edged=True) == 6 and not s.edge_attacks


def test_sale_removes_spares_and_then_clears_every_bonus() -> None:
    sim = kit()
    s = sim.state
    eq.tune(sim, "dagger:0:star")
    while s.inventory["dagger"] > 1:
        sim.emit("item_changed", {"item": "dagger", "quantity": -1, "reason": "sold"})
    assert eq.active(s, "weapon").stars == 1
    weapon_magic.sharpen(sim, EDGE)
    sim.emit("item_changed", {"item": "dagger", "quantity": -1, "reason": "sold"})
    assert not s.edge_attacks and "dagger" not in s.finishes and "weapon" not in s.equipped
    sim.emit("item_changed", {"item": "dagger", "quantity": 1, "reason": "bought"})
    assert eq.copy_at(s, "dagger") == eq.PLAIN


def test_craft_moves_work_and_preserves_charges() -> None:
    sim = kit()
    eq.tune(sim, "dagger:0:mana")
    sim.state.mana_spent = 2
    eq.trigger(sim, "weapon")
    sim.emit(
        "gear_improved",
        {
            "from": "dagger",
            "to": "sword",
            "piece": "Dagger",
            "name": "Sword",
            "slot": "weapon",
            "reason": "smith",
            "was": None,
            "own_name": None,
            "in_use": True,
        },
    )
    assert eq.active(sim.state, "weapon").remaining == 1
    assert eq.copy_at(sim.state, "dagger") == eq.PLAIN


def test_weapon_and_armour_fire_only_on_their_trigger(force: Any) -> None:
    sim = kit()
    eq.tune(sim, "dagger:0:mana")
    eq.tune(sim, "chain_shirt:0:stamina")
    sim.state.mana_spent = sim.state.stamina_spent = 30  # More than comes back in a turn.
    fight(sim, "strike", "strike")
    with pytest.raises(Rejected):
        eq.tune(sim, "dagger:0:star")
    force(Outcome.FAILURE)
    move(sim, move="attack", target="f1")
    assert eq.active(sim.state, "weapon").remaining == 2
    assert eq.active(sim.state, "armour").remaining == 1
    force(Outcome.SUCCESS)
    move(sim, move="attack", target="f1")
    assert eq.active(sim.state, "weapon").remaining == 1


def test_charm_and_armour_bonuses() -> None:
    sim = kit()
    s = sim.state
    for item in ("silver_ring", "chain_shirt"):
        eq.tune(sim, item + ":0:star")
    assert ("Your silver ring", 10) in bonuses(s, DATA, "presence", None, category="persuasion")
    armour = DATA.item_of("chain_shirt")
    assert armour and gear.number(s, DATA, armour) == 6
    assert "6 block" in eq.workshop(s, DATA)["chain_shirt"][0]["summary"]


def test_elite_loot_is_tiered_and_does_not_overwrite_work() -> None:
    sim = kit()
    sim.state.level = 21
    eq.tune(sim, "chain_shirt:0:star")
    for _ in range(100):
        found = roll_loot(sim, "foe:elite", "test")
        if found.get("equipment"):
            key = found["equipment"][-1]["item"]
            assert eq.copy_at(sim.state, key, sim.state.inventory[key] - 1).tier == 3
            assert not eq.active(sim.state, "armour").rune
            return
    pytest.fail("expected equipment in the seeded loot stream")


def test_armour_upgrades_keep_guard_relevant() -> None:
    s = kit().state
    armour = DATA.item_of("chain_shirt")
    assert armour and gear.after_armour(s, DATA, armour, 15) == 10
    eq.set_copy(s, armour.id, 0, eq.Finish(stars=5, tier=8))
    assert gear.after_armour(s, DATA, armour, 15) == 3
    assert gear.after_armour(s, DATA, armour, 30) == 10
    assert gear.after_armour(s, DATA, armour, 6) == 1
    assert gear.after_armour(s, DATA, armour, 0) == 0


def test_invalid_charges_and_full_pool() -> None:
    with pytest.raises(ValueError):
        eq.Finish(rune="mana", spent=3)
    with pytest.raises(ValueError):
        eq.Finish(rune="resolve", spent=1)
    sim = kit()
    eq.tune(sim, "silver_ring:0:mana")
    sim.state.mana_spent = 0
    eq.trigger(sim, "charm")
    assert eq.active(sim.state, "charm").remaining == 2


def test_charm_uses_a_charge_on_a_real_matching_roll_only() -> None:
    from pantheon.engine.tools import apply_tool, check_preview

    sim = kit()
    eq.tune(sim, "silver_ring:0:mana")
    sim.state.mana_spent = 7
    args = {"category": "persuasion", "stat": "presence", "difficulty": "hard", "challenge_tier": 1}
    check_preview(sim.state, DATA, args)
    assert eq.active(sim.state, "charm").remaining == 2
    result = apply_tool(sim, "request_check", args)
    assert result.accepted
    assert eq.active(sim.state, "charm").remaining == 1 and sim.state.mana_spent == 4
