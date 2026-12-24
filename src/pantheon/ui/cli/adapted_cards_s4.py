"""The cards of the weapon moves of MF7.S4 (D-216), whose rules are in `engine/own/adapted_s4.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
Take the High Ground has no rule of its own, so its card comes from its data.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from pantheon.engine.own.adapted_s4 import HELPLESS
from pantheon.ui.cli.cards import MOVE_COST, Card, card, chances, count, listed
from pantheon.ui.cli.skill_cards import Use, attack_card, condition_word, facts_of, hits_word

THROUGH = "If the foe is [[blocking|blocking]], that doesn't protect it."
FOE = "the foe you choose"


def _own(use: Use) -> dict[str, Any]:
    """The numbers of the skill's own rule."""
    return next(a.params for a in use.acts if a.kind == "own")


def _change(percent: int) -> str:
    """An attack that does `percent` of its damage, as the difference."""
    return f"{abs(100 - percent)} % {'less' if percent < 100 else 'more'} damage"


def _hits(use: Use, lead: str, does: Sequence[str], more: int = 0) -> Card:
    """An attack whose results differ only in how many hits the foe loses."""
    table = use.data.combat.attack_hits
    rolls = {
        "triumph": f"The foe loses {count(table['triumph'] + more, 'hit')}",
        "success": f"The foe loses {count(table['success'] + more, 'hit')}",
        "success_at_cost": f"The foe loses {count(table['success_at_cost'], 'hit')}, or none if it is "
        "blocking",
        "failure": "The foe loses no hits",
    }
    said = [f"The foe you choose loses {hits_word(table['success'] + more)}.", THROUGH, *does]
    say = "Your [[roll|roll]] decides how many hits it loses:"
    return card(lead, said, (say, rolls), facts_of(use, MOVE_COST))


def _step(use: Use, lead: str, does: Sequence[str], still: str = "The foes still attack you.") -> Card:
    """A move with no roll, after which the character is still in the fight."""
    said = [*does, "It always works. You don't roll for it. You stay in the fight."]
    return card(lead, said, None, facts_of(use, f"{MOVE_COST} {still}"))


def _heavy_cut(use: Use) -> Card:
    p = _own(use)
    return _hits(use, "Attack one foe for more hits, with a harder roll.", [
        f"The roll gets {chances(-p['less'])}.",
    ], p["hits"])  # fmt: skip


def _cleave(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and hit the next if it falls.", [
        f"If that puts the foe out of the fight, the next foe on the list loses "
        f"{count(_own(use)['hits'], 'hit')} too, even if it is blocking.",
    ])  # fmt: skip


def _aimed_shot(use: Use) -> Card:
    return attack_card(use, "Attack one foe, for more hits after a turn without an attack.", [
        f"If you didn't attack last turn, the foe loses {count(_own(use)['hits'], 'more hit')}.",
        "The first turn of a fight has no turn before it, so you don't get this then.",
    ])  # fmt: skip


def _shield_bash(use: Use) -> Card:
    return _hits(use, "Attack one foe and weaken its attack this turn.", [
        f"If {FOE} still attacks you this turn, its attack does {_change(_own(use)['percent'])}. This "
        "happens on any roll, even a Failure.",
    ])  # fmt: skip


def _wild_swing(use: Use) -> Card:
    p = _own(use)
    return _hits(use, "Attack one foe for more hits, but get hurt more this turn.", [
        f"Attacks on you this turn do {_change(p['percent'])}. This happens on any roll, even a Failure.",
    ], p["hits"])  # fmt: skip


def _pommel_strike(use: Use) -> Card:
    return _hits(use, "Attack one foe and take it alive.", [
        "If this attack puts the foe out of the fight, it is knocked out, not dead. After the fight you can "
        "question it, tie it up or let it go.",
    ])  # fmt: skip


def _palm_strike(use: Use) -> Card:
    return _hits(use, "Attack one foe, and stop it for a turn on your best roll.", [
        f"On a Triumph, the foe is also {condition_word(use.data, 'held')} this turn and next turn: it can't "
        "attack or block.",
        "This does nothing to a foe that was stopped in the last 3 turns.",
    ])  # fmt: skip


def _opening_blow(use: Use) -> Card:
    return attack_card(use, "Attack one foe, for more hits on the first turn of a fight.", [
        f"On the first turn of a fight, the foe loses {count(_own(use)['hits'], 'more hit')}.",
    ])  # fmt: skip


def _side_by_side(use: Use) -> Card:
    return _hits(use, "Attack one foe together with whoever fights beside you.", [
        "This is for when you have a [[companion|companion]] in the fight, or a helper that one of your "
        "skills called.",
        f"Then the roll gets {chances(_own(use)['bonus'])}, and your helper attacks {FOE} too, if it attacks "
        "this turn.",
    ])  # fmt: skip


def _quick_knife(use: Use) -> Card:
    names = listed([condition_word(use.data, c) for c in HELPLESS], "or")
    return attack_card(use, "Attack one foe, for more hits if it can't defend itself well.", [
        f"If the foe is already {names}, it loses {count(_own(use)['hits'], 'more hit')}.",
    ])  # fmt: skip


def _sidestep(use: Use) -> Card:
    return _step(
        use,
        "Make one foe's attack miss you.",
        ["If the foe you choose attacks you this turn, it does no damage to you."],
        "The other foes still attack you.",
    )


def _give_ground(use: Use) -> Card:
    p = _own(use)
    return _step(use, "Take less damage, then hit back harder.", [
        f"Attacks on you this turn do {_change(p['percent'])}.",
        "Each foe that attacks you this turn can't block next turn.",
        f"If you attack one of those foes next turn, it loses {count(p['hits'], 'more hit')} on a Triumph or "
        "a Success.",
    ])  # fmt: skip


def _headlong_rush(use: Use) -> Card:
    p = _own(use)
    return _step(use, "Get ready to hit much harder next turn.", [
        f"If you attack next turn, the foe loses {count(p['hits'], 'more hit')} on a Triumph or a Success.",
        f"Attacks on you this turn do {_change(p['percent'])}.",
    ])  # fmt: skip


def _rolling_fall(use: Use) -> Card:
    made = _step(use, "Take much less damage this turn.", [
        f"Attacks on you this turn do {_change(_own(use)['percent'])}.",
    ])  # fmt: skip
    facts = dict(made["facts"])
    facts["Also"] = " ".join([*([facts["Also"]] if "Also" in facts else []), "A fall never hurts you."])
    return {**made, "facts": [[name, text] for name, text in facts.items()]}


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "heavy_cut": _heavy_cut,
    "cleave": _cleave,
    "aimed_shot": _aimed_shot,
    "shield_bash": _shield_bash,
    "wild_swing": _wild_swing,
    "pommel_strike": _pommel_strike,
    "palm_strike": _palm_strike,
    "opening_blow": _opening_blow,
    "side_by_side": _side_by_side,
    "quick_knife": _quick_knife,
    "sidestep": _sidestep,
    "give_ground": _give_ground,
    "headlong_rush": _headlong_rush,
    "rolling_fall": _rolling_fall,
}
