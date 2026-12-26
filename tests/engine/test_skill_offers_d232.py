"""Skill offers a player can use or turn down (D-232 (7) and (8), MF10.S5)."""

from types import SimpleNamespace
from typing import Any

import pytest

from pantheon.engine import lessons, own_paths, usable
from pantheon.engine.progression import (
    _offer_at_rest,
    can_decline,
    first_pick,
    offer_taught_skill,
    pick_skill,
    rested,
)
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.app import ledger_lines, skill_offer_title
from pantheon.ui.cli.session import Session
from tests.conftest import WORLD
from tests.engine.test_affinity_rite import made
from tests.engine.test_lessons_d214 import begun
from tests.engine.test_rest_skills_regions import assert_replays

assert WORLD.data is not None
DATA = WORLD.data
SKILLS = {s.id: s for s in DATA.skills_on(True)}


def knowing(*skills: str) -> GameState:
    return GameState(skills=dict.fromkeys(skills, 1))


def session(name: str, state: GameState) -> Any:
    return getattr(Session, name)(SimpleNamespace(world=WORLD), state)


def wake(sim: Simulation, name: str) -> None:
    sim.state.affinities[name] = 1
    sim.state.affinity_values[name] = 12


# (8) A starting pick always holds an attack.


def test_eng01_every_starting_pick_holds_an_attack() -> None:
    sim = made()
    sim.state.skill_offers = []
    for element in (*DATA.affinities.basic, *DATA.affinity_rules.choosable_rare):
        for _ in range(25):  # Three at random missed every attack about once in five or more.
            offer_taught_skill(sim, element)
            offer = sim.state.skill_offers.pop()
            assert len(set(offer)) == 3 and {SKILLS[s].affinity for s in offer} == {element}
            assert any(SKILLS[s].form in ("bolt", "strike") for s in offer), offer


def test_an_affinity_that_wakes_later_is_offered_an_attack_too() -> None:
    for seed in range(1, 25):
        sim = begun(seed)
        name = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
        wake(sim, name)
        rested(sim)
        offer = next(o for o in sim.state.skill_offers if {SKILLS[s].affinity for s in o} == {name})
        assert any(SKILLS[s].form in ("bolt", "strike") for s in offer), offer


# (7) A full rest's offer: what can be used first.


@pytest.mark.parametrize(
    ("skill", "without", "with_it"),
    [
        (
            "push_away",
            ["forge_armour", "spark_bolt"],
            "tempered_edge",
        ),  # Needs a magnetised foe: a clean Iron hit.
        ("spark_dodge", ["thunderstep"], "spark_bolt"),  # Needs a charge: a clean Storm hit.
        ("spark_dodge", [], "static_coat"),  # Or Build Charge.
        ("keep_on_ice", ["frost_shell"], "ember_brand"),  # Needs any mark on a foe.
        ("frozen_blood", ["ember_brand"], "bloodletting_cut"),  # Needs a bleeding foe.
        ("strike_the_fallen", ["ember_brand"], "mudslide"),  # Hits harder on a fallen foe.
        ("set_them_off", ["iron_skin"], "ember_brand"),
    ],
)
def test_a_skill_that_waits_on_another_is_usable_once_that_is_known(
    skill: str, without: list[str], with_it: str
) -> None:
    assert not usable.usable(knowing(*without), DATA, SKILLS[skill])
    assert usable.usable(knowing(*without, with_it), DATA, SKILLS[skill])


@pytest.mark.parametrize(
    "skill", ["pull_in", "forge_armour", "buried_in_sand", "y_banish", "wake_your_shadow"]
)
def test_a_skill_that_asks_for_nothing_is_usable_alone(skill: str) -> None:
    assert usable.usable(knowing(), DATA, SKILLS[skill])


