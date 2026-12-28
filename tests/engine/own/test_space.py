"""Space's two paths: portals, and near and far (docs/specs/affinity-own.md J4; MP3.S10, D-199)."""

from typing import Any

import pytest

from pantheon.engine import own
from pantheon.engine.checks import Outcome
from pantheon.engine.own import space
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.skill_cards import skill_card
from tests.engine.own.test_shadow import TWO, the
from tests.engine.test_magic import DATA, HOUND, damage, force, move, of
from tests.engine.test_own import facing, struck
from tests.engine.test_play_types_outside import no
from tests.test_effects import BRUTE, armed

__all__ = ["force"]  # The fixture is imported so pytest finds it here.

HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
PORTAL = ("open_a_portal", "step_through")
FAR = ("push_far", "pull_near")
THREE = (*TWO, HOUND)


def play(
    sim: Simulation, how: str, skill: str | None = None, target: str | None = None, intent: str = "strike"
) -> dict[str, Any]:
    """A turn with nothing waiting; `target` is the first foe for an attack."""
    sim.state.wounds = 0
    sim.state.cooldowns.clear()
    aim = target or ("f1" if how == "attack" else None)
    more = {"target": aim} if aim else {}
    return move(armed(sim, intent), move=how, **more, **({"skill": skill} if skill else {}))


def portals(sim: Simulation) -> int:
    return the(sim).counts.get("portal", 0)


def opened(sim: Simulation, n: int) -> Simulation:
    sim.emit("count_changed", {"count": "portal", "to": n, "tag": "set by the test"})
    return sim


def far(sim: Simulation) -> dict[str, int]:
    return {f.id: f.own["far"] for f in the(sim).foes if f.own.get("far")}


# Portals ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("outcome", "opens"),
    [(Outcome.TRIUMPH, 1), (HIT, 1), (Outcome.SUCCESS_AT_COST, 1), (MISS, 0)],
)
def test_eng01_a_failed_roll_opens_no_portal(force: Any, outcome: Outcome, opens: int) -> None:
    """D-266 (1): in the playtest a portal from a failed roll turned a blow back and ended a fight."""
    force(outcome)
    sim = opened(facing(*PORTAL, hits=30), 1)
    done = play(sim, "guard", "open_a_portal", intent="guard")  # No blow comes, so none is used.
    assert portals(sim) == 1 + opens
    assert ("A portal opens." in done["result"]["summary"]) == bool(opens)
    assert ("No portal opens." in done["result"]["summary"]) != bool(opens)


def test_the_portal_card_says_that_a_failure_opens_none() -> None:
    sim = facing(*PORTAL, hits=30)
    does = " ".join(skill_card(sim.state, DATA, "open_a_portal")["does"])
    assert "This happens on any roll except a Failure." in does and "even a Failure" not in does


def test_portal_rule(force: Any) -> None:
    force(Outcome.SUCCESS_AT_COST)
    sim = facing(*PORTAL, hits=30)
    done = play(sim, "guard", "open_a_portal", intent="heavy")
    assert portals(sim) == 1 and damage(done["events"]) > 0  # Not in the turn it opens.
    force(MISS)
    assert "A portal opens." in done["result"]["summary"]
    assert any("Portals: 1 of 2" in t for t in ledger_lines(done["events"], DATA))
    done = play(sim, "guard", intent="guard")  # No blow comes, so none is used.
    assert portals(sim) == 1 and struck(done) == 0
    done = play(sim, "attack")
    assert portals(sim) == 0 and damage(done["events"]) == 0 and struck(done) == 1
    assert "Brute's blow goes into a portal and comes out behind Brute." in done["result"]["summary"]
    assert "from its own blow" in done["result"]["summary"]
    assert damage(play(sim, "attack")["events"]) > 0


def test_each_portal_takes_one_blow_in_fight_order(force: Any) -> None:
    force(MISS)
    sim = opened(facing(*PORTAL, foes=THREE, hits=30), 1)
    for foe in the(sim).foes:
        foe.hits_left = 30
    done = play(sim, "attack")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 0, 0] and damage(done["events"]) > 0
    done = play(opened(sim, 2), "attack")
    assert [struck(done, f) for f in ("f1", "f2", "f3")] == [1, 1, 0] and portals(sim) == 0


def test_a_portal_opened_beside_another_waits_a_turn(force: Any) -> None:
    force(Outcome.SUCCESS_AT_COST)
    sim = opened(facing(*PORTAL, foes=THREE, hits=30), 1)
    play(sim, "guard", "open_a_portal")
    assert portals(sim) == 1  # The older one took a blow; the new one is still there.
    done = play(opened(sim, 2), "guard", "open_a_portal")
    assert "No more portals can be held open." in done["result"]["summary"] and portals(sim) == 0


def test_a_blow_that_lands_on_nothing_uses_no_portal(force: Any) -> None:
    force(MISS)
    sim = opened(facing(*PORTAL, "half_a_step_out", hits=30), 1)
    play(sim, "flee", "half_a_step_out")
    assert portals(sim) == 1
    sim = opened(facing(*PORTAL, "lightning_rod", hits=30), 1)
    play(sim, "guard", "lightning_rod")
    assert portals(sim) == 1 and the(sim).body is not None  # The body goes first.


def test_portal_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*PORTAL, foes=TWO, hits=30)
    assert "no portal open" in no(
        sim, "fight_move", move="attack", stat="agility", target="f1", skill="step_through"
    )
    done = play(opened(sim, 2), "attack", "step_through", intent="heavy")
    assert struck(done) == 3 and portals(sim) == 1 and damage(done["events"]) == 0
    assert "Step Through: the blows slide off." in done["result"]["summary"]
    assert sim.state.cooldowns["step_through"] == 3
    force(MISS)
    done = play(sim, "attack", "step_through", intent="heavy")  # A miss uses none to step with.
    assert "slide off" not in done["result"]["summary"] and struck(done) == 1 and portals(sim) == 0


