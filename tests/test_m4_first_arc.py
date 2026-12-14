"""M4.S6 (D-135, D-148, owner round questions-arc-1): the first canon arc and ways through a beat.

The arc's text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

from pantheon.engine.calendar import pass_time
from pantheon.engine.checks import Outcome
from pantheon.engine.due import mark_due
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.world.arcs import arc_problems
from pantheon.world.schemas import Arc
from tests.conftest import WORLD
from tests.engine.test_tools import sworn

assert WORLD.data is not None
CANON = WORLD.data
FLAGS = set(WORLD.flags)
ARC = Path(__file__).parents[1] / "world" / "arcs" / "rooks_toll.yaml"
DAY = 1440


def _next(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _days(sim: Simulation, days: int) -> Simulation:
    """Let `days` pass one at a time, checking what is due after each, as play does after every commit."""
    for _ in range(days):
        pass_time(sim, DAY, "day", "a day elsewhere")
        mark_due(sim)
        sim = _next(sim)
    return sim


def test_canon_has_the_approved_outline() -> None:
    """Owner round questions-arc-1: outline A, 6 beats in the Ford Reaches, Veshra and Kaul, Hale, the
    Ironmarch and the Tallyhouse, and the Toll War clock; nothing else."""
    [arc] = CANON.arcs
    assert (arc.id, arc.region, len(arc.beats)) == ("rooks_toll", "ford_reaches", 6)
    effects = [
        e for b in arc.beats for e in (b.on_done, b.on_failed, b.on_missed, *(w.effects for w in b.ways)) if e
    ]
    assert {k for e in effects for k in e.standing} == {"veshra", "kaul", "hale", "ironmarch", "tallyhouse"}
    assert {k for e in effects for k in e.clocks} == {"grain_war"}
    assert all(k.startswith("story.rooks_") for e in effects for k in e.flags)


def test_every_beat_has_two_ways_through_that_differ_and_the_world_moves_unasked() -> None:
    """D-135 (2): at least two ways through each beat, with different lasting effects; an ignored beat still
    changes the world, and at least one beat comes due on the calendar alone."""
    [arc] = CANON.arcs
    for beat in arc.beats:
        assert len(beat.ways) >= 2, beat.id
        effects = [w.effects.model_dump_json() for w in beat.ways]
        assert len(set(effects)) == len(effects), beat.id
        assert all(w.effects.flags for w in beat.ways), beat.id  # Each way leaves a lasting mark.
        missed = beat.on_missed
        assert missed.rumour and (missed.clocks or missed.flags), beat.id
    assert any(b.when.startswith("day >=") and " and " not in b.when for b in arc.beats)


def test_the_first_beat_comes_due_early_in_cinder_ford() -> None:
    """Owner's answer: early, within the first few days."""
    sim = sworn()
    assert sim.state.region == "ford_reaches"
    sim = _days(sim, 2)
    assert "rt_landing" in sim.state.beats_due and sim.state.beats_due["rt_landing"] == 2
    material = due_material(sim.state, WORLD)
    assert "- Beat rt_landing (The Rooks' Toll, DUE, 5 days left)" in material
    assert "Ways through: expose (" in material and "; settle (" in material
    assert "Way back: beat:rt_landing" in material


def test_an_ignored_arc_ends_in_the_toll_war() -> None:
    """Nobody takes part: each beat runs out off-screen, the Toll War clock fills and its written effects run
    (D-146, D-147)."""
    sim = _days(sworn(), 40)
    state = sim.state
    assert {
        b: state.beats.get(b) for b in ("rt_landing", "rt_copyist", "rt_riders", "rt_hearing")
    } == dict.fromkeys(("rt_landing", "rt_copyist", "rt_riders", "rt_hearing"), "missed")
    assert state.flags.get("story.rooks_hale_post") is True
    assert "grain_war" in state.clocks_filled and state.flags.get("story.toll_war") is True
    assert state.beats.get("rt_burned_wagon") == "missed"  # On the calendar alone, before the hearing.
    assert "rt_iron_answer" not in state.beats_due  # The war is Kaulgard's answer: the envoy never comes.


def _due_landing() -> Simulation:
    sim = _days(sworn(), 2)
    sim.checks["insight"] = Outcome.SUCCESS
    return sim


