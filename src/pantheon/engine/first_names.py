"""One first name, one person (D-240): nobody new shares the first name of somebody known.

A blind playtest met two Corwins and two Wennas, and the player lost track of who was who (F24, F48). An
invented person is refused such a name when they are introduced, and so is prose that gives one a surname.
Somebody the story has already named keeps their name, and so does everybody in `world/`. A refusal never
speaks of a person in `world/` whom the player may not know of: only `regions.yaml` names the well-known ones.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from pantheon.engine.state import GameState, Npc
from pantheon.world.names import name_words, same_name
from pantheon.world.schemas import GameData

# What may stand before a name, or in its place, and is no first name.
_TITLES = frozenset(
    (
        *("aunt", "brother", "captain", "commander", "cousin", "dame", "doctor", "elder", "father", "gaffer"),
        *("goodwife", "grandfather", "grandmother", "granny", "guildmaster", "high", "king", "lady", "lord"),
        *("madam", "master", "mayor", "miss", "mistress", "mother", "mr", "mrs", "nurse", "officer", "old"),
        *("prince", "princess", "prior", "queen", "reeve", "saint", "sergeant", "ser", "sir", "sister"),
        *("uncle", "warden", "widow", "widower", "young"),
    )
)
_SURNAME = r"[ \t]+([A-Z][\w-]*)"


def first_name(name: str, role: str = "") -> str:
    """The first name in a person's name, in lower case; empty for one called by what they are ("the toll
    clerk", "Old Captain", "the cousin with the ears")."""
    if name.lower().startswith(("the ", "a ", "an ")):
        return ""
    what = _TITLES | set(name_words(role))
    return next((w for w in name_words(name) if w not in what), "")


def _canon(data: GameData) -> list[str]:
    """Everybody `world/` names, those the player has not heard of too."""
    rival = [data.rival.name] if data.rival is not None else []
    named = [p.name for p in data.regions.notables] + [p.name for p in data.written_people]
    return [*rival, *named, *(p.name for a in data.arcs for p in a.people)]


def _met(state: GameState) -> dict[str, list[str]]:
    """The first names of the character and of everybody they know, each with whose it is."""
    found: dict[str, list[str]] = {}
    for name, role in [(state.name, ""), *((n.name, n.role) for n in state.npcs)]:
        if first := first_name(name, role):
            found.setdefault(first, []).append(name)
    return found


def _named_before(state: GameState, name: str, told: Iterable[str] = ()) -> bool:
    """Whether the story has used this whole name: in an open thread, a memory or the scenes just told."""
    said = [t for h in state.hooks for t in (h.description, h.who)]
    said += [d.text for n in state.npcs for d in n.deeds]
    return any(name.casefold() in text.casefold() for text in (*said, *told))


def taken(state: GameState, data: GameData, name: str, role: str) -> str:
    """Why an invented person cannot have this name, or an empty string."""
    first, words = first_name(name, role), name_words(name)
    if not first or any(same_name(words, name_words(n)) for n in _canon(data)):
        return ""
    if _named_before(state, name):
        return ""
    if others := _met(state).get(first):
        whose = "the player's character" if state.name in others else f"{others[0]}, who is known"
    elif canon := next((n.name for n in data.regions.notables if first_name(n.name) == first), ""):
        whose = f"{canon}, who lives in this world"
    else:
        return ""
    return f"{first.capitalize()} is the first name of {whose}: give this new person another first name"


def spoken_of(state: GameState, text: str) -> list[Npc]:
    """The people the character knows whom a line names, by first or last name."""
    words = set(name_words(text))
    return [n for n in state.npcs if words & {first_name(n.name, n.role), *name_words(n.name)[-1:]}]


def clashes(state: GameState, name: str) -> bool:
    """Whether somebody known already has this person's first name, so they are better met in another game."""
    return first_name(name) in _met(state)


def doubled(state: GameState, data: GameData, prose: str, told: Iterable[str]) -> list[str]:
    """What is wrong with prose that gives somebody new a known person's first name."""
    past = [state.past.name] if state.past is not None else []
    problems = []
    for first, names in _met(state).items():
        whole = [name_words(n) for n in (*names, *past, *_canon(data)) if first in name_words(n)]
        if [first] in whole:
            continue  # Known by a first name alone: a surname may be theirs.
        for surname in dict.fromkeys(re.findall(rf"\b{re.escape(first.capitalize())}{_SURNAME}", prose)):
            new = f"{first.capitalize()} {surname}"
            if any(surname.lower() in words for words in whole) or _named_before(state, new, told):
                continue
            problems.append(
                f"{new} has the first name of {names[0]}, who is somebody else: give the new person another "
                "first name"
            )
    return problems


def line(state: GameState, data: GameData) -> str:
    """The first names in use, for the narrator to keep clear of."""
    used = dict.fromkeys([*_met(state), *(first_name(n.name) for n in data.regions.notables)])
    listed = ", ".join(n.capitalize() for n in used if n)
    return f"First names in use, so nobody new has one of them: {listed}." if listed else ""
