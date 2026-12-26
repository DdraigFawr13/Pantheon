"""M4.S4 (D-135 (3), spec branching.md D5 and D7): a filled clock runs its written effects and stays full;
session play can fork a timeline, and two forks diverge in clocks and beats."""

import json
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.arcs import run_effects
from pantheon.engine.calendar import pass_time
from pantheon.engine.checks import Outcome
from pantheon.engine.due import mark_due
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.storage.db import Database, TurnRecord
from pantheon.world.arcs import clock_problems, load_arcs
from pantheon.world.schemas import BeatEffects, GameData
from tests.conftest import WORLD
from tests.engine.test_tools import RULES, sworn
from tests.test_session import Game

FIXTURE = Path(__file__).parent / "fixtures" / "arcs"
FLAGS = set(WORLD.flags)
DAY = 1440
assert WORLD.data is not None
TOLL_WAR = BeatEffects(
    flags={"story.toll_war_open": True},
    standing={"hale": "-slight"},
    clocks={"seat_vote": 5},
    rumour="Test: the toll war is open.",
    hook="Test: the war reaches the ford",
)


def _data(grain_war_start: int = 5, effects: BeatEffects = TOLL_WAR) -> GameData:
    """Canon with the test arc, and the Toll War clock one segment from full with written effects."""
    assert WORLD.data is not None
    clocks = tuple(
        c.model_copy(update={"start": grain_war_start, "on_filled": effects}) if c.id == "grain_war" else c
        for c in WORLD.data.clocks
    )
    data = WORLD.data.model_copy(update={"clocks": clocks})
    return data.model_copy(update={"arcs": load_arcs(FIXTURE, data, FLAGS)})


DATA = _data()


def _sim(data: GameData = DATA) -> Simulation:
    base = sworn()
    return Simulation(base.state, base.rng, Rules(data, RULES.flag_setters), base.turn + 1)


def _fill_grain_war(sim: Simulation) -> None:
    sim.emit(
        "clock_advanced",
        {"clock": "grain_war", "name": "The Toll War", "value": 6, "segments": 6, "neglected": False,
         "filled": True},
    )  # fmt: skip


def _payloads(sim: Simulation, type_: str) -> list[dict[str, Any]]:
    return [p for t, p in sim.events if t == type_]


def test_m4_a_filled_clock_runs_its_written_effects_once() -> None:
    sim = _sim()
    _fill_grain_war(sim)
    mark_due(sim)
    mark_due(sim)
    filled = _payloads(sim, "clock_filled")
    assert [p["clock"] for p in filled] == ["grain_war", "seat_vote"]  # Its effects filled the Seat Vote too.
    assert filled[0] == {"clock": "grain_war", "name": "The Toll War", "day": 0}
    state = sim.state
    assert state.flags["story.toll_war_open"] is True
    assert state.standing["hale"] == -DATA.rewards.standing["slight"]
    assert "hale" not in sim.standing_causes  # No deed of the player's: nothing witnessed.
    assert "Test: the toll war is open." in state.rumours
    # The Toll War's hook, then the Seat Vote's own canon hook (G-46), since it filled in the same pass.
    assert [h.description.split(" (")[0] for h in state.hooks[-2:]] == [
        "Test: the war reaches the ford",
        "The vote on an Heir: whose side are you seen on?",
    ]
    assert state.clocks["seat_vote"] == 6 and set(state.clocks_filled) == {"grain_war", "seat_vote"}
    moved = [p for p in _payloads(sim, "clock_advanced") if p["clock"] == "seat_vote"]
    assert moved[0]["cause"] == "clock:grain_war"


def test_m4_a_filled_clock_stays_full() -> None:
    sim = _sim()
    _fill_grain_war(sim)
    mark_due(sim)
    lower = BeatEffects(clocks={"grain_war": -3})
    run_effects(sim, lower, "beat:test_toll", "test", witnessed=False)
    pass_time(sim, 100 * DAY, "day", "a season away")  # The seasonal tick holds it at full.
    assert sim.state.clocks["grain_war"] == 6
    refused = apply_tool(
        sim, "advance_clock", {"clock_id": "grain_war", "cause": "standing:hale", "reason": "more war"}
    )
    assert not refused.accepted and "already filled" in refused.reason
    mark_due(sim)
    assert [p["clock"] for p in _payloads(sim, "clock_filled")].count("grain_war") == 1


def test_m4_a_clock_without_written_effects_still_records_its_filling() -> None:
    sim = _sim(_data(effects=BeatEffects()))
    _fill_grain_war(sim)
    mark_due(sim)
    assert [p["clock"] for p in _payloads(sim, "clock_filled")] == ["grain_war"]
    assert "story.toll_war_open" not in sim.state.flags


def test_m4_clock_filled_replays_and_old_saves_load() -> None:
    state = GameState()
    apply_event(state, "clock_filled", {"clock": "grain_war", "name": "The Toll War", "day": 7})
    assert state.clocks_filled == {"grain_war": 7}
    assert GameState.model_validate({}).clocks_filled == {}


@pytest.mark.parametrize(
    "effects, problem",
    [
        (BeatEffects(clocks={"grain_war": 1}), "moves its own clock"),
        (BeatEffects(clocks={"no_clock": 1}), "unknown clock no_clock"),
        (BeatEffects(standing={"nobody": "+slight"}), "entity nobody"),
        (BeatEffects(flags={"Loud": True}), "flag Loud"),
    ],
)
def test_m4_bad_written_effects_are_refused_at_load(effects: BeatEffects, problem: str) -> None:
    problems = clock_problems(_data(effects=effects), FLAGS)
    assert any(problem in p and p.startswith("clock grain_war on_filled") for p in problems), problems


