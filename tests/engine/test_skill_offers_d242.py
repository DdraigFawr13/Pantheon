"""Each skill offer holds one for life outside fights, for a character who talks (D-242, MF14.S6)."""

import pytest

from pantheon.engine import affinity, lessons, own_paths, usable
from pantheon.engine.progression import (
    _offer_at_rest,
    _offer_class_skills,
    _offer_row,
    _outside_skills,
    offer_deed_skill,
    pick_skill,
    rested,
)
from pantheon.engine.timeline import Simulation
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_lessons_d214 import begun
from tests.engine.test_rest_skills_regions import assert_replays
from tests.test_skills_rework_s1 import _new

assert WORLD.data is not None
DATA = WORLD.data
SKILLS = {s.id: s for s in DATA.skills_on(True)}
CLASS_SKILLS = {s.id: s for s in DATA.skills_on(False)}


def outside(offer: list[str]) -> list[str]:
    return [s for s in offer if usable.outside(DATA, SKILLS[s])]


def only(name: str, *skills: str) -> Simulation:
    """A character of Level 5 with one affinity and these skills, and no offer open."""
    sim = begun()
    state = sim.state
    state.affinities, state.affinity_values = {name: 1}, {name: 12}
    state.skills, state.level = dict.fromkeys(skills, 1), 5
    return sim


# What counts.


@pytest.mark.parametrize("skill", ["y_sleight_of_space", "familiar_door", "surface_thoughts", "y_wash"])
def test_a_shape_or_a_sense_is_for_life_outside_fights(skill: str) -> None:
    assert usable.outside(DATA, SKILLS[skill])


def test_so_is_a_ward_that_a_purpose_names() -> None:
    old = next(s for s in DATA.skills if s.id == "y_water_breathing")  # The class rules' own row is one.
    assert old.form == "ward" and usable.outside(DATA, old)


@pytest.mark.parametrize(
    "skill", ["soak_the_ground", "clear_spring", "mending_tide", "rolling_fall", "lungful"]
)
def test_a_fight_skill_with_a_use_beside_it_is_not(skill: str) -> None:
    """The tester who talks was shown the first three at Level 5 and called them all fight skills."""
    assert not usable.outside(DATA, SKILLS[skill])


# An offer for big deeds (D-256).


def deed_offer(sim: Simulation) -> None:
    sim.state.big_deeds = DATA.affinity_rules.skill_deeds.count
    offer_deed_skill(sim)


def test_eng01_every_offer_for_deeds_holds_one_for_life_outside_fights() -> None:
    for name in sorted({*DATA.affinities.basic, *DATA.affinity_rules.choosable_rare}):
        sim = only(name)
        for _ in range(12):  # Three at random missed it in Tide and Spirit most of the time.
            deed_offer(sim)
            offer = sim.state.skill_offers.pop()
            assert len(set(offer)) == 3 and outside(offer), (name, offer)
            assert not set(offer) & DATA.everyday_magic()


def test_everyday_magic_stands_in_only_when_nothing_else_is_left() -> None:
    sim = only("tide")
    first = _outside_skills(sim.state, DATA)
    assert first and not set(first) & DATA.everyday_magic()
    sim.state.skills = dict.fromkeys(first, 1)
    then = _outside_skills(sim.state, DATA)
    assert then and set(then) <= DATA.everyday_magic()
    deed_offer(sim)
    assert len(outside(sim.state.skill_offers[-1])) == 1
    sim.state.skills |= dict.fromkeys(then, 1)
    sim.state.skill_offers = []
    deed_offer(sim)  # None left to learn: three fight skills, as before.
    assert len(sim.state.skill_offers[-1]) == 3 and not outside(sim.state.skill_offers[-1])


# A start's picks.


def test_eng01_a_starting_pick_holds_an_attack_and_one_for_life_outside_fights() -> None:
    for seed in range(1, 40):
        for offer in made(seed).state.skill_offers:
            assert len(set(offer)) == 3 and len({SKILLS[s].affinity for s in offer}) == 1
            assert outside(offer) and any(usable.attacks(DATA, SKILLS[s]) for s in offer), offer


# A full rest's offers.


def test_eng01_every_paths_offer_has_one_beside_the_paths_own() -> None:
    pathed = {s for t in DATA.own_things for s in t.offer}
    for seed in range(1, 25):
        sim = begun(seed)
        rested(sim)
        offers = [o for o in sim.state.skill_offers if not SKILLS[o[0]].rest_only]
        assert offers
        for offer in offers:
            assert offer[0] in pathed and len(offer) <= 3 and len(outside(offer)) == 1
        beside = [s for o in offers for s in outside(o)]
        assert len(beside) == len(set(beside))  # Never the same one in two offers.
        sold = {s.id for row in lessons.taught(begun(seed).state, DATA).values() for s in row}
        assert set(beside) <= sold


def test_a_path_with_three_skills_or_more_keeps_two_places() -> None:
    for seed in range(1, 12):
        sim = begun(seed)
        _offer_row(sim, "own:test", ["pull_in", "forge_blade", "forge_armour", "iron_skin"])
        offer = sim.state.skill_offers[-1]
        assert len(offer) == 3 and len(outside(offer)) == 1


def test_the_offers_only_attack_keeps_its_place() -> None:
    row = ["forge_armour", "iron_skin", "ember_brand"]
    assert [usable.attacks(DATA, SKILLS[s]) for s in row] == [False, False, True]
    for seed in range(1, 20):
        sim = begun(seed)
        sim.state.skills = {}
        _offer_at_rest(sim, row, ["y_wash"])
        offer = sim.state.skill_offers[-1]
        assert {"ember_brand", "y_wash"} < set(offer) and len(offer) == 3


def test_joined_skills_get_none_beside_them() -> None:
    """They come back at every rest until learned: one beside them would be a free lesson every night."""
    sim = begun()
    joined = [s.id for s in own_paths.rest_skills(DATA)]
    assert not outside(joined)
    _offer_at_rest(sim, joined)
    assert set(sim.state.skill_offers[-1]) <= set(joined)


def test_turning_every_offer_down_brings_no_new_ones() -> None:
    sim = begun()
    rested(sim)
    while sim.state.skill_offers:
        pick_skill(sim, "decline")
    rested(sim)
    assert sim.state.skill_offers == []


# The class rules.


def test_a_class_offers_one_where_its_list_has_one() -> None:
    for class_id in ("cantor", "cutpurse", "elementalist"):
        for seed in range(12):
            sim = _new(class_id, seed)
            assert not affinity.on(sim.state)
            sim.state.skill_offers.clear()
            _offer_class_skills(sim)
            (offer,) = sim.state.skill_offers
            assert all(class_id in CLASS_SKILLS[s].classes for s in offer)
            assert any(usable.outside(DATA, CLASS_SKILLS[s]) for s in offer), offer


def test_eng06_a_pick_from_beside_a_path_replays() -> None:
    sim = begun()
    rested(sim)
    pick_skill(sim, taken := outside(sim.state.skill_offers[0])[0])
    assert taken in sim.state.skills
    assert_replays(sim)
