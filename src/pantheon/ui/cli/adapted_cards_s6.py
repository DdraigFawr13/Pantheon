"""The cards of the ten joined skills of MF7.S6 (D-216), whose rules are in `engine/own/adapted_s6.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from pantheon.ui.cli.cards import MOVE_COST, Card, card, chances, count
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    block_card,
    condition_word,
    facts_of,
    hits_word,
    span,
)

_NOTHING = "Nothing happens"
_ALL_OR_NOTHING = {
    "triumph": "All of it",
    "success": "All of it",
    "success_at_cost": _NOTHING,
    "failure": _NOTHING,
}
_SAY = "Your [[roll|roll]] decides if this happens:"


def _own(use: Use) -> dict[str, Any]:
    """The numbers of the skill's own rule."""
    return next(a.params for a in use.acts if a.kind == "own")


def _also(made: Card, words: str) -> Card:
    """The card with one more use outside a fight."""
    facts = dict(made.get("facts", []))
    facts["Also"] = " ".join(w for w in (facts.get("Also", ""), words) if w)
    return {**made, "facts": [[name, text] for name, text in facts.items()]}


def _no_hit(use: Use, lead: str, does: Sequence[str], when: str = MOVE_COST) -> Card:
    """An attack skill that does no hit: only its rule, on a Triumph or a Success."""
    return card(lead, does, (_SAY, _ALL_OR_NOTHING), facts_of(use, when))


def _blizzard(use: Use) -> Card:
    p = _own(use)
    long = span(p["turns"])
    return block_card(use, "Block, and make foes miss for some turns.", [
        f"{long[0].upper()}{long[1:]}, each foe's attack misses you 1 time in {p['one_in']}.",
        "A foe that misses this way can't attack next turn.",
        f"While this lasts, your own attacks get {chances(-p['penalty'])}.",
    ])  # fmt: skip


def _scalding_steam(use: Use) -> Card:
    p, burning = _own(use), condition_word(use.data, "burning")
    return _no_hit(use, "Hurt every burning foe and blind the others.", [
        f"Every foe that is already {burning} loses {hits_word(p['hits'])} and stops burning.",
        f"Every other foe is {condition_word(use.data, 'blinded')} {span(use.longer(p['blind']))}: its "
        "attacks do half damage.",
        "It reaches all foes, whichever you choose.",
    ])  # fmt: skip


def _shared_life(use: Use) -> Card:
    p = _own(use)
    return _no_hit(use, "Make your healing hurt one foe.", [
        f"You tie yourself to the foe you choose {span(p['turns'] + 1)}.",
        f"Each of those turns in which you heal, that foe loses {hits_word(p['hits'])}. Healing twice in one "
        "turn counts once.",
        "Any healing counts: a skill, an item or anything else that gives you HP back.",
        "You can be tied to one foe at a time.",
        "It does nothing else, so use it only if you can heal.",
    ])  # fmt: skip


def _carry_a_voice(use: Use) -> Card:
    turns = span(use.longer(_own(use)["exchanges"]))
    made = card("Stop one foe for a turn, then make your move.", [
        f"The foe you choose turns round {turns}: it can't attack or block.",
        "You then make a second move, before the foes attack.",
        "It always works. You don't roll for it. You stay in the fight.",
    ], None, facts_of(use, "In a fight."))  # fmt: skip
    return _also(
        made,
        "Outside a fight, once a day, you talk for a minute with anyone you have met, wherever they are.",
    )


def _peace_to_the_dead(use: Use) -> Card:
    p = _own(use)
    return attack_card(use, "Attack one foe, for more hits once other foes have fallen.", [
        f"The foe you choose loses 1 more hit for each foe that has fallen in this fight, up to {p['most']} "
        "more. A foe that gave up doesn't count.",
        f"If the affinity of the foe you choose is Death or Spirit, it loses {count(p['dead'], 'more hit')}.",
        "If the foe you choose is [[blocking|blocking]], it loses hits only on a Triumph.",
    ])  # fmt: skip


def _wake_the_stone(use: Use) -> Card:
    heals = use.hp(_own(use)["heal"])
    made = block_card(use, "Block, and have a helper take an attack for you.", [
        f"If the stone guardian is still there when you win the fight, you heal {heals} HP.",
    ])  # fmt: skip
    return _also(made, "Outside a fight, you ask a statue one question about what it has seen.")


def _tornado(use: Use) -> Card:
    return _no_hit(use, "Stop every foe for a turn and weaken them for the next.", [
        "Every foe is lifted into the air: none can attack this turn.",
        "Next turn every foe is on the ground: it can't block, and its attacks do half damage.",
        "Next turn you can't block either.",
    ])  # fmt: skip


def _pillar_of_fire(use: Use) -> Card:
    return attack_card(
        use, own=["If the foe you choose resists fire or light, it still loses all these hits."]
    )


def _hidden_order(use: Use) -> Card:
    made = attack_card(use, "Attack one foe, and turn its next attack away from you.", [
        f"The next attack that the foe you choose makes on you doesn't hurt you. Another foe loses "
        f"{count(_own(use)['hits'], 'hit')} instead, or the foe itself if it is alone.",
        "The order waits until that foe attacks you, or the fight ends.",
    ])  # fmt: skip
    return _also(
        made,
        "Outside a fight, choose a word and a person. When they hear the word, they do one small, harmless "
        "thing you chose.",
    )


def _black_fire(use: Use) -> Card:
    p = _own(use)
    burning = condition_word(use.data, "burning")
    return _no_hit(use, "Burn one foe and make it miss.", [
        f"The foe you choose is {burning} {span(use.longer(p['exchanges']))}. It loses 1 [[hits|hit]] at the "
        "end of each of those turns.",
        f"While it burns, each of its attacks misses you 1 time in {p['one_in']}.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "blizzard": _blizzard,
    "scalding_steam": _scalding_steam,
    "shared_life": _shared_life,
    "carry_a_voice": _carry_a_voice,
    "peace_to_the_dead": _peace_to_the_dead,
    "wake_the_stone": _wake_the_stone,
    "tornado": _tornado,
    "pillar_of_fire": _pillar_of_fire,
    "hidden_order": _hidden_order,
    "black_fire": _black_fire,
}
