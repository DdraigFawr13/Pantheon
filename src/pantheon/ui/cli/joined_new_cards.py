"""The cards of the joined skills of MF15.S10 (D-247) and of Held Edge (MF21.S7d, D-309), whose rules
are in `engine/own/joined_new.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import prices
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import Card
from pantheon.ui.cli.path_cards import NO_LOCK
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, span

ONLY_HP = "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
CREATURE, DOSES = "[[path_your_creature|creature]]", "[[path_dose|doses]]"
THINGS = "[[path_things_that_stand|standing things]]"
NEEDS_CREATURE = "You need a creature with you."
NEEDS_DOSES = "This works only with the path [[path_dose|Doses That Add Up]]. Without it,"


def _pendulum(use: Use) -> Card:
    p = numbers(use)
    back = [use.takes(n, later=True) for n in range(1, p["most"] + 1)]
    return attack_card(use, "Attack, and start a heavy pendulum of force.", [
        "It comes back at you at the end of the second turn after this one, and then every second turn.",
        "If you [[block|block]] on that turn, with any block, you send it at a foe. The first time the foe "
        f"loses {back[0]}, then {back[1]}, then {back[2]}. Then it stops.",
        f"If you don't block on that turn, you lose {use.hp(p['costs'])} HP and it stops. This can't bring "
        "you down.",
        "A new pendulum takes the place of the old one and starts again.",
        ONLY_HP,
    ])  # fmt: skip


def _bursting_double(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and fill your doubles with force.", [
        "Each foe that attacks one of your [[path_doubles|doubles]] loses "
        f"{use.takes(p['hits'], later=True)} at the end of that turn. "
        "This starts now, and lasts for as long as a double stands.",
        "If none stands at the end of this turn, 1 double appears.",
        "This works only with the path [[path_doubles|Which One Is You]]. Without it, you only block.",
    ])  # fmt: skip


def _throw_what_stands(use: Use) -> Card:
    p, word = numbers(use), condition_word
    return attack_card(use, "Throw a thing that stands beside you.", [
        f"Choose one of your {THINGS}. If the foe loses HP, the thing is gone. If not, it stays.",
        f"A sword: the foe loses {use.more(p['sword'])}, and [[blocking|blocking]] doesn't protect it.",
        f"A shield: the foe loses {use.more(p['hits'])} and is {word(use.data, 'prone')} {span(p['down'])}: "
        "its attacks do half damage.",
        f"A net: the foe loses {use.more(p['hits'])} and is {word(use.data, 'held')}: it can't attack "
        f"{span(p['held'])}. {NO_LOCK}",
        "With a shield or a net, a foe that is blocking loses HP only on a Triumph.",
        "You need a thing that stands beside you.",
    ])  # fmt: skip


def _teach_a_spell(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and teach your creature a spell.", [
        f"Your {CREATURE} learns the last Common attack spell you used in this fight, hit or miss.",
        "Each time the creature attacks a foe, it casts that spell too. The foe loses "
        f"{use.more(p['hits'], later=True)} and gets what the spell leaves on a foe, such as Burning. What "
        "else the spell does, it does only for you.",
        f"Each cast costs you {p['mana']} mana. If you have less, the creature only attacks.",
        "It knows one spell at a time, and takes it along when it goes home.",
        f"{NEEDS_CREATURE} It attacks only if you tell it to.",
    ])  # fmt: skip


def _buried_spell(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and bury a spell for the next attacker.", [
        "Choose one of your Common attack spells. You pay its mana now, on top of this skill's.",
        "From next turn on, the first foe that is about to attack you steps on it. The foe loses "
        f"{use.takes(p['hits'], later=True)}, gets what the spell leaves on a foe, such as Burning, and its "
        f"attack does {p['cut']} % less damage that turn. What else the spell does is left out.",
        "On that turn it counts as if you had cast a spell.",
        "You can have one spell buried at a time. After the fight it is gone.",
    ])  # fmt: skip


def _brew_poison(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and pay mana to poison a foe.", [
        f"Choose how much. For {p['mana']} more mana the foe gets 1 dose, for {2 * p['mana']} more it gets 2 "
        f"{DOSES}.",
        "You don't have to hit the foe, and it doesn't matter if it is [[blocking|blocking]].",
        "If you name no foe, the first one gets them.",
        f"{NEEDS_DOSES} you only block.",
    ])  # fmt: skip


def _imaginary_poison(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack, and make the foe believe it is poisoned.", [
        f"{span(p['exchanges']).capitalize()}, the foe believes that it has {p['doses']} more {DOSES} in it "
        "than it has.",
        "If its real doses and these together would be enough to bring it down, it faints. It is out of the "
        "fight, alive, and you get all its XP.",
        "An [[elite|elite]] foe and the last guardian of a rift don't faint: they fall.",
        "After that the foe stops believing in them. A second use starts the turns again, but adds no more.",
        ONLY_HP,
        f"{NEEDS_DOSES} this is only an attack.",
    ])  # fmt: skip


def _poisoned_long_ago(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack, and find that you poisoned the foe earlier.", [
        f"The foe gets 1 dose for each turn that the fight has lasted, this one too, up to {p['most']} "
        f"{DOSES}. That includes the dose it gets from any good hit.",
        "This works once on each foe in a fight. After that, it gets 1 dose.",
        ONLY_HP,
        f"{NEEDS_DOSES} this is only an attack.",
    ])  # fmt: skip


def _hourglass(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and set up an hourglass to turn over later.", [
        f"While its sand runs, {span(p['most'])}, attacks on you do {p['less']} % less damage.",
        "On any later turn you can turn it over, together with any move. The sand then stops protecting you.",
        "For as many turns as it ran, that turn included, each attack of yours that makes a foe lose HP "
        f"takes {use.more(p['hits'])}. After {p['most']} turns it gives no more, but it waits for you.",
        "You can't set up another one until all of this is over.",
    ])  # fmt: skip


def _sand_copy(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and copy a thing that stands beside you.", [
        f"Choose one of your {THINGS}. A copy made of sand rises beside it. It works once and falls apart.",
        f"A sword: a foe loses {use.takes(p['hits'], later=True)} at the end of next turn.",
        "A shield: it takes half the damage of the next attack that comes through to you.",
        "A net: it falls on the next foe that is about to make a [[heavy|heavy attack]], which then can't "
        f"attack. {NO_LOCK}",
        "The copy doesn't count as one of your three things, and a new thing doesn't end it.",
        "You need a thing that stands beside you.",
    ])  # fmt: skip


def _arm_your_creature(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and give your creature a tool.", [
        f"Choose what you make for your {CREATURE}.",
        f"A sword: with its next attack, a foe loses {use.more(p['hits'], later=True)}.",
        "A shield: it can protect you 1 more time.",
        "A net: the next foe that it protects you from can't attack on the turn after. If something else "
        "stopped that foe in the last 3 turns, the net waits for another one.",
        "It can hold one sword and one net at a time, and takes them along when it goes home.",
        NEEDS_CREATURE,
    ])  # fmt: skip


def _take_its_turn(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack, and move again in your creature's place.", [
        "You make another move this turn, before any foe attacks. This happens even if you miss.",
        f"Your {CREATURE} stands still {span(p['exchanges'])}. It doesn't attack or protect you, and you "
        "can't tell it what to do.",
        "You can't use this as the second move of a turn, or while the creature stands still.",
        NEEDS_CREATURE,
    ])  # fmt: skip


def _held_edge(use: Use) -> Card:
    p = numbers(use)
    more = use.more(p["hits"], later=True)
    return block_card(use, "Block, and keep a blade of mana for next turn.", [
        "It goes with your first attack next turn, with any skill or none. If that is a "
        f"[[good_hit|good hit]], it gets past a [[blocking|block]] and the foe loses {more}.",
        "Whatever you roll for that attack, the blade is then gone.",
        "If you don't attack next turn, the blade turns back into mana when the turn ends: you get up to "
        f"{prices.now(use.state, p['mana'])} back.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "pendulum": _pendulum,
    "bursting_double": _bursting_double,
    "throw_what_stands": _throw_what_stands,
    "teach_a_spell": _teach_a_spell,
    "buried_spell": _buried_spell,
    "brew_poison": _brew_poison,
    "imaginary_poison": _imaginary_poison,
    "poisoned_long_ago": _poisoned_long_ago,
    "hourglass": _hourglass,
    "sand_copy": _sand_copy,
    "arm_your_creature": _arm_your_creature,
    "take_its_turn": _take_its_turn,
    "held_edge": _held_edge,
}
