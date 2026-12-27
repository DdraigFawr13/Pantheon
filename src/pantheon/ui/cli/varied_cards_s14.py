"""The cards of the rarer weapon moves with a new rule (MF16.S14b, D-251). Their rules are in
`engine/own/varied_s14.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.own import varied_s14 as rules
from pantheon.engine.own.joined import SUNDERED
from pantheon.engine.own.parts import share_of
from pantheon.ui.cli.adapted_cards_s6 import no_hit, numbers
from pantheon.ui.cli.cards import MOVE_COST, Card, adds, card
from pantheon.ui.cli.skill_cards import Use, attack_card, block_card, condition_word, facts_of, span
from pantheon.ui.cli.varied_cards_s13 import ELITE, FIGHT, HEAVY, LATER, SOON, SURE

BLOCKS = "[[blocking|blocking]]"
HALF = "its attacks do half damage"
EARLIER = f"This doesn't stop {SOON}."


def _capital(words: str) -> str:
    return f"{words[0].upper()}{words[1:]}"


# Attacks ----------------------------------------------------------------------------------------------------


def _shoulder_in(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and stop another from attacking.", [
        "The foe is thrown against another foe. That one can't attack this turn. You can choose which; if "
        "you don't, it is the one with the strongest attack.",
        f"If there is no other foe, the one you attacked is {condition_word(use.data, SUNDERED)} "
        f"{span(use.longer(numbers(use)['turns']))}: it can't block.",
        EARLIER,
    ])  # fmt: skip


def _hamstring(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and make it fall after each heavy attack.", [
        f"The foe is lame {FIGHT}. Each time it makes a {HEAVY} on you, it falls: next turn it can't attack, "
        "and a block doesn't protect it. The heavy attack itself still does its damage.",
        f"An {ELITE} falls {numbers(use)['elite']} times at most in a fight.",
        f"{SOON[0].upper()}{SOON[1:]} doesn't fall.",
    ])  # fmt: skip


def _hew(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and hit it harder each time you do this again.", [
        f"The next time this skill hits the same foe, it loses {use.more(p['more'])}. Each time after that, "
        f"it loses {use.more(p['most'])}.",
        f"This holds {FIGHT}, whatever you do in between.",
    ])  # fmt: skip


def _twin_shafts(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and keep a second arrow for later.", [
        f"On one of the next {p['turns']} turns, when you block or use a Move skill, you can shoot the "
        f"second arrow as well, at any foe. It loses {use.takes(p['hits'])}. You don't roll for it.",
        f"You can't shoot it at a foe that is {BLOCKS}.",
        "You can keep one arrow at a time.",
    ])  # fmt: skip


def _lunge(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, then be safer or do more damage.", [
        LATER,
        f"Pull back: the attacks of all other foes do {p['part']} % less damage this turn.",
        f"Drive on: the foe loses {use.more(p['hits'])}, but you can't block next turn.",
    ])  # fmt: skip


def _flurry(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and choose between more damage and a better roll.", [
        "Choose before you roll how many times you attack this foe. The HP above is for attacking it twice.",
        f"Three times: the foe loses {use.more(1)}, but you get {adds(-p['three'])} to hit.",
        f"Four times: the foe loses {use.more(2)}, but you get {adds(-p['four'])} to hit.",
    ])  # fmt: skip


def _last_warning(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Make a badly hurt foe give up, or warn any other.", [
        f"The foe loses no HP now. If {use.damage(p['left'])} HP or less would put it out of the fight, or "
        f"{use.damage(p['elite'])} HP or less for an {ELITE}, it gives up: it is out of the fight, alive, "
        "and counts as beaten.",
        f"Any other foe is warned: the next time it attacks you in this fight, it loses "
        f"{use.takes(p['hits'], later=True)}.",
        "The last foe of a [[rift|rift]] never gives up, but you can warn it.",
        "A block doesn't protect a foe from this.",
    ])  # fmt: skip


def _maul(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and hold it down while you go on attacking it.", [
        f"You hold the foe down {span(p['turns'])}, or {span(p['elite'])} for an {ELITE}. It can't attack, "
        "and a block doesn't protect it.",
        "This lasts only while you attack that foe every turn, with any attack and whatever you roll. If you "
        "do anything else, it gets up.",
        f"While you hold it, the attacks of all other foes do {p['more']} % more damage to you.",
        f"You can't hold down {SOON}.",
    ])  # fmt: skip


def _hammer_blow(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and make your other attack skills hit it harder.", [
        f"The foe has a dent {FIGHT}. The first time each of your other attack skills hits it, the foe loses "
        f"{use.more(p['hits'])}.",
        f"This works for {p['most']} different skills at most. An attack without a skill doesn't count.",
        "A foe can have one dent in a fight.",
    ])  # fmt: skip


def _pommel_blow(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and use another Strike next turn for free.", [
        "If you use a different Strike skill next turn, it costs you no stamina.",
    ])  # fmt: skip


def _low_blow(use: Use) -> Card:
    does = [
        f"The foe you choose loses {use.takes(1)}, even if it is {BLOCKS}.",
        "It can't attack this turn.",
        "You can use this once on each foe in a fight.",
        SURE,
    ]
    return card("Attack one foe, and never miss.", does, None, facts_of(use, MOVE_COST))


def _gut_hook(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and hurt it again on turns when you leave it alone.", [
        f"Your hook stays in the foe for the next {p['turns']} turns. At the end of each of them, if you "
        f"didn't attack this foe on that turn, it loses "
        f"{use.takes(p['hits'], later=True)}, even if it is {BLOCKS}.",
        "It doesn't matter what you did instead: you can block, or attack another foe.",
        "You can have your hook in one foe at a time.",
    ])  # fmt: skip


def _leg_shot(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and get away from its next attacks.", [
        f"The foe has an arrow in its leg for the next {numbers(use)['turns']} turns. On any of them on "
        "which you use a Move skill and stay in the fight, its attack misses you.",
        "While every foe in the fight has an arrow in its leg, you can run away without a roll.",
    ])  # fmt: skip


def _leg_sweep(use: Use) -> Card:
    time, table = span(use.longer(numbers(use)["turns"])), use.data.combat.attack_hits
    prone = condition_word(use.data, rules.PRONE)
    more = table["triumph"] - table["success"]
    does = [
        "Choose one of these before you roll:",
        f"Low: the foe you choose loses {use.takes(2)}, even if it is {BLOCKS}, and is {prone} {time}: "
        f"{HALF}.",
        f"Wide: every foe that isn't {BLOCKS} is {prone} {time}. No foe loses HP.",
    ]
    rolls = {
        "triumph": f"All of it. With Low, the foe loses {use.damage(more)} more HP",
        "success": "All of it",
        "success_at_cost": f"With Low, the foe loses {use.damage(table['success_at_cost'])} HP, or none if "
        "it is blocking. Nothing else happens",
        "failure": "Nothing happens",
    }
    say = "Your [[roll|roll]] decides how much of this happens:"
    lead = "Hurt one foe and make it fall, or make all foes fall."
    return card(lead, does, (say, rolls), facts_of(use, MOVE_COST))


def _groundfall(use: Use) -> Card:
    prone = condition_word(use.data, rules.PRONE)
    return attack_card(use, "Attack one foe, much harder if it is on the ground.", [
        f"If the foe is already {prone}, it loses {use.more(numbers(use)['hits'])}, and the fight is on "
        f"[[ground_broken|broken ground]] {FIGHT}.",
        f"On broken ground, each foe that attacks you on a turn on which you block is {prone} after it.",
    ])  # fmt: skip


def _arrowrain(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack every foe that isn't blocking.", [
        f"Every other foe loses {use.takes(p['hits'])} too.",
        f"A foe that is {BLOCKS} loses nothing, on any roll.",
        f"If you use this again on the very next turn, it costs {p['again']} stamina, but attacks on you do "
        f"{p['more']} % more damage that turn. This holds for as long as you use it every turn, whatever you "
        "roll.",
    ])  # fmt: skip


def _hollow_strike(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and hurt the next one if it falls.", [
        "If the foe is out of the fight before it has lost all of that HP, the rest goes on to another foe, "
        f"even if that one is {BLOCKS}, and from there to a third. You can choose them.",
        f"It goes on in steps of {use.damage(1)} HP.",
    ])  # fmt: skip


# Blocks -----------------------------------------------------------------------------------------------------


def _hold_the_line(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block for 2 or 3 turns, and make your attackers pay at the end.", [
        "Choose how many turns you hold the line, this turn included. It ends without effect if you do "
        "anything but block before then. You can block with a skill or without.",
        f"{p['short']} turns: at the end, one foe that attacked you in that time loses "
        f"{use.takes(p['one'], later=True)}. On the last turn, you can choose which.",
        f"{p['long']} turns: at the end, each foe that attacked you in that time loses "
        f"{use.takes(p['each'], later=True)}.",
        f"A foe loses this HP even if it is {BLOCKS}.",
    ])  # fmt: skip


def _shieldwall(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, then attack for 2 turns from behind your shield.", [
        f"On the next {p['turns']} turns, attacks on you do {p['part']} % less damage, whatever you do.",
        f"On those turns, an attack of yours makes the foe you choose lose {use.damage(p['most'])} HP at "
        "most. What else the attack does still happens.",
        "It ends if you use a Move skill or try to run away.",
    ])  # fmt: skip


def _unmoving(use: Use) -> Card:
    fight, lead = use.state.fight, "Block, and take no damage if you didn't attack last turn."
    still = "No attack costs you HP this turn"
    if fight is None:
        return block_card(use, lead, [
            f"If you made no attack last turn, {still[0].lower()}{still[1:]}, and you don't roll.",
            "The first turn of a fight counts as a turn after no attack.",
        ])  # fmt: skip
    if rules.still(use.state):
        does = [f"{still}. You don't roll for it, because you made no attack last turn."]
        return card(lead, does, None, facts_of(use, MOVE_COST))
    made = block_card(use, lead)
    return {**made, "does": ["You attacked last turn, so this is only a block."]}


def _unbroken(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and stay up for 3 turns whatever hits you.", [
        f"{_capital(span(p['turns']))}, attacks can't take you below {p['left']} HP. Nothing can heal you.",
        "Each turn on which they would have taken you to 0 HP makes your next attack that hits stronger: "
        f"the foe loses {use.more(p['hits'])} for each such turn, up to {use.damage(p['most'])} HP.",
    ])  # fmt: skip


def _set_your_feet(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and take less damage while you attack only one foe.", [
        f"Each attack on you does about {use.blow_hp(p['defence'])} HP less damage {FIGHT}, whether you "
        "block or attack.",
        "It ends if you attack a second foe, use a Move skill or try to run away. The first foe you attack "
        "after this is the one you can go on attacking. Once it is out of the fight, choose a new one.",
    ])  # fmt: skip


def _horse_stance(use: Use) -> Card:
    p, state = numbers(use), use.state
    back = share_of(state.max_stamina, p["percent"])
    return block_card(use, "Block, and get stamina back for each attack on you.", [
        f"{_capital(span(p['turns']))}, each attack on you does about {use.blow_hp(p['defence'])} HP less "
        "damage.",
        f"In that time, each foe that attacks you gives you {back} stamina back at the end of the turn, "
        f"whether it hurts you or not. {p['most']} foes a turn count at most.",
    ])  # fmt: skip


def answered(choice: str) -> str | None:
    """What is chosen after a roll of one of these skills, in words."""
    if choice == rules.BACK:
        return "Pull back: the attacks of all other foes do half damage this turn"
    if choice == rules.ON:
        return "Drive on: the foe loses more HP, but you can't block next turn"
    return None


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "shoulder_in": _shoulder_in,
    "hold_the_line": _hold_the_line,
    "hamstring": _hamstring,
    "shieldwall": _shieldwall,
    "hew": _hew,
    "twin_shafts": _twin_shafts,
    "lunge": _lunge,
    "flurry": _flurry,
    "unmoving": _unmoving,
    "last_warning": _last_warning,
    "maul": _maul,
    "hammer_blow": _hammer_blow,
    "t2_sellsword_unbroken": _unbroken,
    "t2_sellsword_pommel_blow": _pommel_blow,
    "t2_cutpurse_low_blow": _low_blow,
    "t2_warden_dig_in": _set_your_feet,
    "t2_warden_hammerfall": _groundfall,
    "t2_reaver_gut_hook": _gut_hook,
    "t2_wayfinder_leg_shot": _leg_shot,
    "t2_wayfinder_arrowrain": _arrowrain,
    "t2_fistsworn_leg_sweep": _leg_sweep,
    "t2_fistsworn_rooted_stance": _horse_stance,
    "t2_fistsworn_hollow_strike": _hollow_strike,
}
