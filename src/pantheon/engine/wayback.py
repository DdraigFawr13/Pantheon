"""One way back every turn (M4.S3, D-135, D-145, spec `docs/specs/branching.md` D4).

While something is due, the engine picks the most urgent open thread: a due arc beat (nearest expiry first,
`arcs.due_beats`), then a hook the engine marked due (earliest first), then a filled clock, then the clock
that has moved furthest. The narrator's material names it as `Way back:`; `suggest_actions` is accepted only
if exactly one action carries `leads_to` with its id, and an engine-written turn (NAR-07) adds a template
action that leads there. This replaces D-048's prompt-only rule. Nothing applies in a fight, before the
Dual Offer is answered, or after death: those menus are not the player's open road.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pantheon.engine import arcs
from pantheon.engine.calendar import clock_value
from pantheon.engine.state import Action, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData

MAX_LABEL_WORDS = 12  # The same cap as a suggested action's label (`tools.MAX_ACTION_WORDS`).
_DIGITS = re.compile(r"\d")


@dataclass(frozen=True)
class WayBack:
    id: str  # The `leads_to` value: `beat:<id>`, `hook:<n>` or `clock:<id>`.
    line: str  # What the thread is, for the narrator's material.
    label: str  # The template action an engine-written turn offers.


def _label(prefix: str, text: str) -> str:
    """A short action line with no digits (the engine owns the numbers, D-030)."""
    words = f"{prefix} {_DIGITS.sub('', text)}".split()[:MAX_LABEL_WORDS]
    return " ".join(words).rstrip(".,;:")


def way_back(state: GameState, data: GameData) -> WayBack | None:
    """The most urgent due thread, or None when nothing is due or the menu is not the open road."""
    if not state.offer_resolved or state.fight is not None or state.dead:
        return None
    beats = arcs.due_beats(state, data)
    if beats:
        arc, beat = beats[0]
        return WayBack(f"beat:{beat.id}", f"{arc.name}: {beat.brief}", _label("Turn back to", arc.name))
    hooks = sorted(
        (h for h in state.hooks if h.due_day is not None and not h.resolved), key=lambda h: (h.due_day, h.id)
    )
    if hooks:
        hook = hooks[0]
        return WayBack(
            f"hook:{hook.id}", hook.description, _label("Follow up:", hook.shown or "what is still unsettled")
        )
    moved = []
    for order, clock in enumerate(data.clocks):
        value = clock_value(state, data, clock.id)
        if value >= clock.segments:
            moved.append((0, 0.0, order, clock))
        elif value > clock.start:
            moved.append((1, -(value - clock.start) / (clock.segments - clock.start), order, clock))
    if moved:
        clock = min(moved, key=lambda m: m[:3])[3]
        state_word = "has filled" if clock_value(state, data, clock.id) >= clock.segments else "is moving"
        return WayBack(f"clock:{clock.id}", f"{clock.name} {state_word}", _label("Look into", clock.name))
    return None


def ensure(sim: Simulation) -> None:
    """After an engine-written turn or dropped options: if a thread is due and no offered action leads to
    it, keep up to three of the offered actions and add the template one (NAR-07 never leaves the player
    without a way back)."""
    thread = way_back(sim.state, sim.rules.data)
    if thread is None or any(a.leads_to == thread.id for a in sim.state.suggested):
        return
    kept = [a for a in sim.state.suggested if a.leads_to is None][:3]
    template = Action(label=thread.label, leads_to=thread.id)
    sim.emit("actions_suggested", {"actions": [a.model_dump() for a in (*kept, template)]})
