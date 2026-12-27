"""Hooks the engine can read (M4.S1, D-135, `docs/specs/branching.md` D3).

A hook may carry a structured `due`: a precondition in the reveal-gate language (`world/gates.py`),
widened with `day`, `steps`, `place`, `town`, `region`, `clock.<id>`, `hook.<id>.resolved` and `beat.<id>`.
After every commit `mark_due` checks each open hook with a `due`; the first time it holds the engine emits
`hook_due {"hook_id", "day"}`, and the narrator's material lists that hook first. A hook stays due once
marked. Free-text `due_condition` stays the narrator's words; hooks without `due` behave as before.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import grudges, jobs, rare_story_state, vows
from pantheon.engine.calendar import clock_value
from pantheon.engine.clocks import fill_clocks
from pantheon.engine.reveal import gate_view
from pantheon.engine.state import GameState, StoryPast, StoryRun
from pantheon.engine.timeline import Simulation
from pantheon.world.gates import GateError, Node, evaluate, parse
from pantheon.world.schemas import GameData

_PLAIN = ("tier", "level", "steps", "day", "place", "town", "region")


def precondition_view(state: GameState, data: GameData) -> dict[str, Any]:
    """The paths a precondition may read: the reveal-gate view plus the M4 paths."""
    return {
        **gate_view(state),
        "day": state.day,
        "steps": state.steps,
        "place": state.place,
        "town": jobs.town_of(state, data),
        "region": state.region,
        "clock": {c.id: clock_value(state, data, c.id) for c in data.clocks},
        "hook": {str(h.id): {"resolved": h.resolved} for h in state.hooks},
        "beat": dict(state.beats),
        "way": dict(state.beat_ways),
        # The running story's own; a hook may not read them, since it can outlive the story (D-236).
        **own_paths(state.story),
    }


def own_paths(story: StoryRun | StoryPast | None) -> dict[str, Any]:
    """What only this story's own conditions read: its truths, whether its lead foe fell (D-263), and how
    far a loop story is (D-264)."""
    truths, beaten = (story.truths, story.beaten) if story is not None else ((), ())
    loop = story.loop if story is not None else None
    found: dict[str, Any] = {"truth": dict.fromkeys(truths, True), "beaten": dict.fromkeys(beaten, True)}
    return {**found, "pass": loop.n} if loop is not None else found


def _path_problem(path: str, state: GameState, data: GameData, own_id: int) -> str | None:
    head, _, rest = path.partition(".")
    if head in _PLAIN and not rest:
        return None
    if head == "flags" and rest:
        return None
    if head == "standing":
        return None if rest in data.god_ids() or rest in data.faction_ids() else f"no god or faction {rest}"
    if head == "clock":
        return None if rest in {c.id for c in data.clocks} else f"no clock {rest}"
    if head in ("beat", "way") and rest and "." not in rest:
        return None
    if head == "hook":
        number, _, field = rest.partition(".")
        if field != "resolved" or not number.isdigit():
            return f"{path}: a hook path is hook.<id>.resolved"
        return None if 1 <= int(number) < own_id else f"no hook {number}"
    return (
        f"{path} is not a path a due can read (tier, level, steps, day, place, town, region, flags.<key>, "
        "standing.<id>, clock.<id>, hook.<id>.resolved, beat.<id>, way.<id>); write text values in quotes, "
        'as place == "cinder_ford"'
    )


def parse_due(text: str, state: GameState, data: GameData) -> Node:
    """Parse a hook's `due` against the current state, or raise GateError naming what is wrong."""
    try:
        node = parse(text)
    except GateError as exc:
        raise GateError(f"due does not parse: {exc}") from exc
    own_id = len(state.hooks) + 1  # The hook being registered; it may name only earlier ones.
    problems = [p for p in (_path_problem(path, state, data, own_id) for path in sorted(node.paths())) if p]
    if problems:
        raise GateError("; ".join(problems))
    return node


def mark_due(sim: Simulation) -> None:
    """First fill each clock that came full (`clock_filled` and its written effects, M4.S4); then emit
    `hook_due` for each open hook whose `due` now holds and was not due before, in id order. Jobs and small
    rifts come before all of it, since a rift left alone may fill a clock (MF.S4); then foes with a grudge,
    whose hooks may be due (MF.S7), and vows that can no longer be kept (MF.S9)."""
    jobs.refresh(sim)
    grudges.refresh(sim)
    vows.release(sim)
    fill_clocks(sim)
    waiting = [h for h in sim.state.hooks if h.due and h.due_day is None and not h.resolved]
    waiting = [h for h in waiting if not rare_story_state.waits(sim.state, h.id)]  # Frozen Sleep (D-208).
    if not waiting:
        return
    view = precondition_view(sim.state, sim.rules.data)
    for hook in waiting:
        assert hook.due is not None
        if evaluate(parse(hook.due), view):
            sim.emit("hook_due", {"hook_id": hook.id, "day": sim.state.day})
