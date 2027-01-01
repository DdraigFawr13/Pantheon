"""The faults that two audits found in the gear and the weapon magic (D-309, docs/audit/2027-01-01-repo*.md):
each test is named after its finding, and for each finding one failed before the fix. The edge of a pair that
missed is the exception: the audit only read that case, and it held already."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import equipment as eq
from pantheon.engine import foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, equip_item
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_magic_outside import cast
from tests.engine.test_own import awake, facing
from tests.engine.test_talent_moves_d197 import held
from tests.engine.unique.scene import say, scene

__all__ = ["force"]

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
FORMULA = "unique_inventive_formula_arcane1"
MADE, EDGE, BOLT, HOLD = "conjure_weapon", "mana_blade", "arcane_bolt", "jaws_that_hold"
FIELD = {"stat": "intellect", "challenge_tier": 1}


def equipped(sim: Simulation, **pack: int) -> Simulation:
    """A character of Level 10 who uses a dagger, a chain shirt and a ring, with this in the pack too."""
    have = {"dagger": 1, "chain_shirt": 1, "silver_ring": 1, "salvage": 200, "stairglass": 50, **pack}
    sim.state.level, sim.state.finishes = 10, {}
    sim.state.inventory = {item: n for item, n in have.items() if n}
    sim.state.equipped = {"weapon": "dagger", "armour": "chain_shirt", "charm": "silver_ring"}
    return sim


def key_of(sim: Simulation, item: str, work: str, copy: int = 0) -> str:
    """The key that the page would send for this work on this copy."""
    row = eq.workshop(sim.state, DATA)[item][copy]
    return next(str(a["key"]) for a in row["actions"] if a["key"].split(":")[2] == work)


# Repo audit 1 ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("purpose", ["open", "other"])
@pytest.mark.parametrize("order", [(MADE, EDGE), (EDGE, MADE)])
def test_f3_the_weapon_and_its_edge_pair_in_any_order_outside(
    force: Any, purpose: str, order: tuple[str, str]
) -> None:
    """Whichever of the two rolls goes first; if neither does, the weapon comes before its edge."""
    force(HIT)
    sim = held(FORMULA, *order)
    sim.state.equipped.pop("weapon", None)
    sim.state.equipped["weapon"] = "dagger"
    target = {MADE: "a spear for the lock", EDGE: "the lock"}
    first, second = order
    pair = {"skill": second, "purpose": "other", "target": target[second]}
    done = cast(sim, skill=first, purpose=purpose, target=target[first], **FIELD, formula=pair)
    assert len(of(done["events"], "check_resolved")) == (purpose == "open")
    assert len(of(done["events"], "skill_spent")) == 2
    if MADE in (first if purpose == "other" else "", second):
        assert sim.state.conjured == "spear"
    if purpose == "other":
        assert sim.state.edge_attacks == 2


@pytest.mark.parametrize("second", [BOLT, EDGE])
def test_f3_the_pair_works_in_a_fight_with_either_first(force: Any, second: str) -> None:
    force(HIT)
    sim = scene("inventive", "formula", MADE, EDGE, BOLT, hits=100)
    done = say(
        sim, f"formula:{second}", move="attack", stat="agility", target="f1", skill=MADE, choice="spear"
    )
    assert len(of(done["events"], "check_resolved")) == 1
    assert sim.state.conjured == "spear" and sim.state.edge_attacks == (2 if second == EDGE else 0)


def test_f4_a_second_tap_on_the_same_button_pays_nothing() -> None:
    sim = equipped(awake(EDGE))
    key = key_of(sim, "dagger", "star")
    eq.tune(sim, key)
    salvage = sim.state.inventory["salvage"]
    with pytest.raises(Rejected):
        eq.tune(sim, key)
    assert sim.state.inventory["salvage"] == salvage and eq.copy_at(sim.state, "dagger").stars == 1
    eq.tune(sim, key_of(sim, "dagger", "star"))
    assert eq.copy_at(sim.state, "dagger").stars == 2


def test_f18_a_rest_with_nothing_to_heal_ends_the_weapon_and_its_edge() -> None:
    sim = awake(MADE, EDGE)
    for skill, target in ((MADE, "axe"), (EDGE, "self")):
        cast(sim, skill=skill, purpose="other", target=target, **FIELD)
    assert sim.state.conjured and sim.state.edge_attacks
    sim.emit("time_advanced", {"span": "rest", "minutes": 480})
    assert not sim.state.conjured and not sim.state.edge_attacks


def test_f19_a_spell_fires_no_weapon_rune(force: Any) -> None:
    force(HIT)
    sim = facing(BOLT, EDGE, hits=100)
    sim.state.inventory["dagger"], sim.state.equipped["weapon"] = 1, "dagger"
    eq.set_copy(sim.state, "dagger", 0, eq.Finish(rune="mana"))
    sim.state.mana_spent = 20
    move(sim, move="attack", skill=BOLT, stat="intellect", target="f1")
    assert eq.active(sim.state, "weapon").remaining == 2
    move(sim, move="attack", stat="agility", target="f1")
    assert eq.active(sim.state, "weapon").remaining == 1


# Repo audit 2 ----------------------------------------------------------------------------------------------


def test_2f5_a_second_rune_for_the_same_stat_adds_nothing() -> None:
    from pantheon.engine.traits import bonuses

    sim = equipped(awake(EDGE))
    plain = sum(n for _, n in bonuses(sim.state, DATA, "agility", None))
    for item in ("dagger", "chain_shirt", "silver_ring"):
        eq.tune(sim, key_of(sim, item, "agility"))
    assert sum(n for _, n in bonuses(sim.state, DATA, "agility", None)) == plain + 5


def test_2f5_both_ways_to_a_better_piece_cost_the_same() -> None:
    """A star bought before a tier went up was cheaper than the same star bought after it."""
    spent = []
    for plan in (["star"] * 5 + ["raise"], ["star"] * 3 + ["raise"] + ["star"] * 2):
        sim = equipped(awake(EDGE))
        sim.state.level = 11
        for work in plan:
            eq.tune(sim, key_of(sim, "dagger", work))
        assert eq.copy_at(sim.state, "dagger") == eq.Finish(stars=5, tier=2)
        spent.append((sim.state.inventory["salvage"], sim.state.inventory["stairglass"]))
    assert spent[0] == spent[1]


def test_2f6_pelts_and_plates_pay_for_a_star() -> None:
    sim = equipped(awake(EDGE), salvage=0, rat_pelt=1, crawler_plate=2)
    for _ in range(2):
        eq.tune(sim, key_of(sim, "dagger", "star"))
    assert eq.copy_at(sim.state, "dagger").stars == 2
    assert not {"rat_pelt", "crawler_plate", "salvage"} & set(sim.state.inventory)


def test_2f7_an_edge_with_no_weapon_is_refused_before_it_costs() -> None:
    sim = awake(EDGE)
    sim.state.equipped.pop("weapon", None)
    pools = (sim.state.mana, sim.state.stamina)
    result = apply_tool(sim, "cast", {"skill": EDGE, "purpose": "other", "target": "self", **FIELD})
    assert not result.accepted and (sim.state.mana, sim.state.stamina) == pools


def test_2f7_an_edge_adds_to_weapon_attacks_alone_and_only_they_use_it(force: Any) -> None:
    force(HIT)
    took = {}
    for edge in (0, 2):
        for skill, stat in ((BOLT, "intellect"), (None, "agility")):
            sim = facing(BOLT, EDGE, hits=100)
            sim.state.equipped["weapon"] = "dagger"
            sim.state.edge_attacks = edge
            args = {"move": "attack", "stat": stat, "target": "f1", **({"skill": skill} if skill else {})}
            took[edge, skill] = of(move(sim, **args)["events"], "foe_hit")[0]["damage"]
            assert sim.state.edge_attacks == (edge - 1 if edge and skill is None else edge)
    assert took[2, BOLT] == took[0, BOLT] and took[2, None] == took[0, None] + 3


def test_2f7_a_hold_that_is_cast_gets_nothing_from_the_edge(force: Any) -> None:
    force(HIT)
    took = []
    for edge in (0, 2):
        sim = facing(HOLD, EDGE, hits=100)
        sim.state.equipped["weapon"] = "dagger"
        sim.state.edge_attacks = edge
        done = move(sim, move="cast", skill=HOLD, stat="vigor", target="f1")
        took.append([p["damage"] for p in of(done["events"], "foe_hit")])
        assert sim.state.edge_attacks == edge
    assert took[0] == took[1]


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_2f7_the_second_spell_of_a_pair_leaves_its_edge_only_if_it_hit(force: Any, outcome: Outcome) -> None:
    force(outcome)
    sim = scene("inventive", "formula", BOLT, EDGE, hits=100)
    sim.state.equipped["weapon"] = "dagger"
    say(sim, f"formula:{EDGE}", move="attack", stat="intellect", target="f1", skill=BOLT)
    assert sim.state.edge_attacks == (2 if outcome is HIT else 0)


def test_2f8_the_story_asks_which_copy_goes_when_they_differ() -> None:
    sim = equipped(awake(EDGE), dagger=2)
    sim.state.finishes = {"dagger": [eq.PLAIN, eq.Finish(stars=2)]}
    sold = {"item": "dagger", "quantity": -1, "reason": "sold"}
    asked = apply_tool(sim, "adjust_inventory", sold)
    assert not asked.accepted and "2 of 5 stars" in asked.reason
    assert apply_tool(sim, "adjust_inventory", {**sold, "copy": 0}).accepted
    assert eq.copy_at(sim.state, "dagger").stars == 2 and sim.state.inventory["dagger"] == 1
    last = apply_tool(sim, "adjust_inventory", sold)
    assert last.accepted and "2 of 5 stars" in last.data["lost"][0]


def test_2f8_a_recipe_never_takes_a_piece_with_work_on_it() -> None:
    from pantheon.engine import professions

    sim = equipped(awake(EDGE), sword=2)
    sim.state.finishes = {"sword": [eq.PLAIN, eq.Finish(stars=3)]}
    recipe = next(r for r in DATA.crafts.recipes if "sword" in r.inputs)
    assert "sword" not in professions.lacking(sim.state, DATA, recipe)
    professions.spend(sim, {"sword": 1}, "test")
    assert sim.state.finishes == {"sword": [eq.Finish(stars=3)]}
    assert professions.lacking(sim.state, DATA, recipe)["sword"] == recipe.inputs["sword"]


def test_2f13_no_rule_names_the_two_skills() -> None:
    """What makes or sharpens a weapon is a row of data (GAME-04), so a third such skill needs no new code."""
    from pathlib import Path

    import pantheon.engine

    engine = Path(pantheon.engine.__file__).parent
    for name in ("weapon_magic", "foe_hp", "combat", "traits", "tools", "gear", "state", "unique/fights"):
        text = (engine / f"{name}.py").read_text(encoding="utf-8")
        assert f'"{MADE}"' not in text and f'"{EDGE}"' not in text, name


def test_a_ready_weapon_from_chatgpts_version_still_loads() -> None:
    """Its events name no skill. The first that makes such a weapon, or sharpens one, stands in."""
    from pantheon.engine.weapon_magic import describe, said

    sim = awake(EDGE)
    old = {"shape": "spear", "attacks": 2, "quality": 0}
    sim.emit("weapon_ready", old)
    assert foe_hp.weapon(sim.state, DATA, edged=True) == 9
    assert describe(sim.state, DATA).startswith("Conjured spear (+1 to hit, +6 damage) · Mana Blade +3")
    assert said(old) == "Conjured spear · its edge has 2 left"
    sim.state.inventory["dagger"] = 1
    equip_item(sim, "dagger")
    assert not sim.state.conjured and not sim.state.edge_attacks


# The cut ---------------------------------------------------------------------------------------------------


def test_stars_and_runes_open_with_levels_and_none_at_level_1() -> None:
    """At Level 1 the strongest kits win 85 of 100 fights with two elites, the most any may (D-251)."""
    seen = {}
    for level in (1, 2, 3, 10):
        sim = equipped(awake(EDGE))
        sim.state.level = level
        works = {a["key"].split(":")[2] for a in eq.workshop(sim.state, DATA)["dagger"][0]["actions"]}
        seen[level] = ("star" in works, "vigor" in works)
    assert seen == {1: (False, False), 2: (True, False), 3: (True, True), 10: (True, True)}
    sim.state.level = 1
    (row,) = eq.workshop(sim.state, DATA)["dagger"]
    assert row["later"] == "The next star opens at Level 2, and runes open at Level 3."


def test_a_found_piece_has_no_more_work_than_the_level_allows() -> None:
    sim = equipped(awake(EDGE))
    for level, stars, rune in ((1, 0, ""), (2, 1, ""), (3, 1, "stamina"), (4, 2, "stamina")):
        sim.state.level = level
        assert eq.found(sim.state, DATA, 2, "stamina", 1) == eq.Finish(stars=stars, rune=rune, tier=1)
