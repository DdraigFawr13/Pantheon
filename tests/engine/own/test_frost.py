"""Frost's two paths: cold that deepens, and kept on ice (docs/specs/affinity-own.md J4; MP3.S3, D-199)."""

from typing import Any

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.magic import apply_condition
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.test_effects import armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
THREE = (*TWO, HOUND)
FROST = "rime_dart"  # Icicle: a Frost hit that chills for 2.


def cold(sim: Simulation) -> list[int]:
    return [f.own.get("cold", 0) for f in the(sim).foes]


def frozen(sim: Simulation, foe: int = 0) -> bool:
    return bool(own.foe_marks(sim.state, DATA, the(sim).foes[foe]).get("frozen, extra hits"))


def colder(sim: Simulation, n: int, foe: str = "f1") -> None:
    sim.emit("own_changed", {"key": "cold", "to": n, "foe": foe})


def put(sim: Simulation, foe: int = 0, **conditions: int) -> None:
    for condition, left in conditions.items():
        apply_condition(sim, the(sim).foes[foe], condition, left)


# Cold that deepens ------------------------------------------------------------------------------------------


def test_cold_rule(force: Any) -> None:
    force(HIT)
    sim = facing("deep_chill", FROST)
    before = _blow_percent(armed(sim, "heavy"), the(sim).foes[0])
    colder(sim, 2)
    assert _blow_percent(sim, the(sim).foes[0]) == before - 20
    sim = facing("deep_chill", FROST)
    for how, now in ((MISS, 0), (COST, 0), (HIT, 1)):
        force(how)
        done = attack(sim, FROST)
        assert cold(sim) == [now]
    assert "cold: 1 of 3." in done["result"]["summary"]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"cold": 1}
    attack(sim)  # A plain attack chills nobody.
    assert cold(sim) == [1]
    attack(sim, FROST)
    done = attack(sim, FROST)
    assert cold(sim) == [0] and frozen(sim)
    assert "freezes" in done["result"]["summary"]
    assert any(line.endswith(" freezes") for line in ledger_lines(done["events"], DATA))
    assert the(sim).foes[0].conditions["held"] == 1  # It misses its next turn.
    done = attack(sim)  # Any clean hit shatters it.
    assert struck(done) == 3 and "The ice shatters: 2 hits more." in done["result"]["summary"]
    assert not frozen(sim) and "held" not in the(sim).foes[0].conditions


def test_a_frozen_foe_takes_no_cold_and_thaws_when_the_hold_runs_out(force: Any) -> None:
    force(HIT)
    sim = facing("deep_chill", FROST)
    colder(sim, 2)
    attack(sim, FROST)
    assert frozen(sim)
    assert struck(attack(sim, FROST)) == 3 and cold(sim) == [0]  # The hit that shatters leaves none.
    sim = facing("deep_chill", FROST)
    colder(sim, 2)
    attack(sim, FROST)
    force(COST)  # Not a clean hit: it stays frozen, until the turn is over.
    attack(sim)
    assert not frozen(sim) and the(sim).foes[0].own.get("frozen") is None
    force(HIT)
    assert struck(attack(sim)) == 1


def test_a_foe_stopped_lately_freezes_at_the_first_end_it_can(force: Any) -> None:
    force(HIT)
    sim = facing("deep_chill", FROST)
    put(sim, held=1)
    begun = the(sim).exchange
    colder(sim, 2)
    attack(sim, FROST)
    assert cold(sim) == [3] and not frozen(sim)
    while not frozen(sim):
        turn = the(sim).exchange
        done = move(armed(sim), move="guard")
        assert turn - begun < 5
    assert turn - begun == 4 and cold(sim) == [0] and "freezes" in done["result"]["summary"]


def test_cold_skills(force: Any) -> None:
    force(HIT)
    sim = facing("deep_chill", "cold_wave", foes=THREE)
    attack(sim, "deep_chill")
    assert cold(sim) == [2, 0, 0] and the(sim).foes[0].conditions == {}
    colder(sim, 2, "f2")
    done = attack(armed(sim, "heavy"), "cold_wave")
    assert cold(sim) == [0, 0, 1] and frozen(sim) and frozen(sim, 1)  # Two freeze, and neither strikes.
    assert "f3" not in {e["foe"] for e in of(done["events"], "condition_applied")}
    attack(sim, "cold_wave")
    assert cold(sim) == [0, 0, 2]  # The one still frozen takes none.
    force(MISS)
    attack(sim, "cold_wave")
    assert cold(sim) == [0, 0, 2]


