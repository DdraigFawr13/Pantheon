"""Light's two paths: what the light shows, and coloured light (affinity-own.md J4; MP3.S7, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own, own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.own import light
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_flame import THREE
from tests.engine.own.test_growth import part
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, awake, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
SHOWS = ("reveal_weakness", "reveal_attack")
COLOURED = ("every_colour", "white_light")
LIGHT, FROST = "glare", "rime_dart"


def weak(sim: Simulation) -> list[bool]:
    return [bool(f.own.get("weak_spot")) for f in the(sim).foes]


def show(sim: Simulation, *foes: str) -> Simulation:
    for foe in foes:
        sim.emit("own_changed", {"key": "weak_spot", "to": 1, "foe": foe})
    return sim


def used(sim: Simulation, *affinities: str) -> Simulation:
    """As if skills of these affinities were used, in this order."""
    sim.emit("own_changed", {"key": "colours", "to": " ".join(affinities)})
    sim.emit("own_changed", {"key": "last_skill", "to": affinities[-1]})
    return sim


def rested(sim: Simulation) -> Simulation:
    sim.state.wounds = 0
    return sim


def colours(sim: Simulation) -> str:
    return the(sim).own_words.get("colours", "")


def marks(done: dict[str, Any]) -> list[tuple[str, str, int]]:
    return [(e["foe"], e["condition"], e["exchanges"]) for e in of(done["events"], "condition_applied")]


# What the light shows ---------------------------------------------------------------------------------------


def test_weak_spot_rule(force: Any) -> None:
    sim = facing(*SHOWS, LIGHT, FROST, foes=TWO, hits=30)
    for how in (MISS, COST):
        force(how)
        attack(sim, LIGHT)
        assert weak(sim) == [False, False]
    force(HIT)
    attack(rested(sim), FROST)
    attack(rested(sim))
    move(armed(sim, "guard"), move="attack", target="f1", skill=FROST)
    assert weak(sim) == [False, False]  # Only a clean Light hit that does something.
    done = attack(rested(sim), LIGHT)
    assert struck(done) == 1 and weak(sim) == [True, False]
    assert "Brute's weak spot shows" in ledger_lines(done["events"], DATA)
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"weak spot": 1}
    done = attack(sim)  # Any clean hit uses it.
    assert struck(done) == 2 and weak(sim) == [False, False]
    assert "Weak spot: 1 hit more." in done["result"]["summary"]
    attack(sim, LIGHT)
    done = attack(rested(sim), LIGHT)  # The hit that uses it shows no new one.
    assert struck(done) == 2 and weak(sim) == [False, False]


def test_a_weak_spot_stays_when_the_hit_does_nothing(force: Any) -> None:
    sim = show(facing(*SHOWS, FROST, hits=30), "f1")
    force(HIT)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill=FROST)
    assert struck(done) == 0 and weak(sim) == [True]
    for how in (MISS, COST):
        force(how)
        attack(sim)
        assert weak(sim) == [True]


def test_weak_spot_skills(force: Any) -> None:
    force(HIT)
    sim = show(facing(*SHOWS, foes=THREE, hits=30), "f1")
    done = attack(sim, "reveal_weakness")
    assert struck(done) == 2 and weak(sim) == [True, True, True]  # It shows a new one on its own foe too.
    sim = facing(*SHOWS, foes=TWO, hits=1)
    attack(sim, "reveal_weakness")
    assert weak(sim) == [False, True]  # Not on one that fell.
    sim = facing(*SHOWS)
    force(MISS)  # A ward's effect comes whatever the roll.
    done = move(armed(sim), move="guard", skill="reveal_attack")
    assert damage(done["events"]) > 0 and "The next blow is seen coming" in ledger_lines(done["events"], DATA)
    assert "Seen coming: no blow lands this turn" in own.chips(sim.state, DATA)
    done = attack(armed(sim, "heavy"))
    assert damage(done["events"]) == 0 and "Seen coming: the blows slide off." in done["result"]["summary"]
    assert damage(attack(sim)["events"]) > 0  # One turn only.


def test_reveal_attack_waits_with_the_skills_that_slip(force: Any) -> None:
    force(HIT)
    sim = facing(*SHOWS, "slip_away")
    move(armed(sim), move="guard", skill="reveal_attack")
    assert sim.state.cooldowns["slip_away"] == sim.state.cooldowns["reveal_attack"] > 0


# Coloured light ---------------------------------------------------------------------------------------------


def test_colours_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*COLOURED, LIGHT, FROST, "dread_word", foes=TWO, hits=40)
    assert struck(attack(rested(sim), LIGHT)) == 1 and colours(sim) == ""
    attack(rested(sim), FROST)
    assert colours(sim) == "frost"
    assert "Colours: Frost (Frost in your next Light hit)" in own.chips(sim.state, DATA)
    attack(rested(sim))  # A plain move between doesn't matter.
    the(sim).foes[0].conditions.clear()
    done = attack(rested(sim), LIGHT)
    assert struck(done) == 2 and ("f1", "chilled", 2) in marks(done)
    assert "Frost-coloured light: 1 hit more." in done["result"]["summary"]
    assert "Colours: Frost" in own.chips(sim.state, DATA)
    done = attack(rested(sim), LIGHT)  # Now the last skill was Light.
    assert struck(done) == 1 and not any(c == "chilled" for _, c, _ in marks(done))
    force(MISS)
    attack(rested(sim), "dread_word")  # A miss is a skill used too.
    force(HIT)
    assert colours(sim) == "frost mind" and struck(attack(rested(sim), LIGHT)) == 2


def test_a_coloured_hit_that_does_nothing_leaves_nothing(force: Any) -> None:
    force(HIT)
    sim = used(facing(*COLOURED, LIGHT), "death")
    done = move(armed(sim, "guard"), move="attack", target="f1", skill=LIGHT)
    assert struck(done) == 0 and not any(c == "withered" for _, c, _ in marks(done))


def test_the_last_three_colours_are_kept_and_a_first_move_counts(force: Any) -> None:
    force(HIT)
    sim = used(facing(*COLOURED, LIGHT, FROST, "in_and_out", hits=40), "flame", "storm", "death")
    attack(sim, FROST)
    assert colours(sim) == "storm death frost"
    move(armed(sim), move="flee", skill="in_and_out")
    done = attack(sim, LIGHT)
    assert struck(done) == 2 and ("f1", "winded", 2) in marks(done) and colours(sim) == "death frost wind"


@pytest.mark.parametrize("colour", [a for a in DATA.affinities.all_named() if a != "light"])
def test_every_affinity_leaves_its_mark(force: Any, colour: str) -> None:
    force(HIT)
    sim = used(facing(*COLOURED, LIGHT, hits=30), colour)
    sim.state.wounds = sim.state.max_hp // 2
    done = attack(armed(sim), LIGHT)
    assert done["result"]["hits"] == 2  # The attack's own: a bleeding foe loses one more at the turn's end.
    if colour == "life":
        assert part(sim, 3) in [
            e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"
        ]
        return
    condition, turns = {**light.LEAVES, **DATA.affinities.colours}[colour]
    assert ("f1", condition, turns) in marks(done) and DATA.condition_of(condition) is not None


def test_a_colour_that_stops_a_foe_never_locks_it(force: Any) -> None:
    force(HIT)
    sim = used(facing(*COLOURED, LIGHT, hits=30), "storm")
    attack(sim, LIGHT)
    for _ in range(3):
        done = attack(used(sim, "storm"), LIGHT)
        assert struck(done) == 2 and not any(c == "held" for _, c, _ in marks(done))
    assert any(c == "held" for _, c, _ in marks(attack(used(sim, "storm"), LIGHT)))


def test_colours_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*COLOURED, hits=30)
    why = no(sim, "fight_move", move="attack", stat="vigor", target="f1", skill="every_colour")
    assert why == "you have used no other affinity in this fight"
    sim.emit("own_changed", {"key": "colours", "to": "frost death"})
    assert struck(attack(sim, "every_colour")) == 3
    sim.emit("own_changed", {"key": "colours", "to": "frost death iron"})
    sim.emit("own_changed", {"key": "last_skill", "to": "iron"})
    done = attack(sim, "every_colour")  # 3 colours and its own coloured hit: 3 at most.
    assert done["result"]["hits"] == 4 and ("f1", "bleeding", 1) in marks(done)
    for held, percent in (("", 4), ("frost", 8), ("frost death iron", 16)):
        sim = facing(*COLOURED)
        if held:
            sim.emit("own_changed", {"key": "colours", "to": held})
        sim.state.wounds = sim.state.max_hp - 1
        done = move(armed(sim, "guard"), move="guard", skill="white_light")
        assert [e["amount"] for e in of(done["events"], "effect_applied")] == [part(sim, percent)]


def test_coloured_light_needs_another_affinity() -> None:
    sim, path = awake(), next(t for t in DATA.own_things if t.id == "colours")
    sim.state.affinities = {"light": 20}
    assert not own_paths.is_open(sim.state, DATA, path)
    sim.state.affinities = {"light": 20, "frost": 10}
    assert own_paths.is_open(sim.state, DATA, path)


# Both -------------------------------------------------------------------------------------------------------


def test_light_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)

    def going() -> Simulation:
        return show(used(facing(*SHOWS, *COLOURED, LIGHT, FROST, foes=THREE, hits=30), "death"), "f1")

    done = attack(going(), LIGHT)
    assert struck(done) == 3  # The weak spot and the colour.
    assert [m for m in marks(done) if m[1] == "withered"] == [(f, "withered", 2) for f in ("f1", "f2", "f3")]
    done = attack(going())  # Any hit on a weak spot leaves the last colour.
    assert struck(done) == 2 and sum(c == "withered" for _, c, _ in marks(done)) == 3
    done = attack(going(), FROST)  # A skill of another affinity is itself the last colour.
    assert {f for f, c, _ in marks(done) if c == "chilled"} == {"f1", "f2", "f3"}
    sim = going()
    sim.emit("own_changed", {"key": "weak_spot", "to": None, "foe": "f1"})
    assert [m[0] for m in marks(attack(sim, LIGHT)) if m[1] == "withered"] == ["f1"]  # No weak spot.
    monkeypatch.setattr(light, "met", lambda state, data, affinity: False)
    assert [m[0] for m in marks(attack(going(), LIGHT)) if m[1] == "withered"] == ["f1"]


def test_light_paths_meet_before_any_colour(force: Any) -> None:
    force(HIT)
    done = attack(show(facing(*SHOWS, *COLOURED, foes=TWO), "f1"))
    assert struck(done) == 2 and marks(done) == []


def test_light_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing(LIGHT, FROST, hits=30)
    attack(sim, FROST)
    assert struck(attack(sim, LIGHT)) == 1
    assert weak(sim) == [False] and the(sim).own_words == {} and the(sim).own == {}
