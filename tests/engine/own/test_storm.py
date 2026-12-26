"""Storm's two paths: charge, and thunder follows (docs/specs/affinity-own.md J4; MP3.S3, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import attack as strike
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types import counts
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
THREE = (*TWO, HOUND)
STORM = "before_the_thunder"  # Piercing Bolt: a Storm hit that leaves nothing on its foe.


def charged(*skills: str, held: int = 0, **more: Any) -> Simulation:
    sim = facing("spark_dodge", STORM, *skills, **more)
    if held:
        sim.emit("count_changed", {"count": "static", "to": held, "tag": "set by the test"})
    return sim


def attack(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    sim.state.wounds = 0  # These fights go on for longer than the character would.
    return strike(sim, skill)


def charge(sim: Simulation) -> int:
    return counts(sim).get("static", 0)


def lost(done: dict[str, Any]) -> list[int]:
    """The hits each of three foes lost."""
    return [struck(done, f) for f in ("f1", "f2", "f3")]


def heard(done: dict[str, Any]) -> str | None:
    """What the thunder did this turn; the Ledger and the turn's words both say it."""
    said = [e["tag"] for e in of(done["events"], "own_changed") if e["key"] == "heard"]
    assert all(t in ledger_lines(done["events"], DATA) and t in done["result"]["summary"] for t in said)
    assert len(said) < 2
    return said[0].split()[1].rstrip(".") if said else None


# Charge -----------------------------------------------------------------------------------------------------


def test_charge_rule(force: Any) -> None:
    force(HIT)
    sim = charged(foes=THREE)
    assert charge(sim) == 0
    done = attack(sim, STORM)
    assert charge(sim) == 1 and "Charges: 1 of 3." in done["result"]["summary"]
    attack(sim)  # A plain attack is no Storm hit.
    assert charge(sim) == 1
    done = move(armed(sim), move="guard")
    assert charge(sim) == 0 and "Your guard lets a charge go" in done["result"]["summary"]
    for how in (COST, MISS):
        force(how)
        attack(sim, STORM)
        assert charge(sim) == 0
    force(HIT)
    for held in (1, 2, 3):
        assert lost(attack(sim, STORM)) == [1, 0, 0] and charge(sim) == held
    the(sim).foes[1].hits_left = the(sim).foes[2].hits_left = 5
    done = attack(sim, STORM)  # The overload.
    assert lost(done) == [2, 1, 1] and charge(sim) == 0
    assert "Overload spends 3 charges." in done["result"]["summary"]


def test_a_hit_that_does_nothing_or_misses_keeps_a_full_charge(force: Any) -> None:
    sim = charged("spark_bolt", held=3, foes=TWO)
    force(MISS)
    attack(sim, "spark_bolt")
    force(HIT)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="spark_bolt")
    assert struck(done) == 0 and charge(sim) == 3
    attack(sim)  # Nor does a plain hit overload.
    assert charge(sim) == 3


def test_an_overload_on_a_lone_foe_and_one_that_ends_the_fight(force: Any) -> None:
    force(HIT)
    sim = charged(held=3)
    assert struck(attack(sim, STORM)) == 2 and charge(sim) == 0
    sim = charged(held=3, foes=TWO, hits=1)
    the(sim).foes[1].hits_left = 1
    done = attack(sim, STORM)
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


def test_release_charge_spends_and_never_adds_or_overloads(force: Any) -> None:
    force(HIT)
    sim = charged("discharge_all", held=3, foes=TWO)
    the(sim).foes[1].hits_left = 5
    done = attack(sim, "discharge_all")
    assert struck(done) == 4 and struck(done, "f2") == 0 and charge(sim) == 0
    sim = charged("discharge_all", held=2, hits=1)
    the(sim).foes.append(the(sim).foes[0].model_copy(update={"id": "f2", "hits_left": 3}))
    attack(sim, "discharge_all")  # The foe needs nothing more: they stay, and none is added.
    assert charge(sim) == 2


def test_charge_skills(force: Any) -> None:
    force(HIT)
    sim = charged("in_and_out")
    why = no(sim, "fight_move", move="flee", stat="agility", skill="spark_dodge")
    assert why == "you hold no charge to spend"
    attack(sim, STORM)
    done = move(armed(sim), move="flee", skill="spark_dodge", choice="1")
    assert charge(sim) == 0 and the(sim).extra_move and "spends 1 charge" in done["result"]["summary"]
    force(MISS)
    assert damage(attack(sim)["events"]) == 0  # No blow lands on the second move's miss.
    assert sim.state.cooldowns["spark_dodge"] > 0
    sim = charged("in_and_out", held=2)
    move(armed(sim), move="flee", skill="in_and_out")
    why = no(sim, "fight_move", move="flee", stat="agility", skill="spark_dodge", choice="1")
    assert why == "Spark Dodge can't be a second move"


