"""Flame's two paths: a fire you feed, and embers (docs/specs/affinity-own.md J4; MP3.S5, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import flame
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_growth import part
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
FIRE = ("heat_burst", "bank_the_fire", "vent")
EMBERS = ("scatter_embers", "wake_the_embers")
THREE = (*TWO, HOUND)


def heat(sim: Simulation) -> int:
    return the(sim).counts.get("heat", 0)


def lit(sim: Simulation, size: int) -> Simulation:
    sim.emit("count_changed", {"count": "heat", "to": size, "tag": "set by the test"})
    return sim


def embers(sim: Simulation) -> list[int]:
    return [f.own.get("embers", 0) for f in the(sim).foes]


def glowing(sim: Simulation, *each: int) -> Simulation:
    for foe, n in zip(the(sim).foes, each, strict=False):
        sim.emit("own_changed", {"key": "embers", "to": n or None, "foe": foe.id})
    return sim


def burned(done: dict[str, Any]) -> list[int]:
    return [
        e["amount"]
        for e in of(done["events"], "effect_applied")
        if e["kind"] == "damage" and e["source"] == own.SOURCE
    ]


def lost(done: dict[str, Any], foe: str) -> int:
    """Hits a path cost this foe, besides the attack's own and the burning."""
    return sum(
        h["hits"] for h in of(done["events"], "foe_hit") if h["foe"] == foe and h.get("source") == own.SOURCE
    )


# A fire you feed --------------------------------------------------------------------------------------------


def test_fire_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*FIRE, "cinder_shot", hits=30)
    assert heat(sim) == 1  # As before, for who can build it and let it go.
    done = attack(sim, "cinder_shot")
    assert heat(sim) == 2 and "Heat: 2 of 3" in ledger_lines(done["events"], DATA)
    assert burned(done) == [] and lost(done, "f1") == 0
    attack(sim)  # A plain hit is no Flame hit: it shrinks.
    assert heat(sim) == 1
    move(armed(sim), move="guard")
    move(armed(sim), move="guard")
    assert heat(sim) == 0
    force(MISS)
    attack(lit(sim, 2), "cinder_shot")
    assert heat(sim) == 1
    force(HIT)
    move(armed(sim, "guard"), move="attack", target="f1", skill="cinder_shot")
    assert heat(sim) == 0  # A guard took the hit.


def test_the_fire_runs_wild_at_three(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE, "cinder_shot", foes=THREE, hits=30), 2)
    for foe in the(sim).foes[1:]:
        foe.hits_left = 9
    for _ in range(2):  # As long as it is fed.
        before = sim.state.hp
        done = attack(sim, "cinder_shot")
        assert heat(sim) == 3 and [lost(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 1]
        assert burned(done) == [part(sim, 6)] and sim.state.hp <= before - part(sim, 6)
        assert f"A Fire You Feed costs the character {part(sim, 6)} HP." in done["result"]["summary"]
    done = move(armed(sim), move="guard")
    assert heat(sim) == 2 and burned(done) == []


def test_build_heat_feeds_the_fire(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE), 0)
    move(armed(sim), move="guard", skill="bank_the_fire")
    assert heat(sim) == 2  # Its own 2; it neither grows by one more nor shrinks.
    sim.state.cooldowns.clear()  # It waits a turn (MF16.S17).
    done = move(armed(sim), move="guard", skill="bank_the_fire")
    assert heat(sim) == 3 and burned(done) == [part(sim, 6)]


def test_the_fire_moves_once_in_a_turn_of_two_moves(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE, "in_and_out", "cinder_shot"), 0)
    move(armed(sim), move="flee", skill="in_and_out")
    attack(sim, "cinder_shot")
    assert heat(sim) == 1


def test_fire_skills(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE, foes=THREE), 2)
    done = attack(sim, "heat_burst")
    assert struck(done) == 2 and [lost(done, f) for f in ("f2", "f3")] == [1, 1] and heat(sim) == 0
    sim = lit(facing(*FIRE, foes=THREE), 1)
    done = attack(sim, "heat_burst")  # Too small a fire: a plain Bolt, and it does not feed it.
    assert struck(done) == 1 and lost(done, "f2") == 0 and heat(sim) == 0
    sim = lit(facing(*FIRE, foes=THREE), 3)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="heat_burst")
    assert struck(done) == 0 and lost(done, "f2") == 0 and heat(sim) == 2  # A guard took it.
    sim = lit(facing(*FIRE, foes=TWO, hits=2), 3)
    done = attack(sim, "vent")  # It needed 1 and all of it goes.
    assert struck(done) == 2 and heat(sim) == 0
    assert "The rest of the fire goes out with it." in done["result"]["summary"]


def test_the_worst_case_a_wild_fire_on_the_last_hp(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE, "cinder_shot"), 3)
    sim.state.wounds = sim.state.max_hp - 1
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "held", "exchanges": 2})
    done = attack(sim, "cinder_shot")
    assert sim.state.hp == 1 and burned(done) == [] and lost(done, "f1") == 1 and not sim.state.downed


