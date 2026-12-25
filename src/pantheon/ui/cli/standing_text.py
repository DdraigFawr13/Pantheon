"""What a Standing says to the player: who it is with, what the number means and what it changes (D-237).

It may promise only what a rule does (D-218). A god's Standing opens Oaths (`engine/oaths.py`). A faction's
moves no roll and no price; the narrator reads it, and a deed for the faction also pleases its gods.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.checks import DIVINE_FAVOR_STANDING
from pantheon.engine.state import GameState
from pantheon.ui.cli.cards import listed
from pantheon.world.schemas import GameData

# The bands of world/power_tiers.md (Standing), each from its lowest value, in one plain word.
_BANDS = ((60, "loved"), (20, "liked"), (-19, "neutral"), (-59, "disliked"), (-100, "an enemy"))


def word(value: int) -> str:
    return next(said for least, said in _BANDS if value >= least)


def name_of(data: GameData, entity: str) -> str:
    """A god's or a faction's name; an id that the data doesn't know reads with spaces."""
    names = {g.id: g.name for g in data.gods} | {f.id: f.name for f in data.factions}
    return names.get(entity) or entity.replace("_", " ").capitalize()


def ledger_line(p: dict[str, Any], data: GameData) -> str:
    """A change as the Ledger tells it."""
    name = name_of(data, p["entity"])
    name = f"the {name.removeprefix('The ')}" if name.startswith("The ") else name
    why = p["reason"].rstrip(".")
    return f"Standing with {name}: {p['delta']:+d}, now {p['value']:+d}, {word(p['value'])} ({why})."


def meaning(data: GameData, entity: str) -> str:
    """What the number changes, for the Ledger: it holds for every god, or for every faction."""
    if entity not in data.god_ids():
        return "This changes how they treat you in the story."
    t = data.rewards.oath
    return (
        f"A god can offer you an Oath at {t.notice_standing} or more, and raise it at {t.favoured_standing} "
        f"and {t.chosen_standing}."
    )


def rows(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """The Journal's list. What holds for all of them stands once, at the top of the page's card."""
    return [
        {
            "name": name_of(data, entity),
            "value": value,
            "word": word(value),
            "about": _god(state, data, entity, value) if entity in data.god_ids() else _people(data, entity),
        }
        for entity, value in state.standing.items()
    ]


def _people(data: GameData, entity: str) -> str:
    gods = [g.name for g in data.gods if entity in g.factions]
    if not gods:
        return "This changes how they treat you in the story."
    return (
        f"When someone sees you do something important for them, your Standing with {listed(gods)} rises by "
        f"{data.rewards.standing['slight']} too."
    )


def _god(state: GameState, data: GameData, god_id: str, value: int) -> str:
    terms, name = data.rewards.oath, name_of(data, god_id)
    oath = next((o for o in data.oaths if o.god == god_id and o.id in state.oaths), None)
    if oath is not None:
        level = state.oath_levels.get(oath.id, "sworn")
        needs = {"sworn": terms.favoured_standing, "favoured": terms.chosen_standing}.get(level)
        said = f"You have sworn {name}'s Oath."
        if oath.id == state.main_oath and needs is not None:
            said += f" It can rise at {needs} or more. Its card, under Oaths, says what else it needs."
    elif len(state.oaths) >= terms.max_oaths:
        said = f"You have {terms.max_oaths} Oaths, the most you can have, so {name} offers you none."
    else:
        said = (
            f"At {terms.notice_standing} or more, {name} can offer you an Oath, when someone sees you do "
            "something important for them."
        )
    if value >= DIVINE_FAVOR_STANDING:
        said += " A god who loves you can also let you try something too far above your Tier to roll for."
    return said
