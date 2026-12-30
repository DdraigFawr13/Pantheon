"""Mind's two paths: a thought that grows, and a step ahead (docs/specs/affinity-own.md J4; MP3.S7, D-199)."""

from typing import Any

import pytest

from pantheon.engine import combat, own
from pantheon.engine.checks import Outcome
from pantheon.engine.combat import _blow_percent
from pantheon.engine.effects import facts
from pantheon.engine.own import mind
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.engine.own.test_flame import THREE, lost
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import attack, facing, struck
from tests.test_effects import armed

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, COST, MISS = Outcome.SUCCESS, Outcome.SUCCESS_AT_COST, Outcome.FAILURE
GROWS = ("plant_thought", "spread_thought")
AHEAD = ("predict_a_blow", "predict_a_guard")


def thoughts(sim: Simulation) -> list[int]:
    return [f.own.get("thought", 0) for f in the(sim).foes]


def planted(sim: Simulation, *each: int) -> Simulation:
    for foe, n in zip(the(sim).foes, each, strict=False):
        sim.emit("own_changed", {"key": "thought", "to": n or None, "foe": foe.id})
    return sim


def next_is(monkeypatch: pytest.MonkeyPatch, *intents: str) -> None:
    """What each standing foe shows at the end of every exchange, in fight order; the last for the rest."""
    left = list(intents)
    monkeypatch.setattr(
        combat,
        "_next_intent",
        lambda sim, foe, used, lost_partner=False: left.pop(0) if len(left) > 1 else left[0],
    )


def sure(sim: Simulation) -> bool:
    return "A step ahead: your next clean hit does more" in own.chips(sim.state, DATA)


def say(sim: Simulation, what: str = "blow", foe: str | None = None) -> dict[str, Any]:
    """Predict a Blow, or a Guard, with no wait left over."""
    sim.state.cooldowns.clear()
    how = "guard" if what == "blow" else "attack"
    aimed = {"target": foe or "f1"} if foe or how == "attack" else {}
    return move(armed(sim), move=how, skill=f"predict_a_{what}", **aimed)


# A thought --------------------------------------------------------------------------------------------------


def test_thought_rule(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    next_is(monkeypatch, "strike")
    for how in (MISS, COST):
        force(how)
        sim = facing(*GROWS, hits=30)
        attack(sim, "plant_thought")
        assert thoughts(sim) == [0]
    force(HIT)
    done = attack(sim, "plant_thought")
    assert thoughts(sim) == [2] and "A thought is planted in Brute" in ledger_lines(done["events"], DATA)
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"thought, turns left": 2}
    done = attack(sim, "plant_thought")  # It has one already.
    assert thoughts(sim) == [1] and lost(done, "f1") == 0
    done = move(armed(sim), move="guard")  # Two turns later.
    assert lost(done, "f1") == 1 and thoughts(sim) == [0]
    assert "The thought breaks Brute" in done["result"]["summary"]
    assert the(sim).foes[0].conditions["held"] == 1
    assert damage(attack(sim)["events"]) == 0  # It can't strike back.


def test_a_guard_that_takes_the_hit_keeps_the_thought_out(force: Any) -> None:
    force(HIT)
    sim = facing(*GROWS)
    done = move(armed(sim, "guard"), move="attack", target="f1", skill="plant_thought")
    assert struck(done) == 0 and thoughts(sim) == [0]


def test_a_thought_still_costs_a_hit_when_its_foe_cant_be_stopped_again(force: Any) -> None:
    force(HIT)
    sim = planted(facing(*GROWS), 1)
    sim.emit("own_changed", {"key": "stopped", "to": the(sim).exchange, "foe": "f1"})
    done = move(armed(sim), move="guard")
    assert lost(done, "f1") == 1 and "held" not in the(sim).foes[0].conditions


def test_thought_skills(force: Any) -> None:
    force(HIT)
    sim = planted(facing(*GROWS, foes=THREE), 3, 1)
    done = move(armed(sim), move="guard", skill="spread_thought")
    # 3 to 2 and 1 stays 1, the third gets one; then the turn ends.
    assert thoughts(sim) == [1, 0, 2] and [lost(done, f) for f in ("f1", "f2", "f3")] == [0, 1, 0]
    assert "Every thought comes due a turn sooner." in done["result"]["summary"]
    sim = facing(*GROWS, foes=TWO)
    force(MISS)  # A ward's effect comes whatever the roll.
    move(armed(sim), move="guard", skill="spread_thought")
    assert thoughts(sim) == [2, 0]


def test_the_last_foe_falling_to_a_thought_wins_the_fight(force: Any) -> None:
    force(HIT)
    sim = planted(facing(*GROWS, hits=1), 1)
    done = move(armed(sim), move="guard")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


