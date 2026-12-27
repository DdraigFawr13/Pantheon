"""Improving a piece of gear, and salvage in a tonic or meal (MF12.S5c, D-238; docs/specs/crafting.md).

An improvement is a recipe like any other to whoever prices, buys or refuses it: one rare part and some
salvage make the next step of a ladder (`gear.above`). `professions.finish_improve` pays it out: the piece in
use becomes the step's item and keeps its name.
"""

from __future__ import annotations

import re

from pantheon.engine import gear, offers
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected
from pantheon.world.schemas import GameData, Recipe

KINDS = {"improve_weapon": "weapon", "improve_armour": "armour"}
_NAME = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ '\-])*$")


def ids(state: GameState, data: GameData) -> list[str]:
    """What the character's trade can improve, as `craft` names it."""
    return [i for i, kind in KINDS.items() if kind in gear.works(state, data)]


def recipe(state: GameState, data: GameData, improve_id: str) -> Recipe:
    """The improvement as a recipe, or why there is none."""
    terms, kind = data.crafts.improve, KINDS[improve_id]
    if terms is None or improve_id not in ids(state, data):
        raise Rejected(f"a {state.profession} cannot improve {'a weapon' if kind == 'weapon' else kind}")
    step = gear.above(state, data, kind)
    if step is None:
        raise Rejected(f"no better {kind} is left to make at Tier {max(1, state.tier)}")
    return Recipe(
        id=improve_id,
        profession=state.profession or "",
        output=step.id,
        inputs={terms.part: 1, terms.salvage: terms.salvage_by_tier[step.tier]},
        hours=terms.hours,
    )


def label(state: GameState, data: GameData, kind: str) -> str:
    """What is being done, for a list, a check or the Ledger: "improve your Hand axe"."""
    piece = gear.piece(state, data, kind)
    if piece is not None:
        return f"improve your {gear.called(state, piece)}"
    return "make a better weapon" if kind == "weapon" else "make better armour"


def takes_salvage(data: GameData, made: Recipe) -> bool:
    """Whether salvage can make the fine version: of a tonic, draught or meal, and never a rare one."""
    output, fine = data.item_of(made.output), data.item_of(made.fine or "")
    return (
        data.crafts.improve is not None
        and output is not None
        and output.kind == "consumable"
        and fine is not None
        and fine.rarity in ("common", "uncommon")
    )


def with_salvage(data: GameData, made: Recipe) -> Recipe:
    """The recipe with the salvage that makes a success the fine version."""
    terms = data.crafts.improve
    if terms is None or not takes_salvage(data, made):
        raise Rejected(f"salvage does nothing for {made.id}; it makes a common tonic, draught or meal finer")
    return made.model_copy(update={"inputs": {**made.inputs, terms.salvage: terms.fine_salvage}})


def checked_name(said: str, name: str, whose: str = "a piece's") -> str:
    """A new name for the piece: only one the player typed this turn."""
    name = " ".join(name.split())
    if not 2 <= len(name) <= 40 or not _NAME.match(name):
        raise Rejected(f"{whose} name is 2 to 40 letters, with spaces, apostrophes or hyphens")
    if f" {offers.plain(name)} " not in f" {offers.plain(said)} ":
        raise Rejected("only the player names a piece, in their own typed words; leave name out")
    return name
