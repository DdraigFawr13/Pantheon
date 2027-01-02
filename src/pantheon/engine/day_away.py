"""What comes up while the character rests for a day or is away (MF22.S13, D-321).

A full rest outside a rift jumps to the next morning in one call, and nothing asked what happened meanwhile.
So the engine picks one or two things the character already knows of, a thread that waits and a person who may
come by, and now and then a quiet day. The brief tells the narrator, and `session finish` looks once whether
the scene has it. The pick hangs on the save alone and rolls nothing, so no seed moves.

It also keeps what ran out while time passed and no scene told (`lapsed`), for the next brief.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass

from pantheon.engine import leftoff, rare_story_state
from pantheon.engine.state import GameState, Hook, Npc
from pantheon.engine.timeline import Simulation
from pantheon.world.names import name_words
from pantheon.world.schemas import GameData

CAME_UP, QUIET = "day_away", "quiet_day"  # The two events.
# What a day holds, in turn: the third and the last of five differ, so visits make no pattern.
SHAPES = ("both", "thread", "both", "quiet", "person")
SOON = 3  # Days before a last day from which a thread comes first, on a quiet day too.
MOST_LAPSED = 3
# How the engine closes what nobody came for. A promise's maker, a vow or a story has words of its own.
_RAN_OUT = {
    "they moved on": "they have moved on",
    "the moment passed": "the moment for it has passed",
    "past the day promised": "the day it was promised for has passed",
}
_WORD = re.compile(r"[^\W\d_]{4,}")
_LABEL = re.compile(r"^(?:Debt|Complication|Sign|Bounty|Job): ")
_PLAIN = frozenset({"that", "this", "with", "from", "have", "been", "will", "they", "them", "their", "your"})


@dataclass(frozen=True)
class Day:
    """What one day away holds. Both empty on a quiet day."""

    thread: Hook | None = None
    person: Npc | None = None

    @property
    def quiet(self) -> bool:
        return self.thread is None and self.person is None

    @property
    def keys(self) -> list[str]:
        """What is remembered of it, so that the next day brings something else."""
        thread = [f"hook:{self.thread.id}"] if self.thread is not None else []
        return [*thread, *([f"npc:{self.person.id}"] if self.person is not None else [])]


def _urgent(state: GameState, hook: Hook) -> bool:
    near = bool(hook.deadline_day) and hook.deadline_day - state.day <= SOON
    return hook.due_day is not None or near


def _threads(state: GameState) -> list[Hook]:
    """Open threads that the character knows of and no other rule brings up by itself."""
    hidden = leftoff.HIDDEN_SOURCES
    return [
        h
        for h in state.hooks
        if h.shown
        and not (h.resolved or h.past or h.hunt or h.grudge or h.tests_vow or h.companion_step)
        and h.deal is None
        and not h.source_choice.startswith(hidden)
        and not rare_story_state.waits(state, h.id)
        and h.region in ("", state.region)
    ]


def _people(state: GameState, data: GameData, there: Collection[str]) -> list[Npc]:
    """Who could come by: known, near, and not with the character already."""
    rival = data.rival.id if data.rival else None
    side = state.companion.npc if state.companion is not None else None
    return [
        n
        for n in state.npcs
        if n.id not in (rival, side)
        and not n.away
        and not n.dead
        and n.disposition != "hostile"
        and n.region in (None, state.region)
        and not rare_story_state.in_ice(state, n.id)
        and n.name.casefold() not in there
    ]


def of(state: GameState, data: GameData) -> Day | None:
    """What a day that passes from here holds, or None where no such day can be told. In a rift it is told too:
    one turn may climb out and sleep, as `Stair`'s turn 73 did."""
    if (
        not state.created
        or state.dead
        or state.downed
        or state.fall_waits
        or state.in_trial
        or state.fight is not None
        or state.in_story_rift
        or state.wonders.dead_since is not None
    ):
        return None

    def last(key: str) -> int:
        return state.came_up.index(key) if key in state.came_up else -1

    shape = SHAPES[state.days_away % len(SHAPES)]
    turned = -1 if state.days_away % 2 else 1  # The oldest thread one day, the newest the next.
    threads = sorted(
        _threads(state),
        key=lambda h: (not _urgent(state, h), last(f"hook:{h.id}"), turned * h.id),
    )
    thread = threads[0] if threads else None
    if thread is not None and shape in ("quiet", "person") and not _urgent(state, thread):
        thread = None
    if shape == "quiet":
        return Day(thread)
    there = {p.name.casefold() for p in state.moment.here} if state.moment is not None else set()
    people = _people(state, data, there)
    if thread is not None:
        people = [n for n in people if n.name.casefold() != thread.who.casefold()]
    people.sort(key=lambda n: (last(f"npc:{n.id}"), -max(n.turn, n.seen), n.id))
    person = people[0] if people and shape in ("both", "person") else None
    if thread is None and person is None and threads:  # Nobody is near: something still waits.
        thread = threads[0]
    return Day(thread, person)


