"""A weapon's history on its card (MF19.S2b, D-265; mock-up `mockups/weapon-and-moves.html`). The engine keeps
it in `engine/weapon_history.py`; here it gets its words."""

from __future__ import annotations

from typing import Any

from pantheon.engine.calendar import MINUTES_PER_DAY, day_and_month
from pantheon.engine.state import START_SHRINE, GameState
from pantheon.engine.weapon_history import START, Came, Felled, Spot, Step
from pantheon.ui.cli.cards import adds, found_on
from pantheon.world.schemas import GameData, Item


def _on(minutes: int) -> str:
    return day_and_month(minutes // MINUTES_PER_DAY)


def inside(name: str) -> str:
    """A name as it stands inside a sentence."""
    return f"the {name[4:]}" if name.startswith("The ") else name


def spot_words(state: GameState, data: GameData, spot: Spot) -> str:
    """ "17 Seedtide, Goose Bridge"; the rift's name for something in a rift."""
    place = spot.place or START_SHRINE
    names = {p.id: p.name for p in data.regions.places} | {p.id: p.name for p in state.locations}
    rift = data.rift_of(spot.rift)
    where = rift.name if rift is not None else names.get(place, place)
    return f"{_on(spot.minutes)}, {inside(where)}"


def _got(state: GameState, data: GameData, item: Item, came: Came, named: int | None) -> str:
    first = data.item_of(came.item)
    was = f", as a plain {first.name.lower()}" if first is not None and first.id != item.id else ""
    if came.reason == START:
        said = f"You had it from the start{was}."
    elif came.made:
        said = f"You made it on {_on(came.spot.minutes)}{was}."
    elif came.found:
        said = (
            f"You got it from {inside(found_on(came.reason))} on {spot_words(state, data, came.spot)}{was}."
        )
    else:  # In the narrator's own words, as the Ledger had them.
        why = f" ({found_on(came.reason).rstrip('.')})" if came.reason else ""
        said = f"You got it on {spot_words(state, data, came.spot)}{why}{was}."
    return said if named is None else f"{said} You named it on {_on(named)}."


def _step(step: Step) -> str:
    was, now = step.was, step.now
    said = []
    if adds(was["chance"]) != adds(now["chance"]):
        said.append(f"{adds(was['chance'])} to {adds(now['chance'])} to hit")
    if was["damage"] != now["damage"]:
        said.append(f"damage {was['damage']} to {now['damage']}")
    return f"{_on(step.minutes)}: {', '.join(said)}"


def _foe(state: GameState, data: GameData, foe: Felled) -> list[str]:
    elite = ", elite" if foe.elite else ""
    name = foe.name[:1].upper() + foe.name[1:]
    return [name, f"Tier {foe.tier}{elite} · {spot_words(state, data, foe.spot)}"]


def history(state: GameState, data: GameData, item: Item) -> dict[str, Any] | None:
    """The card's part "Its history": rows of a label and its lines, where a foe is a pair of its name and the
    rest. None for what is no weapon, or not carried."""
    if item.kind != "weapon" or not state.inventory.get(item.id):
        return None
    kept, came = state.weapons.get(item.id), state.came.get(item.id)
    rows: list[tuple[str, list[Any]]] = []
    if came:
        rows.append(("Where you got it", [_got(state, data, item, came[0], kept.named if kept else None)]))
    if kept is not None and kept.steps:
        rows.append(("How you improved it", [_step(s) for s in kept.steps]))
    best = [_foe(state, data, f) for f in kept.best] if kept is not None else []
    rows.append(("The best foes you brought down with it", best or ["None yet."]))
    return {"title": "Its history", "rows": rows}