def test_m4_canon_clocks_load() -> None:
    assert WORLD.data is not None
    assert clock_problems(WORLD.data, FLAGS) == []


def test_g46_every_canon_clock_changes_the_world_when_full() -> None:
    """G-46 (owner's round questions-clocks-1): each canon clock sets a story flag and a rumour when it fills;
    the Rift Tide's Overflow moves the Ember Fever one segment."""
    assert WORLD.data is not None
    assert all(c.on_filled.flags and c.on_filled.rumour for c in WORLD.data.clocks)
    sim = _sim(WORLD.data)
    sim.emit(
        "clock_advanced",
        {"clock": "rift_tide", "name": "The Rift Tide", "value": 8, "segments": 8, "neglected": False,
         "filled": True},
    )  # fmt: skip
    fever = sim.state.clocks.get("ember_fever", 0)
    mark_due(sim)
    assert [p["clock"] for p in _payloads(sim, "clock_filled")] == ["rift_tide"]
    assert sim.state.flags.get("story.overflow") is True
    assert sim.state.clocks["ember_fever"] == fever + 1


def _turn(db: Database, tid: str, sim: Simulation, text: str) -> None:
    stories.settle(sim)
    mark_due(sim)
    db.commit_turn(tid, TurnRecord(sim.turn, text, text), sim.events, sim.rng.state(), sim.state)


def _next(db: Database, tid: str, data: GameData) -> Simulation:
    rng = RngStreams.from_state(db.rng_state(tid), db.seed(tid))
    return Simulation(db.load_state(tid), rng, Rules(data, RULES.flag_setters), db.last_turn(tid) + 1)


def test_m4_forks_diverge_in_clocks_and_beats(tmp_path: Path) -> None:
    base = sworn()
    with Database.open(tmp_path / "game.db") as db:
        main = db.create_timeline(seed=1, rng_state=base.rng.state(), events=base.events)
        sim = _next(db, main, DATA)
        sim.emit("story_begun", {"story": "test_ferry", "name": "x", "adopted": False, "turn": sim.turn})
        _turn(db, main, sim, "take the story up")
        assert "test_toll" in db.load_state(main).beats_due
        branch = db.fork(main, 1)

        settled = _next(db, main, DATA)  # One choice: settle the toll.
        settled.checks["talk"] = Outcome.SUCCESS
        args = {"beat_id": "test_toll", "outcome": "done", "reason": "talked them down"}
        assert apply_tool(settled, "record_beat", args).accepted
        _turn(db, main, settled, "settle the toll")

        ignored = _next(db, branch, DATA)  # The other: walk away for three days.
        pass_time(ignored, 3 * DAY, "day", "three days elsewhere")
        _turn(db, branch, ignored, "leave the ford")

        a, b = db.load_state(main), db.load_state(branch)
    assert a.beats["test_toll"] == "done" and b.beats["test_toll"] == "missed"
    assert "test_road" in a.beats_due and "test_ashes" not in a.beats_due
    assert "test_ashes" in b.beats_due and "test_road" not in b.beats_due
    assert a.clocks.get("grain_war", 5) == 5 and b.clocks["grain_war"] == 6  # The miss filled the Toll War.
    assert a.clocks_filled == {} and set(b.clocks_filled) == {"grain_war", "seat_vote"}
    assert b.flags["story.toll_war_open"] is True and "story.toll_war_open" not in a.flags


def test_m4_session_fork_makes_the_branch_live(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    code, out = game("timelines")
    assert code == 1 and "no game yet" in out
    game.create()
    with Database.open(game.db) as db:
        parent = db.latest_timeline()
        assert parent is not None
        db.commit_turn(
            parent, TurnRecord(1, "look", "You look."), [], db.rng_state(parent), db.load_state(parent)
        )
    code, out = game("fork", "5")
    assert code == 1 and "no turn 5" in out
    code, out = game("fork", "0")
    assert code == 0 and f"from turn 0 of {parent[:8]}" in out, out
    _, turn = game.state()
    assert turn == 0  # Play goes on from the branch.
    code, out = game("timelines")
    lines = out.splitlines()
    assert code == 0 and lines[0] == f"  {parent[:8]}: turns 0 to 1"
    assert lines[1].startswith("* ") and lines[1].endswith(f"turns 0 to 0, from turn 0 of {parent[:8]}")
    screen = tmp_path / "screen.json"
    assert game("screen", str(screen))[0] == 0
    assert json.loads(screen.read_text(encoding="utf-8"))["branch"].startswith("Branch ")


def test_m4_session_fork_waits_for_the_turn_in_progress(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    game.choose_start()
    assert game("begin")[0] == 0
    code, out = game("fork", "0")
    assert code == 1 and "turn is in progress" in out


def test_m4_an_unforked_game_shows_no_branch(tmp_path: Path, capsys: Any) -> None:
    game = Game(tmp_path, capsys)
    game.create()
    screen = tmp_path / "screen.json"
    assert game("screen", str(screen))[0] == 0
    assert json.loads(screen.read_text(encoding="utf-8"))["branch"] == ""
