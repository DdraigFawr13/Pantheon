"""Iron's two paths: metal you forge, and a magnet (docs/specs/affinity-own.md J4; MP3.S5, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import iron
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_shadow import TWO, percent, the
from tests.engine.test_magic import DATA, damage, force, move
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
FORGE = ("forge_blade", "forge_armour")
MAGNET = ("pull_in", "push_away")
EACH = {s: int(DATA.effect_of(f"own_{s}").params["each"]) for s in FORGE}  # type: ignore[union-attr, arg-type]


def metal(sim: Simulation) -> int:
    return the(sim).counts.get("metal", 0)


def hammered(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "metal", "to": n, "tag": "set by the test"})
    return sim


def drawn(sim: Simulation) -> list[bool]:
    return [bool(f.own.get("magnet")) for f in the(sim).foes]


def magnetise(sim: Simulation, *foes: str) -> Simulation:
    for foe in foes:
        sim.emit("own_changed", {"key": "magnet", "to": 1, "foe": foe})
    return sim


def edge(sim: Simulation) -> int:
    return dict(own.attack_bonuses(sim.state, DATA, "attack")).get("Metal You Forge", 0)


# Metal you forge --------------------------------------------------------------------------------------------


def test_metal_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*FORGE, hits=30)
    done = attack(sim)  # A clean hit of any kind.
    assert metal(sim) == 1 and "Metal: 1 of 3" in ledger_lines(done["events"], DATA)
    move(armed(sim), move="guard")  # A guard against a blow.
    assert metal(sim) == 2
    move(armed(sim, "guard"), move="guard")  # Nobody struck.
    assert metal(sim) == 2
    move(armed(sim, "guard"), move="attack", target="f1")  # A guard took the hit.
    force(MISS)
    attack(sim)
    assert metal(sim) == 2
    force(HIT)
    attack(sim)
    attack(sim)
    assert metal(sim) == 3  # The most.


def test_metal_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*FORGE, hits=30)
    for skill, how in (("forge_blade", "attack"), ("forge_armour", "guard")):
        at = {"target": "f1"} if how == "attack" else {}
        why = no(sim, "fight_move", move=how, stat="vigor", skill=skill, **at)
        assert why == "you have no metal to forge"
    whole = percent(sim)
    done = attack(hammered(sim, 2), "forge_blade")
    assert struck(done) == 1 and edge(sim) == 2 * EACH["forge_blade"]
    assert f"Forged edge: +{2 * EACH['forge_blade']}." in done["result"]["summary"]
    assert metal(sim) == 1  # All of it went, then this turn's hit hammered.
    move(armed(sim), move="guard", skill="forge_armour")
    assert percent(sim) == whole - EACH["forge_armour"] and metal(sim) == 1
    said = own.chips(sim.state, DATA)
    assert f"Forged edge +{2 * EACH['forge_blade']}" in said
    assert f"Forged armour +{EACH['forge_armour']}" in said


def test_an_edge_and_armour_have_a_most(force: Any) -> None:
    force(HIT)
    sim = facing(*FORGE, hits=30)
    most = own.running(sim.state, DATA)["metal"].params["most"]
    for _ in range(3):
        attack(hammered(sim, 3), "forge_blade")
        move(armed(hammered(sim, 3)), move="guard", skill="forge_armour")
    assert edge(sim) == most and the(sim).own["plate"] == most


def test_a_forging_that_misses_keeps_the_metal(force: Any) -> None:
    force(MISS)
    sim = hammered(facing(*FORGE), 2)
    attack(sim, "forge_blade")
    assert metal(sim) == 2 and edge(sim) == 0
    move(armed(sim), move="guard", skill="forge_armour")  # A guard's effect comes whatever the roll.
    assert the(sim).own["plate"] == 2 * EACH["forge_armour"]


# Magnet -----------------------------------------------------------------------------------------------------


def test_magnet_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*MAGNET, "tempered_edge", foes=TWO)
    attack(sim)
    move(armed(sim), move="guard")
    assert drawn(sim) == [False, False]
    done = attack(sim, "tempered_edge")
    assert drawn(sim) == [True, False] and "Brute is magnetised" in ledger_lines(done["events"], DATA)
    assert done["result"]["summary"].count("Brute is magnetised.") == 1
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"magnetised": 1}
    for _ in range(4):
        move(armed(sim), move="guard")
    assert drawn(sim) == [True, False]  # For the fight.
    force(MISS)
    move(armed(sim), move="attack", target="f2", skill="tempered_edge")
    assert drawn(sim) == [True, False]


def test_magnet_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*MAGNET, foes=THREE)
    why = no(sim, "fight_move", move="guard", stat="vigor", skill="push_away")
    assert why == "no foe is magnetised"
    done = attack(sim, "pull_in")  # Not magnetised yet: a plain Strike, which magnetises.
    assert struck(done) == 1 and drawn(sim) == [True, False, False]
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="pull_in")
    assert struck(done) == 2 and lost(done, "f2") == 0  # Its guard does nothing. Nobody to crash into.
    magnetise(sim, "f3")
    done = attack(sim, "pull_in")
    assert struck(done) == 2 and lost(done, "f3") == 1
    done = move(armed(sim), move="guard", skill="push_away")
    assert damage(done["events"]) == 0 and "the blows slide off" in done["result"]["summary"]


def test_a_crash_knocks_the_other_foe_down(force: Any) -> None:
    force(HIT)
    sim = magnetise(facing(*MAGNET, foes=TWO, hits=2), "f1", "f2")
    the(sim).foes[1].hits_left = 5
    done = attack(sim, "pull_in")  # The pulled one falls, and hits the other all the same.
    assert the(sim).foes[0].hits_left == 0 and lost(done, "f2") == 1
    assert the(sim).foes[1].conditions == {"prone": 1}  # 2 turns, this one's end counted.


def test_push_away_waits_with_the_other_slips(force: Any) -> None:
    force(HIT)
    sim = magnetise(facing(*MAGNET, "slip_away"), "f1")
    move(armed(sim), move="guard", skill="push_away")
    assert sim.state.cooldowns["push_away"] == sim.state.cooldowns["slip_away"] > 0


def test_the_last_foes_falling_to_a_crash_win_the_fight(force: Any) -> None:
    force(HIT)
    sim = magnetise(facing(*MAGNET, foes=TWO, hits=2), "f1", "f2")
    the(sim).foes[1].hits_left = 1
    attack(sim, "pull_in")
    assert sim.state.fight is None


# Both -------------------------------------------------------------------------------------------------------


def test_iron_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    sim = facing(*FORGE, *MAGNET, hits=30)
    attack(sim, "pull_in")
    assert metal(sim) == 1  # It wasn't magnetised before this.
    attack(sim, "pull_in")
    assert metal(sim) == 3  # Two.
    hammered(sim, 0)
    force(MISS)
    attack(sim, "pull_in")
    assert metal(sim) == 0
    force(HIT)
    attack(sim)
    assert metal(sim) == 1  # A plain hit still hammers once.
    monkeypatch.setattr(iron, "met", lambda state, data, affinity: False)
    attack(sim, "pull_in")
    assert metal(sim) == 2


def test_iron_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("tempered_edge", "iron_skin")
    attack(sim, "tempered_edge")
    assert metal(sim) == 0 and the(sim).own == {} and drawn(sim) == [False]