def test_a_thought_waits_in_a_foe_out_of_the_world(force: Any) -> None:
    force(HIT)
    sim = planted(facing(*GROWS, foes=TWO), 0, 1)
    sim.emit("condition_applied", {"foe": "f2", "name": "Hound", "condition": "away", "exchanges": 2})
    assert lost(move(armed(sim), move="guard"), "f2") == 0 and thoughts(sim) == [0, 1]


# A step ahead -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("shown", ["strike", "heavy"])
def test_foretold_rule_for_a_blow(force: Any, monkeypatch: pytest.MonkeyPatch, shown: str) -> None:
    force(MISS)  # A ward's effect comes whatever the roll.
    next_is(monkeypatch, shown)
    sim = facing(*AHEAD, foes=TWO, hits=30)
    done = say(sim)
    one, two = the(sim).foes
    assert "The character was right: Brute's strike will fail." in done["result"]["summary"]
    assert sure(sim) and _blow_percent(sim, one) == 0 and _blow_percent(sim, two) > 0
    assert own.foe_marks(sim.state, DATA, one) == {"foreseen, its move fails": 1}
    done = move(sim, move="guard")
    assert "Brute does what was foreseen, and it fails." in done["result"]["summary"]
    assert _blow_percent(sim, one) > 0 and own.foe_marks(sim.state, DATA, one) == {}  # That turn only.
    force(HIT)
    assert sure(sim)  # It waits for a clean hit, on any foe.
    done = move(armed(sim), move="attack", target="f2")
    assert struck(done, "f2") == 2 and not sure(sim)
    assert "A step ahead: 1 hit more." in done["result"]["summary"]


def test_foretold_rule_for_a_guard(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    next_is(monkeypatch, "guard")
    sim = facing(*AHEAD, "glare", hits=30)
    done = say(sim, "guard")
    assert struck(done) == 1 and "Brute's guard will fail" in done["result"]["summary"]
    assert not facts(DATA, the(sim).foes[0], the(sim)).guarding
    done = move(sim, move="attack", target="f1", skill="glare")
    assert struck(done) == 2 and not sure(sim)  # Its guard takes nothing off, and 1 more.


def test_a_wrong_guess_does_nothing(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    next_is(monkeypatch, "guard")
    sim = facing(*AHEAD, hits=30)
    done = say(sim)
    assert not sure(sim) and "Brute does not strike: the guess was wrong." in done["result"]["summary"]
    next_is(monkeypatch, "strike")
    say(sim, "guard")
    assert not sure(sim) and _blow_percent(sim, the(sim).foes[0]) > 0
    move(armed(sim), move="guard")
    assert not sure(sim)  # What was said is not kept for a later turn.


def test_a_guess_is_about_the_foe_it_names(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    next_is(monkeypatch, "guard", "strike")
    sim = facing(*AHEAD, foes=TWO, hits=30)
    say(sim, foe="f2")
    assert sure(sim) and [f.foiled for f in the(sim).foes] == [False, True]
    sim = facing(*AHEAD, foes=TWO, hits=1)
    done = say(sim, "guard")  # The foe it was about has fallen.
    assert the(sim).foes[0].hits_left == 0 and not sure(sim) and "says that" not in done["result"]["summary"]


def test_a_guess_in_the_turn_an_older_one_comes_true(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    next_is(monkeypatch, "strike")
    sim = facing(*AHEAD, hits=30)
    say(sim)
    done = say(sim)  # The first still fails its strike while the second is said.
    assert damage(done["events"]) == 0 and the(sim).foes[0].foiled and sure(sim)


def test_a_failed_attack_keeps_the_step(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    next_is(monkeypatch, "strike")
    sim = facing(*AHEAD, hits=30)
    say(sim)
    for how in (MISS, COST):
        force(how)
        attack(sim)
        assert sure(sim)


# Both -------------------------------------------------------------------------------------------------------


def test_mind_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    force(HIT)
    next_is(monkeypatch, "strike")
    sim = planted(facing(*GROWS, *AHEAD, foes=TWO, hits=30), 3, 3)
    done = say(sim)
    assert thoughts(sim) == [1, 2] and "The thought in Brute comes due" in done["result"]["summary"]
    done = move(sim, move="guard")  # The turn in which it is right.
    assert lost(done, "f1") == 1 and thoughts(sim) == [0, 1]
    next_is(monkeypatch, "guard")
    planted(sim, 3)
    say(sim)
    assert thoughts(sim)[0] == 2  # Wrong.
    monkeypatch.setattr(mind, "met", lambda state, data, affinity: False)
    next_is(monkeypatch, "strike")
    planted(sim, 3)
    say(sim)
    assert thoughts(sim)[0] == 2


def test_mind_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("dread_word")
    attack(sim, "dread_word")
    assert thoughts(sim) == [0] and the(sim).own == {} and the(sim).own_words == {}
