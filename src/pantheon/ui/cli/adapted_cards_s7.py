"""The cards of the 21 joined skills of MF7.S7 (D-216), whose rules are in `engine/own/adapted_s7.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.own.parts import LOCK
from pantheon.ui.cli.adapted_cards_s6 import no_hit, numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, also, card
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    block_card,
    condition_word,
    facts_of,
    span,
)


def _spread_the_bleeding(use: Use) -> Card:
    p, bleeding = numbers(use), condition_word(use.data, "bleeding")
    return attack_card(use, "Attack a bleeding foe to make every foe bleed and heal yourself.", [
        f"If the foe you choose was already {bleeding}, every foe bleeds {span(use.longer(p['bleeds']))}, "
        "this one included. If it wasn't, this is a plain attack.",
        f"You then heal about {use.hp(p['heal'])} HP for each foe that bleeds.",
    ])  # fmt: skip


def _tie_its_shadow(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and hurt it when foes hurt you.", [
        f"You tie the foe's shadow to yours for the {p['turns']} turns after this one.",
        f"On each of those turns, if that foe attacks you and you lose HP to any foe's attack, it loses "
        f"{use.takes(p['hits'], later=True)} at the end of the turn.",
        "If you lose no HP that turn, it loses nothing.",
    ])  # fmt: skip


def _iron_heart(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and get armour whenever you heal.", [
        f"{_cap(span(p['turns']))}, each time you heal, you get as much armour as the HP you heal. You still "
        "heal.",
        f"You can have up to {use.hp(p['most'])} HP of armour this way. Attacks take the armour's HP before "
        "yours.",
        "A healing skill gives its full amount as armour even when you have no HP to heal.",
        "The armour stays until attacks use it up or the fight ends.",
    ])  # fmt: skip


def _ringing_steel(use: Use) -> Card:
    more = use.more(numbers(use)["hits"])
    return attack_card(use, "Attack one foe, then do more damage if you keep attacking.", [
        f"If your attack next turn makes a foe lose HP, that foe loses {more}. Any attack counts, with a "
        "skill or without.",
        f"If it did, your attack on the turn after that takes {more} in the same way.",
        "A turn in which you make no foe lose HP with an attack ends this.",
    ])  # fmt: skip


def _returning_blade(use: Use) -> Card:
    return attack_card(use, "Throw your weapon at one foe; it hits again next turn.", [
        f"At the end of next turn the weapon comes back, and one foe loses "
        f"{use.takes(numbers(use)['hits'], later=True)}. It needs no roll, and blocking doesn't stop it.",
        "It is the foe you choose for your move next turn. If you choose none, it is the first foe.",
        "Next turn you can't use a [[strike|Strike]] skill. You can attack with any other skill, or with "
        "none.",
    ])  # fmt: skip


def _heavy_world(use: Use) -> Card:
    long = span(numbers(use)["turns"])
    return block_card(use, "Block, and stop every foe's heavy attacks.", [
        f"{_cap(long)}, a foe's heavy attack does nothing to you. Other attacks work as usual.",
        "During those turns you can't run away or use a move skill.",
    ])  # fmt: skip


def _thunder_underground(use: Use) -> Card:
    n = numbers(use)["prone"]
    return attack_card(use, "Attack one foe, then knock foes down next turn.", [
        "At the end of next turn, every foe that isn't blocking on that turn falls to the ground.",
        f"A foe on the ground is {condition_word(use.data, 'prone')} for the {n} turns after that.",
    ])  # fmt: skip


def _grow_from_the_dead(use: Use) -> Card:
    return block_card(use, "Block, and heal for each foe that has fallen.", [
        f"You heal about {use.hp(numbers(use)['heal'])} HP for each foe that has fallen in this fight.",
        "Each fallen foe counts once in the fight. A foe that gave up doesn't count.",
        "You can use this only when a foe has fallen that you haven't counted yet.",
    ])  # fmt: skip


def _blood_rose(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, then hurt it and heal each time it attacks you.", [
        f"For the {p['turns']} turns after this one, each turn in which that foe attacks you, it loses "
        f"{use.takes(p['hits'], later=True)} and you heal {use.hp(p['heal'])} HP at the end of the turn.",
        "This also happens when you block its attack.",
    ])  # fmt: skip


def _dream_pollen(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and stop every foe for a turn.", [
        "No foe attacks or blocks this turn.",
        "No foe makes a heavy attack next turn. One that was about to makes a plain attack instead.",
    ])  # fmt: skip


def _night_hunter(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and hide if it falls.", [
        "If the foe you choose falls to this attack, you are hidden until an attack of yours next makes a "
        "foe lose HP.",
        f"While you are hidden, each attack does about {use.blow_hp(p['defence'])} HP less damage to you.",
        f"The attack that ends your hiding takes {use.more(p['hits'])} from the foe.",
    ])  # fmt: skip


def _sun_lion(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and have every foe attack a lion instead of you.", [
        f"{_cap(span(p['turns']))}, every foe that attacks hits the lion and not you. "
        f"After {p['attacks']} attacks it is gone, and any more hit you as usual.",
        f"A foe that attacks the lion is {condition_word(use.data, 'blinded')} on the turn after: its "
        "attacks do half damage.",
    ])  # fmt: skip


def _pack_from_everywhere(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, stop foes from blocking, and hit one foe next turn.", [
        f"No foe can block {span(p['turns'])}.",
        f"At the end of next turn, your companion attacks from behind, and one foe loses "
        f"{use.takes(p['hits'], later=True)}. If you have no companion in the fight, a wolf does it.",
        "It is the foe you choose for your move next turn. If you choose none, it is the first foe.",
    ])  # fmt: skip


def _siren_song(use: Use) -> Card:
    return no_hit(use, "Stop every foe that hasn't been hurt.", [
        f"Every foe that has lost no HP in this fight can't attack or block "
        f"{span(use.longer(numbers(use)['exchanges']))}.",
        "If such a foe loses HP, this ends for that foe.",
        "It reaches all foes, whichever you choose. You can't use it once every foe has been hurt.",
    ])  # fmt: skip


def _frozen_blood(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Stop a bleeding foe for as long as it would have bled.", [
        f"You can use this only on a foe that is {condition_word(use.data, 'bleeding')}. It stops bleeding.",
        f"It is {condition_word(use.data, 'held')} this turn, and one more turn for each turn of bleeding it "
        f"had left, up to {p['most']} more. It can't attack or block.",
        f"If it was Held, or another skill stopped it from attacking, in the last {LOCK} turns, nothing "
        "happens, and it goes on bleeding.",
    ])  # fmt: skip


def _break_the_cold_blade(use: Use) -> Card:
    p, data = numbers(use), use.data
    return attack_card(use, "Attack one foe, and break its weapon if it is cold.", [
        f"If the foe you choose was already {condition_word(data, 'chilled')} or "
        f"{condition_word(data, 'held')}, or has [[path_cold|cold]] on it, its attacks "
        f"do {p['part']} % less damage to you for the rest of the fight.",
        "A foe's weapon can break once.",
    ])  # fmt: skip


def _strike_twice(use: Use) -> Card:
    return attack_card(use, "Attack one foe now, and hit again next turn.", [
        f"At the end of next turn, one foe loses {use.takes(numbers(use)['hits'], later=True)}. It needs no "
        "roll, and blocking doesn't stop it.",
        "It is the foe you choose for your move next turn. If you choose none, it is the first foe.",
    ])  # fmt: skip


def _family_ghost(use: Use) -> Card:
    more = use.more(numbers(use)["hits"])
    return block_card(use, "Block, and have a ghost take an attack for you.", [
        "The next attack that gets past your block, this turn or later in the fight, hits the ghost and not "
        "you. The ghost is then gone.",
        "You learn which affinities the foe that hit the ghost is weak to.",
        f"If it is weak to none, the next attack of yours that makes it lose HP takes {more}.",
    ])  # fmt: skip


def _haunt(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Hurt one foe on each turn it doesn't attack you.", [
        f"{_cap(span(p['turns']))}, on each turn in which the foe you choose doesn't attack you, it loses "
        f"{use.takes(p['hits'], later=True)} at the end of the turn.",
        "It doesn't matter why it doesn't attack: it blocked, something stopped it, or its attack missed. "
        "That includes this turn: this skill works as an attack, so the foe can't attack you this turn.",
    ])  # fmt: skip


def _fire_dance(use: Use) -> Card:
    p = numbers(use)
    return card("Dance, then attack and block, to hurt every foe.", [
        f"You dance {span(p['turns'])}. Do three things in that time, in any order: move, attack and block. "
        "Using this skill counts as the move.",
        f"At the end of the turn in which you have done all three, every foe loses "
        f"{use.takes(p['hits'], later=True)} and the dance ends. Each turn, only one of the three counts.",
        "The attack and the block count with any skill or none, on any roll.",
        f"While you dance, attacks do {p['open']} % more damage to you.",
        "It always works. You don't roll for it. You stay in the fight.",
    ], None, facts_of(use, f"{MOVE_COST} The foes still attack you."))  # fmt: skip


def _voices_in_the_wind(use: Use) -> Card:
    p = numbers(use)
    made = block_card(use, "Block, see what foes will do, and take less damage.", [
        f"Attacks do {p['part']} % less damage to you {span(p['turns'] + 1)}.",
    ])  # fmt: skip
    return also(made, "Outside a fight, once a day, you hear what was said where you are in the last day.")


def _cap(text: str) -> str:
    return text[0].upper() + text[1:]


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "spread_the_bleeding": _spread_the_bleeding,
    "tie_its_shadow": _tie_its_shadow,
    "iron_heart": _iron_heart,
    "ringing_steel": _ringing_steel,
    "returning_blade": _returning_blade,
    "heavy_world": _heavy_world,
    "thunder_underground": _thunder_underground,
    "grow_from_the_dead": _grow_from_the_dead,
    "blood_rose": _blood_rose,
    "dream_pollen": _dream_pollen,
    "night_hunter": _night_hunter,
    "sun_lion": _sun_lion,
    "pack_from_everywhere": _pack_from_everywhere,
    "siren_song": _siren_song,
    "frozen_blood": _frozen_blood,
    "break_the_cold_blade": _break_the_cold_blade,
    "strike_twice": _strike_twice,
    "family_ghost": _family_ghost,
    "haunt": _haunt,
    "fire_dance": _fire_dance,
    "voices_in_the_wind": _voices_in_the_wind,
}