def begin(sim: Simulation) -> None:
    """A turn begins: fix what its day would hold, so that the brief and the calls after it agree."""
    sim.day_away = of(sim.state, sim.rules.data)
    sim.lapses_told = bool(lines(sim.state))


def passes(sim: Simulation) -> None:
    """A night's sleep or whole days are about to pass. Once a turn."""
    if sim.day_away is None or any(type_ in (CAME_UP, QUIET) for type_, _ in sim.events):
        return
    sim.emit(QUIET if sim.day_away.quiet else CAME_UP, {"keys": sim.day_away.keys})


def _words(day: Day) -> set[str]:
    said: set[str] = set()
    names = [day.person.name if day.person else "", day.thread.who if day.thread else ""]
    for name in names:
        said |= {w for w in name_words(name) if len(w) > 2}
    if day.thread is not None:
        about = _LABEL.sub("", f"{day.thread.shown}").casefold()
        said |= {w[:5] for w in _WORD.findall(about) if w not in _PLAIN}
    return said


def told_in(day: Day, prose: str) -> bool:
    """Whether a scene seems to have any of it: a name, or a word of what the thread is about."""
    heard = prose.casefold()
    return day.quiet or any(re.search(rf"\b{re.escape(word)}", heard) for word in _words(day))


def held(day: Day) -> str:
    """The thread and the person, for the narrator."""
    found = []
    if day.thread is not None:
        who = f" ({day.thread.who})" if day.thread.who else ""
        found.append(f"hook {day.thread.id}{who}, “{leftoff.dated(day.thread).rstrip('.')}”")
    if day.person is not None:
        found.append(f"{day.person.name}, {day.person.role}, who comes by for a reason of their own")
    return "; and ".join(found)


def settle(sim: Simulation) -> None:
    """At the end of a story turn: what ran out in it, for the next brief; what this one told is gone."""
    state = sim.state
    closed = {p["hook_id"]: p["reason"] for t, p in sim.events if t == "hook_closed"}
    lapsed = [
        f"“{h.shown.rstrip('.')}”: {_RAN_OUT[closed[h.id]]}"
        for h in state.hooks
        if h.shown and closed.get(h.id) in _RAN_OUT
    ][-MOST_LAPSED:]
    if not sim.lapses_told:  # No brief has had them yet, as in a rift or a fight.
        lapsed = [*state.lapsed, *lapsed][-MOST_LAPSED:]
    if lapsed != state.lapsed:
        sim.emit("lapses_noted", {"lapsed": lapsed})


def lines(state: GameState) -> list[str]:
    """For the narrator: what ran out while nobody was looking."""
    if not state.lapsed or state.fight is not None or state.rift is not None or state.in_trial:
        return []
    return [
        f"Ran out meanwhile, and no scene has told it: {'; '.join(state.lapsed)}. Let the character hear it "
        "in passing, from somebody who would know, in a sentence."
    ]
