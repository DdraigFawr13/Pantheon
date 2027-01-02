"""Where you left off (MF.S2, D-164): what was going on and who was there, as the narrator told it with the
turn (D-242), and who is waiting on the player and why, picked from the save.

The page shows it after a break. It reads only the threads the Journal already lists, never a hook's
`due_condition` or `due`, and leaves out threads an arc beat or a clock registered. Due threads come
first, then the nearest deadline, then the newest, one a person. A written story under way stands before them
all (D-236). A thread that names no one shows only when
it is due, has a deadline or is the newest: old saves hold many threads the story settled and nothing closed.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from typing import Any

from pantheon.engine import companion, jobs, story_where
from pantheon.engine.calendar import day_and_month
from pantheon.engine.oaths import god_of, oath_of
from pantheon.engine.state import GameState, Hook, Npc, Present
from pantheon.engine.trust import find
from pantheon.world.schemas import GameData

SHOWN = 3
HERE_MOST = 5  # People in a scene that the card can name.
# "Osk" or "Osk, the miller's boy": one name, and what follows a comma is no second name.
_ONE_PERSON = re.compile(
    r"(?!.*(?:\band\b|&))(?!(?i:nobody|no one|none|alone|just|only)\b)"
    r"(?:(?:the|a|an) |(?=[^\W\d_a-z]))[^,\n]+(?:, *[a-z][^,\n]*)?",
    re.DOTALL,
)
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
    now: str = ""  # What was going on when the turn on the page ended; empty when nobody told it.
    here: tuple[Present, ...] = ()  # Who was there.


def dated(hook: Hook) -> str:
    """A thread as the player reads it, with the date it must be done by when it has one (D-223)."""
    if not hook.shown or not hook.deadline_day:
        return hook.shown
    date = day_and_month(hook.deadline_day)
    return hook.shown if date in hook.shown else f"{hook.shown} (by {date})"


@dataclass(frozen=True)
class Deadline:
    text: str
    day: int  # The last day it can still be done.
    hook: int | None = None  # The thread it comes from, if it is one.


def _has_last_day(state: GameState, hook: Hook) -> bool:
    """Whether an open thread that the player knows of has a date. A finished job only waits for its pay."""
    if hook.resolved or not hook.shown or hook.source_choice.startswith(_HIDDEN_SOURCES):
        return False
    job = jobs.held(state, hook.job)
    return hook.deadline_day > 0 and not (job is not None and not jobs.needs(job))


def deadlines(state: GameState, data: GameData) -> list[Deadline]:
    """Everything the player knows of that has a last day, the soonest first (MF21.S7c, D-309): threads with a
    date, jobs and promises among them, a god's offer of an Oath, and the search for a companion left behind.
    `weeks.warnings` warns of the same things when a week would miss them. A day that has passed is
    nobody's last day any more, so what had it goes on waiting in the other list."""
    out = [Deadline(h.shown, h.deadline_day, h.id) for h in state.hooks if _has_last_day(state, h)]
    for oath_id, made in state.offered_on.items():
        oath = oath_of(data, oath_id)
        if oath is not None:
            lapses = made + data.rewards.oath.offer_days
            out.append(Deadline(f"{god_of(data, oath.god).name}'s offer of the {oath.name}", lapses))
    held, side = state.companion, companion.beside(state)
    if held is not None and side is not None and held.search_until is not None:
        returns = side.person is None and any(t.returns for t in companion.tricks_of(state, data))
        if not returns:  # A beast that finds its way back is never lost.
            out.append(Deadline(f"Find {side.name}, who was left behind", held.search_until))
    return sorted((d for d in out if d.day >= state.day), key=lambda d: d.day)


def commitments(state: GameState, name: str) -> list[str]:
    """What the character still owes somebody by their word, as the player reads it."""
    return [
        dated(h)
        for h in state.hooks
        if h.promise and h.shown and not h.resolved and h.who.casefold() == name.casefold()
    ]


