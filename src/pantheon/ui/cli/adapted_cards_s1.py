"""The cards of the three skills MF7.S1 gave a rule of their own (D-216; `engine/own/adapted_s1.py`).

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
The slice's other repairs need no card here: their effects have sentences of their own in `skill_cards.py`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.ui.cli.cards import LIMIT, Card, adds
from pantheon.ui.cli.skill_cards import Use, attack_card, condition_word, span


def _own(use: Use) -> dict[str, Any]:
    """The numbers of the skill's own rule."""
    return next(a.params for a in use.acts if a.kind == "own")


def _static_dart(use: Use) -> Card:
    p = _own(use)
    return attack_card(use, "Attack one foe, and make your next attack on it surer.", [
        f"Your next attack on that foe gets {adds(p['bonus'])} to hit. It must come this turn or in the next "
        f"{p['turns']} turns.",
        "One attack on that foe uses this up, even if it fails.",
    ])  # fmt: skip


def _snarl(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and scare it away if it is nearly beaten.", [
        f"If the foe then has {use.foes(_own(use)['left'])} or less left, it runs away. It is out of the "
        f"fight, alive, and counts as beaten. {LIMIT}",
        "An [[elite|elite]] foe doesn't run, and neither does a foe on the last floor of a [[rift|rift]].",
    ])  # fmt: skip


def _death_rattle(use: Use) -> Card:
    p = _own(use)
    scared = condition_word(use.data, "frightened")
    after = "next turn" if p["exchanges"] == 1 else f"for the next {p['exchanges']} turns"
    return attack_card(use, "Attack one foe, and frighten the others each time a foe falls.", [
        f"This lasts {span(p['turns'])}. Each time a foe is put out of the fight in that time, every other "
        f"foe is {scared} {after}.",
        "The foe this attack puts out of the fight counts too.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "spark_bolt": _static_dart,
    "y_snarl": _snarl,
    "y_death_rattle": _death_rattle,
}
