"""M2d (D-061, NAR-05): the Tallyhouse bounty board, take_bounty and record_beat."""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.narrator.loop import SCRIBE_TOOLS, turn_tools
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_story_tools import DATA, next_turn, sworn


def take(sim: Simulation, bounty: str = "stair_mouth") -> Any:
    return apply_tool(sim, "take_bounty", {"bounty_id": bounty})


def passed_check(sim: Simulation) -> None:
    args = {"stat": "vigor", "difficulty": "routine", "challenge_tier": 0}
    assert apply_tool(sim, "request_check", args).accepted


def beat(sim: Simulation, outcome: str, bounty: str = "stair_mouth") -> Any:
    return apply_tool(sim, "record_beat", {"beat_id": bounty, "outcome": outcome, "reason": "the mill"})


def test_m2d_board_has_three_to_five_bounties_with_known_posters_and_clocks() -> None:
    assert 3 <= len(DATA.bounties) <= 5
    assert {b.clock for b in DATA.bounties} <= {c.id for c in DATA.clocks} | {None}


def test_nar05_taking_a_bounty_registers_a_hook_with_a_deadline() -> None:
    sim = sworn()
    assert "Tallyhouse board" in due_material(sim.state, WORLD)
    assert "- stair_mouth: Clear the Stair's mouth" in due_material(sim.state, WORLD)
    result = take(sim)
    assert result.accepted, result.reason
    hook = sim.state.hooks[-1]
    assert (hook.bounty, hook.deadline_day, hook.resolved) == ("stair_mouth", 10, False)
    assert "stair_mouth:" not in due_material(sim.state, WORLD)  # Off the board, now a hook.
    assert "Bounty: Clear the Stair's mouth" in due_material(sim.state, WORLD)
    assert "already been taken" in take(next_turn(sim)).reason
    assert "no bounty" in take(sim, "nonsense").reason


def test_m2d_a_bounty_more_than_a_tier_above_is_refused() -> None:
    sim = sworn()
    assert sim.state.tier == 1
    hard = DATA.bounties[0].model_copy(update={"id": "hard", "tier": 3})
    rules = replace(sim.rules, data=DATA.model_copy(update={"bounties": (*DATA.bounties, hard)}))
    sim = Simulation(sim.state, sim.rng, rules, sim.turn + 1)
    assert "will not give" in take(sim, "hard").reason
    assert "- hard:" not in due_material(sim.state, replace(WORLD, data=rules.data))


def test_eng02_done_needs_a_check_that_paid_off() -> None:
    sim = sworn()
    assert take(sim).accepted
    sim = next_turn(sim)
    before = len(sim.events)
    assert "paid off" in beat(sim, "done").reason
    assert len(sim.events) == before
    assert "not a taken" in beat(sim, "done", "brannock_run").reason


def test_m2d_done_pays_standing_a_rumour_and_engages_the_clock() -> None:
    sim = sworn()
    assert take(sim).accepted
    sim = next_turn(sim)
    passed_check(sim)
    result = beat(sim, "done")
    assert result.accepted, result.reason
    assert sim.state.standing["tallyhouse"] == DATA.rewards.standing["notable"]
    assert sim.state.beats == {"stair_mouth": "done"}
    assert sim.state.hooks[-1].resolved
    assert 500 <= result.data["loot"]["coin_cp"] <= 3000  # The engine pays it (D-166).
    assert sim.state.rumours[-1].startswith("The mill over the Sunken Stair is quiet")
    assert (
        "clock_engaged",
        {"clock": "rift_tide", "counted_day": 0, "reason": "Clear the Stair's mouth"},
    ) in (sim.events)
    assert "[bold]Bounty done:[/bold] Clear the Stair's mouth" in ledger_lines(sim.events)
    assert replay([*sworn().events]).beats == {}  # Old saves fold to no beats.
    assert "not a taken" in beat(next_turn(sim), "failed").reason  # Once only.


def test_m2d_a_won_fight_also_counts_as_done() -> None:
    sim = sworn()
    assert take(sim).accepted
    sim = next_turn(sim)
    sim.events.append(("fight_ended", {"result": "victory"}))
    assert beat(sim, "done").accepted


def test_m2d_failure_lets_its_clock_advance_by_beat_that_turn_only() -> None:
    sim = sworn()
    assert take(sim).accepted
    sim = next_turn(sim)
    assert beat(sim, "failed").accepted
    assert sim.state.standing["tallyhouse"] == -DATA.rewards.standing["slight"]
    args = {"clock_id": "rift_tide", "cause": "beat:rift_tide", "reason": "the nest spread"}
    result = apply_tool(sim, "advance_clock", args)
    assert result.accepted, result.reason
    assert sim.state.clocks["rift_tide"] == 3
    assert not apply_tool(next_turn(sim), "advance_clock", args).accepted


def test_m2d_a_bounty_past_its_deadline_lapses_as_failed() -> None:
    sim = sworn()
    assert take(sim, "brannock_run").accepted  # 6 days.
    sim = next_turn(sim)
    assert apply_tool(sim, "advance_time", {"span": "days", "count": 7, "reason": "road"}).accepted
    assert sim.state.beats == {"brannock_run": "lapsed"}
    assert sim.state.standing["tallyhouse"] == -DATA.rewards.standing["slight"]
    assert "tallyhouse" not in sim.standing_causes  # A lapse is no witnessed deed.
    assert "[bold]Bounty lapsed:[/bold] The Brannock run" in ledger_lines(sim.events)
    assert replay(sim.events).beats == sim.state.beats  # ENG-06.


@pytest.mark.parametrize("name", ["take_bounty", "record_beat"])
def test_d031_bounty_tools_are_scribe_tools_only(name: str) -> None:
    state = sworn().state
    assert name in SCRIBE_TOOLS
    assert name not in turn_tools(state, "I look around")
    assert name in turn_tools(state, "I look around", narrated=True, checked=True)
