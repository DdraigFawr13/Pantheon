"""Blood's two paths: a debt, and on the edge (docs/specs/affinity-own.md J4; MP3.S8, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import blood
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import the
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
DEBT = ("blood_debt", "collect_debt")
EDGE = ("cut_deep", "hold_the_edge")


def at(sim: Simulation, percent: int) -> int:
    """Put the character at this share of HP, rounded up. Returns the HP."""
    hp = -(-sim.state.max_hp * percent // 100)
    sim.state.wounds = sim.state.max_hp - hp
    return hp


def play(sim: Simulation, how: str, skill: str | None = None, intent: str = "guard") -> dict[str, Any]:
    """A turn in which no blow comes, unless another intent is asked for."""
    aim = {"target": "f1"} if how == "attack" else {}
    return move(armed(sim, intent), move=how, **aim, **({"skill": skill} if skill else {}))


def owed(sim: Simulation) -> int:
    return the(sim).own.get("debt", 0)


def bleed(sim: Simulation) -> None:
    where = {"foe": "f1", "name": "Brute", "condition": "bleeding", "exchanges": 2}
    sim.emit("condition_applied", where)


def changed(done: dict[str, Any], kind: str) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == kind]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


def bonus(sim: Simulation) -> dict[str, int]:
    return dict(own.attack_bonuses(sim.state, DATA, "attack"))


# A debt -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bleeding", [True, False])
def test_debt_rule(force: Any, bleeding: bool) -> None:
    force(HIT)
    sim = facing(*DEBT, hits=30)
    at(sim, 80)
    done = play(sim, "guard", "blood_debt")
    price = part(sim, 8)
    assert changed(done, "damage") == [price] and owed(sim) == price
    assert f"Owed: {price} HP" in own.chips(sim.state, DATA)
    assert f"Owed: {price} HP" in ledger_lines(done["events"], DATA)
    assert f"Blood Debt costs the character {price} HP." in done["result"]["summary"]
    play(sim, "attack")
    assert owed(sim) == price  # Only Collect Debt collects.
    if bleeding:
        bleed(sim)
    done = play(sim, "attack", "collect_debt")
    assert changed(done, "heal") == [price if bleeding else -(-price // 2)] and owed(sim) == 0
    said = "The debt is paid in full." if bleeding else "Half the debt is paid, and the rest is lost."
    assert said in done["result"]["summary"]


def test_half_of_an_odd_debt_is_rounded_up(force: Any) -> None:
    force(HIT)
    sim = facing(*DEBT, hits=30)
    at(sim, 50)
    sim.emit("own_changed", {"key": "debt", "to": 5})
    assert changed(play(sim, "attack", "collect_debt"), "heal") == [3]


def test_debt_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*DEBT, hits=30)
    assert "owed nothing" in no(
        sim, "fight_move", move="attack", stat="vigor", target="f1", skill="collect_debt"
    )
    sim.state.wounds = sim.state.max_hp - 1
    assert "no health left" in no(sim, "fight_move", move="guard", stat="vigor", skill="blood_debt")
    sim.state.wounds = sim.state.max_hp - 3
    done = play(sim, "guard", "blood_debt")
    assert changed(done, "damage") == [2] and owed(sim) == 2 and sim.state.hp == 1  # Never the last of it.
    (rage,) = (e for e in the(sim).self_effects if e.kind == "bonus")
    assert rage.params["amount"] == 20 and rage.left == 2  # 3 turns, this one's end counted.
    assert sim.state.cooldowns["blood_debt"] == 3
    sim.state.cooldowns.clear()
    at(sim, 80)
    force(MISS)
    play(sim, "guard", "blood_debt")  # A ward works whatever the roll, and debts add up.
    total = 2 + part(sim, 8)
    assert owed(sim) == total
    for outcome in (MISS, COST):
        force(outcome)
        play(sim, "attack", "collect_debt")
        assert owed(sim) == total


# On the edge ------------------------------------------------------------------------------------------------


def test_edge_of_death_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*EDGE, "bloodletting_cut", "hard_gust", hits=60)
    sim.state.wounds = sim.state.max_hp // 2  # Half, or a little over.
    assert (
        bonus(sim) == {} and struck(play(sim, "attack", "bloodletting_cut")) == 2
    )  # The hit, and the bleed.
    the(sim).foes[0].conditions = {}
    sim.state.wounds = sim.state.max_hp // 2 + 1
    assert bonus(sim) == {"On the Edge": 5} and "On the Edge" in own.chips(sim.state, DATA)
    done = play(sim, "attack", "bloodletting_cut")
    assert struck(done) == 3 and "On the Edge: 1 hit more." in done["result"]["summary"]
    the(sim).foes[0].conditions = {}
    assert struck(play(sim, "attack", "hard_gust", "strike")) == 1  # Blood skills only.
    sim.state.wounds = 0
    assert bonus(sim) == {} and "On the Edge" not in own.chips(sim.state, DATA)


def test_cut_deep(force: Any) -> None:
    force(HIT)
    sim = facing(*EDGE, hits=60)
    at(sim, 52)
    done = play(sim, "attack", "cut_deep")
    assert struck(done) == 2 and changed(done, "damage") == [part(sim, 8)]  # Its own price comes after.
    assert struck(play(sim, "attack", "cut_deep")) == 3
    force(MISS)
    assert changed(play(sim, "attack", "cut_deep"), "damage") == []
    sim.state.wounds = sim.state.max_hp - 1
    assert "no health left" in no(
        sim, "fight_move", move="attack", stat="vigor", target="f1", skill="cut_deep"
    )


def test_hold_the_edge(force: Any) -> None:
    force(MISS)
    sim = facing(*EDGE, hits=60, foes=(BRUTE, BRUTE, BRUTE))
    floor = part(sim, 10)
    sim.state.wounds = sim.state.max_hp - floor - 2
    done = play(sim, "guard", "hold_the_edge", "heavy")
    assert sim.state.hp == floor and changed(done, "damage") == [2]
    assert "Hold the Edge" in own.chips(sim.state, DATA) and sim.state.cooldowns["hold_the_edge"] == 3
    done = play(sim, "attack", None, "heavy")  # The second turn.
    assert sim.state.hp == floor and changed(done, "damage") == []
    assert "Hold the Edge" not in own.chips(sim.state, DATA)
    play(sim, "attack", None, "heavy")
    assert sim.state.downed


def test_an_edge_held_under_the_floor_lets_no_blow_cost_anything(force: Any) -> None:
    force(MISS)
    sim = facing(*EDGE, hits=60)
    sim.state.wounds = sim.state.max_hp - 2
    play(sim, "guard", "hold_the_edge", "heavy")
    assert sim.state.hp == 2


# Both -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("together", "percent", "full"), [(True, 40, 1), (True, 80, 0), (False, 40, 0)])
def test_blood_paths_meet(
    force: Any, monkeypatch: pytest.MonkeyPatch, together: bool, percent: int, full: int
) -> None:
    force(HIT)
    if not together:
        monkeypatch.setattr(blood, "met", lambda state, data, affinity: False)
    sim = facing(*DEBT, *EDGE, hits=30)
    at(sim, 80)
    play(sim, "guard", "blood_debt")
    price = owed(sim)
    at(sim, percent)
    done = play(sim, "attack", "collect_debt")
    assert changed(done, "heal") == [price if full else -(-price // 2)]


def test_blood_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("bloodletting_cut", "thick_blood", hits=30)
    at(sim, 30)
    play(sim, "attack", "bloodletting_cut")
    play(sim, "guard", "thick_blood")
    assert bonus(sim) == {} and the(sim).own == {} and the(sim).counts == {}
