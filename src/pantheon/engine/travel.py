"""Arriving at a known place (G-40), however the character got there."""

from __future__ import annotations

from typing import NamedTuple

from pantheon.engine import jobs
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.names import name_words
from pantheon.world.schemas import GameData


class Known(NamedTuple):
    id: str
    name: str
    region: str


def known_place(state: GameState, data: GameData, wanted: str) -> Known:
    """A canon place or one of the story's, by id or name, or Rejected."""
    words = name_words(wanted)
    known = [Known(p.id, p.name, p.region) for p in data.regions.places]
    known += [Known(loc.id, loc.name, loc.region) for loc in state.locations]
    match = next((k for k in known if k.id == wanted.strip().lower()), None) or next(
        (k for k in known if words and name_words(k.name) == words), None
    )
    if match is None:
        raise Rejected(f"there is no known place {wanted}; introduce_location it first")
    return match


def arrive(sim: Simulation, place: Known, reason: str) -> None:
    """The region, and so the Tier cap, follow the character."""
    region = sim.rules.data.regions.region_of(place.region)
    sim.emit(
        "arrived",
        {
            "place": place.id,
            "name": place.name,
            "region": place.region,
            "region_name": region.name if region else place.region,
            "reason": reason,
            **({"first": True} if place.id not in sim.state.been else {}),  # For a Ledger task (D-256).
        },
    )
    jobs.arrived(sim, place.id)
