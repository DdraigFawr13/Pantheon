"""Room in the lore layer (MEM-03, D-086): canon can grow without pushing out the lore a scene needs."""

import re
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine.state import GameState, Hook, Npc, StoryNear
from pantheon.memory import lore
from pantheon.memory.budget import estimate
from pantheon.storage.db import Summary
from pantheon.world.loader import World
from tests.conftest import WORLD

INDEX = lore.index_for(WORLD)
FEUDS = "## Relationships (starting Standing between factions"
# Names enough to match every section of the lore files.
ASK = "The Tallyhouse, Hale, the Ironmarch, the Rift Tide clock, the Riftborn and an affinity rite."
PEOPLE_ROOM = 350  # Tokens left for people when all canon matches. A game at turn 15 used 274 for its people.
NEW = [f"Newtown {'abcdefghijklmnopqrst'[n]}" for n in range(20)]


def _grown() -> World:
    """Canon with 20 more places in the Ford Reaches, as new stories bring them."""
    assert WORLD.data is not None
    regions = WORLD.data.regions
    first = next(p for p in regions.places if p.region == "ford_reaches")
    more = [first.model_copy(update={"id": f"new_{n}", "name": name}) for n, name in enumerate(NEW)]
    places: Any = [*regions.places, *more]
    data = WORLD.data.model_copy(update={"regions": regions.model_copy(update={"places": places})})
    note = "Village off the Rooks' Road, a day's walk from Cinder Ford and from Brannock"
    rows = "".join(f"| {name} | Ford Reaches | {note} |\n" for name in NEW)
    entries = []
    for entry in WORLD.lore:
        if entry.id == "geography":
            body = entry.body.replace("| The Long Wall |", f"{rows}| The Long Wall |")
            assert body != entry.body
            entry = replace(entry, body=body)
        entries.append(entry)
    return replace(WORLD, lore=entries, data=data)


@pytest.fixture(scope="module")
def grown() -> Iterator[lore.LoreIndex]:
    index = lore.LoreIndex(_grown())
    yield index
    index.conn.close()


def _state() -> GameState:
    """A character at the Sunken Stair who has met five people, as in a game some 15 turns old."""
    names = ("Marrow", "Tansy", "Odo", "Brill", "Wick")
    return GameState(
        place="sunken_stair",
        npcs=[
            Npc(id=n.lower(), name=n, role="rifter", tier=1, disposition="friendly", turn=1) for n in names
        ],
    )


SCENES = [
    Summary("scene", n, n, f"{name} went down the steps first and held the rope while the others followed.")
    for n, name in enumerate(("Marrow", "Tansy", "Odo", "Brill", "Wick"), 1)
]
SAID = f"{ASK} Marrow, Tansy, Odo, Brill and Wick look up."


def _rows(text: str) -> set[str]:
    assert INDEX.world.data is not None
    names = {p.name for p in INDEX.world.data.regions.places} | set(NEW)
    return {m.strip("* ") for m in re.findall(r"(?m)^\| ([^|]+) \|", text)} & names


def test_mem03_new_places_push_no_lore_out(grown: lore.LoreIndex) -> None:
    now = INDEX.retrieve_parts(_state(), SCENES, "I look around.", SAID)[1]
    later = grown.retrieve_parts(_state(), SCENES, "I look around.", SAID)[1]
    assert any(FEUDS in part for part in now)
    heads = [{part.split("\n", 1)[0] for part in found} for found in (now, later)]
    assert heads[0] == heads[1]
    assert sum(map(estimate, later)) == sum(map(estimate, now))  # Not a token more.


def test_mem03_all_matching_canon_leaves_room_for_people() -> None:
    """When this fails, canon has outgrown the layer: a scene would lose lore, and nobody would be told."""
    digests, found = INDEX.retrieve_parts(GameState(place="cinder_ford"), [], ASK, cap=1_000_000)
    assert len(found) == len(INDEX.sections)  # The ask matches every section there is.
    used = sum(estimate(p) + 1 for p in [*digests, *found])
    assert lore.LORE_CAP - used >= PEOPLE_ROOM


def test_mem03_a_far_place_is_listed_only_when_named() -> None:
    quiet = _rows(INDEX.retrieve(GameState(place="cinder_ford"), [], "I sit down."))
    assert {"Cinder Ford", "The Tallyhouse of Brannock", "Greywater Shrine"} <= quiet
    assert not {"Kaulgard", "Eldermere"} & quiet
    assert "Kaulgard" in _rows(INDEX.retrieve(GameState(place="cinder_ford"), [], "Where is Kaulgard?"))
    hook = Hook(id=1, turn=1, description="A letter for Kaulgard.", due_condition="soon")
    asked = GameState(place="cinder_ford", hooks=[hook])
    assert "Kaulgard" in _rows(INDEX.retrieve(asked, [], "I sit down."))
    region = _rows(INDEX.retrieve(GameState(place="cinder_ford"), [], "What lies in the Barrow-Lands?"))
    assert {"Sorrowfield", "The Black Orchard"} <= region


def test_mem03_a_people_is_told_of_only_when_named_or_the_characters_own() -> None:
    """D-309: eight peoples with a look, a custom and a rite each would push other lore out."""
    state = GameState(place="cinder_ford", people="kilnborn")
    told = INDEX.retrieve(state, [], "I ask the Stonekin smith about her customs.")
    for start in ("- **Stonekin** have", "- **Kilnborn** have"):
        assert start.replace(" have", "") in told
    assert "Count the beads" in told and "clay token" in told
    assert "- **Duskkin**" not in told and "stall lamp" not in told
    assert "| **Duskkin** |" in told  # The table still lists all eight.
    assert told.count("Canon has more peoples") == 4  # Traits, looks, customs and rites.
    human = INDEX.retrieve(state, [], "Is he a human or a Duskkin?")
    assert "upturned bucket" in human and "stall lamp" in human
    hook = Hook(id=1, turn=1, description="A Galecrest guide waits.", due_condition="soon")
    asked = GameState(place="cinder_ford", people="kilnborn", hooks=[hook])
    assert "white strip" in INDEX.retrieve(asked, [], "I sit down.")


def test_mem03_the_list_says_that_there_are_more_places() -> None:
    found = INDEX.retrieve(GameState(place="cinder_ford"), [], "I sit down.")
    assert found.count("Canon has more places") == 1


def test_mem03_a_new_place_is_listed_where_it_is_named_or_the_character_stands(grown: lore.LoreIndex) -> None:
    last = NEW[-1]
    state = GameState(place="cinder_ford")
    assert last not in _rows(grown.retrieve(state, [], "I sit down."))
    assert last in _rows(grown.retrieve(state, [], f"I walk to {last}."))
    here = GameState(place=f"new_{len(NEW) - 1}")
    assert last in _rows(grown.retrieve(here, [], "I sit down."))


def test_mem03_a_written_story_at_hand_brings_its_places() -> None:
    """Counts only: no failure may tell which story goes where."""
    assert WORLD.data is not None
    brought = 0
    for arc in WORLD.data.arcs:
        near = StoryNear(id=arc.id, turn=1)
        brought += len(INDEX.places_now(GameState(region="nowhere", story_near=near), ""))
    assert brought > 0 and not INDEX.places_now(GameState(region="nowhere"), "")
