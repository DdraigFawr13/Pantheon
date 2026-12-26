"""The cards of the Common skills of Flame, Frost, Water, Storm and Wind with a new rule (MF16.S6b, D-251).
Their rules are in `engine/own/varied_s6.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pantheon.engine.magic import HELD
from pantheon.engine.own import varied_s6 as rules
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import ATTACKER, MOVE_COST, Card, card
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, facts_of, span

ONLY_ON_A_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
)
HP_ON_A_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest still happens."
)
HEAVY = "[[heavy|heavy attack]]"
ICY = "[[ground_icy|icy ground]]"
FALLS = "it can't block, and its attacks do half damage"


def _step(use: Use, lead: str, does: Sequence[str], quick: bool = False) -> Card:
    """A Move skill with no roll. A `quick` one leaves the turn's move."""
    moves = ["You still make a move this turn, before the foes attack."] if quick else []
    said = [*does, *moves, "It always works. You don't roll for it. You stay in the fight."]
    return card(lead, said, None, facts_of(use, "In a fight." if quick else MOVE_COST))


# Flame ------------------------------------------------------------------------------------------------------


def _ember_brand(use: Use) -> Card:
    return attack_card(use, "Attack one foe and leave a brand on it, to wake later.", [
        "A brand stays on the foe. On any later turn you can wake it along with your move.",
        f"The foe then loses {use.takes(numbers(use)['hits'], later=True)} before you make your move, even "
        "if it is blocking, and it can't block that turn.",
        "You can have one brand at a time.",
    ])  # fmt: skip


def _ember_mantle(use: Use) -> Card:
    most = numbers(use)["most"]
    return block_card(use, "Block, and save up heat from the foes that attack you.", [
        f"For each foe that attacks you this turn, your next Flame attack does {use.more(1)}, up to "
        f"{use.damage(most)} more.",
        "The heat stays until a Flame attack of yours makes a foe lose HP, or the fight ends.",
    ])  # fmt: skip


def _spreading_flame(use: Use) -> Card:
    burning = condition_word(use.data, rules.BURNING)
    return attack_card(use, "Attack one foe and set a fire that jumps from foe to foe.", [
        f"The foe is {burning} this turn: it loses {use.takes(1, later=True)} at the end of it.",
        "Each turn after that, the fire jumps to a foe that it hasn't burned yet, and that foe is "
        f"{burning} for that turn.",
        "When there is no such foe left, the fire goes out.",
        ONLY_ON_A_TRIUMPH,
    ])  # fmt: skip


def _red_hot_hilt(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe and make its weapon too hot to hold.", [
        f"What the foe holds is red-hot {span(p['turns'])}.",
        f"Each of those turns in which it blocks, it loses {use.takes(p['hits'], later=True)}.",
        f"In those turns, its {HEAVY}s do {p['less']} % less damage.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _delayed_blast(use: Use) -> Card:
    return block_card(use, "Block, and leave a fire that blows up next turn.", [
        f"If you attack on that turn, you lose {use.hp(numbers(use)['hp_percent'])} HP too, but never your "
        "last HP. With any other move, you are out of its way.",
    ])  # fmt: skip


# Frost ------------------------------------------------------------------------------------------------------


def _ice_skates(use: Use) -> Card:
    return _step(use, "Take less damage this turn, and still make a move.", [
        f"Attacks on you this turn do {numbers(use)['less']} % less damage.",
        f"If the fight is on {ICY}, they do no damage at all.",
    ], quick=True)  # fmt: skip


def _frostbite_cut(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, then leave it alone and hit it harder later.", [
        "The foe gets frostbite. It grows at the end of each later turn in which you don't attack that foe.",
        f"Your next attack on the foe does {use.more(p['each'])} for each turn it grew, up to "
        f"{use.damage(p['most'])} more, and the frostbite is gone.",
    ])  # fmt: skip


