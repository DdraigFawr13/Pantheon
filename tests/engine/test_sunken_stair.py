"""The Sunken Stair (owner's form stair1, D-118): canon, foe drops, the core, its title and its Standing."""

from dataclasses import replace

from pantheon.engine import rifts
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import victory_loot
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import RequestCheck, _check_request
from pantheon.narrator.assemble import state_view
from pantheon.world.loader import load_data
from tests.conftest import WORLD_DIR
from tests.engine.test_rest_skills_regions import DATA, assert_replays, call, make, refused, turn

STAIR = DATA.rift_of("sunken_stair")


def at_stair() -> Simulation:
    sim = make()
    call(sim, "travel_to", place="sunken_stair", reason="the mill")
    sim = turn(sim)
    call(sim, "enter_rift", rift="sunken_stair", reason="down")
    return sim


def test_d117_the_stair_is_canon() -> None:
    assert STAIR is not None and STAIR.affinity == "tide" and STAIR.refill_days == 7
    assert [f.tier for f in STAIR.floors] == [1, 1, 1, 2, 2, 2]  # world/geography.md rule of thumb.
    used = {kind for f in STAIR.floors for kind in f.foes}
    assert used == {f.id for f in load_data(WORLD_DIR / "data").foes}  # Small rifts' foes are elsewhere.
    assert STAIR.core is not None and STAIR.core.title == "stairbreaker"
    assert STAIR.core.standing == {"tallyhouse": "-slight", "hale": "+notable"}
    assert all(DATA.item_of(i) for f in DATA.foes for i in f.drops)


def test_d117_a_fallen_foe_kind_leaves_one_of_its_drops() -> None:
    sim = at_stair()
    call(
        sim,
        "start_fight",
        foes=[  # Floor 1 sends its foes 2 at a time (D-134).
            {"name": "Rats", "tier": 1, "threat": "minion", "kind": "mill_rats"},
            {"name": "Moth", "tier": 1, "threat": "minion", "kind": "lantern_moth"},
        ],
        reason="x",
    )
    assert sim.state.fight is not None
    for foe in sim.state.fight.foes:
        foe.hits_left = 0
    sim.rules = replace(
        sim.rules,
        data=DATA.model_copy(update={"rewards": DATA.rewards.model_copy(update={"foe_drop_percent": 100})}),
    )
    victory_loot(sim)
    dropped = [p for t, p in sim.events if t == "item_changed" and p["reason"] == "Rats"]
    assert {"item": "rat_pelt", "quantity": 1, "reason": "Rats"} in dropped


def _on_core_floor(won: bool = True) -> Simulation:
    sim = at_stair()
    for n in range(1, 6):
        sim.emit("rift_floor_cleared", {"rift": "sunken_stair", "floor": n, "day": sim.state.day})
        sim.emit("rift_descended", {"rift": "sunken_stair", "floor": n + 1})
    if won:
        sim.emit("fight_ended", {"result": "victory"})
    return sim


def test_d117_closing_the_core_needs_the_guardian_down_and_a_passed_check() -> None:
    sim = _on_core_floor(won=False)
    sim.checks["c1"] = Outcome.SUCCESS
    assert "guardian still stands" in refused(sim, "close_core", reason="strike the column")
    sim = _on_core_floor()
    assert "check that did not fail" in refused(sim, "close_core", reason="strike the column")
    sim = at_stair()
    sim.checks["c1"] = Outcome.SUCCESS
    assert "the core is on floor 6" in refused(sim, "close_core", reason="too soon")


def _back_on_core_floor(days: int) -> Simulation:
    """The guardian fell and its floor was cleared; the character left and came down again `days` later."""
    sim = _on_core_floor()
    call(sim, "clear_floor", reason="search")
    call(sim, "leave_rift", reason="up")
    sim = turn(sim)
    call(sim, "advance_time", span="days", count=days, reason="the town")
    sim = turn(sim)
    call(sim, "enter_rift", rift="sunken_stair", reason="back")
    for n in range(1, 6):  # The floors above were cleared again on the way.
        sim.emit("rift_floor_cleared", {"rift": "sunken_stair", "floor": n, "day": sim.state.day})
        call(sim, "descend", reason="down")
    sim.checks["c1"] = Outcome.SUCCESS
    return sim


def test_eng02_d237_a_beaten_guardian_stays_beaten_while_its_floor_is_clear() -> None:
    sim = _back_on_core_floor(days=4)
    assert sim.state.rift is not None and not sim.state.rift.won  # As a save from before D-237 holds it.
    assert state_view(sim.state, DATA)["rift"]["fight_won"] is True
    assert call(sim, "close_core", reason="strike the column")["closed"]
    assert_replays(sim)


def test_eng02_d237_a_guardian_is_back_once_its_floor_fills_again() -> None:
    sim = _back_on_core_floor(days=7)
    assert state_view(sim.state, DATA)["rift"]["fight_won"] is False
    assert "guardian still stands" in refused(sim, "close_core", reason="strike the column")


def test_nar05_d237_the_narrator_is_told_how_deep_a_rift_is() -> None:
    sim = _on_core_floor()
    view = state_view(sim.state, DATA)["rift"]
    assert (view["floor"], view["floors"]) == (6, 6)
    call(sim, "leave_rift", reason="up")
    [near] = [line for line in rifts.lines(sim.state, DATA) if "floor 1: " in line]
    assert "(6 floors)" in near and "Still clear" in near  # Before they go in, too.


def test_d117_closing_the_core_closes_the_stair_for_good() -> None:
    sim = _on_core_floor()
    tallyhouse, hale = sim.state.standing.get("tallyhouse", 0), sim.state.standing.get("hale", 0)
    sim.checks["c1"] = Outcome.SUCCESS
    result = call(sim, "close_core", reason="strike the column")
    state = sim.state
    assert result["closed"] and state.closed_rifts == ["sunken_stair"] and state.rift is None
    assert state.flags["rifts_closed"] == 1 and "stairbreaker" in state.titles
    assert state.standing["tallyhouse"] == tallyhouse - 2 and state.standing["hale"] == hale + 5
    assert state.inventory.get("core_glass") == 1
    assert ("loot_granted", {"source": "The Sunken Stair's core"}) in sim.events
    assert_replays(sim)  # The whole run, since closing it can bring a level (D-226).
    sim = turn(sim)
    assert "closed for good" in refused(sim, "enter_rift", rift="sunken_stair", reason="again")


def test_d117_stairbreaker_adds_5_on_athletics_checks() -> None:
    sim = make()
    args = RequestCheck(
        stat="agility", difficulty="routine", challenge_tier=1, stakes="a climb", category="athletics"
    )
    before = _check_request(sim.state, DATA, args).bonus
    sim.emit("title_earned", {"title": "stairbreaker", "stat": None, "bonus": 0})
    assert _check_request(sim.state, DATA, args).bonus == before + 5
    other = RequestCheck(
        stat="agility", difficulty="routine", challenge_tier=1, stakes="a lie", category="persuasion"
    )
    assert _check_request(sim.state, DATA, other).bonus == _check_request(make().state, DATA, other).bonus
