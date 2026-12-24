"""The cards of the six joined skills of MF7.S12 (D-216), whose rules are in `engine/own/adapted_s12.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.own.parts import LOCK
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import Card, count
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, hits_word, span

ORDINAL = {2: "second", 3: "third"}


def _rust_rain(use: Use) -> Card:
    p = numbers(use)
    long = span(p["turns"])
    return attack_card(use, "Attack one foe, and weaken every foe that attacks you.", [
        f"No foe can block {long}.",
        f"During those turns, each turn in which a foe attacks you makes its later attacks do {p['part']} % "
        f"less damage to you, up to {p['part'] * p['most']} % less. This lasts for the rest of the fight.",
        "It also happens when you block the foe's attack.",
    ])  # fmt: skip


def _buried_in_sand(use: Use) -> Card:
    p, buried = numbers(use), condition_word(use.data, "buried")
    return block_card(use, "Block, and bury foes that keep attacking you.", [
        f"This works {span(p['turns'])}. Each of those turns in which a foe attacks you counts, even when "
        "you block the attack.",
        f"At the end of a foe's {ORDINAL[p['needs']]} such turn it is {buried}: it can't attack for the "
        f"next {p['buried']} turns. Its count then starts again from 0.",
        "A foe keeps its count for the whole fight, also when you use this again.",
        f"If a skill already stopped that foe from attacking in the last {LOCK} turns, it is {buried} as "
        "soon as those turns are over.",
    ])  # fmt: skip


def _same_thought(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, then have a companion do what you do.", [
        f"For the {p['turns']} turns after this one, your companion does what you do. If you have no "
        "companion in the fight, a wolf does it.",
        f"If your attack on one of those turns makes a foe lose a hit, that foe loses "
        f"{count(p['hits'], 'more hit')} at the end of the turn.",
        "If you block on one of those turns, one foe's attack hits your companion and does nothing to you or "
        "to it.",
        f"On each of those turns in which you heal in any way, you heal {use.hp(p['heal'])} HP more.",
    ])  # fmt: skip


def _four_seasons(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and choose a season each turn.", [
        f"Choose a season now, and another on each of the {p['turns'] - 1} turns after this one, together "
        "with any move. You can have each season once. If you choose none on a later turn, you "
        "get the first season below that you haven't had.",
        f"Spring: you heal {use.hp(p['heal'])} HP at once.",
        f"Summer: every foe loses {hits_word(p['hits'])} at the end of the turn.",
        "Autumn: no foe can block this turn.",
        "Winter: no foe's attack reaches you this turn.",
    ])  # fmt: skip


def _circling_crows(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, then hurt the weakest foe each turn.", [
        f"Crows stay {span(p['turns'])}. At the end of each of those turns, the foe with the fewest hits "
        f"left loses {hits_word(p['hits'])}.",
        f"Each foe that falls while they are there makes them stay {count(p['longer'], 'turn')} longer. "
        "A foe that gives up doesn't.",
    ])  # fmt: skip


def _half_light(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, then attack harder and be safe by turns.", [
        f"The {p['turns']} turns after this one are light, dark, light, dark.",
        f"In a light turn, an attack of yours that makes a foe lose a hit does "
        f"{count(p['hits'], 'more hit')}.",
        "In a dark turn, no foe's attack reaches you, and you can't attack. You can make any other move.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "rust_rain": _rust_rain,
    "buried_in_sand": _buried_in_sand,
    "same_thought": _same_thought,
    "four_seasons": _four_seasons,
    "circling_crows": _circling_crows,
    "half_light": _half_light,
}
