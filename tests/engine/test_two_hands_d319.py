"""Conjure Weapon makes a thin sword and a round shield too, and Inventive Formula two weapons at once
(D-319, MF22.S11). The rules are ENG-12's and ENG-01's."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import foe_hp, in_hand, skill_growth, weapon_magic, weapon_words
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool, equip_item, unequip_item
from tests.engine.own.test_shadow import TWO
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import awake, facing
from tests.engine.test_talent_moves_d197 import held
from tests.engine.unique.scene import no, say, scene

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
MAKE = "conjure_weapon"
FORMULA = "unique_inventive_formula_arcane1"
AT = {"move": "attack", "target": "f1", "stat": "agility"}
SKILL = next(s for s in DATA.skills if s.id == MAKE)
RIGHT = next(t for t in DATA.own_things if t.id == "right_weapon")
assert SKILL.weapon is not None
COVER = SKILL.weapon.cover


def field(sim: Simulation, target: str, **more: Any) -> Any:
    call = {"skill": MAKE, "purpose": "other", "target": target, "stat": "intellect", "challenge_tier": 1}
    return apply_tool(sim, "cast", call | more)


def both(sim: Simulation, one: str, two: str) -> Any:
    return field(sim, one, formula={"skill": MAKE, "purpose": "other", "target": two})


def fighting(*skills: str, does: str = "strike", hits: int = 100) -> Simulation:
    sim = facing(MAKE, *skills, hits=hits)
    shows(sim, does)
    return sim


def shows(sim: Simulation, does: str) -> Simulation:
    assert sim.state.fight is not None
    sim.state.wounds = 0
    for foe in sim.state.fight.foes:
        foe.intent = does
    return sim


def pair(hits: int = 100) -> Simulation:
    sim = scene("inventive", "formula", MAKE, hits=hits)
    sim.state.ruleset = "affinity"
    return sim


def test_eng12_a_rapier_and_a_buckler_are_real_things_outside_a_fight() -> None:
    sim = awake(MAKE)
    assert field(sim, "a slim rapier").accepted and sim.state.conjured == "sword"
    assert "thin sword" in in_hand.holds(sim.state, DATA)
    assert field(sim, "a buckler").accepted
    assert (sim.state.conjured, sim.state.other_hand) == ("sword", "shield")  # Side by side.
    line = weapon_words.in_hand_line(sim.state, DATA)
    assert "Conjured thin sword" in line and f"attacks on you do {COVER} % less damage" in line
    field(sim, "a hammer")
    assert (sim.state.conjured, sim.state.other_hand) == ("hammer", "shield")  # The shield stays.
    back = replay(sim.events, GameState())
    assert (back.conjured, back.other_hand) == ("hammer", "shield")
    assert "one weapon" in (field(sim, "a hammer and a spear").reason or "")


def test_eng12_a_shield_goes_beside_the_weapon_of_ones_own_and_is_put_away() -> None:
    sim = awake(MAKE)
    sim.state.inventory["dagger"] = 1
    sim.state.equipped["weapon"] = "dagger"
    field(sim, "round shield")
    assert sim.state.conjured is None and foe_hp.weapon(sim.state, DATA) == 5
    line = weapon_words.in_hand_line(sim.state, DATA)
    assert line.startswith("In hand now: Dagger") and "round shield" in line
    unequip_item(sim, "weapon")
    assert sim.state.other_hand is None and sim.state.equipped["weapon"] == "dagger"
    field(sim, "round shield")
    equip_item(sim, "dagger")
    assert sim.state.other_hand is None


def test_eng01_a_made_shield_takes_a_part_of_every_attack(force: Any) -> None:
    force(MISS)
    sim = fighting()
    whole = damage(move(sim, **AT)["events"])
    move(shows(sim, "guard"), **AT, skill=MAKE, choice="shield")
    for _ in range(2):  # Not only in the turn that makes it.
        assert abs(damage(move(shows(sim, "strike"), **AT)["events"]) - whole * (100 - COVER) / 100) <= 1


@pytest.mark.parametrize("outcome", [HIT, MISS])
def test_eng01_the_thin_sword_strikes_back_once_in_its_own_turn(force: Any, outcome: Outcome) -> None:
    force(outcome)
    sim = fighting()
    name = weapon_magic.name("sword")

    def answered(done: dict[str, Any]) -> list[int]:
        return [e["damage"] for e in of(done["events"], "foe_hit") if e.get("tag") == name]

    # A Success stops the blow of the foe it hits, so a second foe is there to attack.
    if outcome is HIT:
        sim = facing(MAKE, hits=100, foes=TWO)
        shows(sim, "strike")
    done = move(sim, **AT, skill=MAKE, choice="sword")
    size = skill_growth.part(foe_hp.hit(sim.state, DATA), RIGHT.params["sword"])
    assert answered(done) == [size]
    assert answered(move(shows(sim, "strike"), **AT)) == []
    sim = fighting(does="guard")
    assert answered(move(sim, **AT, skill=MAKE, choice="sword")) == []  # Nobody attacked.


def test_eng12_formula_makes_two_weapons_at_once_in_a_fight(force: Any) -> None:
    force(HIT)
    sim = pair()
    mana = sim.state.mana
    done = say(sim, f"formula:{MAKE}:spear", **AT, skill=MAKE, choice="axe")
    s = sim.state
    assert (s.conjured, s.other_hand) == ("axe", "spear") and mana - s.mana == 20
    assert len(of(done["events"], "check_resolved")) == 1
    hits = [e for e in of(done["events"], "foe_hit") if e["foe"] == "f1"]
    assert len(hits) >= 2  # The axe's attack, and the spear's.
    assert s.fight is not None and {"axed", "speared"} <= {*s.fight.own, *s.fight.foes[0].own}
    size = weapon_magic.damage(s, DATA)
    assert foe_hp.weapon(s, DATA) == size  # A spell's hit has the first alone.
    assert foe_hp.weapon(s, DATA, edged=True) == size + size // 2
    assert weapon_words.held(s, DATA) == {"axe", "spear"}
    why = no(sim, "nothing", **AT, skill=MAKE, choice="spear")
    assert why
    from tests.engine.test_play_types_outside import no as refused

    assert "one of ['hammer', 'sword', 'shield']" in refused(
        sim, "fight_move", **AT, skill=MAKE, choice="axe"
    )


def test_eng12_a_miss_still_leaves_both_in_hand(force: Any) -> None:
    force(MISS)
    sim = pair()
    done = say(sim, f"formula:{MAKE}:shield", **AT, skill=MAKE, choice="axe")
    assert (sim.state.conjured, sim.state.other_hand) == ("axe", "shield")
    assert len(of(done["events"], "skill_spent")) == 2 and not of(done["events"], "foe_hit")


def test_eng12_formula_wants_two_shapes_and_the_mana_for_both(force: Any) -> None:
    force(HIT)
    assert "two different weapons" in no(pair(), f"formula:{MAKE}:axe", **AT, skill=MAKE, choice="axe")
    sim = pair()
    assert no(sim, f"formula:{MAKE}", **AT, skill=MAKE, choice="axe")
    sim.state.mana_spent += sim.state.mana - 19
    before = sim.state.mana
    assert no(sim, f"formula:{MAKE}:spear", **AT, skill=MAKE, choice="axe") and sim.state.mana == before


def test_eng12_formula_makes_two_weapons_outside_a_fight_once_an_hour() -> None:
    sim = held(FORMULA, MAKE)
    sim.state.ruleset = "affinity"
    mana = sim.state.mana
    assert "two different weapons" in (both(sim, "a spear", "another spear").reason or "")
    done = both(sim, "a spear", "a thin sword")
    assert done.accepted, done.reason
    assert (sim.state.conjured, sim.state.other_hand) == ("spear", "sword") and mana - sim.state.mana == 20
    assert "works again" in (both(sim, "an axe", "a hammer").reason or "")


def test_eng12_without_formula_a_second_weapon_takes_the_place_of_the_first() -> None:
    sim = awake(MAKE)
    field(sim, "a spear")
    field(sim, "an axe")
    assert (sim.state.conjured, sim.state.other_hand) == ("axe", None)


def test_eng12_a_second_weapon_is_in_hand_when_the_first_has_left_it() -> None:
    sim = held(FORMULA, MAKE)
    sim.state.ruleset = "affinity"
    both(sim, "a spear", "a hammer")
    in_hand.leave(sim, "thrown", "in the gate")
    assert (sim.state.conjured, sim.state.other_hand) == ("hammer", None)
    in_hand.back(sim)
    assert (sim.state.conjured, sim.state.other_hand) == ("spear", "hammer")
