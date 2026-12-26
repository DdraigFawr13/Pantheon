"""The cards of the rarer skills of Flame, Storm, Wind and Iron with a new rule (MF16.S11b, D-251). Their
rules are in `engine/own/varied_s11.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pantheon.engine.own import varied_s11 as rules
from pantheon.engine.own.joined import SUNDERED
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, also, card, chances
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    bind_card,
    block_card,
    condition_word,
    facts_of,
    span,
)

ELITE = "[[elite|elite]]"
FIGHT = "for the rest of the fight"
HEAVY = "[[heavy|heavy attack]]"
BLOCKING = "[[blocking|blocking]]"
SURE = "It always works. You don't roll for it."
SOON = "a foe that was stopped in the last 3 turns"
HP_ON_A_TRIUMPH = f"If the foe is {BLOCKING}, it loses HP only on a Triumph. The rest happens all the same."
_BIND_MOVE = f"{MOVE_COST} The other foes still attack you."


def _cap(text: str) -> str:
    return text[0].upper() + text[1:]


def _own_bind(use: Use, lead: str, does: Sequence[str]) -> Card:
    """A Bind that doesn't make its foe Held: only its rule, on a Triumph or a Success."""
    rolls = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": "Nothing happens",
        "failure": "Nothing happens",
    }
    facts = [(name, text) for name, text in facts_of(use, _BIND_MOVE) if name != "Limit"]  # Nothing is Held.
    return card(lead, does, ("Your [[roll|roll]] decides if this happens:", rolls), facts)


# Flame ------------------------------------------------------------------------------------------------------


def _flame_curtain(use: Use) -> Card:
    p, time = numbers(use), _cap(span(numbers(use)["turns"]))
    return block_card(use, "Block, and put a fire between you and the foes.", [
        f"{time}, a foe with {use.damage(p['left'], later=True)} HP or less left, which one attack of yours "
        "could finish, can't attack you.",
        f"In that time, any other foe that attacks you is {condition_word(use.data, rules.BURNING)} that "
        "turn.",
        f"An {ELITE} always comes through. So does {SOON}.",
    ])  # fmt: skip


