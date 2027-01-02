"""ENG-07. Conjure Weapon's own ways to grow, and practice that counts (D-319, MF22.S11). Each outcome is
forced, so the tests pin the rule."""

from __future__ import annotations

from typing import Any

import pytest

from pantheon.engine import foe_hp, skill_growth, weapon_magic
from pantheon.engine.calendar import pass_time
from pantheon.engine.checks import Outcome
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from tests.engine.own.test_shadow import TWO
from tests.engine.test_magic import DATA, damage, force, move, of
from tests.engine.test_own import awake, facing
from tests.engine.test_play_types_outside import no
from tests.engine.test_skill_growth import grows, with_ways

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
HIT, MISS = Outcome.SUCCESS, Outcome.FAILURE
MAKE, BLADE = "conjure_weapon", "mana_blade"
AT = {"move": "attack", "target": "f1", "stat": "agility"}
TABLE = DATA.skill_growth
assert TABLE is not None
OWN = {w.id for w in TABLE.rows if w.skill == MAKE}


def field(sim: Simulation, skill: str = MAKE, target: str = "a spear") -> None:
    call = {"skill": skill, "purpose": "other", "target": target, "stat": "intellect", "challenge_tier": 1}
    done = apply_tool(sim, "cast", call)
    assert done.accepted, done.reason


def fighting(*ways: str, foes: tuple[dict[str, Any], ...] = TWO, does: str = "strike") -> Simulation:
    sim = with_ways(facing(MAKE, hits=100, foes=foes), MAKE, *ways)
    return shows(sim, does)


def shows(sim: Simulation, does: str) -> Simulation:
    assert sim.state.fight is not None
    sim.state.wounds = sim.state.mana_spent = 0
    for foe in sim.state.fight.foes:
        foe.intent = does
    return sim


def make(sim: Simulation, shape: str) -> dict[str, Any]:
    return move(sim, **AT, skill=MAKE, choice=shape)


def lost(done: dict[str, Any], foe: str = "f1") -> int:
    return sum(e["damage"] for e in of(done["events"], "foe_hit") if e["foe"] == foe)


# Practice ---------------------------------------------------------------------------------------------------


def test_eng07_a_use_with_no_roll_counts_three_times_a_day() -> None:
    sim = awake(MAKE)
    for n in (1, 2, 3, 3):
        field(sim)
        assert sim.state.skill_clean_uses.get(MAKE, 0) == n
    sim.emit("time_advanced", {"minutes": 24 * 60, "span": "day", "reason": "waiting"})
    field(sim)
    assert sim.state.skill_clean_uses[MAKE] == 4
    assert replay(sim.events, GameState()).skill_clean_uses == sim.state.skill_clean_uses


def test_eng07_it_counts_for_every_skill_and_teaches_no_affinity() -> None:
    """The cause was shared: no skill cast with purpose other was counted."""
    sim = awake("handy_tool", MAKE)
    before = (dict(sim.state.affinities), dict(sim.state.skill_uses))
    field(sim, "handy_tool", "a needle")
    assert sim.state.skill_clean_uses == {"handy_tool": 1}
    assert (sim.state.affinities, sim.state.skill_uses) == before


def test_eng07_rolled_and_unrolled_uses_share_the_limit(force: Any) -> None:
    force(HIT)
    sim = awake("handy_tool")
    for n in range(4):
        args = {"skill": "handy_tool", "target": "a door", "stat": "intellect", "challenge_tier": 1}
        sim.call_counts.clear()
        done = apply_tool(sim, "cast", {**args, "purpose": "open" if n % 2 else "other"})
        assert done.accepted, done.reason
    assert sim.state.skill_clean_uses["handy_tool"] == 3


def test_eng07_conjure_weapon_is_offered_its_own_ways_alone() -> None:
    assert len(OWN) == 5
    sim = awake(MAKE)
    for _ in range(3):
        field(sim)
    found = grows(sim, MAKE, TABLE.uses[0], split=9, carry=9)
    assert len(found) == 3 and set(found) <= OWN


# What the ways do -------------------------------------------------------------------------------------------