# Thunder follows --------------------------------------------------------------------------------------------


def thundering(*skills: str, **more: Any) -> Simulation:
    return facing("call_thunder", "rolling_thunder", STORM, *skills, **{"foes": THREE, **more})


def test_thunder_rule(force: Any) -> None:
    force(HIT)
    sim = thundering()
    assert heard(attack(sim, STORM)) is None
    assert "Thunder: due this turn" in own.chips(sim.state, DATA)
    done = attack(sim)  # Something else: it rolls, and the foe misses its next turn.
    assert heard(done) == "rolls" and lost(done) == [1, 0, 0]
    assert the(sim).foes[0].conditions == {"held": 1}
    assert heard(attack(sim)) is None and the(sim).foes[0].conditions == {}
    attack(sim, STORM)
    the(sim).foes[1].hits_left = the(sim).foes[2].hits_left = 5
    done = attack(sim, STORM)  # Storm again: it claps, and is due once more.
    assert heard(done) == "claps" and lost(done) == [2, 1, 1]
    assert "Thunder: due this turn" in own.chips(sim.state, DATA)


def test_thunder_rolls_over_the_foe_struck_last_or_the_first(force: Any) -> None:
    for fallen, over in ((False, 1), (True, 0)):
        force(HIT)
        sim = thundering()
        the(sim).foes[1].hits_left = 5
        move(armed(sim), move="attack", target="f2", skill=STORM)
        if fallen:
            the(sim).foes[1].hits_left = 0
        force(MISS)
        assert heard(attack(sim)) == "rolls"
        assert [f.id for f in the(sim).foes if f.conditions.get("held")] == [f"f{over + 1}"]


def test_thunder_never_locks_a_foe(force: Any) -> None:
    force(HIT)
    sim = thundering(foes=(HOUND,))
    held = []
    for _ in range(7):
        the(sim).foes[0].hits_left = 9
        attack(sim, STORM)
        force(MISS)
        begun = the(sim).exchange
        done = attack(sim)
        force(HIT)
        if of(done["events"], "condition_applied"):
            held.append(begun)
        else:
            assert "can't be stopped again so soon" in done["result"]["summary"]
    assert held == [held[0] + 4 * n for n in range(len(held))] and len(held) > 2


def test_thunder_skills(force: Any) -> None:
    force(MISS)
    sim = thundering()
    done = move(armed(sim), move="guard", skill="call_thunder")
    assert heard(done) == "rolls" and the(sim).foes[0].conditions == {"held": 1}
    assert heard(move(armed(sim), move="guard")) is None  # Nothing follows it.
    force(HIT)
    sim = thundering()
    said = [heard(attack(sim, s)) for s in ("rolling_thunder", None, None, None, None)]
    assert said == [None, "rolls", "rolls", "rolls", None]


def test_calling_it_takes_the_place_of_what_is_due(force: Any) -> None:
    force(HIT)
    sim = thundering()
    attack(sim, STORM)
    assert heard(move(armed(sim), move="guard", skill="call_thunder")) == "rolls"
    assert heard(move(armed(sim), move="guard")) is None


def test_a_clap_that_fells_the_last_foes_wins_in_that_exchange(force: Any) -> None:
    force(HIT)
    sim = thundering(foes=TWO)
    attack(sim, STORM)
    for foe, left in zip(the(sim).foes, (2, 1), strict=True):
        foe.hits_left = left
    done = attack(sim, STORM)
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


def test_storm_paths_meet(force: Any) -> None:
    """The thunder after an overload claps, also on a turn with no Storm hit; without charge it rolls."""

    def after(*skills: str, full: bool = True, then: str = "attack") -> str | None:
        force(HIT)
        sim = thundering(*skills)
        if full:
            sim.emit("count_changed", {"count": "static", "to": 3, "tag": "set by the test"})
        attack(sim, STORM)
        skill = {"skill": "call_thunder"} if then == "guard" else {"target": "f1"}
        return heard(move(armed(sim), move=then, **skill))

    assert after("spark_dodge") == "claps"
    assert after("spark_dodge", then="guard") == "claps"  # Called or not.
    assert after("spark_dodge", full=False) == "rolls"
    assert after() == "rolls"


def test_storm_does_nothing_without_its_paths(force: Any) -> None:
    force(HIT)
    sim = facing(STORM, foes=TWO)
    for _ in range(3):
        attack(sim, STORM)
        the(sim).foes[0].hits_left = 9
    assert counts(sim) == {} and the(sim).own == {} and the(sim).own_words == {}
