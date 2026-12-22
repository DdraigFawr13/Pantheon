"""Rifts (M3.5 item 3, D-116 Assumed): entering, floors, clearing, refilling, own foe intents.

The Sunken Stair's content waits on the owner's form (`stair1`), so these tests use a fixture rift."""

from typing import Any

from pantheon.engine.calendar import MINUTES_PER_DAY
from pantheon.engine.combat import intent_label
from pantheon.engine.state import replay
from pantheon.engine.timeline import Simulation
from pantheon.world.loader import _rift_problems
from pantheon.world.schemas import FoeIntent, FoeKind, GameData, LootEntry, LootTable, Rift, RiftFloor
from tests.engine.test_rest_skills_regions import DATA, call, make, refused, turn

RAT = FoeKind(
    id="test_rat",
    name="Test rat",
    tier=1,
    threat="minion",
    affinity="beast",
    intents=(FoeIntent(kind="strike", label="a darting bite", weight=1),),
)
WARDEN = FoeKind(id="test_warden", name="Test warden", tier=1, threat="elite")
STAIR = Rift(
    id="test_stair",
    name="The Test Stair",
    place="sunken_stair",
    affinity="tide",
    refill_days=7,
    floors=(
        RiftFloor(n=1, tier=1, name="Top", foes=("test_rat",), group=1),
        RiftFloor(n=2, tier=1, name="Middle", foes=("test_rat", "test_warden")),
    ),
)
FLOOR_LOOT = LootTable(rolls=1, entries=(LootEntry(weight=1, fragment=True),))
FIXTURE: GameData = DATA.model_copy(
    update={
        "foes": (RAT, WARDEN),
        "rifts": (STAIR,),
        "rewards": DATA.rewards.model_copy(update={"loot": {**DATA.rewards.loot, "rift_floor": FLOOR_LOOT}}),
    }
)
RAT_ARG = {"name": "Rat", "tier": 1, "threat": "minion", "kind": "test_rat"}


def at_stair() -> Simulation:
    sim = make(data=FIXTURE)
    call(sim, "travel_to", place="sunken_stair", reason="the mill")
    return turn(sim)


def inside() -> Simulation:
    sim = at_stair()
    call(sim, "enter_rift", rift="test_stair", reason="down the steps")
    return sim


def won(sim: Simulation, *foes: dict[str, Any]) -> None:
    call(sim, "start_fight", foes=list(foes or [RAT_ARG]), reason="they come")
    sim.emit("fight_ended", {"result": "victory"})


def assert_replays(sim: Simulation) -> None:
    assert replay([*getattr(sim, "history", []), *sim.events]) == sim.state


def test_d116_rift_data_is_checked() -> None:
    assert _rift_problems(FIXTURE, {i.id for i in FIXTURE.items}) == []
    bad = STAIR.model_copy(
        update={"affinity": "binding", "floors": (RiftFloor(n=2, tier=1, name="x", foes=("nobody",)),)}
    )
    problems = _rift_problems(FIXTURE.model_copy(update={"rifts": (bad,)}), set())
    assert any("not a basic affinity" in p for p in problems)  # No rift grants a rare or sealed affinity.
    assert any("floors must run" in p for p in problems)
    assert any("unknown foe nobody" in p for p in problems)


def test_d116_canon_rifts_only_lean_to_basic_affinities() -> None:
    # BUILD_PLAN M3.5 item 7 (D-012): no first-version rift or loot source grants the sealed affinity.
    assert all(r.affinity is None or r.affinity in DATA.affinities.basic for r in DATA.rifts)


def test_d116_a_rift_is_entered_at_its_place() -> None:
    sim = make(data=FIXTURE)
    assert "travel_to sunken_stair" in refused(sim, "enter_rift", rift="test_stair", reason="down")
    sim = at_stair()
    result = call(sim, "enter_rift", rift="The Test Stair", reason="down")
    assert result == {"rift": "test_stair", "floor": 1, "name": "Top", "tier": 1}
    assert sim.state.rift is not None and sim.state.rift.floor == 1
    assert "already inside" in refused(sim, "enter_rift", rift="test_stair", reason="again")


def test_d116_rift_fights_use_the_floors_foe_kinds_and_their_own_intents() -> None:
    sim = inside()
    assert "foes are kinds from" in refused(
        sim,
        "start_fight",
        foes=[{"name": "Wolf", "tier": 1, "threat": "standard", "person": True}],
        reason="x",
    )
    assert "Tier 1 minion" in refused(sim, "start_fight", foes=[{**RAT_ARG, "threat": "elite"}], reason="x")
    call(sim, "start_fight", foes=[RAT_ARG], reason="they come")
    assert sim.state.fight is not None
    [foe] = sim.state.fight.foes
    assert foe.kind == "test_rat" and foe.affinity == "beast" and foe.intent == "strike"
    assert intent_label(FIXTURE, foe.intent, foe.kind) == "a darting bite"
    assert intent_label(FIXTURE, "heavy", foe.kind) == intent_label(
        FIXTURE, "heavy"
    )  # Unlisted: shared words.