def _firepot(use: Use) -> Card:
    burning, turns = condition_word(use.data, rules.BURNING), span(use.longer(numbers(use)["turns"]))
    return attack_card(use, "Attack one foe, and burn two now or all of them later.", [
        "Choose before you throw:",
        f"Lit: that foe and one other foe are {burning} {turns}.",
        f"Unlit: oil covers every foe {FIGHT}. The next time a Flame attack of yours makes one of them lose "
        f"HP, they are all {burning} {turns}, and the oil is gone.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _mirage(use: Use) -> Card:
    p, burning = numbers(use), condition_word(use.data, rules.BURNING)
    return block_card(use, "No attack hits you, for longer if foes are burning.", [
        "No attack does damage to you this turn.",
        f"This lasts {p['each']} turn longer for each foe that is {burning} when you use it, and "
        f"{p['most']} turns longer at most.",
    ])  # fmt: skip


def _leather_apron(use: Use) -> Card:
    p = numbers(use)
    made = block_card(use, "Block, and take less damage for the rest of the fight.", [
        f"{_cap(FIGHT)}, each attack does about {use.blow_hp(p['defence'])} HP less damage to you.",
        f"In that time, attacks of foes whose [[affinity|affinity]] is Flame do {100 - p['flame_percent']} % "
        "less damage as well.",
    ])  # fmt: skip
    return also(
        made, "Outside a fight, you can hold anything hot in your bare hands for a minute. It always works."
    )


def _melt_armour(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Soften a foe's armour, and choose next turn what it is good for.", [
        f"The foe is {condition_word(use.data, SUNDERED)} {span(use.longer(p['turns']))}: it can't block.",
        f"If you attack that foe next turn, your attack makes it lose {use.more(p['hits'])}.",
        "If you don't attack it next turn, the metal sets hard: it can't attack you on the turn after that.",
        f"This doesn't stop {SOON}.",
    ])  # fmt: skip


def _ring_of_fire(use: Use) -> Card:
    p, burning = numbers(use), condition_word(use.data, rules.BURNING)
    return attack_card(use, "Attack two foes, and burn the others whenever one is out.", [
        f"Fire burns round the foes, {span(p['turns'])}. When a foe is brought down in that time, every "
        f"other foe is {burning} on the next turn.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


# Storm ------------------------------------------------------------------------------------------------------


def _chain_lightning(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and the foes after it in the list.", [
        f"The lightning jumps to the next {p['jumps']} foes in the list. Each loses {use.takes(1)}. After "
        "the last foe it goes on from the top, and it never comes back to a foe.",
        f"A foe that is {BLOCKING} stops it and loses no HP, the first one too unless you roll a Triumph. "
        f"But that foe can't block on the next {use.longer(p['turns'])} turns.",
    ])  # fmt: skip


def _stormfence(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and pay mana later to stop the attacks you choose.", [
        f"On each of the next {p['turns']} turns, you can stop attacks along with your move. You see what "
        "the foes are about to do, and choose which attacks to stop.",
        f"An attack that you stop does nothing. It costs you {p['mana']} mana, or {p['heavy']} for a "
        f"{HEAVY}.",
    ])  # fmt: skip


def _live_wire(use: Use) -> Card:
    p = numbers(use)
    lost = use.takes(p["hits"], later=True)
    return block_card(use, "Block, and join two foes so that one pays for the other's attack.", [
        f"You choose two foes. A live wire joins them, {span(p['turns'])}.",
        f"Once a turn, when one of them attacks you, the other loses {lost}.",
        "The wire is gone when one of them is out of the fight.",
        f"If there is only one foe, it loses {lost} the first time it attacks you, and the wire is gone.",
    ])  # fmt: skip


def _lockbolt(use: Use) -> Card:
    p = numbers(use)
    return bind_card(use, "Stop one foe from attacking, and attack another one through it.", [
        f"{_cap(span(p['turns']))}, when your attack makes that foe lose HP, one other foe loses "
        f"{use.takes(p['hits'], later=True)} too.",
    ])  # fmt: skip


def _skyfall(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and pay HP for bolts that find the strongest.", [
        f"You choose 1, 2 or {len(rules.Skyfall.BOLTS)} bolts. Each costs you {use.hp(p['hp_percent'])} HP, "
        "whatever you roll, but never your last HP.",
        "The bolts come down one by one. Each time, the foe with the most HP left at that moment loses "
        f"{use.takes(1)}, even if it is {BLOCKING}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _stormcrown(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, then attack harder for some turns or lose HP.", [
        f"On each of the next {p['turns']} turns, a foe that loses HP to your attack loses "
        f"{use.more(p['hits'])}.",
        f"On each of those turns in which no foe has lost HP by the time the foes have attacked, you lose "
        f"{use.hp(p['hp_percent'])} HP, but never your last HP.",
    ])  # fmt: skip


def _ball_lightning(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and leave lightning that follows who moved last.", [
        f"A ball of lightning floats in the fight, {span(p['turns'])}. At the end of each turn, the last foe "
        f"in the list that attacked you loses {use.takes(p['hits'], later=True)}.",
        f"If no foe attacked you in a turn, you lose {use.hp(p['hp_percent'])} HP, but never your last HP.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _discharge(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Hurt one foe badly, then go without Storm skills for some turns.", [
        f"The foe loses {use.more(p['hits'])}.",
        f"If the foe is {BLOCKING}, it loses HP only on a Triumph.",
        f"Whatever you roll, you can't use a Storm skill for the next {p['turns']} turns.",
    ])  # fmt: skip


def _bolas(use: Use) -> Card:
    p, prone = numbers(use), condition_word(use.data, rules.PRONE)
    time = span(p["turns"])
    return attack_card(use, "Attack one foe, and tangle one, two or three.", [
        "Choose how the three weights fly:",
        f"All three on one: that foe can't attack you {time}. This doesn't stop {SOON}.",
        f"Two and one: that foe is {prone} {span(use.longer(p['turns']))}, so its attacks do half damage. "
        f"The next foe's attacks do {p['percent']} % less damage, {time}.",
        f"One each: the attacks of three foes do {p['percent']} % less damage, {time}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _lightning_speed(use: Use) -> Card:
    does = [
        "You still make a move this turn, before the foes attack.",
        "That move can be a skill that you still have to wait for, as if the wait were over. It costs what "
        "it always costs, and you then wait for it again.",
        "A skill with a limit, such as once a fight, keeps its limit.",
        f"{SURE} You stay in the fight.",
    ]
    return card(
        "Use a skill that you still have to wait for.",
        does,
        None,
        facts_of(use, "In a fight."),
    )


# Wind -------------------------------------------------------------------------------------------------------


def _rebound(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and catch an attack that you can throw back later.", [
        "The first attack on you this turn does no damage: the wind catches it, and you keep it until the "
        "fight ends.",
        "On any later turn, you can throw it at a foe that you choose, along with your move. The foe loses "
        f"{use.takes(p['hits'], later=True)}, or {use.damage(p['heavy'], later=True)} if you caught a "
        f"{HEAVY}, even if it is {BLOCKING}.",
        "You can't use this skill again until you have thrown it.",
    ])  # fmt: skip


# Iron -------------------------------------------------------------------------------------------------------


def _iron_bulwark(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and raise a wall that you can push over on a foe.", [
        "On each later turn, the wall takes the first attack that your own block doesn't stop fully. It "
        f"takes {p['attacks']} attacks in all, and is then gone. A {HEAVY} goes over it.",
        "On a later turn in which you block, you can push it over on a foe that you choose. That foe loses "
        f"{use.takes(1, later=True)} for each attack the wall could still take, even if it is {BLOCKING}. "
        "The wall is then gone.",
    ])  # fmt: skip


def _iron_fetters(use: Use) -> Card:
    p = numbers(use)
    return _own_bind(use, "Chain one foe, so that it reaches you only if you come close.", [
        f"The foe is chained to the spot, {span(p['turns'])}, or {span(p['elite'])} for an {ELITE}. It can't "
        "attack you in that time.",
        "But on a turn in which you attack it with your weapon or with a Strike skill, it can attack you. "
        "A Bolt skill doesn't bring you close.",
        f"This doesn't stop {SOON}.",
    ])  # fmt: skip


def _pinning_rune(use: Use) -> Card:
    p = numbers(use)
    return _own_bind(use, "Forbid one foe one thing: to attack, to block or to attack heavily.", [
        "Choose what the foe can't do:",
        f"Attack: {span(p['attack'])}, or only {span(p['elite'])} for an {ELITE}. This doesn't stop {SOON}.",
        f"Block: it is {condition_word(use.data, SUNDERED)} {span(use.longer(p['block']))}.",
        f"Heavy attacks: {FIGHT}. When it would make a {HEAVY}, it makes a plain attack instead.",
        "A foe has one rune at a time: a new one takes the place of the old one.",
    ])  # fmt: skip


def _bind_the_blade(use: Use) -> Card:
    p, disarmed = numbers(use), condition_word(use.data, rules.DISARMED)
    return _own_bind(use, "Lock weapons with one foe for as long as you do nothing but block.", [
        "The foe can't attack you this turn.",
        "On each turn after that, block without a skill to keep the lock: the foe still can't attack you. It "
        f"lasts {p['turns']} turns at most, or {p['elite']} with an {ELITE}.",
        f"When the lock ends, the foe is {disarmed} for {p['each']} turns for each turn that it lasted: its "
        "attacks do half damage.",
        f"The lock ends at once on {SOON}.",
    ])  # fmt: skip


def _wrench(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and take away its block if it is blocking.", [
        f"If the foe is {BLOCKING}, it is {condition_word(use.data, SUNDERED)} {FIGHT}: it can't block. You "
        "keep what it blocked with.",
        "The next attack that your own block doesn't stop fully then does nothing to you.",
    ])  # fmt: skip


