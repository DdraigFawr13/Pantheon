"""The cards of skills with a rule of their own (D-211, D-216), one file for each slice that adds some.

Such a rule can't be put into words from data, so its sentences are written by hand, by the id of the skill's
effect, with every number read from that effect's `params`.
"""

from __future__ import annotations

from pantheon.ui.cli.own_cards import adapted_s3
from pantheon.ui.cli.own_cards.base import Hand
from pantheon.world.schemas import GameData, Skill

HANDS: dict[str, Hand] = {**adapted_s3.HANDS}


def hand_of(data: GameData, skill: Skill) -> Hand | None:
    """The words written for this skill; None when it has none, or an effect of it still waits for its own."""
    rows = [e for i in skill.effects if (e := data.effect_of(i)) is not None and e.kind in ("own", "story")]
    if not rows or any(e.id not in HANDS for e in rows):
        return None
    return HANDS[rows[-1].id]