# Kept on ice ------------------------------------------------------------------------------------------------


def test_on_ice_rule(force: Any) -> None:
    force(HIT)
    sim = facing("keep_on_ice", FROST)
    put(sim, cursed=2, blinded=5, frightened=2)
    done = attack(sim, FROST)
    # 2 more each, 6 at most, then the turn's tick; the hit's own chill and what stops the foe get none.
    assert the(sim).foes[0].conditions == {"cursed": 3, "blinded": 5, "frightened": 1, "chilled": 1}
    assert "blinded and cursed for longer" in done["result"]["summary"]
    attack(sim)  # Not a Frost hit.
    assert the(sim).foes[0].conditions == {"cursed": 2, "blinded": 4}
    force(MISS)
    attack(sim, FROST)
    assert the(sim).foes[0].conditions == {"cursed": 1, "blinded": 3}


def test_on_ice_skills(force: Any) -> None:
    force(MISS)
    sim = facing("keep_on_ice", "thaw", foes=TWO)
    put(sim, cursed=1, frightened=2)
    put(sim, 1, blinded=1)
    move(armed(sim), move="guard", skill="keep_on_ice")
    assert "Kept on Ice: 2 turns" in own.chips(sim.state, DATA)
    assert [f.conditions for f in the(sim).foes] == [{"cursed": 1, "frightened": 1}, {"blinded": 1}]
    for left in ([{"cursed": 1}, {"blinded": 1}], [{"cursed": 1}, {"blinded": 1}], [{}, {}]):
        move(armed(sim), move="guard")
        assert [f.conditions for f in the(sim).foes] == left
    force(HIT)
    for marks, hits in ((0, 2), (1, 3), (2, 4), (3, 5), (4, 5)):
        sim = facing("keep_on_ice", "thaw")
        put(sim, **dict.fromkeys(("cursed", "blinded", "withered", "poisoned")[:marks], 3))
        assert struck(attack(sim, "thaw")) == hits - 1, marks
        assert len(the(sim).foes[0].conditions) == marks  # They stay.


def test_burning_kept_on_ice_still_costs_its_hit(force: Any) -> None:
    force(MISS)
    sim = facing("keep_on_ice")
    put(sim, burning=1)
    move(armed(sim), move="guard", skill="keep_on_ice")
    assert [struck(move(armed(sim), move="guard")) for _ in range(4)] == [1, 1, 1, 0]


def test_frost_paths_meet(force: Any) -> None:
    """One that freezes while the foes are kept on ice stays frozen for 3 turns' ends, or until it is hit."""

    def freezing(*skills: str, ice: bool = True) -> Simulation:
        force(HIT)
        sim = facing("deep_chill", FROST, *skills, foes=TWO)
        if ice:
            move(armed(sim), move="guard", skill="keep_on_ice")
        colder(sim, 2)
        attack(sim, FROST)
        assert frozen(sim)
        return sim

    def lasts(sim: Simulation) -> int:
        turns = 0
        while frozen(sim):
            move(armed(sim), move="guard")
            turns += 1
        return turns

    assert lasts(freezing("keep_on_ice")) == 2
    assert lasts(freezing("keep_on_ice", ice=False)) == 1
    sim = freezing("keep_on_ice")
    move(armed(sim), move="guard")
    assert struck(attack(sim)) == 3 and not frozen(sim)


def test_thaw_on_a_frozen_foe_stops_at_three(force: Any) -> None:
    force(HIT)
    sim = facing("deep_chill", "thaw", FROST)
    colder(sim, 2)
    attack(sim, FROST)
    assert struck(attack(sim, "thaw")) == 4  # Held and chilled are 2 marks, and the ice is 2 more.


def test_frost_does_nothing_without_its_paths(force: Any) -> None:
    force(HIT)
    sim = facing(FROST)
    put(sim, cursed=3)
    attack(sim, FROST)
    assert the(sim).foes[0].own == {} and the(sim).foes[0].conditions == {"chilled": 1, "cursed": 2}
