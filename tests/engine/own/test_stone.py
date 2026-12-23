"""Stone's one path: rooted (docs/specs/affinity-own.md J4; MP3.S6, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import bonus_of
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import skill_words
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move
from tests.engine.test_own import attack as strike
from tests.engine.test_own import facing, struck
from tests.test_effects import armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
STONE = ("hold_firm", "waiting_strike")
THREE = (*TWO, HOUND)


def attack(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    sim.state.wounds = 0  # These fights go on for longer than the character would.
    return strike(sim, skill)


def guard(sim: Simulation, skill: str | None = None, intent: str = "strike") -> dict[str, Any]:
    sim.state.wounds = 0
    return move(armed(sim, intent), move="guard", **({"skill": skill} if skill else {}))


def guards(sim: Simulation) -> int:
    return the(sim).own.get("guards", 0)


def test_rooted_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*STONE, "dig_in", "in_and_out")
    assert guards(sim) == 0
    for turns, skill in ((1, None), (2, "dig_in"), (3, None), (3, None)):  # Any guard, to 3.
        guard(sim, skill)
        assert guards(sim) == turns
    assert own.chips(sim.state, DATA)[-1] == "Rooted: 3 turns on guard"
    attack(sim)
    assert guards(sim) == 0 and "Rooted" not in " ".join(own.chips(sim.state, DATA))
    guard(sim)
    assert own.chips(sim.state, DATA)[-1] == "Rooted: 1 turn on guard"
    move(armed(sim), move="flee", skill="in_and_out")  # A step gives a second move, and this one guards.
    guard(sim)
    assert guards(sim) == 2
    sim.state.cooldowns.clear()
    move(armed(sim), move="flee", skill="in_and_out")
    attack(sim)
    assert guards(sim) == 0


@pytest.mark.parametrize(("turns", "hits"), [(0, 1), (1, 2), (2, 3), (3, 4), (4, 4)])
def test_rooted_skills(force: Any, turns: int, hits: int) -> None:
    force(HIT)
    sim = facing(*STONE)
    for _ in range(turns):
        guard(sim)
    assert struck(attack(sim, "waiting_strike")) == hits
    assert guards(sim) == 0
    assert struck(attack(sim, "waiting_strike")) == 1  # A plain Strike.


def test_a_miss_loses_the_wait_and_a_guard_does_not_stop_it(force: Any) -> None:
    for outcome, hits in ((MISS, 0), (HIT, 2)):
        force(HIT)
        sim = facing(*STONE)
        guard(sim)
        force(outcome)
        done = move(armed(sim, "guard"), move="attack", target="f1", skill="waiting_strike")
        assert guards(sim) == 0 and struck(done) == hits  # A Strike goes through a guard.


def test_hold_firm_caps_what_a_turn_costs(force: Any) -> None:
    force(MISS)
    loose = facing(*STONE, foes=THREE)
    whole = damage(move(armed(loose, "heavy"), move="attack", target="f1")["events"])
    sim = facing(*STONE, foes=THREE)
    most = -(-sim.state.max_hp * 15 // 100)
    assert whole > most
    done = guard(sim, "hold_firm", "heavy")
    assert damage(done["events"]) == most  # From the turn it is taken.
    assert any(c.startswith("Firm: ") for c in own.chips(sim.state, DATA))
    sim.state.wounds = 0
    assert damage(move(armed(sim, "heavy"), move="attack", target="f1")["events"]) == most
    done = guard(sim, "hold_firm", "heavy")  # Used again, it ends.
    assert damage(done["events"]) > most and "You stop being Firm" in done["result"]["summary"]
    small = facing(*STONE)
    guard(small, "hold_firm")
    force(HIT)
    assert damage(guard(small)["events"]) < most  # A blow under it costs what it does.


def test_hold_firm_goes_when_another_stance_comes_and_costs_attack(force: Any) -> None:
    force(HIT)
    sim = facing(*STONE, "no_leash")
    guard(sim, "hold_firm")
    assert [n for _, n in bonus_of(the(sim), "attack")] == [-5]
    guard(sim, "no_leash")
    assert own.cap(sim.state, DATA, 10**6) == 10**6


def test_what_hold_firm_reads_as() -> None:
    said = skill_words(facing(*STONE).state, DATA, "hold_firm")
    assert "while you are Firm, no turn's blows take more than 15 % HP" in said and "attack \u22125" in said


def test_rooted_does_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("rock_fist", "granite_hide")
    guard(sim)
    assert the(sim).own == {}