def _battle_rhythm(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, then use one skill turn after turn, cheaper and surer.", [
        f"{_cap(FIGHT)}, a skill that you also used on the turn before costs {p['half']} % less and gets "
        f"{chances(p['bonus'])}.",
        f"From the third turn in a row, it gets {chances(p['most'])}.",
        "A turn with another skill or with none starts the count again.",
    ])  # fmt: skip


def _notch(use: Use) -> Card:
    disarmed = condition_word(use.data, rules.DISARMED)
    return attack_card(use, "Attack one foe, so that its next heavy attack breaks its weapon.", [
        f"The next time that foe makes a {HEAVY} on you in this fight, its weapon breaks: the attack does "
        f"nothing, and the foe is {disarmed} {FIGHT}. Its attacks then do half damage.",
    ])  # fmt: skip


def _scrap_strike(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and break spare gear to hurt it more.", [
        "Before you roll, you can break a weapon or a piece of armour from your pack that you aren't using. "
        "It is gone for good, whatever you roll.",
        f"The foe then loses {use.more(p['common'])}, or {use.more(p['better'])} if what you broke was "
        "Uncommon or better.",
    ])  # fmt: skip


def _burst_armour(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and burst your shell or your armour.", [
        "Choose what bursts. You need one of the two:",
        f"Your [[shell|shell]]: it is gone, and every other foe loses {use.takes(p['others'], later=True)}, "
        f"even if it is {BLOCKING}.",
        f"The armour you wear: the foe you attack loses {use.more(p['hits'])}. Your armour doesn't protect "
        "you until the fight ends. Then you put it back on.",
        f"If the foe is {BLOCKING}, it loses HP only on a Triumph, and your armour stays on otherwise.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "flame_curtain": _flame_curtain,
    "firepot": _firepot,
    "t2_spellblade_heat_shimmer": _mirage,
    "t2_hearthwright_leather_apron": _leather_apron,
    "slagged_plate": _melt_armour,
    "gutter": _ring_of_fire,
    "chain_lightning": _chain_lightning,
    "cordon": _stormfence,
    "tripwire_arc": _live_wire,
    "seizing_arc": _lockbolt,
    "t2_elementalist_skyfall": _skyfall,
    "t2_wildblood_stormcrown": _stormcrown,
    "t2_wildblood_ball_lightning": _ball_lightning,
    "t2_wildblood_discharge": _discharge,
    "t2_gearwright_bolas": _bolas,
    "eyeblink": _lightning_speed,
    "return_post": _rebound,
    "iron_bulwark": _iron_bulwark,
    "iron_fetters": _iron_fetters,
    "nail_rune": _pinning_rune,
    "t2_sellsword_bind_the_blade": _bind_the_blade,
    "t2_marshal_wrench": _wrench,
    "t2_marshal_cadence": _battle_rhythm,
    "t2_runesmith_notch": _notch,
    "finders_keepers": _scrap_strike,
    "burst_the_buckles": _burst_armour,
}