def _crack_the_ice(use: Use) -> Card:
    names = " or ".join(condition_word(use.data, c) for c in (rules.CHILLED, HELD))
    return attack_card(use, "Attack one foe, and break the ice on it for more damage.", [
        f"If the foe is already {names}, it loses {use.more(numbers(use)['hits'])}, and it is no longer "
        "either.",
        f"The pieces also turn the ground into {ICY} for the rest of the fight.",
    ])  # fmt: skip


# Water ------------------------------------------------------------------------------------------------------


def _ebb(use: Use) -> Card:
    most = numbers(use)["most"]
    return _step(use, f"Stay out of every foe's reach for up to {most} turns.", [
        f"Choose how many turns, from 1 to {most}, this one included.",
        "In those turns no attack does damage to you, and you can't attack.",
        "You can still block, heal, or use any other skill or item.",
    ])  # fmt: skip


def _water_lash(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and pull it down or in front of you.", [
        "You also choose one of two things:",
        f"Feet: the foe is {condition_word(use.data, rules.PRONE)} {span(use.longer(p['exchanges']))}: "
        f"{FALLS}.",
        "Front: the next attack that another foe makes on you this turn hits this foe instead, for "
        f"{use.foes(p['hits'])}. {ATTACKER} You can choose this only while there are two foes or more.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _healing_spring(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and heal each turn until an attack hurts you.", [
        f"You heal {use.hp(p['heal'])} HP at the end of each turn, {span(p['turns'])}.",
        "The first attack that costs you HP ends this, and you don't heal on that turn.",
    ])  # fmt: skip


def _returning_wave(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and do damage on the next turns that you block.", [
        f"At the end of each turn after this one, if you blocked again, one foe loses "
        f"{use.takes(p['hits'], later=True)}, even if it is blocking.",
        f"This ends on the first turn in which you don't block, or after {p['times']} times.",
    ])  # fmt: skip


# Storm ------------------------------------------------------------------------------------------------------


def _flash_step(use: Use) -> Card:
    return _step(use, "Make heavy attacks miss you, and still make a move.", [
        f"Each foe that makes a {HEAVY} on you this turn misses, and loses "
        f"{use.takes(numbers(use)['hits'], later=True)}.",
        "Other attacks still reach you.",
    ], quick=True)  # fmt: skip


def _static_skin(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and hold a shock for the next foe you touch.", [
        f"From next turn, you hold a shock for {p['turns']} turns. It goes into the first foe that you hit "
        "with a "
        "weapon, your hands or a [[strike|Strike]] skill, or whose attack costs you HP.",
        f"That foe is {condition_word(use.data, HELD)} on the turn after: it can't attack or block.",
        "A foe that was stopped in the last 3 turns can't be stopped again. The shock then waits for "
        "another.",
    ])  # fmt: skip


