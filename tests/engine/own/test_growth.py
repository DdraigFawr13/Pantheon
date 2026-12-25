"""Growth's two paths: a seed that doubles, and a vine that feeds (docs/specs/affinity-own.md J4; MP3.S4,
D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.own import growth, parts
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine import test_own
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, force, move, of
from tests.engine.test_own import facing, struck
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
SEED = ("plant_a_seed", "harvest_growth")
VINE = ("feeding_vine", "strangle")


def attack(sim: Simulation, skill: str | None = None) -> dict[str, Any]:
    """An attack by a character who has lost 40 HP and no more, so that every heal has room."""
    sim.state.wounds = 40
    return test_own.attack(sim, skill)


def seed(sim: Simulation) -> int:
    return the(sim).counts.get("seed", 0)


def sown(sim: Simulation, size: int) -> Simulation:
    sim.emit("count_changed", {"count": "seed", "to": size, "tag": "set by the test"})
    return sim


def vines(sim: Simulation) -> list[int | None]:
    return [f.own.get("vine") for f in the(sim).foes]


def vined(sim: Simulation, strength: int, foe: str = "f1") -> Simulation:
    sim.emit("own_changed", {"key": "vine", "to": strength, "foe": foe})
    return sim


def healed(done: dict[str, Any]) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# A seed that doubles ----------------------------------------------------------------------------------------


def test_seed_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*SEED, "barkskin", "water_lash", hits=20)
    move(armed(sim), move="guard", skill="barkskin")
    assert seed(sim) == 0  # Nothing is planted yet.
    done = attack(sim, "plant_a_seed")
    assert seed(sim) == 1 and "Seed growth: 1 of 8" in ledger_lines(done["events"], DATA)
    attack(sim)  # Any other turn, it waits.
    attack(sim, "water_lash")
    move(armed(sim), move="guard")
    assert seed(sim) == 1
    move(armed(sim), move="guard", skill="barkskin")
    assert seed(sim) == 2
    force(MISS)
    attack(sim, "plant_a_seed")  # Used again it doubles it, and a miss does too.
    assert seed(sim) == 4
    force(HIT)
    attack(sim, "plant_a_seed")
    attack(sim, "plant_a_seed")
    assert seed(sim) == 8  # The most.


def test_a_miss_or_a_guard_plants_nothing(force: Any) -> None:
    force(MISS)
    sim = facing(*SEED)
    attack(sim, "plant_a_seed")
    assert seed(sim) == 0
    force(HIT)
    move(armed(sim, "guard"), move="attack", target="f1", skill="plant_a_seed")
    assert seed(sim) == 0


def test_the_seed_doubles_once_in_a_turn_of_two_moves(force: Any) -> None:
    force(HIT)
    sim = sown(facing(*SEED, "in_and_out", "thorn_spray"), 1)
    move(armed(sim), move="flee", skill="in_and_out")
    attack(sim, "thorn_spray")
    assert seed(sim) == 2
    sim.state.cooldowns.clear()
    move(armed(sim), move="flee", skill="in_and_out")
    # No canon Growth skill gives a second move, so the first is told of one here.
    growth.RULES["seed"].between(sim, own.running(sim.state, DATA)["seed"], parts.Found(used=["barkskin"]))
    attack(sim)
    assert seed(sim) == 4


@pytest.mark.parametrize(("size", "hits"), [(1, 1), (2, 2), (4, 3), (8, 4)])
def test_seed_skills(force: Any, size: int, hits: int) -> None:
    """Harvest Growth: 1 hit more for every 2, 3 at most, and healing for each, whatever the foe needed."""
    force(HIT)
    sim = sown(facing(*SEED), size)
    done = attack(sim, "harvest_growth")
    assert struck(done) == hits and seed(sim) == 0 and healed(done) == [part(sim, 3 * size)]


def test_a_harvest_that_does_nothing_takes_nothing(force: Any) -> None:
    sim = sown(facing(*SEED), 4)
    force(MISS)
    attack(sim, "harvest_growth")
    assert seed(sim) == 4  # It isn't lost, and Harvest Growth doesn't double it.
    force(HIT)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="harvest_growth")
    assert seed(sim) == 4 and struck(done) == 0 and healed(done) == []
    sown(sim, 0)
    assert struck(attack(sim, "harvest_growth")) == 1  # A plain Bolt.


# A vine that feeds ------------------------------------------------------------------------------------------


def test_vine_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*VINE, foes=TWO)
    armed(sim, "heavy")
    before = [_blow_percent(sim, f) for f in the(sim).foes]
    done = attack(sim, "feeding_vine")
    assert vines(sim) == [1, None] and healed(done) == [part(sim, 3)]
    assert "The vine on Brute: 1 of 3" in ledger_lines(done["events"], DATA)
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"your vine": 1}
    armed(sim, "heavy")
    after = [_blow_percent(sim, f) for f in the(sim).foes]
    assert after == [max(0, before[0] - 20), before[1]]
    for strength in (2, 3, 3):
        attack(sim)  # Whatever you do, it feeds.
        assert vines(sim) == [strength, None]
    the(sim).foes[0].hits_left = 1
    attack(sim)
    assert vines(sim) == [None, 3]  # It moved on with its strength, and is at its most.


def test_a_vine_whose_foe_falls_after_the_turn_moves_on(force: Any) -> None:
    """Bleeding fells it once the paths have had their end of the turn."""
    force(HIT)
    sim = vined(facing(*VINE, foes=TWO, hits=1), 1)
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "bleeding", "exchanges": 1})
    move(armed(sim), move="guard")
    assert the(sim).foes[0].hits_left == 0 and vines(sim) == [None, 2]


def test_vine_skills(force: Any) -> None:
    force(HIT)
    sim = vined(facing(*VINE, foes=TWO), 2)
    done = attack(sim, "strangle")
    assert struck(done) == 3 and "Strangle: 2 hits more." in done["result"]["summary"]
    assert vines(sim) == [1, None]  # All its strength went, and it grew by 1 again.
    vined(sim, 3)
    done = move(armed(sim), move="attack", target="f2", skill="strangle")
    assert struck(done, "f2") == 1 and vines(sim) == [3, None]  # A plain Bolt on any other foe.
    move(armed(sim, "guard"), move="attack", target="f1", skill="strangle")
    assert vines(sim) == [3, None]  # A guard took the hit.
    attack(sim, "feeding_vine")
    assert vines(sim) == [3, None]  # On its own foe it stays as strong.
    the(sim).foes[1].hits_left = 9
    move(armed(sim), move="attack", target="f2", skill="feeding_vine")
    assert vines(sim) == [None, 1]  # Moved here at 0, and it fed.


def test_strangle_takes_only_what_the_foe_needs_and_a_vine_set_on_a_fallen_foe_moves_on(force: Any) -> None:
    force(HIT)
    sim = vined(facing(*VINE, foes=TWO, hits=2), 3)
    done = attack(sim, "strangle")
    assert struck(done) == 2 and "Strangle: 1 hit more." in done["result"]["summary"]
    assert vines(sim) == [None, 1]
    sim = facing(*VINE, foes=TWO, hits=1)
    attack(sim, "feeding_vine")
    assert vines(sim) == [None, 1]


def test_the_last_foe_falling_ends_the_fight_with_the_vine_on_it(force: Any) -> None:
    force(HIT)
    sim = vined(facing(*VINE, hits=1), 3)
    done = attack(sim, "strangle")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


# Both -------------------------------------------------------------------------------------------------------


def test_growth_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    sim = vined(sown(facing(*SEED, *VINE, foes=(*TWO, HOUND)), 1), 0)
    attack(sim)
    assert seed(sim) == 2  # A plain attack, and the vine doubles it.
    attack(sim, "feeding_vine")
    assert seed(sim) == 4  # Once a turn, whatever doubles it.
    sown(sim, 0)
    attack(sim, "plant_a_seed")
    assert seed(sim) == 1  # Not in the turn it was planted.
    monkeypatch.setattr(growth, "met", lambda state, data, affinity: False)
    attack(sim)
    assert seed(sim) == 1
    monkeypatch.undo()
    the(sim).foes[0].own.clear()
    attack(sim)
    assert seed(sim) == 1  # No vine, nothing to feed on.


def test_growth_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("thorn_spray", "barkskin")
    attack(sim, "thorn_spray")
    assert seed(sim) == 0 and the(sim).own == {} and vines(sim) == [None]
