"""Spirit's two paths: spirits that ask, and out of your body (docs/specs/affinity-own.md J4; MP3.S10)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import spirit
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
WISHES = ("spirit_circle", "grant_every_wish")
BODY = ("leave_your_body", "snap_back")


def play(sim: Simulation, how: str, skill: str | None = None, intent: str = "strike") -> dict[str, Any]:
    sim.state.wounds = 30  # Room for every heal, and no blow brings the character down.
    aim = {"target": "f1"} if how == "attack" else {}
    return move(armed(sim, intent), move=how, **aim, **({"skill": skill} if skill else {}))


def asks(sim: Simulation) -> str | None:
    return the(sim).own_words.get("asks")


def asking(sim: Simulation, who: str) -> Simulation:
    sim.emit("own_changed", {"key": "asks", "to": who})
    return sim


def out(sim: Simulation) -> int | None:
    return the(sim).own.get("out")


def healed(done: dict[str, Any]) -> list[int]:
    return [e["amount"] for e in of(done["events"], "effect_applied") if e["kind"] == "heal"]


def part(sim: Simulation, percent: int) -> int:
    return -(-sim.state.max_hp * percent // 100)


# Spirits that ask -------------------------------------------------------------------------------------------


def test_wishes_rule(force: Any) -> None:
    force(MISS)
    sim = facing(*WISHES, hits=30)
    done = play(sim, "guard", "spirit_circle")
    assert asks(sim) == "soldier" and struck(done) == 0  # It asks from the next turn.
    assert "The Soldier asks next: attack" in ledger_lines(done["events"], DATA)
    assert "The Soldier asks: attack" in own.chips(sim.state, DATA)
    play(sim, "guard")
    assert asks(sim) == "soldier"  # It waits.
    done = play(sim, "attack")  # Hit or miss.
    assert struck(done) == 1 and "from The Soldier" in done["result"]["summary"] and asks(sim) == "aunt"
    plain = play(facing("y_ghost_touch", hits=30), "guard")["result"]["block_percent"]
    done = play(sim, "guard")
    assert done["result"]["block_percent"] == plain + 20 and asks(sim) == "midwife"
    assert "The Aunt blocks too: 20 percent more." in done["result"]["summary"]
    done = play(sim, "guard")  # A turn with no skill.
    assert healed(done) == [part(sim, 5)] and asks(sim) == "soldier"
    assert "The Midwife heals" in done["result"]["summary"]


def test_only_the_spirit_who_asks_is_granted(force: Any) -> None:
    force(HIT)
    for who, how, skill in (
        ("soldier", "guard", None),
        ("aunt", "attack", None),
        ("midwife", "attack", "y_ghost_touch"),
        ("midwife", "guard", "y_lend_a_spirit"),
    ):
        sim = asking(facing(*WISHES, "y_ghost_touch", "y_lend_a_spirit", hits=30), who)
        done = play(sim, how, skill)
        assert asks(sim) == who and healed(done) == [] and struck(done) == (how == "attack"), who
    sim = asking(facing(*WISHES, hits=30), "midwife")
    assert healed(play(sim, "attack")) == [part(sim, 5)]  # A plain attack is no skill.


def test_a_first_moves_skill_is_a_skill_for_the_midwife(force: Any) -> None:
    force(HIT)
    sim = asking(facing(*WISHES, "in_and_out", hits=30), "midwife")
    play(sim, "flee", "in_and_out")
    assert healed(play(sim, "attack")) == [] and asks(sim) == "midwife"


def test_a_guard_before_an_attack_is_an_attack(force: Any) -> None:
    """A turn with an attack in it is one: the Aunt goes on waiting, and the Soldier is granted."""
    force(HIT)
    for who, granted in (("aunt", False), ("soldier", True)):
        sim = asking(facing(*WISHES, "in_and_out", hits=30), who)
        play(sim, "attack")
        asking(sim, who)
        play(sim, "flee", "in_and_out")
        play(sim, "attack")
        assert (asks(sim) != who) == granted


def test_wishes_skills(force: Any) -> None:
    force(MISS)
    sim = facing(*WISHES, hits=30)
    done = play(sim, "guard", "grant_every_wish")  # With no spirits it is a plain guard.
    assert struck(done) == 0 and healed(done) == [] and asks(sim) is None
    sim = asking(facing(*WISHES, hits=30), "midwife")
    assert "stand with you already" in no(
        sim, "fight_move", move="guard", stat="resolve", skill="spirit_circle"
    )
    done = play(sim, "guard", "grant_every_wish")
    assert struck(done) == 1 and healed(done) == [part(sim, 5)]
    assert "The Aunt blocks too" in done["result"]["summary"]
    assert asks(sim) == "midwife" and sim.state.cooldowns["grant_every_wish"] == 4


def test_the_last_foe_falling_to_the_soldier_wins_in_that_exchange(force: Any) -> None:
    force(MISS)
    sim = asking(facing(*WISHES, hits=1), "soldier")
    done = play(sim, "attack")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


# Out of your body -------------------------------------------------------------------------------------------


def test_out_of_body_rule(force: Any) -> None:
    force(HIT)
    sim = facing(*BODY, "y_banish", hits=30)
    assert struck(play(sim, "attack", "y_banish", "guard")) == 0  # A guard takes a Bolt's one hit.
    done = play(sim, "guard", "leave_your_body")
    assert out(sim) == 0 and "You are out of your body" in ledger_lines(done["events"], DATA)
    assert "Out of Your Body" in own.chips(sim.state, DATA)
    done = play(sim, "attack", "y_banish", "guard")
    assert struck(done) == 2 and "Out of Your Body: 1 hit more." in done["result"]["summary"]
    assert struck(play(sim, "attack")) == 2 and out(sim) == 2  # A plain attack too.
    force(COST)
    assert struck(play(sim, "attack")) == 1  # No clean hit.
    done = play(sim, "guard")
    assert out(sim) is None and "calls you back" in done["result"]["summary"]
    force(HIT)
    assert struck(play(sim, "attack")) == 1


def test_out_of_body_skills(force: Any) -> None:
    force(MISS)
    sim = facing(*BODY, hits=30)
    assert "in your body" in no(sim, "fight_move", move="guard", stat="resolve", skill="snap_back")
    play(sim, "guard", "leave_your_body")
    assert "out of your body already" in no(
        sim, "fight_move", move="guard", stat="resolve", skill="leave_your_body"
    )
    for _ in range(2):
        play(sim, "attack")
    done = play(sim, "guard", "snap_back", "heavy")
    assert healed(done) == [part(sim, 6)] and out(sim) is None and done["result"]["damage"] == 0
    assert sim.state.cooldowns["snap_back"] == 3
    play(sim, "guard", "leave_your_body")
    for _ in range(6):
        play(sim, "attack")
    assert healed(play(sim, "guard", "snap_back")) == [part(sim, 12)]  # 4 turns at most.


# Both -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("together", [True, False])
def test_spirit_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch, together: bool) -> None:
    force(HIT)
    if not together:
        monkeypatch.setattr(spirit, "met", lambda state, data, affinity: False)
    sim = facing(*WISHES, *BODY, "y_ghost_touch", hits=60)
    play(sim, "guard", "leave_your_body")
    asking(sim, "aunt")
    done = play(sim, "attack", "y_ghost_touch")
    assert done["result"]["block_percent"] == (20 if together else 0)
    assert asks(sim) == ("midwife" if together else "aunt")
    asking(sim, "midwife")
    done = play(sim, "attack", "y_ghost_touch")
    assert healed(done) == ([part(sim, 5)] if together else [])
    play(sim, "guard", "snap_back")
    asking(sim, "aunt")
    play(sim, "attack")  # In the body the Aunt wants a guard again.
    assert asks(sim) == "aunt"


def test_spirit_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("y_ghost_touch", "y_lend_a_spirit", foes=(BRUTE, *TWO), hits=9)
    play(sim, "attack", "y_ghost_touch")
    play(sim, "guard", "y_lend_a_spirit")
    assert the(sim).own == {} and the(sim).own_words == {} and all(not f.own for f in the(sim).foes)
