"""Water's one path: a tide that moves (docs/specs/affinity-own.md J4; MP3.S4, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE


def water(sim: Simulation) -> int:
    return the(sim).counts.get("tide", 0)


def pour(sim: Simulation, held: int) -> Simulation:
    sim.emit("count_changed", {"count": "tide", "to": held, "tag": "set by the test"})
    return sim


def bonus(sim: Simulation) -> int:
    return dict(own.attack_bonuses(sim.state, DATA, "attack")).get("A Tide That Moves", 0)


def test_tide_rule(force: Any) -> None:
    force(HIT)
    sim = facing("recall_the_tide", "water_lash", foes=TWO)
    assert water(sim) == 3 and bonus(sim) == 0
    armed(sim, "heavy")
    whole = _blow_percent(sim, the(sim).foes[0])
    done = attack(sim, "water_lash")
    assert water(sim) == 2 and "Gathered water: 2 of 3" in ledger_lines(done["events"], DATA)
    assert own.chips(sim.state, DATA)[-2:] == ["Gathered water 2 of 3", "Water around the foes 1"]
    assert bonus(sim) == 3
    pour(sim, 0)
    assert bonus(sim) == 9
    the(sim).foes[0].conditions.clear()  # Water Lash knocked it over.
    armed(sim, "heavy")
    assert _blow_percent(sim, the(sim).foes[0]) == whole + 6  # Each held is 2 off a blow.
    move(armed(sim), move="guard")
    assert water(sim) == 1


def test_only_a_clean_water_hit_sends_water_out(force: Any) -> None:
    force(HIT)
    sim = facing("recall_the_tide", "water_lash")
    attack(sim)  # A plain attack is no Water hit.
    assert water(sim) == 3
    move(armed(sim, "guard"), move="attack", target="f1", skill="water_lash")  # A guard took it.
    assert water(sim) == 3
    force(MISS)
    attack(sim, "water_lash")
    assert water(sim) == 3
    pour(sim, 1)
    attack(sim)  # Neither a clean Water hit nor a guard: it stays where it is.
    assert water(sim) == 1


def test_tide_skills(force: Any) -> None:
    force(HIT)
    sim = facing("recall_the_tide", "floodmark")
    why = no(sim, "fight_move", move="guard", stat="resolve", skill="recall_the_tide")
    assert why == "all your water is with you already"
    done = attack(sim, "floodmark")
    assert struck(done) == 4 and water(sim) == 0  # 1 hit, and 3 more.
    sim.state.wounds = 60
    done = move(armed(sim), move="guard", skill="recall_the_tide")
    healed = [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]
    assert water(sim) == 3 and healed == [-(-sim.state.max_hp * 12 // 100)]
    assert done["result"]["summary"].count(f"heals {healed[0]} HP") == 1
    pour(sim, 2)
    sim.state.wounds = 60
    done = move(armed(sim), move="guard", skill="recall_the_tide")
    assert [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"] == [
        -(-sim.state.max_hp * 4 // 100)
    ]


def test_the_flood_spends_what_the_foe_needs_and_sends_out_the_rest(force: Any) -> None:
    force(HIT)
    sim = facing("recall_the_tide", "floodmark", foes=TWO, hits=2)
    done = attack(sim, "floodmark")
    assert struck(done) == 2 and water(sim) == 0
    assert "The rest of the water goes out with it." in done["result"]["summary"]
    sim = facing("recall_the_tide", "floodmark")
    move(armed(sim, "guard"), move="attack", target="f1", skill="floodmark")
    assert water(sim) == 3  # A guard took the hit: nothing is spent, nothing goes out.
    pour(sim, 0)
    assert struck(attack(sim, "floodmark")) == 1  # With none held it is a plain Bolt.


def test_the_tide_with_the_stances(force: Any) -> None:
    """Low Water gathers on top of the path; High Water spends 1, and the Water hit sends 1 more."""
    force(HIT)
    sim = pour(facing("turn_the_tide", "water_lash", foes=TWO), 0)
    move(armed(sim), move="guard", skill="turn_the_tide")
    assert water(sim) == 2  # 1 by Low Water and 1 by the guard.
    attack(sim, "water_lash")
    assert water(sim) == 2  # It gathers what the hit sends out.
    move(armed(sim), move="guard", skill="turn_the_tide")
    assert water(sim) == 3
    done = attack(sim, "water_lash")
    assert struck(done) == 2 and water(sim) == 1


def test_a_tide_not_carried_leaves_the_older_skills_as_they_were(force: Any) -> None:
    force(HIT)
    sim = facing("slip_away", "stoop", "floodmark")
    assert "tide" not in own.running(sim.state, DATA) and water(sim) == 0
    pour(sim, 2)
    assert struck(attack(sim, "floodmark")) == 3 and water(sim) == 0
    assert bonus(sim) == 0
    move(armed(sim), move="guard")
    assert water(sim) == 0


def test_the_worst_case_all_the_water_out_and_every_blow_lands(force: Any) -> None:
    force(HIT)
    sim = facing("recall_the_tide", "floodmark", foes=TWO)
    attack(sim, "floodmark")
    force(MISS)
    for _ in range(2):
        assert damage(attack(armed(sim), "floodmark")["events"]) > 0 and water(sim) == 0