def test_done_needs_a_way_and_runs_on_done_then_the_way() -> None:
    sim = _due_landing()
    args: dict[str, Any] = {"beat_id": "rt_landing", "outcome": "done", "reason": "tested the weights"}
    refused = apply_tool(sim, "record_beat", args)
    assert not refused.accepted and "say which way rt_landing was done: expose, settle" in refused.reason
    refused = apply_tool(sim, "record_beat", {**args, "way": "bribe"})
    assert not refused.accepted and "has no way bribe" in refused.reason
    before = dict(sim.state.standing)
    assert apply_tool(sim, "record_beat", {**args, "way": "expose"}).accepted
    state, notable, slight = sim.state, CANON.rewards.standing["notable"], CANON.rewards.standing["slight"]
    assert state.beats["rt_landing"] == "done" and state.beat_ways == {"rt_landing": "expose"}
    assert state.flags["story.rooks_weights_exposed"] is True and "story.rooks_quiet_deal" not in state.flags
    assert state.standing["veshra"] - before.get("veshra", 0) == notable
    assert state.standing["hale"] - before.get("hale", 0) == -slight
    assert {"veshra", "ironmarch", "hale"} <= sim.standing_causes  # Witnessed: the player took part.


def test_a_failed_beat_takes_no_way_and_a_bounty_takes_none() -> None:
    sim = _due_landing()
    args = {"beat_id": "rt_landing", "outcome": "failed", "reason": "came to blows", "way": "expose"}
    refused = apply_tool(sim, "record_beat", args)
    assert not refused.accepted and "has no way expose for failed" in refused.reason
    refused = apply_tool(
        sim, "record_beat", {"beat_id": "grain_tally", "outcome": "done", "reason": "x", "way": "a"}
    )
    assert not refused.accepted and "only a story beat that lists ways" in refused.reason
    del args["way"]
    clock = sim.state.clocks.get("grain_war", 2)
    assert apply_tool(sim, "record_beat", args).accepted  # No on_failed: on_missed runs.
    assert sim.state.clocks["grain_war"] == clock + 1 and sim.state.beat_ways == {}


def test_a_later_beat_reads_the_way_taken() -> None:
    raw: dict[str, Any] = yaml.safe_load(ARC.read_text(encoding="utf-8"))
    raw["beats"][1]["when"] = 'way.rt_landing == "settle"'
    assert arc_problems((Arc.model_validate(raw),), CANON.model_copy(update={"arcs": ()}), FLAGS) == []
    sim = _due_landing()
    assert apply_tool(
        sim, "record_beat", {"beat_id": "rt_landing", "outcome": "done", "reason": "r", "way": "settle"}
    )
    data = CANON.model_copy(update={"arcs": (Arc.model_validate(raw),)})
    sim = Simulation(sim.state, sim.rng, sim.rules.__class__(data, sim.rules.flag_setters), sim.turn + 1)
    mark_due(sim)
    assert "rt_copyist" in sim.state.beats_due


@pytest.mark.parametrize(
    "change, problem",
    [
        (lambda b: b.update(ways=b["ways"][:1]), "one way is no choice"),
        (lambda b: b["ways"][1].update(id=b["ways"][0]["id"]), "way expose used twice"),
        (
            lambda b: b["ways"][0]["effects"].update(standing={"nobody": "+slight"}),
            "way expose: unknown Standing",
        ),
        (
            lambda b: b.update(when='way.rt_copyist == "x"'),
            "reads way.rt_copyist",
        ),  # A beat with no ways yet.
    ],
)
def test_bad_ways_are_refused_at_load(change: Any, problem: str) -> None:
    raw: dict[str, Any] = yaml.safe_load(ARC.read_text(encoding="utf-8"))
    raw["beats"][1]["ways"] = []  # rt_copyist: no ways, for the last case.
    change(raw["beats"][0])
    problems = arc_problems((Arc.model_validate(raw),), CANON.model_copy(update={"arcs": ()}), FLAGS)
    assert any(problem in p for p in problems), problems


def test_the_way_replays_and_old_saves_load() -> None:
    state = GameState()
    payload = {"beat": "rt_landing", "arc": "rooks_toll", "name": "x", "outcome": "done", "reason": "r"}
    apply_event(state, "beat_recorded", {**payload, "way": "settle"})
    assert state.beat_ways == {"rt_landing": "settle"}
    apply_event(state, "beat_recorded", {**payload, "beat": "grain_tally"})  # No way: a bounty, as before.
    assert state.beat_ways == {"rt_landing": "settle"}
    assert GameState.model_validate({}).beat_ways == {}