def test_a_rest_offers_what_can_be_used_first() -> None:
    row = ["push_away", "pull_in", "forge_blade", "forge_armour"]
    for seed in range(1, 9):
        sim = begun(seed)
        sim.state.skills = {"iron_skin": 1}
        _offer_at_rest(sim, row)
        assert set(sim.state.skill_offers[-1]) == {"pull_in", "forge_blade", "forge_armour"}
        _offer_at_rest(sim, ["push_away", "pull_in"])  # Too few to choose from: the other comes last.
        assert sim.state.skill_offers[-1] == ["pull_in", "push_away"]


# (7) And it can be turned down.


def test_eng02_the_picks_at_a_start_and_of_a_level_cannot_be_turned_down() -> None:
    sim = made()
    before = [list(o) for o in sim.state.skill_offers]
    with pytest.raises(Rejected):
        pick_skill(sim, "decline")
    assert sim.state.skill_offers == before and not can_decline(sim.state)
    assert "decline" not in str(session("choices_due", sim.state))
    sim = begun()
    sim.emit("skill_offered", {"level": 3, "options": ["ember_brand"]})
    with pytest.raises(Rejected):
        pick_skill(sim, "decline")


def test_eng02_a_rests_offer_can_be_turned_down_and_a_town_still_teaches_it() -> None:
    sim = begun()
    rested(sim)
    offer, waiting = list(sim.state.skill_offers[0]), len(sim.state.skill_offers)
    held = dict(sim.state.skills)
    group = next(g for g in session("choice_groups", sim.state) if g["kind"] == "skill")
    assert group["options"][-1] == {
        "id": "decline",
        "name": "Learn none",
        "detail": "Can still be learned from teachers in towns",
    }
    assert any(line.endswith(", decline") for line in session("choices_due", sim.state))
    start = len(sim.events)
    pick_skill(sim, "decline")
    assert sim.state.skills == held and len(sim.state.skill_offers) == waiting - 1
    (line,) = ledger_lines(sim.events[start:], DATA)
    assert line == f"Skills turned down: {', '.join(SKILLS[s].name for s in offer)}"
    while sim.state.skill_offers:
        pick_skill(sim, "decline")
    assert sim.state.rest_offers == []
    sold = {s.id for row in lessons.taught(sim.state, DATA).values() for s in row}
    assert set(offer) <= sold
    rested(sim)
    assert sim.state.skill_offers == []  # A path's offer comes once, taken or not (D-199).


def test_joined_skills_turned_down_may_come_again() -> None:
    sim = begun()
    joined = [s.id for s in own_paths.rest_skills(DATA)][:1]
    _offer_at_rest(sim, joined)
    group = next(g for g in session("choice_groups", sim.state) if g["kind"] == "skill")
    assert group["options"][-1]["detail"] == "May be offered again after a later full rest"


def test_a_later_affinitys_one_pick_can_be_turned_down_and_is_not_asked_again() -> None:
    sim = begun(443)  # A seed whose second rest offers the late one's path.
    name = next(a for a in DATA.affinities.basic if a not in sim.state.affinities)
    wake(sim, name)
    rested(sim)
    assert first_pick(sim.state, DATA) == name and can_decline(sim.state)
    pick_skill(sim, "decline")
    assert sim.state.first_declined == [name]
    rested(sim)
    assert any({SKILLS[s].affinity for s in o} == {name} for o in sim.state.skill_offers)
    while sim.state.skill_offers:  # Its path's own offer is no starting pick.
        assert skill_offer_title(sim.state, DATA) == "Your affinities offer a skill"
        pick_skill(sim, "decline")


def test_eng06_an_offer_saved_before_this_rule_can_be_turned_down_after_a_start() -> None:
    old = {"level": 0, "options": ["ember_brand", "cinder_shot", "vent"], "taught": True}
    state = GameState()
    apply_event(state, "skill_offered", old)
    assert not can_decline(state)  # No time has passed: a pick at the start.
    state = GameState(minutes=600)
    apply_event(state, "skill_offered", old)
    assert can_decline(state)


def test_eng06_an_answer_replays() -> None:
    sim = begun()
    rested(sim)
    pick_skill(sim, "decline")
    assert_replays(sim)
