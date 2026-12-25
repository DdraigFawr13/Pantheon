"""Where you left off (MF.S2, D-164): who is waiting on the player and why, picked from the save.

The page shows it after a break. It reads only the threads the Journal already lists, never a hook's
`due_condition` or `due`, and leaves out threads an arc beat or a clock registered. Due threads come
first, then the nearest deadline, then the newest, one a person. A written story under way stands before them
all (D-236). A thread that names no one shows only when
it is due, has a deadline or is the newest: old saves hold many threads the story settled and nothing closed.
"""

from __future__ import annotations

from dataclasses import dataclass

from pantheon.engine.calendar import day_and_month
from pantheon.engine.oaths import god_of, oath_of
from pantheon.engine.state import GameState, Hook
from pantheon.world.schemas import GameData

SHOWN = 3
_HIDDEN_SOURCES = ("beat:", "clock:", "story:")  # `arcs.run_effects` causes: kept from the owner (D-135).
_CREATION = "character creation"
_ENGINE_SOURCES = (*_HIDDEN_SOURCES, _CREATION, "first Oath sworn", "Dual Offer:")


@dataclass(frozen=True)
class Waiting:
    who: str  # Empty when the thread names no one.
    why: str
    when: str  # "by 7 Seedtide", or empty with no deadline.
    after: str  # The player's choice that led to it, in the narrator's words, or empty.


@dataclass(frozen=True)
class LeftOff:
    waiting: tuple[Waiting, ...]
    more: int  # Open threads the card does not show; the Journal lists them all.


def dated(hook: Hook) -> str:
    """A thread as the player reads it, with the date it must be done by when it has one (D-223)."""
    if not hook.shown or not hook.deadline_day:
        return hook.shown
    date = day_and_month(hook.deadline_day)
    return hook.shown if date in hook.shown else f"{hook.shown} (by {date})"


def _who(hook: Hook, data: GameData) -> str:
    if hook.bounty:
        bounty = next((b for b in data.bounties if b.id == hook.bounty), None)
        faction = next((f for f in data.factions if bounty and f.id == bounty.poster), None)
        return faction.name if faction else ""
    if hook.petition_god:
        return god_of(data, hook.petition_god).name
    if hook.burden_test:
        oath = oath_of(data, hook.burden_test)
        return god_of(data, oath.god).name if oath else ""
    return hook.who


def _waiting(hook: Hook, data: GameData) -> Waiting:
    who = _who(hook, data)
    text = hook.wants or hook.shown.removeprefix("Bounty: ").removeprefix(f"{who} asks: ")
    engine_made = hook.bounty or hook.job or hook.past or hook.written or hook.petition_god or hook.oath_hook
    after = "" if engine_made or hook.source_choice.startswith(_ENGINE_SOURCES) else hook.source_choice
    after = "" if after == text else after
    when = ""
    if hook.deadline_day:
        when = f"by {day_and_month(hook.deadline_day)}"
    return Waiting(who, text, when, after)


def left_off(state: GameState, data: GameData) -> LeftOff:
    """Up to three open threads that wait on the player, and how many more the Journal holds."""
    open_hooks = [h for h in state.hooks if h.shown and not h.resolved]
    ours = [h for h in open_hooks if not h.source_choice.startswith(_HIDDEN_SOURCES)]
    newest = max((h.id for h in ours if h.source_choice != _CREATION), default=None)

    def order(hook: Hook) -> tuple[int, int, int]:
        if hook.due_day is not None:
            return 0, hook.due_day, hook.id
        if hook.deadline_day:
            return 1, hook.deadline_day, hook.id
        return 2, -hook.id, 0

    shown: list[Waiting] = []
    named: set[str] = set()
    for hook in sorted(ours, key=order):
        who = _who(hook, data).casefold()
        if who in named:
            continue
        if not who and hook.due_day is None and not hook.deadline_day and hook.id != newest:
            continue
        if who:
            named.add(who)
        shown.append(_waiting(hook, data))
    arc = data.arc_of(state.story.id) if state.story is not None else None
    story = (Waiting(arc.name, arc.offer, "", ""),) if arc is not None else ()
    threads = tuple(shown[: SHOWN - len(story)])
    return LeftOff((*story, *threads), len(open_hooks) - len(threads))