def test_step_through_shares_the_wait_of_skills_that_slip(force: Any) -> None:
    force(HIT)
    sim = opened(facing(*PORTAL, "slip_away", hits=30), 1)
    play(sim, "attack", "step_through")
    assert sim.state.cooldowns["slip_away"] == 3
    play(sim, "flee", "slip_away")
    assert sim.state.cooldowns["step_through"] == 3


def test_the_last_foe_falling_to_its_own_blow_wins_in_that_exchange(force: Any) -> None:
    force(MISS)
    done = play(opened(facing(*PORTAL, hits=1), 1), "attack")
    assert [e["result"] for e in of(done["events"], "fight_ended")] == ["victory"]


# Near and far -----------------------------------------------------------------------------------------------


def test_far_rule(force: Any) -> None:
    force(MISS)
    sim = facing(*FAR, hits=30)
    done = play(sim, "guard", "push_far", intent="heavy")
    assert damage(done["events"]) == 0 and far(sim) == {"f1": 1}
    assert "Brute is far off" in done["result"]["summary"]
    assert own.foe_marks(sim.state, DATA, the(sim).foes[0]) == {"far": 1}
    assert "too far off" in no(sim, "fight_move", move="attack", stat="agility", target="f1")
    done = play(sim, "guard", intent="heavy")  # Every foe is far, and the fight goes on.
    assert damage(done["events"]) == 0 and far(sim) == {} and sim.state.fight is not None
    assert "Brute is near again" in ledger_lines(done["events"], DATA)
    assert damage(play(sim, "attack", intent="heavy")["events"]) > 0


def test_push_far_takes_a_target_or_the_last_foe(force: Any) -> None:
    force(MISS)
    for target, moved in ((None, "f3"), ("f1", "f1")):
        sim = facing(*FAR, foes=THREE, hits=30)
        done = play(sim, "guard", "push_far", target)
        assert far(sim) == {moved: 1}
        assert not [t for t in ledger_lines(done["events"], DATA) if "near again" in t]
    done = play(sim, "guard", "push_far", "f2")
    assert far(sim) == {"f2": 1}  # One foe is far at a time.
    assert len([t for t in ledger_lines(done["events"], DATA) if "near again" in t]) == 1


def test_a_foe_pushed_far_is_not_stopped_again_for_3_turns(force: Any) -> None:
    force(MISS)
    sim = facing(*FAR, hits=30)
    landed = []
    for _ in range(5):
        done = play(sim, "guard", "push_far")
        landed.append("is far off: it can't" in done["result"]["summary"])
    assert landed == [True, False, False, False, True]


def test_a_foe_just_pushed_far_uses_up_no_portal_and_no_body(force: Any) -> None:
    force(MISS)
    sim = opened(facing(*PORTAL, *FAR, "lightning_rod", hits=30), 1)
    play(sim, "guard", "lightning_rod")
    body = the(sim).body
    assert body is not None
    before = body.model_dump()
    play(sim, "guard", "push_far")
    after = the(sim).body
    assert portals(sim) == 1 and after is not None and after.model_dump() == before


def test_far_skills(force: Any) -> None:
    force(HIT)
    sim = facing(*FAR, foes=TWO, hits=30)
    assert struck(play(sim, "attack", "pull_near")) == 2  # On a near foe, a plain Uncommon Strike.
    play(sim, "guard", "push_far", "f1")
    force(MISS)
    play(sim, "attack", "pull_near")
    sim.emit("own_changed", {"key": "far", "to": 2, "foe": "f1"})
    force(HIT)
    done = play(sim, "attack", "pull_near")
    assert struck(done) == 4 and far(sim) == {} and "Brute is near again." in done["result"]["summary"]


# Both -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("together", [True, False])
def test_space_paths_meet(force: Any, monkeypatch: pytest.MonkeyPatch, together: bool) -> None:
    force(HIT)
    if not together:
        monkeypatch.setattr(space, "met", lambda state, data, affinity: False)
    sim = opened(facing(*PORTAL, *FAR, foes=(BRUTE, BRUTE), hits=30), 1)
    play(sim, "guard", "push_far", "f1", intent="guard")
    if not together:
        assert "target must be one of ['f2']" in no(
            sim, "fight_move", move="attack", stat="agility", target="f1"
        )
        return
    assert struck(play(sim, "attack")) == 1  # A plain attack, through the portal.
    opened(sim, 0)
    sim.emit("own_changed", {"key": "far", "to": 2, "foe": "f1"})
    assert "target must be" in no(sim, "fight_move", move="attack", stat="agility", target="f1")


def test_a_far_foe_struck_through_a_portal_stays_far_and_strikes_nobody(force: Any) -> None:
    force(HIT)
    sim = opened(facing(*PORTAL, *FAR, hits=30), 1)
    sim.emit("own_changed", {"key": "far", "to": 3, "foe": "f1"})
    done = play(sim, "attack", intent="heavy")
    assert struck(done) == 1 and damage(done["events"]) == 0 and far(sim) == {"f1": 2} and portals(sim) == 1


def test_space_paths_do_nothing_when_not_carried(force: Any) -> None:
    force(HIT)
    sim = facing("rend", "bent_path", foes=(BRUTE, BRUTE), hits=9)
    play(sim, "attack", "rend")
    play(sim, "guard", "bent_path")
    kept = {"block_reaches", "block_share"}  # What the ward itself leaves, not a path (MF16.S9b).
    assert (
        set(the(sim).own) == kept
        and the(sim).counts == {}
        and all(set(f.own) <= {"stopped"} for f in the(sim).foes)
    )
