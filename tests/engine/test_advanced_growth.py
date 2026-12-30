"""Tier 2 growth through the real offer, use and replay paths."""

from typing import Any

from pantheon.engine import skill_growth
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.traits import skill_cost, skill_data
from tests.engine.test_magic import force, move
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import FIRE, facing, grows, shoot, with_ways

__all__ = ["force"]


def test_third_offer_respects_history_and_tier() -> None:
    sim = with_ways(awake(FIRE), FIRE, "split", "carry")
    assert not grows(sim, FIRE, 30)
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})
    assert not grows(sim, FIRE, 29)
    choices = grows(sim, FIRE, 30, after_block=7, half=4)
    assert "catch_breath" in choices and "after_block" in choices and len(choices) == 3
    assert not skill_growth.ADVANCED.intersection(skill_growth.rewrites(sim.state, DATA, FIRE))
    skill_growth.choose(sim, "catch_breath")
    assert "catch_breath" in sim.state.skill_growth[FIRE].ways
    assert "catch_breath" in replay(sim.events, GameState()).skill_growth[FIRE].ways


def test_block_then_cast_reduces_real_cost_for_one_turn(force: Any) -> None:
    force(Outcome.SUCCESS)
    sim = with_ways(facing(FIRE), FIRE, "catch_breath")
    skill = skill_data(sim.state, DATA, FIRE)
    assert skill is not None
    normal = skill_cost(sim.state, DATA, skill)
    move(sim, move="guard")
    cheap = skill_cost(sim.state, DATA, skill)
    assert cheap == (normal + 1) // 2
    before = sim.state.mana
    shoot(sim)
    assert before - sim.state.mana == cheap
    assert skill_cost(sim.state, DATA, skill) == normal


def test_reserve_checks_the_correct_pool_and_rounds_up() -> None:
    for name, pool in ((FIRE, "mana"), ("mana_blade", "stamina")):
        state = with_ways(awake(name), name, "reserve").state
        skill = skill_data(state, DATA, name)
        assert skill is not None
        most = getattr(state, "max_" + pool)
        setattr(state, pool + "_spent", most - most // 4 - 1)
        assert skill_growth.price(state, DATA, skill, 9) == 9
        setattr(state, pool + "_spent", most - most // 4)
        assert skill_growth.price(state, DATA, skill, 9) == 5


def test_shape_has_a_real_third_choice() -> None:
    name = "handy_tool"
    sim = with_ways(awake(name), name, "unseen", "bigger")
    sim.state.level = 11
    skill = skill_data(sim.state, DATA, name)
    assert skill is not None
    advanced = {w.id for w in skill_growth.fitting(sim.state, DATA, skill)} & skill_growth.ADVANCED
    assert advanced == {"reserve", "fieldwork"}
    with_ways(sim, name, "fieldwork")
    assert skill_growth.price(sim.state, DATA, skill, 10) == 8
