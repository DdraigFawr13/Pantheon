"""ENG-06, D-022: any sequence of tool calls replays to the live state, within bounds, through a real save."""

import tempfile
from pathlib import Path
from typing import Any

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from pantheon.engine.calendar import clock_value
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STANDING_MAX, STANDING_MIN, GameState, own_copy, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.storage.db import Database, TurnRecord
from tests.conftest import WORLD as SHARED_WORLD

WORLD = SHARED_WORLD
assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)
GODS = st.sampled_from(["drovash", "veshra", "kaul"])
SAID = "I vow to end the wolves"
CALLS = st.one_of(
    st.fixed_dictionaries(
        {
            "stat": st.sampled_from(["vigor", "presence"]),
            "difficulty": st.sampled_from(["routine", "heroic"]),
        },
        optional={"challenge_tier": st.integers(-1, 9)},
    ).map(lambda a: ("request_check", a)),
    st.sampled_from(["minor", "major", "milestone", "huge"]).map(
        lambda k: ("grant_xp", {"kind": k, "reason": "x"})
    ),
    st.sampled_from(["hazard:fall", "c1", "nonsense"]).map(
        lambda s: ("apply_effect", {"kind": "damage", "source": s, "reason": "x"})
    ),
    st.sampled_from(["rest", "aid:a friend", "nonsense"]).map(
        lambda s: ("apply_effect", {"kind": "heal", "source": s, "reason": "x"})
    ),
    st.tuples(st.sampled_from(["minutes", "hours", "rest", "day", "days", "weeks"]), st.integers(0, 120)).map(
        lambda v: ("advance_time", {"span": v[0], "count": v[1], "reason": "x"})
    ),
    GODS.map(lambda g: ("send_petition", {"god": g, "ask": "an offering", "due_condition": "soon"})),
    st.tuples(st.integers(0, 12), st.booleans()).map(
        lambda v: ("resolve_petition", {"hook_id": v[0], "granted": v[1], "reason": "x"})
    ),
    st.sampled_from(["rift_tide", "lanterns_price", "nonsense"]).map(
        lambda c: ("engage_clock", {"clock_id": c, "reason": "x"})
    ),
    st.tuples(GODS, st.sampled_from(["slight", "grave"]), st.sampled_from(["+", "-"])).map(
        lambda v: (
            "adjust_standing",
            {"entity": v[0], "kind": v[1], "direction": v[2], "witness": "npc:a", "reason": "x"},
        )
    ),
    st.just(("register_hook", {"description": "a debt", "due_condition": "later"})),
    st.just(("introduce_npc", {"name": "Tam", "role": "rifter", "tier": 1, "disposition": "wary"})),
    st.tuples(
        st.sampled_from(["kindness", "help", "amends", "slight", "harm", "betrayal"]),
        st.sampled_from(["You shared your bread", "You lied to them", "They helped"]),
    ).map(lambda v: ("remember_deed", {"npc": "Tam", "kind": v[0], "deed": v[1], "how": "saw"})),
    st.just(
        (
            "register_hook",
            {
                "description": "a promise to Tam",
                "due_condition": "soon",
                "who": "Tam",
                "wants": "Wants the rope back.",
                "promise": "bring back the rope",
                "days": 2,
            },
        )
    ),
    st.tuples(st.integers(0, 12), st.sampled_from([True, False, None])).map(
        lambda v: ("resolve_hook", {"hook_id": v[0], "reason": "settled", "kept": v[1]})
    ),
    st.lists(
        st.fixed_dictionaries(
            {
                "name": st.just("Foe"),
                "tier": st.integers(0, 4),
                "threat": st.sampled_from(["minion", "elite", "nonsense"]),
                "creature": st.just("ash wolf"),
            }
        ),
        max_size=5,
    ).map(lambda foes: ("start_fight", {"foes": foes, "reason": "x"})),
    st.tuples(
        st.sampled_from(["attack", "guard", "flee", "study", "settle", "dance"]),
        st.sampled_from(["f1", "f2", None]),
    ).map(lambda v: ("fight_move", {"move": v[0], "target": v[1], "stat": "agility"})),
    st.just(("end_fight", {"reason": "x"})),
    st.sampled_from(["foes", "rolls", "jobs"]).map(
        lambda kind: (
            "propose_vow",
            {"words": SAID, "kind": kind, "target": "ash wolf" if kind == "foes" else "", "heard_by": "Tam"},
        )
    ),
    st.just(("offer_vow_end", {"vow": 1, "reason": "x"})),
    st.just(("not_a_tool", {})),
)
SCRIPT = st.lists(st.lists(CALLS, max_size=4), min_size=11, max_size=14)


def opening() -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "cutpurse")
    choose_profession(sim, "merchant")
    return sim


