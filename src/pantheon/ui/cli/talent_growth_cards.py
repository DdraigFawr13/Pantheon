"""A new feat, and how one grows, as the player reads them (MF18.S11b, D-261). The words are
canon data (`world/data/talent_growth.yaml`); this module only says them (GAME-02)."""

from __future__ import annotations

from typing import Any

from pantheon.engine import talent_growth
from pantheon.engine.state import GameState
from pantheon.engine.talents_held import of_id
from pantheon.ui.cli.cards import card, once, plain
from pantheon.world.schemas import GameData

TITLE = "A feat grows: choose which, and how"


def say_partners(state: GameState, data: GameData, options: list[dict[str, Any]]) -> None:
    """On each Talent of an offer that works with one already held: which one, and why."""
    for option in options:
        row = data.talent_of(option["id"])
        found = talent_growth.partner(state, data, row) if row is not None else None
        if found is None or "about" not in option:
            continue
        name, why = found
        about = option["about"]
        option["about"] = once({**about, "does": [f"Works with your {name}: {why}", *about["does"]]})


def options(state: GameState, data: GameData) -> list[dict[str, Any]]:
    """Every way a Talent may grow now, for the page. One of a Talent still on offer names it in `needs`: the
    two picks then go in one move, the Talent first."""
    found = []
    for growth in talent_growth.growths(state, data):
        held = of_id(state, data, growth.talent.id)
        name = held.label if held is not None else growth.talent.name
        found.append(
            {
                "id": growth.id,
                "name": name,
                "detail": "",
                "about": card(growth.way.text),
                **({} if growth.held else {"needs": growth.talent.id}),
            }
        )
    return found


def waiting_lines(state: GameState, data: GameData) -> list[str]:
    """The same in a line each, for a terminal."""
    if state.fight is not None:
        return []
    found = []
    if state.talent_adds:
        rows = [t for o in state.talent_offers if (t := data.talent_of(o)) is not None]
        named = ", ".join(f"{t.id} ({t.name})" for t in rows)
        what = "a unique Talent of their own" if state.talent_first else "a new feat"
        found.append(f"{what}: {named} (`session choose talent <id>`, between any two turns)")
    if ways := options(state, data):
        named = "; ".join(f"{o['id']} ({o['name']}: {plain(o['about']['lead'])})" for o in ways)
        found.append(f"{TITLE}: {named} (`session choose talent_growth <id>`, between any two turns)")
    return found
