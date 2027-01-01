"""The Compass on the Character tab: where the character's growth goes next (D-275, D-278).

It shows what the rules already hold: the way to the next Tier, the skills that grow next and two things to
try with the skills in hand. It decides nothing and costs nothing.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.state import GameState
from pantheon.engine.trials import long_name
from pantheon.ui.cli import growth_cards, skill_links, tier_cards
from pantheon.world.schemas import GameData


def page(state: GameState, data: GameData, trial_open: bool) -> dict[str, Any] | None:
    """None for a character whose story is over, or who has no way up yet."""
    if state.dead or state.retired or not (state.level or state.unwritten):
        return None
    return {
        "gate": _gate(state, trial_open),
        "skills": growth_cards.nearest(state, data),
        "practice": skill_links.practice(state, data),
    }


def _gate(state: GameState, trial_open: bool) -> list[str]:
    if state.in_trial:
        return [f"Your {long_name(state)} is under way."]
    if state.trial_ready and not state.trial_recovery and not trial_open:
        return [f"Your {long_name(state)} is ready. Finish this fight or turn first."]
    return [line for line in tier_cards.road(state)[1:] if not line.startswith("[[next_tier|")]
