"""One starting skill for each affinity, and lessons in towns (D-214)."""

from typing import Any

import pytest

from pantheon.engine import affinity, lessons, own_paths, usable
from pantheon.engine.progression import absorb_shard, pick_skill, rested
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import turn_tools
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.skill_cards import lessons_card
from tests.conftest import WORLD
from tests.engine.test_affinity_learning import _shard
from tests.engine.test_affinity_rite import SEED, from_before, made
from tests.engine.test_play_types_outside import do, no

assert WORLD.data is not None
DATA = WORLD.data
SKILLS = {s.id: s for s in DATA.skills}


def begun(seed: int = SEED, **changes: Any) -> Simulation:
    """A new character, in Cinder Ford, who has made the starting picks."""
    sim = made(seed, **changes)
    while sim.state.skill_offers:
        pick_skill(sim, sim.state.skill_offers[0][0])
    return sim


def own_skills(state: GameState) -> list[str]:
    return [s for s in state.skills if s in SKILLS and SKILLS[s].affinity in state.affinities]


@pytest.mark.parametrize("changes", [{}, {"second_affinity": "spirit"}, {"fate": "fated"}])
def test_eng01_a_start_is_one_picked_skill_for_each_affinity(changes: dict[str, Any]) -> None:
    for seed in range(1, 12):
        sim = made(seed, **changes)
        state = sim.state
        assert own_skills(state) == []  # Nothing comes free.
        assert len(state.skill_offers) == len(state.affinities)
        assert all(len(o) == 3 and not set(o) & DATA.everyday_magic() for o in state.skill_offers)
        while state.skill_offers:
            pick_skill(sim, state.skill_offers[0][0])
        assert sorted(str(SKILLS[s].affinity) for s in own_skills(state)) == sorted(state.affinities)


def earned(state: GameState) -> bool:
    """Whether every offer open is one that rests still make: a joined skill or a mix's, or those of a path
    with one for life outside fights beside them (D-242)."""
    pathed = {s for t in DATA.own_things for s in t.offer}
    pathed |= {s.id for s in DATA.skills_on(True) if usable.outside(DATA, s)}
    return all(SKILLS[o[0]].rest_only or set(o) <= pathed for o in state.skill_offers)


def test_d199_rests_offer_a_new_character_the_paths_as_before_and_no_play_types() -> None:
    """After one full rest each affinity has a path, or an offer that starts one, as before D-214."""
    for seed in range(1, 12):
        sim = begun(seed)
        rested(sim)
        state = sim.state
        assert earned(state)
        have = {t.affinity for t in own_paths.started(state, DATA)}
        have |= {str(SKILLS[o[0]].affinity) for o in state.skill_offers if not SKILLS[o[0]].rest_only}
        assert have == set(state.affinities)


def test_a_path_offer_comes_once() -> None:
    sim = begun()
    rested(sim)
    sim.state.skill_offers.clear()
    before = dict(sim.state.skills)
    for _ in range(3):
        rested(sim)
        for offer in sim.state.skill_offers:  # Joined skills are earned, by holding one of each side.
            assert all(SKILLS[s].joins is not None for s in offer)
        sim.state.skill_offers.clear()
    assert sim.state.skills == before


def test_an_affinity_that_wakes_later_brings_one_pick_at_the_next_rest() -> None:
    sim = begun()
    state = sim.state
    hidden = next(a for a in DATA.affinities.basic if a not in state.affinities)
    state.affinity_values[hidden] = 3
    held = set(state.skills)
    absorb_shard(sim, _shard(sim, "affinity", hidden))
    assert hidden in state.affinities and set(state.skills) == held and not state.skill_offers
    rested(sim)
    assert f"first:{hidden}" in state.style_offered
    assert {SKILLS[s].affinity for s in state.skill_offers[0]} == {hidden}
    state.skill_offers.clear()
    rested(sim)
    assert earned(state)  # Its pick came once; its paths may have waited for the pick to be answered.


def test_a_town_teaches_every_other_common_skill_of_the_affinities() -> None:
    state = begun().state
    rows = lessons.taught(state, DATA)
    assert list(rows) == sorted(state.affinities, key=lambda a: -state.affinity_values[a])
    sold = {s.id for row in rows.values() for s in row}
    for skill in DATA.skills:
        mine = skill.affinity in state.affinities and skill.rarity == "common"
        if mine and skill.id not in state.skills:
            assert (skill.id in sold) == (affinity.learn_refusal(state, DATA, skill, "common") is None)
    assert all(SKILLS[s].rarity == "common" for s in sold) and not sold & set(state.skills)
    assert {i for a in state.affinities for i in DATA.affinity_kits[a]} <= sold
    assert any(SKILLS[s].affinity is None for s in sold)  # The martial skills mapped to an affinity too.