def run_script(
    db: Database, tid: str, opened: Simulation, script: list[list[tuple[str, dict[str, Any]]]]
) -> GameState:
    """Play each list of calls as a turn. A rejected call must leave no trace (D-022)."""
    state, rng = opened.state, opened.rng
    db.commit_events(tid, 0, opened.events, rng.state())
    for number, calls in enumerate(script, 1):
        sim = Simulation(state, rng, RULES, number)
        sim.said = SAID
        for name, args in calls:
            before_rng, before_events = rng.state(), len(sim.events)
            before_state = sim.state.model_dump()
            if not apply_tool(sim, name, args).accepted:
                assert rng.state() == before_rng
                assert len(sim.events) == before_events
                assert sim.state.model_dump() == before_state
        assert_bounds(sim.state)
        db.commit_turn(tid, TurnRecord(number, "act", "prose"), sim.events, rng.state(), sim.state)
        state = sim.state
    return state


def assert_bounds(state: GameState) -> None:
    assert 0 <= state.hp <= state.max_hp
    assert state.xp >= 0
    assert state.minutes >= 0
    assert all(STANDING_MIN <= v <= STANDING_MAX for v in state.standing.values())
    for clock in DATA.clocks:
        assert 0 <= clock_value(state, DATA, clock.id) <= clock.segments
    assert len({h.id for h in state.hooks}) == len(state.hooks)
    if state.fight is not None:
        assert state.fight.standing  # A fight with nobody left has ended.
        assert all(f.hits_left >= 0 for f in state.fight.foes)
    assert state.mana <= state.max_mana
    assert state.stamina <= state.max_stamina


@given(SCRIPT)
@settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.too_slow])
def test_eng06_replay_equals_live_state_through_a_real_save(
    script: list[list[tuple[str, dict[str, Any]]]],
) -> None:
    with tempfile.TemporaryDirectory() as folder, Database.open(Path(folder) / "p.db") as db:
        tid = db.create_timeline(seed=1, rng_state=RngStreams.from_seed(1).state())
        live = run_script(db, tid, opening(), script)
        records = [(e["type"], e["payload"]) for e in db.events(tid)]
        assert db.last_turn(tid) == len(script) >= 10
        assert db.conn.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0] >= 1
        assert db.load_state(tid).model_dump() == live.model_dump()  # From the snapshot.
        assert replay(records).model_dump() == live.model_dump()  # From the origin.


@given(SCRIPT)
@settings(max_examples=15, deadline=None, suppress_health_check=[HealthCheck.too_slow])
def test_eng08_a_fork_replayed_with_the_same_calls_ends_the_same(
    script: list[list[tuple[str, dict[str, Any]]]],
) -> None:
    """ENG-03 and ENG-08 together: the RNG restored at a turn gives the parent's later rolls."""
    with tempfile.TemporaryDirectory() as folder, Database.open(Path(folder) / "p.db") as db:
        tid = db.create_timeline(seed=1, rng_state=RngStreams.from_seed(1).state())
        live = run_script(db, tid, opening(), script)
        fork = db.fork(tid, 5)
        state, rng = db.load_state(fork), RngStreams.from_state(db.rng_state(fork))
        for number, calls in enumerate(script[5:], 6):
            sim = Simulation(state, rng, RULES, number)
            sim.said = SAID
            for name, args in calls:
                apply_tool(sim, name, args)
            db.commit_turn(fork, TurnRecord(number, "act", "prose"), sim.events, rng.state(), sim.state)
            state = sim.state
        assert db.load_state(fork).model_dump() == live.model_dump()


def test_d059_old_opening_oath_is_a_sworn_main_oath() -> None:
    """An old save's Dual Offer Oath folds as before and reads as the main Oath at Sworn (D-059, A5)."""
    sim = opening()
    state = replay(sim.events)
    assert state == sim.state
    assert state.oaths == ["fair_wager"] and state.level == 1
    assert state.affinities["shadow"] == 1
    assert state.oath_levels == {"fair_wager": "sworn"}
    assert state.main_oath == "fair_wager"
    assert state.offer_resolved and not state.awakened


def test_d059_old_save_mid_offer_still_resolves() -> None:
    """A save made before the Oath rework, stopped at the Dual Offer, still resolves it (D-059)."""
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 0)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    state = replay(sim.events)
    assert sorted(state.offers) == ["fair_wager", "open_hand"]
    assert state.level == 0 and not state.offer_resolved
    later = Simulation(state, sim.rng, RULES, 1)
    assert resolve_offer(later, "veshra")["sworn"] == "open_hand"
    assert later.state.main_oath == "open_hand" and later.state.level == 1


def test_d009_old_overspend_events_still_fold() -> None:
    """A save from before backlash (magic S4) holds `overspend_rolled`; it still replays (D-056, GAME-05)."""
    sim = opening()
    sim.emit("overspend_rolled", {"skill": "bolt", "percent": 10, "chance": 20, "roll": 7})
    state = replay(sim.events)
    assert state == sim.state
    assert state.strains == {} and not state.exhausted


def test_eng06_a_turns_copy_of_the_state_is_equal_and_shares_nothing() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(4), RULES, 1)
    create_character(sim, CHOICES)
    before = sim.state.model_copy(deep=True)
    copied = own_copy(sim.state)
    assert copied == before and copied.model_fields_set == before.model_fields_set
    copied.skills["made_up"] = 1
    copied.standing.clear()
    copied.deeds.waiting.append("made_up")
    assert sim.state == before
