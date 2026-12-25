"""Wind's second path, and what it does with momentum (docs/specs/affinity-own.md J4; MP3.S2, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import apply_condition
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
PAIR = ("wind_catch", "wind_drop")


def held(sim: Simulation) -> list[str]:
    return [c for c in the(sim).own_words.get("caught", "").split(",") if c]


def mark(sim: Simulation, foe: int = 0, **conditions: int) -> None:
    for condition, turns in conditions.items():
        apply_condition(sim, the(sim).foes[foe], condition, turns)


def carrying(*conditions: str, **more: Any) -> Simulation:
    sim = facing(*PAIR, **more)
    sim.emit("own_changed", {"key": "caught", "to": ",".join(conditions)})
    return sim


def drop(sim: Simulation, **more: Any) -> dict[str, Any]:
    return move(armed(sim), **{"move": "attack", "target": "f1", "skill": "wind_drop", **more})


def test_carried_marks_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*PAIR, foes=TWO)
    mark(sim, burning=1, prone=2)
    done = attack(sim)  # Burning runs out at this exchange's end, prone does not yet.
    assert held(sim) == ["burning"] and "On the Wind: burning" in ledger_lines(done["events"], DATA)
    assert "On the Wind: burning" in own.chips(sim.state, DATA)
    mark(sim, burning=1)
    attack(sim)
    assert held(sim) == ["burning", "prone"]  # Each once.
    mark(sim, foe=1, cursed=3)
    the(sim).foes[1].hits_left = 1
    move(armed(sim), move="attack", target="f2")  # One that falls leaves what it had.
    assert held(sim) == ["burning", "prone", "cursed"]


def test_away_is_never_caught(force: Any) -> None:
    force(HIT)
    sim = facing(*PAIR, foes=TWO)
    mark(sim, foe=1, away=1)
    attack(sim)
    assert held(sim) == []
    sim = facing(*PAIR, foes=TWO)
    mark(sim, foe=1, away=2)
    move(armed(sim), move="flee", skill="wind_catch")
    assert the(sim).foes[1].away and "away" not in held(sim)


def test_carried_marks_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*PAIR, foes=TWO)
    why = no(sim, "fight_move", move="attack", target="f1", stat="agility", skill="wind_drop")
    assert why == "the wind carries nothing to set down"
    mark(sim, burning=3, held=3)
    mark(sim, foe=1, cursed=4, burning=2)
    done = move(armed(sim), move="flee", skill="wind_catch")
    assert damage(done["events"]) == 0 and all(f.conditions == {} for f in the(sim).foes)
    assert sorted(held(sim)) == ["burning", "cursed", "held"]
    done = drop(sim)  # 1 hit, 1 more; f1 was held a moment ago, so that one can't land.
    assert struck(done) == 3 and held(sim) == []  # Burning costs the third at the end.
    assert the(sim).foes[0].conditions == {"cursed": 1, "burning": 1} and the(sim).foes[1].conditions == {}


def test_what_is_set_down_and_when_it_is_kept(force: Any) -> None:
    force(HIT)
    sim = carrying("cursed", foes=TWO)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="wind_drop")
    assert struck(done) == 0 and the(sim).foes[0].conditions == {"cursed": 1}  # A guard took the hit.
    sim = carrying("cursed", foes=TWO, hits=2)
    drop(sim)
    assert held(sim) == ["cursed"] and the(sim).foes[1].conditions == {}  # It fell: they stay with you.
    force(MISS)
    sim = carrying("cursed", foes=TWO)
    drop(sim)
    assert held(sim) == ["cursed"] and the(sim).foes[0].conditions == {}


def test_a_step_then_a_drop_uses_what_the_first_move_caught(force: Any) -> None:
    force(HIT)
    sim = facing(*PAIR, "in_and_out", foes=TWO)
    mark(sim, cursed=1)
    move(armed(sim), move="flee", skill="in_and_out")
    assert held(sim) == []  # The turn is not over: nothing has come off yet.
    attack(sim)
    assert held(sim) == ["cursed"]


def test_wind_paths_meet(force: Any) -> None:
    force(HIT)

    def going(speed: int, hits: int = 9) -> Simulation:
        sim = facing("stoop", *PAIR, foes=(*TWO, HOUND), speed=speed, hits=hits)
        sim.emit("own_changed", {"key": "caught", "to": "cursed,prone"})
        return sim

    def marked(sim: Simulation) -> list[list[str]]:
        return [sorted(f.conditions) for f in the(sim).foes]

    sim = going(2)
    drop(sim)
    assert marked(sim) == [["cursed", "prone"], [], []]
    sim = going(3)
    drop(sim)
    assert marked(sim) == [["cursed", "prone"]] * 3 and held(sim) == []
    sim = going(3, hits=2)  # Its target falls: the others get them all the same, and none are held.
    done = drop(sim)
    landed = {e["foe"] for e in of(done["events"], "condition_applied")}
    assert landed == {"f2", "f3"} and held(sim) == []


def test_no_foe_is_locked(force: Any) -> None:
    """Put on at exchange N by anything, a stop comes from a path again at N + 4 at the soonest."""
    force(HIT)
    sim = facing(*PAIR, foes=TWO)
    mark(sim, held=1)
    begun = the(sim).exchange
    landed = []
    for _ in range(5):
        sim.emit("own_changed", {"key": "caught", "to": "frightened"})
        the(sim).foes[0].hits_left = 9
        turn = the(sim).exchange
        done = drop(sim)
        if of(done["events"], "condition_applied"):
            landed.append(turn - begun)
        else:
            assert "can't be stopped again so soon" in done["result"]["summary"]
    assert landed == [4]
