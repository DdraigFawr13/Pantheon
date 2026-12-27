"""M4.S6 (D-135, D-148, owner round questions-arc-1), as MF11.S2 changed it (D-236): the first canon story and
ways through a step.

The arc's text is kept from the owner (AGENTS.md, D-135 (1)): these tests read ids, counts and effects only.
"""

from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import stories
from pantheon.engine.calendar import pass_time
from pantheon.engine.checks import Outcome
from pantheon.engine.due import mark_due
from pantheon.engine.state import GameState, apply_event
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.narrator.assemble import due_material
from pantheon.world.arcs import arc_problems
from pantheon.world.schemas import Arc
from pantheon.world.yamlio import read_yaml
from tests.conftest import WORLD
from tests.engine.test_tools import sworn

assert WORLD.data is not None
CANON = WORLD.data
FLAGS = set(WORLD.flags)
ARC = Path(__file__).parents[1] / "world" / "arcs" / "rooks_toll.yaml"
DAY = 1440
TOLL = next(a for a in CANON.arcs if a.id == "rooks_toll")


def _next(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def _days(sim: Simulation, days: int) -> Simulation:
    """Let `days` pass one at a time, settling after each, as play does before every commit."""
    for _ in range(days):
        pass_time(sim, DAY, "day", "a day elsewhere")
        stories.settle(sim)
        mark_due(sim)
        sim = _next(sim)
    return sim


def _begun() -> Simulation:
    """The turn after the player took the story up."""
    sim = sworn()
    sim.emit("story_begun", {"story": "rooks_toll", "name": "x", "adopted": False, "turn": sim.turn})
    stories.settle(sim)
    return _next(sim)


def test_canon_has_the_approved_outline() -> None:
    """Owner round questions-arc-1: outline A, 6 beats in the Ford Reaches, Veshra and Kaul, Hale, the
    Ironmarch and the Tallyhouse, and the Toll War clock; nothing else."""
    arc = TOLL
    assert (arc.id, arc.region, len(arc.beats)) == ("rooks_toll", "ford_reaches", 6)
    effects = [
        e for b in arc.beats for e in (b.on_done, b.on_failed, b.on_missed, *(w.effects for w in b.ways)) if e
    ]
    assert {k for e in effects for k in e.standing} == {"veshra", "kaul", "hale", "ironmarch", "tallyhouse"}
    effects += [e.effects for e in (*arc.endings, arc.left)]
    assert {k for e in effects for k in e.clocks} == {"grain_war"}
    assert all(k.startswith("story.rooks_") for e in effects for k in e.flags)


def test_every_beat_has_two_ways_through_that_differ_and_the_world_moves_unasked() -> None:
    """D-135 (2): at least two ways through each beat, with different lasting effects; a failed one still
    changes the world. No step waits for a date or runs out, and the story asks from Level 3 (D-236)."""
    arc = TOLL
    for beat in arc.beats:
        assert len(beat.ways) >= 2, beat.id
        effects = [w.effects.model_dump_json() for w in beat.ways]
        assert len(set(effects)) == len(effects), beat.id
        assert all(w.effects.flags for w in beat.ways), beat.id  # Each way leaves a lasting mark.
        missed = beat.on_missed
        assert missed.rumour and (missed.clocks or missed.flags), beat.id
        assert beat.on_failed is not None or missed, beat.id
    assert all("day" not in b.when and b.expires is None and b.proof == "choice" for b in arc.beats)
    assert arc.beats[0].when == "" and "steps >= 3" in arc.start.when


def test_the_first_step_opens_with_the_players_yes_in_cinder_ford() -> None:
    """Owner's answer: early. It opens as soon as the player takes the story up, on any day."""
    sim = _begun()
    assert sim.state.region == "ford_reaches" and sim.state.day == 0
    assert set(sim.state.beats_due) == {"rt_landing"}
    material = due_material(sim.state, WORLD, sim.turn)
    assert "- Step rt_landing (" in material
    assert "Ways through: expose (" in material and "; settle (" in material
    assert "Way back: story:rooks_toll" in material


def test_a_story_that_goes_wrong_at_every_step_ends_in_the_toll_war() -> None:
    """Every step fails: the Toll War clock fills, the story ends with it in the same turn, and the clock's
    written effects run after (D-146, D-147, D-236). Left alone, the same story moves nothing."""
    alone = _days(sworn(), 40).state  # Nobody took it up: only the season moves the clock, as before.
    assert not alone.beats and not alone.beats_due and "grain_war" not in alone.clocks_filled
    sim = _begun()
    for step in ("rt_landing", "rt_copyist", "rt_riders", "rt_burned_wagon", "rt_hearing"):
        assert sim.state.story is not None and step in sim.state.story.opened
        args = {"beat_id": step, "outcome": "failed", "reason": "r"}
        assert apply_tool(sim, "record_beat", args).accepted
        stories.settle(sim)
        mark_due(sim)
        sim = _next(sim)
    state = sim.state
    assert state.story is None and state.stories["rooks_toll"].ending == "war"
    assert state.flags.get("story.rooks_hale_post") is True and state.day == 0
    assert "grain_war" in state.clocks_filled and state.flags.get("story.toll_war") is True
    assert "rt_iron_answer" not in state.beats_due  # The war is Kaulgard's answer: the envoy never comes.


def _due_landing() -> Simulation:
    sim = _begun()
    sim.checks["insight"] = Outcome.SUCCESS
    return sim


def test_done_needs_a_way_and_runs_on_done_then_the_way() -> None:
    sim = _due_landing()
    args: dict[str, Any] = {"beat_id": "rt_landing", "outcome": "done", "reason": "tested the weights"}
    refused = apply_tool(sim, "record_beat", args)
    assert not refused.accepted and "say which way rt_landing was done: expose, settle" in refused.reason
    refused = apply_tool(sim, "record_beat", {**args, "way": "bribe"})
    assert not refused.accepted and "has no way bribe" in refused.reason
    refused = apply_tool(sim, "record_beat", {**args, "way": "expose"})
    assert not refused.accepted and "expose needs short_scales" in refused.reason  # D-236 (MF11.S3).
    assert apply_tool(sim, "find_truth", {"truth": "short_scales", "clue": 1}).accepted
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
    raw: dict[str, Any] = read_yaml(ARC.read_text(encoding="utf-8"))
    raw["beats"][1]["when"] = 'way.rt_landing == "settle"'
    assert arc_problems((Arc.model_validate(raw),), CANON.model_copy(update={"arcs": ()}), FLAGS) == []
    sim = _due_landing()
    assert apply_tool(
        sim, "record_beat", {"beat_id": "rt_landing", "outcome": "done", "reason": "r", "way": "settle"}
    )
    data = CANON.model_copy(update={"arcs": (Arc.model_validate(raw),)})
    sim = Simulation(sim.state, sim.rng, sim.rules.__class__(data, sim.rules.flag_setters), sim.turn + 1)
    stories.settle(sim)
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
    raw: dict[str, Any] = read_yaml(ARC.read_text(encoding="utf-8"))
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
