"""The cards of the Common weapon moves that were copies, and of Quick Fix, Rally Cry and Taunt (MF16.S10b,
D-251). Their rules are in `engine/own/varied_s10.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pantheon.engine.magic import size_of
from pantheon.engine.own.varied_s10 import PRONE
from pantheon.ui.cli.adapted_cards_s6 import no_hit, numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, also, card, chances
from pantheon.ui.cli.skill_cards import (
    OUTCOMES,
    Use,
    _less,
    attack_card,
    block_card,
    blocked,
    condition_word,
    facts_of,
    mend_card,
    span,
)
from pantheon.ui.cli.varied_cards_s6 import FALLS, HEAVY, _step

CLEAN = "On a Triumph or a Success"
SURE = "It always works. You don't roll for it."


# Blocks -----------------------------------------------------------------------------------------------------


def _clean_block(use: Use, lead: str, does: Sequence[str]) -> Card:
    """A block whose rule needs a good roll, as each line says."""
    return {**block_card(use, lead), "does": list(does)}


def _iron_guard(use: Use) -> Card:
    percent = blocked(use.state, use.data, use.skill)
    least = min(100, percent["failure"] + numbers(use)["least"])
    say = "You block this turn's attacks. Your [[roll|roll]] decides how much:"
    rolls = {o: _less(n) for o, n in (percent | {"failure": least}).items()}
    does = ["Even on a Failure, this block still stops a good part of the damage."]
    return card("Block, and never fail completely.", does, (say, rolls), facts_of(use, MOVE_COST))


def _duck_and_weave(use: Use) -> Card:
    p = numbers(use)
    return _clean_block(use, "Block, and let one foe's attack hit another.", [
        "Also choose a foe.",
        f"{CLEAN}, if {p['attackers']} foes or more attack you this turn, one of them hits the foe you "
        f"chose. That foe loses {use.takes(p['hits'], later=True)}, even if it is [[blocking|blocking]].",
    ])  # fmt: skip


def _brace(use: Use) -> Card:
    p = numbers(use)
    return _clean_block(use, "Block, and throw back every foe that makes a heavy attack.", [
        f"{CLEAN}, each foe that makes a {HEAVY} on you this turn loses {use.takes(p['hits'], later=True)}. "
        f"It is also {condition_word(use.data, PRONE)} next turn: {FALLS}.",
    ])  # fmt: skip


def _take_cover(use: Use) -> Card:
    return block_card(use, "Block, and stay safe next turn if you don't attack.", [
        "Next turn, no attack does damage to you if you use an item, use a skill that heals you, look at a "
        "foe closely, or talk.",
        "Any other move brings you out from behind your cover.",
    ])  # fmt: skip


def _turn_the_blade(use: Use) -> Card:
    return _clean_block(use, "Block, and make one foe lose its next attack.", [
        "Also choose a foe.",
        f"{CLEAN}, if that foe attacks you this turn, it can only block next turn.",
        f"After any block, a foe makes a {HEAVY}, so be ready for one the turn after that.",
    ])  # fmt: skip


def _spell_parry(use: Use) -> Card:
    p = numbers(use)
    return _clean_block(use, "Block, and get mana back from magic attacks.", [
        f"{CLEAN}, you get {p['mana']} [[mana|mana]] back for each foe with an [[affinity|affinity]] that "
        f"attacks you this turn, up to {p['most']}.",
    ])  # fmt: skip


# Moves ------------------------------------------------------------------------------------------------------


def _light_foot(use: Use) -> Card:
    p = numbers(use)
    changed = "[[ground_icy|icy]], [[ground_wet|wet]], dark, overgrown or broken"
    return _step(use, "Make one foe run after you and maybe miss, and still move.", [
        f"Choose a foe. If it attacks you this turn, it misses 1 time in {p['miss_one_in']}.",
        f"If it misses and the ground is {changed}, it is {condition_word(use.data, PRONE)} next "
        f"turn: {FALLS}.",
        "If the foe doesn't attack this turn, nothing happens.",
    ], quick=True)  # fmt: skip


def _flight(use: Use, lead: str, does: Sequence[str], failed: str) -> Card:
    rolls = dict.fromkeys(OUTCOMES[:3], "You get away") | {"failure": failed}
    return card(lead, does, ("Your [[roll|roll]] decides if you get away:", rolls), facts_of(use, MOVE_COST))


def _disengage(use: Use) -> Card:
    return _flight(use, "Run from the fight, and stay unhurt if it fails.", [
        "You run away. The roll is the same as if you ran without this skill.",
    ], "You stay, but no attack does damage to you this turn")  # fmt: skip


def _bound_away(use: Use) -> Card:
    bonus = size_of(use.state, use.data, use.skill.id)["move_bonus"]
    return _flight(use, "Get out of the fight, with a much better chance.", [
        f"You run away. The roll gets {chances(bonus)} than if you ran without this skill.",
    ], "You stay, and the foes attack you")  # fmt: skip


def _back_way(use: Use) -> Card:
    bonus = size_of(use.state, use.data, use.skill.id)["move_bonus"]
    return _flight(use, "Run from the fight, and come back into it later.", [
        f"You run away. The roll gets {chances(bonus)} than if you ran without this skill.",
        "If you get away, you can come back into the same fight once. The HP the foes lost stays lost, and "
        "none of them attacks you on the first turn.",
        "What you used up in the fight stays used, and skills that had to wait still wait.",
        "You can't come back after a [[full_rest|full rest]], after a day, or once you leave the place.",
    ], "You stay, and the foes attack you")  # fmt: skip


def _grapple_line(use: Use) -> Card:
    prone = condition_word(use.data, PRONE)
    does = [
        "Choose one of three things. You can use Up and Trip once each in a fight.",
        "Up: no attack does damage to you this turn. You don't roll.",
        f"Trip: a foe you choose is {prone} {span(use.longer(numbers(use)['exchanges']))}: {FALLS}.",
        f"Away: you get out of the fight. You don't roll. You can choose it only while a foe is {prone}.",
    ]
    rolls = dict.fromkeys(OUTCOMES[:2], "The foe falls") | dict.fromkeys(OUTCOMES[2:], "Nothing happens")
    lead = "Climb out of reach, trip a foe, or swing out of the fight."
    return card(lead, does, ("Only Trip needs a [[roll|roll]]:", rolls), facts_of(use, MOVE_COST))


# Attacks ----------------------------------------------------------------------------------------------------


def _steal(use: Use) -> Card:
    return no_hit(use, "Take a foe's loot now, without hurting it.", [
        "You get the coins and things that the foe would have left when it fell. The foe loses no HP.",
        "You keep them even if you run or let the foe go. It leaves nothing more when it falls.",
        "If the foe is [[blocking|blocking]], that doesn't stop you.",
    ])  # fmt: skip


def _pressure_point(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and stop one of its attacks later.", [
        "Once, on any later turn of this fight, you can stop that foe's attack along with your move.",
        "A foe that was stopped in the last 3 turns can't be stopped again yet.",
    ])  # fmt: skip


def _weapon_master(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, harder after your other attack skills.", [
        f"The foe loses {use.more(p['hits'])} for each different attack skill that has hit since you last "
        f"used this one, up to {use.damage(p['most'] * p['hits'])} HP more.",
        "Using this skill starts the count again, whatever you roll.",
    ])  # fmt: skip


def _edgecast(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and put a Bolt's condition on it too.", [
        "Also choose a [[bolt|Bolt]] of yours that leaves a condition and that you could use now. The foe "
        "gets what that Bolt leaves on a foe, but not its damage.",
        "You pay for the Bolt as well, whatever you roll. If it has a wait, that starts too.",
    ])  # fmt: skip


def _first_shot(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and move again if it falls.", [
        "If that puts the foe out of the fight, you make another move this turn, before the other foes "
        "attack.",
    ])  # fmt: skip


# Without an affinity ----------------------------------------------------------------------------------------


def _quick_fix(use: Use) -> Card:
    outside = "Outside a fight, patch a broken thing until it can be mended."
    return also(block_card(use, "Block, and get a used item back or patch your armour.", [
        "Also choose one of two things:",
        "Item: you get back the last item that you used up in this fight. You can do this once, then again "
        "after a [[full_rest|full rest]].",
        f"Armour: the next time attacks would cost you HP in this fight, they do "
        f"{numbers(use)['less']} % less damage.",
    ]), outside)  # fmt: skip


def _rally_cry(use: Use) -> Card:
    return mend_card(use, "Heal, and heal more the more foes there are.", [
        f"You heal {use.hp(numbers(use)['heal'])} HP more for each foe in the fight after the first.",
    ])  # fmt: skip


def _taunt(use: Use) -> Card:
    surer = size_of(use.state, use.data, use.skill.id)["sense_bonus"]
    does = [
        f"Next turn, the foe you choose makes a {HEAVY} on you, whatever it was going to do.",
        f"For the rest of the fight, your [[roll|rolls]] against it get {chances(surer)}.",
        "You still make a move this turn, before the foes attack. You get it whatever you roll.",
    ]
    rolls = dict.fromkeys(OUTCOMES[:2], "All of it") | dict.fromkeys(OUTCOMES[2:], "Nothing happens")
    say = "Your roll decides if this happens:"
    return card("Make one foe attack you hard next turn.", does, (say, rolls), facts_of(use, "In a fight."))


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "iron_guard": _iron_guard,
    "duck_and_weave": _duck_and_weave,
    "brace": _brace,
    "take_cover": _take_cover,
    "turn_the_blade": _turn_the_blade,
    "x_spellblade_spell_parry": _spell_parry,
    "light_foot": _light_foot,
    "disengage": _disengage,
    "bound_away": _bound_away,
    "x_cutpurse_back_way": _back_way,
    "grapple_line": _grapple_line,
    "x_cutpurse_lift": _steal,
    "x_fistsworn_pressure_point": _pressure_point,
    "x_sellsword_weapon_master": _weapon_master,
    "x_spellblade_edgecast": _edgecast,
    "x_wayfinder_first_shot": _first_shot,
    "x_hearthwright_quick_fix": _quick_fix,
    "x_marshal_rally_cry": _rally_cry,
    "x_warden_taunt": _taunt,
}
