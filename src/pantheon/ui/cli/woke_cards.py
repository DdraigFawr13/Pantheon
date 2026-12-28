"""The card for an affinity that wakes during the story (MF20.S5, D-266): a player nearly missed theirs, which
stood in one small line of the Ledger. It says what the affinity is for, which stat its skills use and how to
learn the first one. The rite's own affinities have the rolls card (D-213)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import affinity
from pantheon.engine.state import GameState, first_offer_key
from pantheon.ui.cli import rolls
from pantheon.world.schemas import GameData


def cards(
    state: GameState, data: GameData, events: Sequence[tuple[str, dict[str, Any]]]
) -> list[dict[str, Any]]:
    """A card for each affinity that woke in these events, the last scene's."""
    if not affinity.on(state) or state.dead:
        return []
    woke = [p for t, p in events if t == "affinity_woke" and p.get("reason") != "rite"]
    return [_card(state, data, p) for p in woke if p["affinity"] in state.affinities]


def _card(state: GameState, data: GameData, woke: dict[str, Any]) -> dict[str, Any]:
    name = woke["affinity"]
    row, label = rolls.affinity_row(state, data, name, state.affinities[name]), data.affinities.label(name)
    lines = [
        f"{label} is {row['strength']}. It gets stronger as you use its skills.",
        row["learns"],
        _first_skill(state, data, name, label),
    ]
    if woke.get("mix"):
        lines.append(f"Your mix has a new name: {woke['mix']}.")
    about = row["about"].removeprefix(f"{label}. ")  # The title above it has the name.
    return {"name": label, "about": about, "lines": lines}


def _first_skill(state: GameState, data: GameData, name: str, label: str) -> str:
    """How the character gets a skill of it (`progression.offer_styles`, `lessons`)."""
    skills = {s.id: s for s in data.skills}
    mine = [skills[s].name for s in state.skills if s in skills and name in skills[s].affinities]
    if mine:
        return f"You already have {' and '.join(mine)}. Teachers in towns sell its other Common skills."
    if state.one_start and first_offer_key(name) not in state.style_offered:
        return (
            f"After your next full rest you can choose your first {label} skill. Teachers in towns sell its "
            "other Common skills."
        )
    return "Teachers in towns sell its Common skills."