def test_eng07_let_it_fly_throws_the_last_weapon_at_another_foe(force: Any) -> None:
    force(HIT)
    sim = fighting("let_it_fly")
    assert lost(make(sim, "axe"), "f2") == 0  # There was none before it.
    flew = lost(make(shows(sim, "strike"), "hammer"), "f2")
    assert flew == skill_growth.part(foe_hp.hit(sim.state, DATA, "agility"), 35)
    assert lost(make(shows(sim, "strike"), "shield"), "f2") == 0  # A shield takes no weapon's place.
    assert lost(make(shows(sim, "strike"), "axe"), "f2") == flew  # The hammer's turn.
    force(MISS)
    assert lost(make(shows(sim, "strike"), "spear"), "f2") == 0


def test_eng07_same_again_lets_the_last_weapon_be_chosen(force: Any) -> None:
    force(HIT)
    for ways in (("same_again",), ()):
        sim = fighting(*ways)
        make(sim, "hammer")
        shows(sim, "strike")
        if ways:
            make(sim, "hammer")
        else:
            assert "one of" in no(sim, "fight_move", **AT, skill=MAKE, choice="hammer")


@pytest.mark.parametrize("ways", [("one_more_swing",), ()])
def test_eng07_one_more_swing_gives_the_next_plain_attack_the_same(force: Any, ways: tuple[str]) -> None:
    force(HIT)
    sim = fighting(*ways)
    make(sim, "hammer")
    assert (lost(move(shows(sim, "guard"), **AT)) > 0) is bool(ways)  # Through the block, once.
    assert lost(move(shows(sim, "guard"), **AT)) == 0
    sim = fighting(*ways)
    make(sim, "axe")
    first, then = (lost(move(shows(sim, "strike"), **AT)) for _ in range(2))
    assert (first > then) is bool(ways)
    force(MISS)
    sim = fighting(*ways, foes=TWO[:1])
    whole = damage(move(sim, **AT)["events"])
    make(shows(sim, "strike"), "spear")
    took = [damage(move(shows(sim, "strike"), **AT)["events"]) for _ in range(2)]
    assert (took[0] < whole) is bool(ways) and took[1] == whole


def test_eng07_break_on_them_hurts_on_a_miss_and_costs_the_weapon(force: Any) -> None:
    force(MISS)
    sim = fighting("break_on_them")
    assert lost(make(sim, "axe")) > 0 and sim.state.conjured is None
    sim = fighting("break_on_them")
    assert lost(make(sim, "shield")) == 0 and sim.state.other_hand == "shield"
    assert lost(make(shows(sim, "strike"), "spear")) > 0
    assert (sim.state.conjured, sim.state.other_hand) == (None, "shield")
    force(HIT)
    make(shows(sim, "strike"), "axe")
    assert sim.state.conjured == "axe"


@pytest.mark.parametrize("ways", [("made_to_last",), ()])
def test_eng07_made_to_last_outlasts_a_sleep(ways: tuple[str]) -> None:
    sim = with_ways(awake(MAKE, BLADE), MAKE, *ways)
    for target in ("a spear", "a shield"):
        field(sim, target=target)
    field(sim, BLADE, "the spear")
    assert sim.state.edge_attacks
    pass_time(sim, 480, "rest", "sleeping")
    kept = ("spear", "shield") if ways else (None, None)
    assert (sim.state.conjured, sim.state.other_hand, sim.state.edge_attacks) == (*kept, 0)
    back = replay(sim.events, sim.state.model_copy(update={"conjured": None, "other_hand": None}))
    assert (back.conjured, back.other_hand) == kept


def test_eng07_made_to_last_makes_plain_attacks_bigger(force: Any) -> None:
    force(HIT)
    sizes = []
    for ways in ((), ("made_to_last",)):
        sim = fighting(*ways)
        before = lost(move(sim, **AT))
        make(shows(sim, "strike"), "hammer")
        sizes.append((before, lost(move(shows(sim, "strike"), **AT))))
    (bare, usual), (still, more) = sizes
    assert bare == still and abs(more - usual * 1.2) < 1


def test_eng07_a_fall_ends_what_was_made_unless_it_lasts() -> None:
    for ways, kept in (((), None), (("made_to_last",), "spear")):
        sim = with_ways(awake(MAKE), MAKE, *ways)
        field(sim)
        weapon_magic.end(sim, "you went down")
        sim.emit("downed", {"reason": "a fall"})
        assert sim.state.conjured == kept
