"""One way back every turn (M4.S3, D-135, D-145, spec `docs/specs/branching.md` D4).

While something is due, the engine picks the most urgent open thread: the written story under way while a step
of it is open, or one that was near for long and nobody asked about (D-236); then a hook the engine marked due
(earliest first), then a filled clock, then the clock that has moved furthest. The narrator's material names
it as `Way back:`; `suggest_actions` is accepted only if exactly one action carries `leads_to` with its id,
and an engine-written turn (NAR-07) adds a template action that leads there. This replaces D-048's prompt-only
rule. Nothing applies in a fight, before the Dual Offer is answered, in a Trial (MF8.S10), or after death:
those menus are not the player's open road.

A thread the player leaves alone on `MAX_PASSED` menus in a row rests (MF8.S5, D-225): the next most urgent
one is asked for, or none. It wakes when the character comes back to its region, a clock when it moves, and
either when the player picks it after all. A written story also wakes when a truth is found or a step closes,
and never rests while the character is in its place (MF11.S5a). Until the character first reaches it, the road
there may take `MAX_ON_THE_ROAD` menus (MF11.S5d). While it rests it stays due, and stays in the
narrator's lists and the Journal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pantheon.engine import arcs, offers, stories
from pantheon.engine.calendar import clock_value
from pantheon.engine.state import Action, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData

MAX_LABEL_WORDS = 12  # The same cap as a suggested action's label (`tools.MAX_ACTION_WORDS`).
MAX_PASSED = 3  # Menus in a row that lead to a thread nobody takes, before it rests.
# The same for the story under way until the character first gets there: a journey's typed turns take no menu.
MAX_ON_THE_ROAD = 8
_DIGITS = re.compile(r"\d")


@dataclass(frozen=True)
class WayBack:
    id: str  # The `leads_to` value: `story:<id>`, `hook:<n>` or `clock:<id>`.
    line: str  # What the thread is, for the narrator's material.
    label: str  # The template action an engine-written turn offers.


def _label(prefix: str, text: str) -> str:
    """A short action line with no digits (the engine owns the numbers, D-030)."""
    words = f"{prefix} {_DIGITS.sub('', text)}".split()[:MAX_LABEL_WORDS]
    return " ".join(words).rstrip(".,;:")


def way_back(state: GameState, data: GameData) -> WayBack | None:
    """The most urgent due thread that does not rest, or None when there is none or the menu is not the open
    road."""
    if not state.offer_resolved or state.fight is not None or state.dead or state.in_trial:
        return None
    if (story := _story(state, data)) is not None and story.id not in state.way_rests:
        return story
    if state.story_holds and state.story is not None and not arcs.due_beats(state, data):
        return None  # Its next step comes by itself in a few turns, and nothing calls them away (MF11.S6).
    hooks = sorted(
        (
            h
            for h in state.hooks
            if h.due_day is not None and not h.resolved and f"hook:{h.id}" not in state.way_rests
        ),
        key=lambda h: (h.due_day, h.id),
    )
    if hooks:
        hook = hooks[0]
        return WayBack(
            f"hook:{hook.id}", hook.description, _label("Follow up:", hook.shown or "what is still unsettled")
        )
    moved = []
    for order, clock in enumerate(c for c in data.clocks if f"clock:{c.id}" not in state.way_rests):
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


def _story(state: GameState, data: GameData) -> WayBack | None:
    """The one written story: its most urgent open step, or the asking that nobody has brought up yet."""
    if steps := arcs.due_beats(state, data):
        arc, beat = steps[0]
        return WayBack(f"story:{arc.id}", f"{arc.name}: {beat.brief}", _label("Turn back to", arc.name))
    near = state.story_near
    if near is None or not near.waits or state.story_offer is not None or state.rift is not None:
        return None
    asked = data.arc_of(near.id)
    if asked is None:
        return None
    return WayBack(f"story:{asked.id}", f"{asked.name}: {asked.start.asks}", "See who is asking for help")


def _led_to(state: GameState) -> Action | None:
    """The approach on the menu that leads to a due thread."""
    return next((a for a in state.suggested if a.leads_to is not None), None)


def _home(state: GameState, data: GameData, thread: str) -> str:
    """The region that wakes a resting thread: an arc's own, or where the character met the hook."""
    kind, _, key = thread.partition(":")
    if kind == "story":
        arc = data.arc_of(key)
        return arc.region if arc is not None else ""
    if kind == "hook":
        return next((h.region for h in state.hooks if str(h.id) == key), "")
    return ""


def begin(sim: Simulation) -> None:
    """A turn begins: what its brief names as the way back, then whether the player's move takes it up."""
    thread = way_back(sim.state, sim.rules.data)
    sim.told_way = thread.id if thread is not None else ""
    led = _led_to(sim.state)
    # First-person credit belongs to the reminder only. Checks still use the unmodified input.
    if led is not None and (
        offers.says(led.label, sim.said) or offers.plain(sim.said) == f"i {offers.plain(led.label)}"
    ):
        turn = {"turn": sim.turn} if str(led.leads_to).startswith("story:") else {}
        sim.emit("way_taken", {"thread": led.leads_to, **turn})


def settle(sim: Simulation) -> None:
    """Before a commit: count the new menu's way back, and let the thread rest once it was offered on enough
    menus in a row (`_patience`). A menu that leads nowhere, such as a fight's, neither counts nor breaks
    the row, and neither does the running story's while the character is where it plays: whatever they type
    there, they are playing it (MF11.S5a)."""
    played = _played(sim.state, sim.rules.data)
    if played and played in {*sim.state.way_shown, *sim.state.way_rests}:
        sim.emit("way_woken", {"thread": played})
    if played and sim.state.story is not None and not sim.state.story.reached:
        sim.emit("story_reached", {"story": sim.state.story.id})
    led = _led_to(sim.state)
    if (
        led is None
        or led.leads_to in (None, played)
        or all(type_ != "actions_suggested" for type_, _ in sim.events)
    ):
        return
    menus = sim.state.way_shown.get(led.leads_to, 0) + 1
    rests = (
        {"rests": _home(sim.state, sim.rules.data, led.leads_to)}
        if menus >= _patience(sim.state, led.leads_to)
        else {}
    )
    sim.emit("way_shown", {"thread": led.leads_to, "menus": menus, **rests})


def _patience(state: GameState, thread: str) -> int:
    """How many menus in a row a thread may be passed over on before it rests."""
    ahead = state.story is not None and thread == f"story:{state.story.id}" and not state.story.reached
    return MAX_ON_THE_ROAD if ahead else MAX_PASSED


def _played(state: GameState, data: GameData) -> str:
    """The thread of the running story, while the character is in its place."""
    arc = data.arc_of(state.story.id) if state.story is not None else None
    return f"story:{arc.id}" if arc is not None and stories.in_its_place(state, data, arc) else ""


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