def test_d116_a_won_floor_clears_once_and_pays_xp_and_loot() -> None:
    sim = inside()
    assert "no fight has been won" in refused(sim, "clear_floor", reason="search")
    assert "not clear" in refused(sim, "descend", reason="down")
    won(sim)
    xp = sim.state.xp
    result = call(sim, "clear_floor", reason="search")
    assert result["xp"] > 0 and sim.state.xp > xp
    assert result["loot"]["fragments"]
    assert ("loot_granted", {"source": "rift_floor:test_stair:1"}) in sim.events
    assert "already clear" in refused(sim, "clear_floor", reason="again")
    below = call(sim, "descend", reason="down")
    assert below["floor"] == 2 and sim.state.rift is not None and not sim.state.rift.won
    won(sim, {"name": "Warden", "tier": 1, "threat": "elite", "kind": "test_warden"})
    call(sim, "clear_floor", reason="search")
    assert "deepest floor" in refused(sim, "descend", reason="down")
    assert_replays(sim)


def test_d116_cleared_floors_refill_after_the_rifts_days() -> None:
    sim = inside()
    won(sim)
    call(sim, "clear_floor", reason="search")
    call(sim, "leave_rift", reason="up")
    sim = turn(sim)
    call(sim, "advance_time", span="days", count=6, reason="the town")
    call(sim, "enter_rift", rift="test_stair", reason="back")
    call(sim, "descend", reason="still clear on day 6")
    call(sim, "leave_rift", reason="up")
    sim = turn(sim)
    call(sim, "advance_time", span="day", reason="one more")
    call(sim, "enter_rift", rift="test_stair", reason="back")
    assert "not clear" in refused(sim, "descend", reason="refilled on day 7")
    assert sim.state.minutes >= 7 * MINUTES_PER_DAY
    assert_replays(sim)


def test_d116_nobody_rests_travels_or_trains_inside_a_rift() -> None:
    sim = inside()
    for span in ("rest", "short_rest", "days"):
        assert "inside a rift" in refused(sim, "advance_time", span=span, reason="tired")
    assert "inside a rift" in refused(sim, "travel_to", place="cinder_ford", reason="home")
    assert "inside a rift" in refused(sim, "train", skill="athletics", days=1, reason="practice")
    call(sim, "advance_time", span="minutes", count=30, reason="a careful search")


def test_d116_leaving_and_a_reckoning_take_the_character_out() -> None:
    sim = inside()
    assert call(sim, "leave_rift", reason="up") == {"rift": "test_stair", "left_from": 1}
    assert sim.state.rift is None
    assert "not inside a rift" in refused(sim, "leave_rift", reason="up")
    sim = inside()
    sim.emit("reckoning", {"count": 1})
    sim.emit("rift_left", {"rift": "test_stair", "reason": "Reckoning 1"})
    assert sim.state.rift is None


def test_d116_the_narrator_sees_the_floor_and_its_foe_kinds() -> None:
    from pantheon.narrator.assemble import state_view
    from pantheon.narrator.loop import SCRIBE_TOOLS

    assert {"enter_rift", "descend", "clear_floor", "leave_rift"} <= set(SCRIBE_TOOLS)
    sim = inside()
    view = state_view(sim.state, FIXTURE)["rift"]
    assert view["floor"] == 1 and view["clear"] is False
    assert view["foe_kinds"] == ["test_rat: Test rat, Tier 1 minion"]
    assert view["foes_per_fight"] == 1  # D-134
    call(sim, "leave_rift", reason="up")
    assert "rift" not in state_view(sim.state, FIXTURE)


def test_d134_every_fight_on_a_floor_is_its_group_size() -> None:
    sim = inside()
    assert "come 1 at a time" in refused(sim, "start_fight", foes=[RAT_ARG, RAT_ARG], reason="x")
    call(sim, "start_fight", foes=[RAT_ARG], reason="a lone rat")
    assert sim.state.fight is not None and len(sim.state.fight.foes) == 1


def test_d134_every_canon_rift_floor_names_its_group_size() -> None:
    assert DATA.rifts
    for rift in DATA.rifts:
        for floor in rift.floors:
            assert floor.group is not None, (rift.id, floor.n)