def test_the_fire_and_the_embers_leave_alone_a_foe_out_of_the_world(force: Any) -> None:
    force(HIT)
    sim = glowing(lit(facing(*FIRE, *EMBERS, "cinder_shot", foes=TWO), 3), 0, 2)
    sim.emit("condition_applied", {"foe": "f2", "name": "Hound", "condition": "away", "exchanges": 3})
    done = attack(sim, "cinder_shot")
    assert lost(done, "f2") == 0 and embers(sim) == [0, 2]
    done = attack(sim, "wake_the_embers")
    assert lost(done, "f2") == 0 and embers(sim) == [0, 2]


def test_the_last_foe_falling_to_the_fire_wins_the_fight(force: Any) -> None:
    force(HIT)
    sim = lit(facing(*FIRE, hits=1), 2)
    done = move(armed(sim), move="guard", skill="bank_the_fire")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


def test_a_fire_not_carried_leaves_the_older_skills_as_they_were(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "stoop", "vent", "bank_the_fire", "cinder_shot")
    assert "fire" not in own.running(sim.state, DATA)
    attack(lit(sim, 1), "cinder_shot")
    move(armed(sim), move="guard")
    assert heat(sim) == 1
    done = move(armed(sim), move="guard", skill="bank_the_fire")
    assert heat(sim) == 3 and burned(done) == [] and lost(done, "f1") == 0


# Embers -----------------------------------------------------------------------------------------------------


def test_embers_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*EMBERS, "cinder_shot", foes=TWO, hits=30)
    done = attack(sim, "cinder_shot")
    assert embers(sim) == [1, 0] and "Embers in Brute: 1 of 3" in ledger_lines(done["events"], DATA)
    assert "Embers in Brute: 1 of 3." in done["result"]["summary"]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"embers": 1}
    attack(sim)  # A plain hit leaves none.
    move(armed(sim, "guard"), move="attack", target="f1", skill="cinder_shot")
    force(MISS)
    attack(sim, "cinder_shot")
    assert embers(sim) == [1, 0]
    force(HIT)
    for n in (2, 3, 3):
        sim.state.wounds = 0
        attack(sim, "cinder_shot")
        assert embers(sim) == [n, 0]


def test_a_fallen_foes_embers_jump_to_the_next(force: Any) -> None:
    force(HIT)
    sim = glowing(facing(*EMBERS, "cinder_shot", foes=TWO, hits=1), 1, 1)
    done = attack(sim, "cinder_shot")  # The one its last hit leaves goes too.
    assert embers(sim) == [0, 3]
    assert done["result"]["summary"].count("Brute's embers jump.") == 1
    sim = glowing(facing(*EMBERS, foes=THREE, hits=1), 2, 3)
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "bleeding", "exchanges": 1})
    move(armed(sim), move="guard")  # It bleeds out after the paths have had their end of the turn.
    assert the(sim).foes[0].hits_left == 0 and embers(sim) == [0, 3, 0]


def test_embers_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*EMBERS, foes=THREE)
    attack(sim, "scatter_embers")
    assert embers(sim) == [1, 1, 1]
    sim = glowing(facing(*EMBERS, foes=THREE), 2, 1, 0)
    done = attack(sim, "wake_the_embers")
    assert struck(done) == 3 and lost(done, "f2") == 1 and lost(done, "f3") == 0
    assert embers(sim) == [0, 0, 0] and "Wake the Embers: 2 hits more." in done["result"]["summary"]
    sim = glowing(facing(*EMBERS, foes=THREE), 2, 1)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="wake_the_embers")
    assert struck(done) == 0 and embers(sim) == [2, 1, 0]  # A guard took it: they still glow.
    force(MISS)
    attack(sim, "wake_the_embers")
    assert embers(sim) == [2, 1, 0]


def test_woken_embers_bring_down_foes_and_leave_nothing(force: Any) -> None:
    force(HIT)
    sim = glowing(facing(*EMBERS, foes=THREE, hits=2), 3, 3, 1)
    the(sim).foes[1].hits_left = 2
    attack(sim, "wake_the_embers")
    assert [f.hits_left > 0 for f in the(sim).foes] == [False, False, True] and embers(sim) == [0, 0, 0]


# Both -------------------------------------------------------------------------------------------------------


def test_flame_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)

    def going() -> Simulation:
        sim = glowing(lit(facing("vent", "bank_the_fire", *EMBERS, "cinder_shot", foes=THREE), 3), 1, 2)
        for foe in the(sim).foes[1:]:
            foe.hits_left = 9
        return sim

    sim = going()
    done = attack(sim, "cinder_shot")
    # 1 to each, and one for each ember: the hit left another in the first.
    assert [lost(done, f) for f in ("f1", "f2", "f3")] == [3, 3, 1] and embers(sim) == [0, 0, 0]
    done = attack(lit(glowing(sim, 0, 2), 2))
    assert lost(done, "f2") == 0 and embers(sim) == [0, 2, 0]  # A fire that isn't wild wakes none.
    monkeypatch.setattr(flame, "met", lambda state, data, affinity: False)
    sim = going()
    done = attack(sim, "cinder_shot")
    assert [lost(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 1] and embers(sim) == [2, 2, 0]


def test_flame_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("cinder_shot")
    attack(sim, "cinder_shot")
    assert heat(sim) == 0 and the(sim).own == {} and embers(sim) == [0]