def test_eng02_a_lesson_costs_coin_and_no_time() -> None:
    sim = begun()
    state = sim.state
    fight = next(s for row in lessons.taught(state, DATA).values() for s in row if s.form == "bolt")
    small = next(
        s for row in lessons.taught(state, DATA).values() for s in row if s.id in DATA.everyday_magic()
    )
    assert (state.purse_cp, lessons.price(DATA, fight), lessons.price(DATA, small)) == (1200, 1000, 300)
    when = (state.day, state.minutes)
    done = do(sim, "learn_in_town", skill=fight.name, reason="pays the ward-teacher")["result"]
    assert done["skill"] == fight.id and state.skills[fight.id] == 1
    assert state.purse_cp == 200 and (state.day, state.minutes) == when
    said = ledger_lines(sim.events[-2:], DATA)
    assert any("a lesson in Cinder Ford" in line for line in said)
    before = len(sim.events)
    assert "costs 3 sp" in no(sim, "learn_in_town", skill=small.id, reason="x")
    assert "knows" in no(sim, "learn_in_town", skill=fight.id, reason="x")
    assert len(sim.events) == before


def test_what_a_town_does_not_teach() -> None:
    sim = begun()
    state = sim.state
    sim.emit("currency_changed", {"delta_cp": 100000, "reason": "test"})
    asleep = next(s for s in DATA.skills if s.rarity == "common" and s.affinity == "flame")
    better = next(s for s in DATA.skills if s.rarity == "uncommon" and s.affinity == "tide")
    assert "flame" not in state.affinities
    for skill in (asleep, better):
        assert "no town teaches" in no(sim, "learn_in_town", skill=skill.id, reason="x")


def test_where_lessons_are_taught() -> None:
    state = begun().state
    assert lessons.refusal(state, DATA) == ""
    assert "Halewick" in lessons.towns(DATA) and "Cinder Ford" in lessons.towns(DATA)
    road = state.model_copy(update={"place": "rooks_road"})
    assert "taught in towns" in lessons.refusal(road, DATA)
    assert lessons.lines(road, DATA) == []
    for town in DATA.jobs.towns:  # type: ignore[union-attr]
        assert lessons.refusal(state.model_copy(update={"place": town}), DATA) == ""
    assert "affinity rules" in lessons.refusal(made(ruleset="classes").state, DATA)


def test_the_narrator_and_the_page_are_told() -> None:
    sim = begun()
    assert "Lessons in this town" in due_material(sim.state, WORLD)
    assert "learn_in_town" in turn_tools(sim.state, "I look around", narrated=True)
    assert "learn_in_town" not in turn_tools(made(ruleset="classes").state, "I look around", narrated=True)
    card = lessons_card(sim.state, DATA)
    assert card is not None and [g["affinity"] for g in card["groups"]] == [
        DATA.affinities.label(a) for a in lessons.taught(sim.state, DATA)
    ]
    assert all((x.get("about") or x.get("blurb")) and x["price"] for g in card["groups"] for x in g["skills"])
    sim.state.place = "rooks_road"
    away = lessons_card(sim.state, DATA)
    assert away is not None and away["groups"] == [] and "Halewick" in away["says"]
    assert lessons_card(made(ruleset="classes").state, DATA) is None


def test_one_made_before_who_has_not_begun_starts_by_the_new_rule() -> None:
    sim = from_before(made())
    free = {i for a in sim.state.affinities for i in DATA.affinity_kits[a]}
    pick_skill(sim, picked := sim.state.skill_offers[0][0])
    assert free <= set(sim.state.skills) and lessons.trim_due(sim.state)
    lessons.trim(sim)
    state = sim.state
    assert not free & set(state.skills) and picked in state.skills and len(state.skill_offers) == 1
    assert not lessons.trim_due(state)
    pick_skill(sim, state.skill_offers[0][0])
    rested(sim)
    assert earned(state)


def test_older_characters_keep_what_they_have_and_may_learn_in_towns() -> None:
    sim = from_before(made())
    sim.state.skill_offers.clear()
    held = set(sim.state.skills)
    rows = lessons.taught(sim.state, DATA)
    assert rows and not held & {s.id for row in rows.values() for s in row}
    rested(sim)
    assert held <= set(sim.state.skills) and sim.state.skill_offers  # Its rests still offer.


def test_a_lesson_replays() -> None:
    sim = begun()
    skill = next(iter(lessons.taught(sim.state, DATA).values()))[0]
    lessons.learn(sim, skill.id)
    state = GameState()
    for type_, payload in sim.events:
        apply_event(state, type_, payload)
    assert (state.skills, state.purse_cp, state.one_start) == (sim.state.skills, sim.state.purse_cp, True)
    with pytest.raises(Rejected, match="already"):
        lessons.learn(sim, skill.id)