def _wild_surge(use: Use) -> Card:
    p, held = numbers(use), condition_word(use.data, HELD)
    fight = use.state.fight
    now = [f"This turn it is {rules.surge(use.state).capitalize()}."] if fight is not None else []
    return attack_card(use, "Attack one foe, with an extra that changes every turn.", [
        "Something else happens too. It changes every turn, and you see it before you choose your move.",
        f"Strong: the foe loses {use.more(p['hits'])}. Wide: every other foe loses "
        f"{use.takes(p['hits'], later=True)}.",
        f"Shock: the foe is {held} {span(use.longer(p['exchanges']))}: it can't attack or block. Kind: you "
        f"heal {use.hp(p['heal'])} HP.",
        *now,
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _bang(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and make every heavy attack come a turn later.", [
        f"Every foe that is about to make a {HEAVY} does nothing this turn, and makes that attack next turn "
        "instead.",
        "This works once a fight on each foe.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _thunderclap_kick(use: Use) -> Card:
    p = numbers(use)
    prone = condition_word(use.data, rules.PRONE)
    return attack_card(use, "Attack one foe, much harder right after a Move skill.", [
        "This is for when you used a Move skill last turn, or earlier this turn.",
        f"Then the foe loses {use.more(p['hits'])} and is {prone} {span(use.longer(p['exchanges']))}: "
        f"{FALLS}.",
    ])  # fmt: skip


def _piercing_bolt(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and hit the next one each time a foe falls.", [
        f"If that puts the foe out of the fight, the next foe loses "
        f"{use.takes(numbers(use)['hits'])}, even if it is blocking. If that one falls too, the bolt flies "
        "on again.",
        "If the foe you choose is [[blocking|blocking]], it loses HP only on a Triumph.",
    ])  # fmt: skip


def _spark_dodge(use: Use) -> Card:
    most = numbers(use)["most"]
    return _step(use, "Use up charges to make attacks miss, and still make a move.", [
        f"Choose how many [[path_charge|charges]] to use up, from 1 to {most}.",
        "For each, one attack on you this turn misses, the worst one first.",
        "You can't use it without a charge, or as your second move.",
    ], quick=True)  # fmt: skip


# Wind -------------------------------------------------------------------------------------------------------


def _shove(use: Use) -> Card:
    p, prone = numbers(use), condition_word(use.data, rules.PRONE)
    return attack_card(use, "Attack one foe and push it into what is behind it.", [
        "You also choose what is behind the foe:",
        f"Nothing: it is {prone} {span(use.longer(p['exchanges']))}: {FALLS}. Another foe: both are {prone} "
        f"{span(use.longer(p['both']))}.",
        f"A wall: it loses {use.more(p['hits'])}. A drop: it is out of the fight, but an [[elite|elite]] is "
        f"only {prone}, as with nothing.",
        "You can choose a wall or a drop only if the story has shown one there, and only once a fight.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _tailwind(use: Use) -> Card:
    return _step(use, "Take far less damage this turn, and make two moves next turn.", [
        f"Attacks on you this turn do {numbers(use)['less']} % less damage.",
        "Next turn you make two moves, one after the other, before the foes attack.",
    ])  # fmt: skip


def _turning_wind(use: Use) -> Card:
    long = span(numbers(use)["turns"])
    return block_card(use, "Block, and make plain attacks miss you for some turns.", [
        f"{long[0].upper()}{long[1:]}, every attack on you misses, except a {HEAVY}.",
    ])  # fmt: skip


def _dust_devil(use: Use) -> Card:
    p = numbers(use)
    long = span(p["turns"])
    return block_card(use, "Block behind a whirl of dust, and throw it later.", [
        f"{long[0].upper()}{long[1:]}, attacks do {p['less']} % less damage to you.",
        "From next turn, you can throw the dust along with your move. The whirl is then gone, and every foe "
        f"is {condition_word(use.data, rules.BLINDED)} {span(use.longer(p['exchanges']))}: its "
        "attacks do half damage.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "ember_brand": _ember_brand,
    "ember_mantle": _ember_mantle,
    "tinderline": _spreading_flame,
    "glowing_hilt": _red_hot_hilt,
    "delayed_blast": _delayed_blast,
    "y_ice_skates": _ice_skates,
    "frostbite_cut": _frostbite_cut,
    "hairline": _crack_the_ice,
    "tideward": _ebb,
    "water_lash": _water_lash,
    "clear_spring": _healing_spring,
    "round_again": _returning_wave,
    "thunderstep": _flash_step,
    "static_skin": _static_skin,
    "x_wildblood_wild_surge": _wild_surge,
    "y_bang": _bang,
    "thunderclap_kick": _thunderclap_kick,
    "before_the_thunder": _piercing_bolt,
    "spark_dodge": _spark_dodge,
    "hard_gust": _shove,
    "tailwind": _tailwind,
    "turning_wind": _turning_wind,
    "y_dust_devil": _dust_devil,
}
