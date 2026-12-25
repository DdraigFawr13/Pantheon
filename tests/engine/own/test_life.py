"""Life's two paths: a heartbeat, and life that spills over (docs/specs/affinity-own.md J4; MP3.S6, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.own import life
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import the
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
BEAT = ("steady_heartbeat", "surging_heartbeat")
OVER = ("fill_to_the_brim", "spill_over")


def play(sim: Simulation, how: str, skill: str | None = None, wounds: int = 60) -> dict[str, Any]:
    """A turn in which no blow comes, by a character with these wounds."""
    sim.state.wounds = wounds
    aim = {"target": "f1"} if how in ("attack", "cast") else {}
    return move(armed(sim, "guard"), move=how, **aim, **({"skill": skill} if skill else {}))


def hit(sim: Simulation, skill: str | None = None, wounds: int = 60) -> dict[str, Any]:
    """An attack on a foe that is held off from striking, and that does not guard."""
    sim.state.wounds = wounds
    armed(sim)
    sim.emit("condition_applied", {"foe": "f1", "name": "Brute", "condition": "frightened", "exchanges": 2})
    return move(sim, move="attack", target="f1", **({"skill": skill} if skill else {}))


def held(sim: Simulation, count: str) -> int:
    return the(sim).counts.get(count, 0)


def holding(sim: Simulation, count: str, n: int) -> Simulation:
    sim.emit("count_changed", {"count": count, "to": n, "tag": "set by the test"})
    return sim


def healed(done: dict[str, Any]) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# A heartbeat ------------------------------------------------------------------------------------------------


def test_beat_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*BEAT, "slip_away", hits=30)
    done = play(sim, "guard")
    assert held(sim, "beat") == 0 and healed(done) == []  # The first turn only sets the kind.
    assert own.chips(sim.state, DATA)[-1] == "Last turn: a guard"
    done = hit(sim)
    assert held(sim, "beat") == 1 and healed(done) == [part(sim, 3)]
    assert "Heartbeats: 1 of 3" in ledger_lines(done["events"], DATA)
    play(sim, "flee", "slip_away")  # Neither.
    assert held(sim, "beat") == 2
    play(sim, "guard")
    done = hit(sim)
    assert held(sim, "beat") == 3 and healed(done) == [part(sim, 3)]  # At its most a beat heals still.
    force(MISS)
    done = hit(sim)  # The same twice, hit or miss.
    assert held(sim, "beat") == 0 and healed(done) == []
    assert "The same again breaks the beat. Heartbeats: 0 of 3" in ledger_lines(done["events"], DATA)
    play(sim, "guard")
    assert held(sim, "beat") == 1


def test_beat_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*BEAT, hits=30)
    play(sim, "guard")
    play(sim, "guard", "steady_heartbeat")  # A guard after a guard, and it keeps the beat.
    assert held(sim, "beat") == 1 and own.chips(sim.state, DATA)[-1] == "Last turn: Steady Heartbeat"
    play(sim, "guard")
    assert held(sim, "beat") == 2
    play(sim, "guard", "steady_heartbeat")
    play(sim, "guard", "steady_heartbeat")
    assert held(sim, "beat") == 0  # Twice running.
    holding(sim, "beat", 3)
    done = hit(sim, "surging_heartbeat")
    assert struck(done) == 4 and healed(done) == [part(sim, 9), part(sim, 3)]
    assert held(sim, "beat") == 1  # All three spent, and this turn kept the beat.


def test_surging_heartbeat_spends_what_the_foe_needs(force: Any) -> None:
    force(HIT)
    sim = holding(facing(*BEAT, hits=2), "beat", 3)
    done = hit(sim, "surging_heartbeat")
    spent = [e["to"] for e in of(done["events"], "count_changed")]
    assert struck(done) == 2 and spent[0] == 2 and healed(done)[0] == part(sim, 3)
    sim = holding(facing(*BEAT), "beat", 2)
    force(MISS)
    play(sim, "guard")
    hit(sim, "surging_heartbeat")
    assert held(sim, "beat") == 3  # A miss spends nothing, and the turn differs all the same.


# Life that spills over --------------------------------------------------------------------------------------


def test_overflow_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*OVER, "laying_on", "give_and_take", hits=30)
    before = _blow_percent(armed(sim), the(sim).foes[0])
    play(sim, "guard", "fill_to_the_brim", wounds=60)
    assert held(sim, "overflow") == 0  # It healed no more than was missing.
    done = play(sim, "guard", "fill_to_the_brim", wounds=1)
    assert held(sim, "overflow") == 1 and healed(done) == [1]
    assert "Life past full: 1 of 3" in ledger_lines(done["events"], DATA)
    done = play(sim, "cast", "laying_on", wounds=0)  # A Mend with nothing to mend is not refused.
    assert held(sim, "overflow") == 2 and "gives nothing" not in done["result"]["summary"]
    hit(sim, "give_and_take", wounds=0)
    assert held(sim, "overflow") == 3
    play(sim, "guard", "fill_to_the_brim", wounds=0)
    assert held(sim, "overflow") == 3
    assert _blow_percent(armed(sim), the(sim).foes[0]) == before - 15
    play(sim, "guard", wounds=0)
    assert held(sim, "overflow") == 3  # Nothing healed, nothing lost.


def test_a_mend_at_full_health_is_refused_without_the_path() -> None:
    sim = facing("laying_on")
    assert "nothing to mend" in no(
        sim, "fight_move", move="cast", stat="resolve", target="f1", skill="laying_on"
    )


def test_overflow_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*OVER, hits=30)
    done = play(sim, "guard", "fill_to_the_brim")
    assert healed(done) == [part(sim, 8)]
    holding(sim, "overflow", 2)
    done = hit(sim, "spill_over")
    assert struck(done) == 3 and held(sim, "overflow") == 0
    assert struck(hit(sim, "spill_over")) == 1  # A plain Bolt.
    holding(sim, "overflow", 2)
    force(MISS)
    hit(sim, "spill_over")
    assert held(sim, "overflow") == 2


def test_spill_over_spends_all_whatever_the_foe_needs(force: Any) -> None:
    force(HIT)
    sim = holding(facing(*OVER, hits=2), "overflow", 3)
    done = hit(sim, "spill_over")
    assert struck(done) == 2 and "Spill Over: 1 hit more." in done["result"]["summary"]
    assert [e["to"] for e in of(done["events"], "count_changed")] == [0]


def test_another_paths_healing_skill_spills_too(force: Any) -> None:
    force(HIT)
    sim = facing(*OVER, "plant_a_seed", "harvest_growth")
    sim.emit("count_changed", {"count": "seed", "to": 2, "tag": "set by the test"})
    hit(sim, "harvest_growth", wounds=0)
    assert held(sim, "overflow") == 1


def test_a_stance_that_lets_nothing_heal_lets_nothing_spill(force: Any) -> None:
    force(HIT)
    sim = facing(*OVER, "hold_your_breath")
    play(sim, "guard", "hold_your_breath")
    for wounds in (0, 60):
        play(sim, "guard", "fill_to_the_brim", wounds=wounds)
        assert held(sim, "overflow") == 0


# Both -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("together", "wounds", "over"), [(True, 0, 1), (True, 60, 0), (False, 0, 0)])
def test_life_paths_meet(
    force: Any, monkeypatch: pytest.MonkeyPatch, together: bool, wounds: int, over: int
) -> None:
    force(HIT)
    sim = facing(*BEAT, *OVER, hits=30)
    if not together:
        monkeypatch.setattr(life, "met", lambda state, data, affinity: False)
    play(sim, "guard", wounds=wounds)
    assert held(sim, "overflow") == 0  # No beat yet to keep.
    hit(sim, wounds=wounds)
    assert (held(sim, "beat"), held(sim, "overflow")) == (1, over)
    hit(sim, wounds=wounds)
    assert (held(sim, "beat"), held(sim, "overflow")) == (0, over)


def test_a_beat_kept_adds_none_while_nothing_can_heal(force: Any) -> None:
    force(HIT)
    sim = facing(*BEAT, *OVER, "hold_your_breath", hits=30)
    play(sim, "guard", "hold_your_breath", wounds=0)
    hit(sim, wounds=0)
    assert (held(sim, "beat"), held(sim, "overflow")) == (1, 0)


def test_a_beat_and_a_fill_in_one_turn_add_two(force: Any) -> None:
    force(HIT)
    sim = facing(*BEAT, *OVER, hits=30)
    hit(sim)
    play(sim, "guard", "fill_to_the_brim", wounds=0)
    assert held(sim, "overflow") == 2


def test_life_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("lifesear", "hearthward")
    play(sim, "guard", "hearthward", wounds=0)
    hit(sim, "lifesear", wounds=0)
    assert the(sim).own == {} and the(sim).own_words == {} and the(sim).counts == {}
