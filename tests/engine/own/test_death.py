"""Death's two paths: last breaths, and the hour (docs/specs/affinity-own.md J4; MP3.S8, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import death
from pantheon.engine.state import AWAY
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
BREATH = ("dying_breath", "inhale", "exhale")
HOUR = ("set_the_hour", "hasten_the_hour")
THREE = (*TWO, HOUND)


def attack(sim: Simulation, skill: str | None = None, target: str = "f1") -> dict[str, Any]:
    sim.state.wounds = 30  # Room for every heal, and no blow brings the character down.
    return move(armed(sim), move="attack", target=target, **({"skill": skill} if skill else {}))


def guard(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    """A turn on guard in which no blow comes."""
    sim.state.wounds = 30
    return move(armed(sim, "guard"), move="guard", **({"skill": skill} if skill else {}))


def breaths(sim: Simulation) -> int:
    return the(sim).counts.get("breath", 0)


def holding(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "breath", "to": n, "tag": "set by the test"})
    return sim


def withered(sim: Simulation, foe: str, exchanges: int) -> None:
    where = {"foe": foe, "name": foe, "condition": "withered", "exchanges": exchanges}
    sim.emit("condition_applied", where)


def hour(sim: Simulation, n: int = 0) -> int | None:
    return the(sim).foes[n].own.get("hour")


def healed(done: dict[str, Any]) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# Last breaths -----------------------------------------------------------------------------------------------


def test_breath_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*BREATH, foes=THREE, hits=1)
    done = attack(sim)  # A foe falls.
    assert breaths(sim) == 1
    assert "Breaths: 1 of 3" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Breaths: 1 of 3") == 1
    guard(sim)
    assert breaths(sim) == 1  # Nobody fell or withers.
    withered(sim, "f2", 2)
    guard(sim)
    assert breaths(sim) == 2
    guard(sim)  # Its last turn counts, being read before the conditions tick.
    assert breaths(sim) == 3 and not the(sim).foes[1].conditions
    withered(sim, "f2", 2)
    guard(sim)
    assert breaths(sim) == 3


def test_two_withered_foes_give_one_breath_and_each_that_falls_gives_one(force: Any) -> None:
    force(MISS)
    sim = facing(*BREATH, foes=THREE, hits=1)
    for foe in ("f1", "f2"):
        withered(sim, foe, 3)
    attack(sim)
    assert breaths(sim) == 1
    for foe in the(sim).foes[:2]:  # Both burn to the ground: whatever fells it counts.
        foe.hits_left = 1
        foe.conditions = {"burning": 1}
    guard(sim)
    assert breaths(sim) == 3


def test_a_risen_corpses_kill_is_a_breath_too(force: Any) -> None:
    force(HIT)
    sim = facing(*BREATH, "raise_the_dead", foes=THREE, hits=1)
    attack(sim)
    guard(sim, "raise_the_dead")
    the(sim).foes[1].hits_left = 1
    held = breaths(sim)
    while the(sim).foes[1].hits_left:
        assert breaths(sim) == held == 1
        guard(sim)
    assert breaths(sim) == 2


def test_a_foe_felled_by_the_first_of_two_moves_gives_one_breath(force: Any) -> None:
    force(HIT)
    sim = facing(*BREATH, "spark_dodge", foes=THREE)
    sim.emit("count_changed", {"count": "static", "to": 2, "tag": "set by the test"})
    the(sim).foes[0].hits_left = 1
    the(sim).foes[0].conditions = {}
    move(armed(sim), move="flee", skill="spark_dodge", choice="1")
    attack(sim)
    assert breaths(sim) == 1
    guard(sim)
    assert breaths(sim) == 1


def test_breath_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*BREATH, hits=30)
    assert "you hold no breath" in no(sim, "fight_move", move="guard", stat="resolve", skill="inhale")
    assert struck(attack(sim, "exhale")) == 1  # A plain Bolt.
    done = attack(sim, "dying_breath")
    assert struck(done) == 1 and the(sim).foes[0].conditions == {"withered": 2}  # 3, this turn's end counted.
    assert breaths(sim) == 1
    holding(sim, 3)
    done = guard(sim, "inhale")
    assert healed(done) == [part(sim, 21)] and breaths(sim) == 1  # All spent, then the withered foe's.
    assert f"Inhale heals {part(sim, 21)} HP." in done["result"]["summary"]
    the(sim).foes[0].conditions = {}
    holding(sim, 3)
    assert struck(attack(sim, "exhale")) == 4 and breaths(sim) == 0
    holding(sim, 2)
    force(MISS)
    attack(sim, "exhale")
    assert breaths(sim) == 2
    guard(sim, "inhale")  # A ward works whatever the roll.
    assert breaths(sim) == 0


def test_exhale_spends_only_the_breaths_the_foe_needs(force: Any) -> None:
    force(HIT)
    sim = holding(facing(*BREATH, foes=TWO, hits=2), 3)
    done = attack(sim, "exhale")
    assert struck(done) == 2 and "Exhale spends 1 breath." in done["result"]["summary"]
    assert [e["to"] for e in of(done["events"], "count_changed")] == [2, 3]  # One spent, one from the fall.


# The hour ---------------------------------------------------------------------------------------------------


def test_hour_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*HOUR, hits=30)
    attack(sim)
    assert hour(sim) is None  # Only Set the Hour sets it.
    done = attack(sim, "set_the_hour")
    assert hour(sim) == 3 and "Brute's hour is 4 turns away." in done["result"]["summary"]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"its hour": 3}
    guard(sim)
    assert hour(sim) == 2
    left = the(sim).foes[0].hits_left
    done = attack(sim)  # A clean hit and the turn's end, but the hit never takes the last turn.
    assert "Brute's hour is 1 turn away." in done["result"]["summary"]
    assert struck(done) == 1 + 3 and the(sim).foes[0].hits_left == left - 4 and hour(sim) is None
    assert "from its hour" in done["result"]["summary"]
    attack(sim, "set_the_hour")
    force(COST)
    attack(sim)  # No clean hit.
    assert hour(sim) == 2
    force(HIT)
    move(armed(sim, "guard"), move="attack", target="f1")  # A guard took it.
    assert hour(sim) == 1
    done = attack(sim)  # On its last turn a hit brings it no closer.
    assert "away" not in done["result"]["summary"] and struck(done) == 4 and hour(sim) is None


def test_an_hour_left_alone_comes_at_the_fourth_turns_end(force: Any) -> None:
    force(HIT)
    sim = facing(*HOUR, hits=30)
    attack(sim, "set_the_hour")
    assert [struck(guard(sim)) for _ in range(4)] == [0, 0, 3, 0]


def test_hour_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*HOUR, hits=30, foes=TWO)
    assert struck(attack(sim, "hasten_the_hour")) == 1 and hour(sim) is None  # A plain Bolt.
    attack(sim, "set_the_hour")
    done = attack(sim, "hasten_the_hour")
    assert "Brute's hour is 1 turn away." in done["result"]["summary"] and struck(done) == 4
    attack(sim, "set_the_hour")
    attack(sim, "set_the_hour")  # On a foe that has one it is a clean hit like any other.
    assert hour(sim) == 1
    the(sim).foes[1].hits_left = 9
    attack(sim, "set_the_hour", target="f2")  # Two foes may each have one.
    assert hour(sim, 1) == 3
    force(MISS)
    sim = facing(*HOUR, hits=30)
    attack(sim, "set_the_hour")
    assert hour(sim) is None


def test_the_hour_of_a_foe_out_of_the_world_waits(force: Any) -> None:
    force(HIT)
    sim = facing(*HOUR, hits=30, foes=TWO)
    attack(sim, "set_the_hour")
    the(sim).foes[0].conditions = {AWAY: 2}
    guard(sim)
    assert hour(sim) == 3


def test_the_last_foe_falling_to_its_hour_wins_in_that_exchange(force: Any) -> None:
    force(HIT)
    sim = facing(*HOUR, hits=4)
    attack(sim, "set_the_hour")
    guard(sim)
    guard(sim)
    done = guard(sim)
    assert sim.state.fight is None
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


# Both -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("together", "held"), [(True, 3), (False, 1)])
def test_death_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch, together: bool, held: int) -> None:
    force(HIT)
    if not together:
        monkeypatch.setattr(death, "met", lambda state, data, affinity: False)
    sim = facing(*BREATH, *HOUR, hits=4, foes=TWO)
    attack(sim, "set_the_hour")
    guard(sim)
    guard(sim)
    assert breaths(sim) == 0
    guard(sim)
    assert the(sim).foes[0].hits_left == 0 and breaths(sim) == held


def test_with_both_paths_a_foe_that_falls_another_way_gives_one_breath(force: Any) -> None:
    force(HIT)
    sim = facing(*BREATH, *HOUR, hits=2, foes=TWO)
    attack(sim, "set_the_hour")
    attack(sim)
    assert the(sim).foes[0].hits_left == 0 and breaths(sim) == 1


def test_death_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("grave_chill", foes=(BRUTE, BRUTE), hits=1)
    attack(sim, "grave_chill")
    attack(sim, "grave_chill", target="f2")
    assert the(sim).own == {} and the(sim).counts == {} and all(not f.own for f in the(sim).foes)