def listed(said: Any) -> Any:
    """People given in one line, "Tam; Osk, the miller's boy", as the list they plainly are (MF17.S5). A line
    that could be read two ways, such as "Tam, Osk" or "Tam and Osk", is left as it is, to be refused."""
    if not isinstance(said, str):
        return said
    entries = [entry.strip() for entry in said.split(";") if entry.strip()]
    return entries if all(_ONE_PERSON.fullmatch(entry) for entry in entries) else said


def present(state: GameState, said: Iterable[str]) -> list[Present]:
    """Who the narrator says is there, each written "name, what they are". Leaves out the character, anybody
    out of reach for good, and a name given twice."""
    found: dict[str, Present] = {state.name.casefold(): Present(name=state.name)}
    for words in said:
        name, _, role = (part.strip() for part in " ".join(words.split()).partition(","))
        person = find(state, name)
        if not name or (person is not None and person.away):
            continue
        shown = Present(name=person.name if person else name, role="" if person else role.rstrip("."))
        found.setdefault(shown.name.casefold(), shown)
    return list(found.values())[1:]


def _role(person: Npc, data: GameData) -> str:
    """What somebody is, in words: a Vessel's card holds the id of its god."""
    kind, _, god = person.role.partition(":")
    if kind.strip().lower() != "vessel" or not god:
        return person.role
    return f"Vessel of {god_of(data, god.strip().lower()).name}"


def _here(state: GameState, data: GameData) -> tuple[Present, ...]:
    cards = [(p, find(state, p.name)) for p in (state.moment.here if state.moment else [])]
    return tuple(Present(name=p.name, role=_role(n, data)) if n else p for p, n in cards)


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


def _waiting(state: GameState, hook: Hook, data: GameData) -> Waiting:
    who = _who(hook, data)
    if hook.job and (job := jobs.held(state, hook.job)) is not None and not jobs.needs(job):
        return Waiting(who, "The job is finished. Any Tallyhouse board pays it.", "", "")
    text = hook.wants or hook.shown.removeprefix("Bounty: ").removeprefix(f"{who} asks: ")
    engine_made = hook.bounty or hook.job or hook.past or hook.written or hook.petition_god or hook.oath_hook
    after = "" if engine_made or hook.source_choice.startswith(_ENGINE_SOURCES) else hook.source_choice
    after = "" if after == text else after
    when = ""
    if hook.deadline_day:
        when = f"by {day_and_month(hook.deadline_day)}"
    return Waiting(who, text, when, after)


def left_off(
    state: GameState, data: GameData, turn: int | None = None, without: Collection[int | None] = ()
) -> LeftOff:
    """Up to three open threads that wait on the player, and how many more the Journal holds. With the `turn`
    on the page, also how that turn ended; a moment of an earlier one is over, so it stays out.
    `without` leaves out the threads that stand in the list of deadlines, by their ids."""
    open_hooks = [h for h in state.hooks if h.shown and not h.resolved and h.id not in without]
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
        shown.append(_waiting(state, hook, data))
    held = state.story.id if state.story is not None else state.story_closing
    if held is None and state.story_apart is not None:  # Between two meetings, and no other is there (D-263).
        held = state.story_apart.id
    arc = data.arc_of(held) if held is not None else None
    between = arc is not None and state.story_apart is not None and arc.id == state.story_apart.id
    said = f"{arc.offer} {story_where.line(state, data)}" if arc is not None and between else ""
    story = (Waiting(arc.name, said or arc.offer, "", ""),) if arc is not None else ()
    threads = tuple(shown[: SHOWN - len(story)])
    waiting, more = (*story, *threads), len(open_hooks) - len(threads)
    if state.moment is None or state.moment.turn != turn:
        return LeftOff(waiting, more)
    return LeftOff(waiting, more, state.moment.now, _here(state, data))
