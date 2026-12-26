"""Rerolls of a new character whose story has not begun (D-244).

The page gets a batch of whole rolls at once, so the player looks through them with no wait. Each one is what
`create_character` makes from the same choices and a seed of its own; only the one taken is saved.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.rng import RngStreams, reroll_seeds
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rules, Simulation
from pantheon.ui.cli import rolls

BATCH = 20  # Assumed: about 25 KB on the page's data.


def record(choices: CharacterChoices) -> dict[str, Any]:
    """What creation saves beside the settings, so a reroll can ask for the same again. Nothing for a quick
    start, whose story begins at once."""
    return {} if choices.quick else {"asked": choices.model_dump(exclude_defaults=True)}


def asked(events: list[dict[str, Any]]) -> CharacterChoices | None:
    """What the player chose for this character. None when creation saved no record of it."""
    kept = (e["payload"]["asked"] for e in events if e["type"] == "settings_set" and "asked" in e["payload"])
    found = next(kept, None)
    return CharacterChoices(**found) if found is not None else None


def rows(choices: CharacterChoices, rules: Rules, seed: int) -> list[dict[str, Any]]:
    """Each reroll as the card shows it. The stats are left out: no dice touch them."""
    found = []
    for number, other in enumerate(reroll_seeds(seed, BATCH), 1):
        sim = Simulation(GameState(), RngStreams.from_seed(other), rules, 0)
        create_character(sim, choices)
        card = rolls.card(sim.state, rules.data, begun=False) or {}
        shown = {k: card[k] for k in ("mix", "affinities", "grows", "talents")}
        found.append({"n": number, **shown})
    return found
