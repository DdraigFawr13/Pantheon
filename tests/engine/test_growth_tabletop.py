"""Growth offers for utility strikes, recorded without using a player's save."""

from typing import Any

import pytest

from pantheon.engine import skill_growth
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.ui.cli.growth_cards import grows_fact
from tests.engine.test_fight_tricks import call, foe, play, ready
from tests.engine.test_magic import force
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import FIRE, grows
from tests.engine.test_skill_growth_outside import grown


@pytest.mark.parametrize(("skill", "element"), [("last_warning", "light"), ("x_cutpurse_lift", "shadow")])
def test_eng07_martial_techniques_can_grow_twice_and_take_a_name(skill: str, element: str) -> None:
    sim = awake(skill)
    sim.state.affinities = {element: 1}
    sim.state.affinity_values = {element: 25}
    first = grows(sim, skill, 5)
    assert {"quick", "unseen"} < set(first)
    assert DATA.skill_growth is not None
    own = next(w.id for w in DATA.skill_growth.rows if w.affinity == element)
    assert own in first
    skill_growth.choose(sim, "quick")
    assert set(grows(sim, skill, 15)) == {own, "unseen"}
    skill_growth.choose(sim, own)
    assert skill in skill_growth.nameable(sim.state, DATA)
    assert replay(sim.events, GameState()).skill_growth == sim.state.skill_growth


def test_eng07_no_hidden_affinity_and_no_dead_end_disguised_as_a_countdown() -> None:
    skill = "x_cutpurse_lift"
    sim = awake(skill)
    sim.state.affinities = {"flame": 1}
    sim.state.affinity_values = {"flame": 25}
    assert set(grows(sim, skill, 5)) == {"unseen", "quick"}
    skill_growth.choose(sim, "quick")
    assert "too few" in grows_fact(sim.state, DATA, skill)[0][1].lower()
    assert not grows(sim, skill, 15)
    sim.state.affinities["shadow"] = 1
    sim.state.affinity_values["shadow"] = 20
    skill_growth.offer(sim)
    assert sim.state.growth_offer and sim.state.growth_offer.growth == 2


def test_eng07_card_shows_an_earned_choice_even_at_the_final_threshold() -> None:
    sim = awake(FIRE)
    assert grows(sim, FIRE, 15)
    assert "choose now" in grows_fact(sim.state, DATA, FIRE)[0][1]


__all__ = ["force"]


@pytest.mark.parametrize("skill", ["x_cutpurse_lift", "last_warning", "x_gearwright_flash_powder"])
def test_eng07_quick_techniques_can_create_an_opening_without_a_free_blow(skill: str, force: Any) -> None:
    sim = grown(ready(skill), skill, "quick")
    health = foe(sim).hp
    force(Outcome.SUCCESS)
    played = play(sim, {**call("down", skill=skill, uses="skill"), "grown": {"quick": True}})
    assert played["second_move"] and foe(sim).hp == health
    assert sim.state.fight is not None and sim.state.fight.quick_tricks == [skill]


def test_eng07_a_damaging_bolt_cannot_become_a_quick_trick() -> None:
    skill = next(s for s in DATA.skills_on(True) if s.id == FIRE)
    assert all(w.id != "quick" for w in skill_growth.fitting(awake(FIRE).state, DATA, skill))


def test_eng07_a_pending_choice_counts_even_in_a_fight() -> None:
    sim = ready(FIRE)
    sim.state.skill_clean_uses[FIRE] = 5
    assert "Ready to grow" in grows_fact(sim.state, DATA, FIRE)[0][1]
