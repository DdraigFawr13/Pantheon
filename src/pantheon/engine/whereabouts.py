"""Where the character is, for the player: one line above the scene (MF22.S10, D-318).

The place, the rift and its floor are the engine's own, so the line follows the character with no help from
the narrator. No rule knows the rooms within a place, so `suggest_actions` gives those as `spot`, in a few
words. The engine keeps it until the character leaves that place or floor, or the narrator gives another.
"""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine import rifts
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.names import name_words
from pantheon.world.schemas import GameData

SPOT_MOST = 48  # Characters; with the place before it the line stays at two lines on a phone.
_DIGIT = re.compile(r"\d")


def place(state: GameState, data: GameData) -> str:
    """The place the character is at by the rules, or the region before they have travelled anywhere."""
    found = rifts.current(state, data)
    if found is not None:
        return found[0].name
    known = data.regions.place_of(state.place) if state.place else None
    met = next((p.name for p in state.locations if p.id == state.place), None)
    name = known.name if known is not None else met
    if name is None:
        region = data.regions.region_of(state.region)
        return region.name if region is not None else state.region
    if any(r.place == state.place and r.name == name for r in data.rifts):  # Its name is the rift's own.
        return f"Outside {'the ' + name[4:] if name.startswith('The ') else name}"
    return name


def floor(state: GameState, data: GameData) -> str:
    """The floor of the rift they are in. A story's own rift has none to count (D-264)."""
    found = rifts.current(state, data)
    if found is None or state.in_story_rift:
        return ""
    return f"Floor {found[1].n}, {found[1].name}"


def spot(state: GameState) -> str:
    """Where within it: a Trial is faced at a place of its own, else what the narrator last said."""
    if state.in_trial and state.trial is not None:
        return _capital(state.trial.place)
    return state.spot


def row(state: GameState, data: GameData) -> list[str]:
    """The line's parts, widest first."""
    parts = [place(state, data), floor(state, data)]
    said = spot(state)
    if said and not any(_says(p, said) for p in parts):  # "The Drowned Chapel" again tells nothing.
        parts.append(said)
    return [p for p in parts if p]


def note(sim: Simulation, said: str) -> dict[str, Any]:
    """What a scene's menu says of the spot, for its event; nothing when it is as before."""
    state = sim.state
    said = _capital(" ".join(said.split()).rstrip("."))
    if not said or state.in_trial:  # A Trial is no place to come back to.
        return {}
    if _DIGIT.search(said):
        raise Rejected("spot takes no digits; the game itself shows the floor")
    for name in _ahead(state, sim.rules.data):
        if _names(said, name):
            raise Rejected(f"spot names {name}, which the character has not reached")
    return {"spot": said} if said != state.spot else {}


def lines(state: GameState, data: GameData) -> list[str]:
    """For the narrator: what the player's page says, so that a wrong one is put right."""
    if state.dead or state.in_trial:
        return []
    said = f"The player's page says they are here: {' · '.join(row(state, data))}."
    return [said + (" Give spot again once that is wrong." if state.spot else " Give spot, the room.")]


def _ahead(state: GameState, data: GameData) -> list[str]:
    """The floors nobody has shown the player yet, of the rift they are in or of one right here."""
    inside = state.rift
    all_rifts = [*data.rifts, *(r.rift for r in state.small_rifts)]
    near = [r for r in all_rifts if (r.id == inside.rift if inside else r.place == state.place)]
    found = []
    for rift in near:
        deepest = max([*state.rift_cleared.get(rift.id, {}), inside.floor if inside else 0], default=0)
        found += [f.name for f in rift.floors if f.n > deepest]
    return found


def _names(said: str, name: str) -> bool:
    """Whether these words hold the whole name, in its order."""
    return f" {' '.join(name_words(name))} " in f" {' '.join(name_words(said))} "


def _says(part: str, said: str) -> bool:
    return bool(name_words(said)) and _names(part, said)


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
