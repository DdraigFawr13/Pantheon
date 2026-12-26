"""The cards of the Common skills of Life, Death, Blood, Light and Spirit with a new rule (MF16.S8b, D-251).
Their rules are in `engine/own/varied_s8.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine.effects import hp_spared
from pantheon.engine.own import varied_s8 as rules
from pantheon.engine.own.joined import BLEEDING, SUNDERED, WITHERED
from pantheon.engine.state import GameState
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import Card, also, card, chances, listed
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    bind_card,
    block_card,
    condition_word,
    facts_of,
    mend_card,
    span,
)
from pantheon.ui.cli.varied_cards_s6 import HEAVY, HP_ON_A_TRIUMPH, ICY

GIVE_IN = "[[roll|roll]] to make it give in"
WET = "[[ground_wet|wet ground]]"


def _next(n: int) -> str:
    """The turns after this one."""
    return f"the next {n} turns"


# Life -------------------------------------------------------------------------------------------------------


def _hearthward(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and heal the next time attacks hurt you.", [
        "From next turn, the first time attacks cost you HP, you heal at the end of that turn.",
        f"You heal {use.hp(p['heal'])} HP if that is next turn, and {use.hp(p['more'])} HP more for each "
        f"turn later that it is, up to {use.hp(p['most'])} HP.",
        "This works once. While it waits, using this skill again only blocks.",
    ])  # fmt: skip


def _calm(use: Use) -> Card:
    return bind_card(use, "Stop one foe from attacking, until something hurts it.", [
        f"It wakes as soon as it loses HP. It is still {condition_word(use.data, 'held')} this turn.",
        f"If it had lost HP, it gets up to {use.damage(numbers(use)['mends'])} HP back.",
    ])  # fmt: skip


def _lay_on_hands(use: Use) -> Card:
    p = numbers(use)
    return mend_card(use, "Heal, and give more healing to yourself or to a foe.", [
        "You also choose one of two things.",
        f"You: you heal {use.hp(p['self'])} HP more.",
        f"A foe that has {p['below']} % of its HP or less: it gets up to {use.damage(p['foe'])} HP back. For "
        f"the rest of the fight, a {GIVE_IN} gets {chances(p['settle'])}.",
    ])  # fmt: skip


def _blessing(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and make one kind of move work more often.", [
        "You also choose attacks, blocks or words. Words are for making a foe give in.",
        f"In {_next(p['turns'])}, each of your [[roll|rolls]] for that kind of move gets "
        f"{chances(p['bonus'])}.",
        "Using this skill again replaces your choice.",
    ])  # fmt: skip


def _soothe(use: Use) -> Card:
    made = mend_card(use, "Heal, and still make a move.", [
        "You still make a move this turn, before the foes attack. You get it whatever you roll.",
    ])  # fmt: skip
    facts = [[k, "In a fight. It leaves you your move."] if k == "When" else [k, v] for k, v in made["facts"]]
    return also({**made, "facts": facts}, "Outside a fight, end pain, a fever or a hangover.")


def _stop_bleeding(use: Use) -> Card:
    p = numbers(use)
    return also(mend_card(use, "Heal, then heal more each turn until you attack.", [
        f"You also heal {use.hp(p['heal'])} HP at the end of each turn, {span(p['turns'])}.",
        "Making an attack ends this at once.",
    ]), "Outside a fight, stop anyone's bleeding.")  # fmt: skip


def _vigour(use: Use) -> Card:
    outside = "Outside a fight, you or someone else can march, work or dance for a day without getting tired."
    return also(block_card(use, "Block, and pay no stamina for your next skills.", [
        f"In this fight, the next {numbers(use)['skills']} skills you use that cost "
        "[[stamina|stamina]] cost you nothing.",
        "A skill that you pay for with HP doesn't count.",
    ]), outside)  # fmt: skip


def _healing_strike(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and heal for each foe in the fight.", [
        f"You heal {use.hp(numbers(use)['heal'])} HP for each foe that was in the fight when you attacked, "
        "the one you chose included.",
    ])  # fmt: skip


def _refuse_to_fall(use: Use) -> Card:
    return block_card(use, "Block, for certain while you are badly hurt.", [
        f"If you have less than {numbers(use)['below']} % of your full HP, you don't roll: you take no "
        "damage from this turn's attacks.",
    ])  # fmt: skip


def _take_their_pain(use: Use) -> Card:
    return block_card(use, "Block, and lose HP later instead of now.", [
        "In a turn in which you use a skill that heals you, you don't lose the HP that was due that turn.",
    ])  # fmt: skip


# Death ------------------------------------------------------------------------------------------------------


def _grave_chill(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and make its attacks weaker while you leave it alone.", [
        f"For the rest of the fight, its attacks do {p['cut']} % less damage.",
        f"After each later turn in which you don't attack it, they do {p['cut']} % less again, up to "
        f"{p['most']} % less, or {p['elite']} % for an [[elite|elite]].",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _witherhand_blow(use: Use) -> Card:
    withered = condition_word(use.data, WITHERED)
    return attack_card(use, "Attack one foe and wither it, for good the second time.", [
        f"The foe is {withered} {span(use.longer(numbers(use)['turns']))}.",
        f"If it was {withered} already, it stays so for the rest of the fight.",
    ])  # fmt: skip


def _grave_shroud(use: Use) -> Card:
    return block_card(use, "Block, and mark the foes that attack you, to hurt them later.", [
        "Each foe that attacks you this turn gets grave dust on it.",
        "The next time any foe is out of the fight, each foe with dust on it loses "
        f"{use.takes(numbers(use)['hits'], later=True)}, even if it is blocking. Then the dust is gone.",
    ])  # fmt: skip


def _borrowed_breath(use: Use) -> Card:
    heals = use.hp(numbers(use)["heal"])
    return attack_card(use, "Attack one foe and heal now, but maybe pay it back.", [
        f"You heal {heals} HP.",
        f"If that foe is still in the fight at the end of the turn after next, you lose {heals} HP, but "
        "never your last HP.",
        "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph.",
    ])  # fmt: skip


def _grave_step(use: Use) -> Card:
    size = use.takes(numbers(use)["hits"], later=True)
    return card("Take no damage this turn, and beat a foe that is nearly down.", [
        "This turn, attacks do no damage to you.",
        f"The first foe on the list that attacks you and has {size} or less left is out of the fight. This "
        "doesn't work on an [[elite|elite]].",
        "It always works. You don't roll for it. You stay in the fight.",
    ], None, facts_of(use, "In a fight. It uses your move for the turn."))  # fmt: skip


def _hasten_rot(use: Use) -> Card:
    p, names = numbers(use), [condition_word(use.data, c) for c in rules.HURTS]
    return also(attack_card(use, "Attack one foe, and rot its armour or its wounds.", [
        f"Its armour rots: it is {condition_word(use.data, SUNDERED)} "
        f"{span(use.longer(p['turns']))}, so it can't block.",
        f"If it is {listed(names, 'or')}, you can choose its wounds instead, after your roll. That ends, and "
        f"it loses at once the HP it would still have cost, up to {use.takes(p['most'])}.",
        HP_ON_A_TRIUMPH,
    ]), "Outside a fight, make armour, rope, wood or leather fall apart.")  # fmt: skip


def _grave_bond(use: Use) -> Card:
    p = numbers(use)
    return mend_card(use, "Heal now, and again when the foe you choose is out of the fight.", [
        "You tie yourself to the foe you choose. You can be tied to one foe at a time.",
        f"When that foe is out of the fight, you heal {use.hp(p['heal'])} HP for each turn you were tied to "
        f"it, up to {use.hp(p['most'])} HP. The first turn and the last both count.",
    ])  # fmt: skip


def _gather_bones(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and gather bones that take damage for you.", [
        f"If attacks break the shell in a turn in which it had {use.hp(p['least'])} HP or more, the last foe "
        f"that attacked you loses {use.takes(p['hits'], later=True)}.",
    ])  # fmt: skip


# Blood ------------------------------------------------------------------------------------------------------


def _bloodletting_cut(use: Use) -> Card:
    bleeding, turns = condition_word(use.data, BLEEDING), use.longer(numbers(use)["turns"])
    return attack_card(use, "Attack one foe and leave a wound that bleeds until it blocks.", [
        f"The foe is {bleeding} {span(turns)}: it loses {use.takes(1, later=True)} at the end of each.",
        "If it blocks on a later turn, the bleeding ends before it costs anything that turn.",
    ])  # fmt: skip


def _blood_lash(use: Use) -> Card:
    p = numbers(use)
    now = use.longer(rules.bleeds(use.state, p))
    return attack_card(use, "Pay HP to attack one foe, which bleeds longer the more hurt you are.", [
        f"The foe is {condition_word(use.data, BLEEDING)}: it loses {use.takes(1, later=True)} at the "
        "end of each turn.",
        f"This lasts {p['turns']} turns, and {p['quarter']} more for each quarter of your full HP that you "
        f"are missing, up to {p['most']}. With the HP you have now, it is {now}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _clot(use: Use) -> Card:
    return mend_card(use, "Heal, and use your next skills without losing HP.", [
        f"The next {numbers(use)['times']} times in this fight that a skill of yours would cost you HP, it "
        "costs none.",
    ])  # fmt: skip


def _taste_of_blood(use: Use) -> Card:
    p, bleeding = numbers(use), condition_word(use.data, BLEEDING)
    return mend_card(use, "Heal, and end the bleeding of every foe to heal more.", [
        f"Every foe stops {bleeding}. You heal {use.hp(p['heal'])} HP more for each turn it would still have "
        f"bled, up to {use.hp(p['most'])} HP more.",
    ])  # fmt: skip


def _thick_blood(use: Use) -> Card:
    left = 100 - numbers(use)["less"]
    return block_card(use, "Block, and take less damage when several foes attack.", [
        "For the rest of the fight, only the first attack on you each turn does its full damage.",
        f"Each attack after it does {left} % of its damage.",
    ])  # fmt: skip


def _warm_blood(use: Use) -> Card:
    p = numbers(use)
    return also(block_card(use, "Block, then heal on each turn that you attack.", [
        f"In {_next(p['turns'])}, you heal {use.hp(p['heal'])} HP each turn in which you attack, whatever "
        "you roll.",
    ]), "Outside a fight, you never feel cold for a day.")  # fmt: skip


def _pain_to_power(use: Use) -> Card:
    p = numbers(use)
    free = ["You have a price in HP that you don't pay, so this one is free."] if hp_spared(use.state) else []
    return attack_card(use, "Attack one foe, then choose to pay HP for more damage.", [
        f"After your roll, you choose to pay nothing, or {use.hp(p['price'])} HP for each time the foe loses "
        f"{use.more(1)}, up to {p['most']} times.",
        *free,
        "You can't pay your last HP. You pay only for damage that the foe takes.",
        "If the foe is [[blocking|blocking]], it loses HP only on a Triumph.",
    ])  # fmt: skip


def _costly_strike(use: Use) -> Card:
    return attack_card(use, "Pay HP to attack one foe very hard.", [
        "If this puts the foe out of the fight, you get back the HP that you paid.",
    ])  # fmt: skip


# Light ------------------------------------------------------------------------------------------------------


def _glare(use: Use) -> Card:
    blinded, turns = condition_word(use.data, rules.BLINDED), span(use.longer(numbers(use)["exchanges"]))
    return attack_card(use, "Attack one foe and blind it, or all of them on wet ground.", [
        f"If the fight is on {ICY} or {WET}, every other foe is {blinded} {turns} too.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _radiant_edge(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and make all your attacks count as Light.", [
        f"In {_next(numbers(use)['turns'])}, every attack you make counts as Light as well as what it is.",
        "A foe that is weak to Light then loses more HP, and one that resists it loses less.",
        f"A skill that you attack with also makes the foe {condition_word(use.data, rules.BLINDED)}, as "
        "Light does: its attacks do half damage.",
    ])  # fmt: skip


def _oathbound_strike(use: Use) -> Card:
    long = span(numbers(use)["turns"])
    return attack_card(use, "Attack one foe, and fight it without blocks on either side.", [
        f"{long[0].upper()}{long[1:]}, neither that foe nor you can block.",
        f"In those turns, a {HEAVY} of that foe does no damage.",
        "You can have one such duel at a time.",
    ])  # fmt: skip


# Spirit -----------------------------------------------------------------------------------------------------


def _ghost_hand(use: Use) -> Card:
    return attack_card(use, "Attack one foe, even one that nothing else can reach.", [
        "You can choose a foe that is far away, behind a wall or under water.",
        f"Such a foe loses {use.more(numbers(use)['hits'])}.",
    ])  # fmt: skip


def _ghostpalm_strike(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe and make it readier to give in.", [
        f"For the rest of the fight, a {GIVE_IN} gets {chances(p['bonus'])}.",
        f"Each time this skill hits it adds as much again, up to {p['most']} in all.",
    ])  # fmt: skip


def _spirit_guide(use: Use) -> Card:
    return block_card(use, "Block, and try again the next time a skill fails.", [
        f"The first time you roll a Failure with a skill in {_next(numbers(use)['turns'])}, you get back "
        "what it cost and make another move, before the foes attack.",
        "This doesn't work on your second move of a turn.",
    ])  # fmt: skip


def _spirits_warning(use: Use) -> Card:
    return block_card(use, "Take no damage this turn, but obey a spirit next turn.", [
        "The spirit then names one thing that you must not do next turn: first attack, then spend mana, then "
        "block, and then attack again.",
        f"If you use this now, it is: don't {rules.next_warning(use.state)}.",
        "If you do it anyway, you can't use this skill again in this fight.",
    ])  # fmt: skip


def answered(state: GameState, choice: str) -> str | None:
    """What is chosen after a roll of one of these skills, in words."""
    if choice in (rules.ARMOUR, rules.WOUNDS):
        return f"Its {choice}"
    if choice == rules.NOTHING:
        return "You pay nothing"
    if not choice.endswith((" more hit", " more hits")):
        return None
    more = rules.more_hits(choice)
    if hp_spared(state):
        return f"{more} time{'s' if more > 1 else ''} more, for free"
    return f"You pay {-(-state.max_hp * rules.PAY * more // 100)} HP"


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "hearthward": _hearthward,
    "bid_stillness": _calm,
    "x_oathknight_lay_on_hands": _lay_on_hands,
    "x_votary_blessing": _blessing,
    "y_soothe": _soothe,
    "y_stop_bleeding": _stop_bleeding,
    "y_vigour": _vigour,
    "give_and_take": _healing_strike,
    "one_more": _refuse_to_fall,
    "take_their_pain": _take_their_pain,
    "grave_chill": _grave_chill,
    "witherhand_blow": _witherhand_blow,
    "grave_shroud": _grave_shroud,
    "borrowed_breath": _borrowed_breath,
    "grave_step": _grave_step,
    "hasten_rot": _hasten_rot,
    "x_gravewalker_grave_bond": _grave_bond,
    "gather_bones": _gather_bones,
    "bloodletting_cut": _bloodletting_cut,
    "blood_lash": _blood_lash,
    "scab_over": _clot,
    "x_reaver_taste_of_blood": _taste_of_blood,
    "thick_blood": _thick_blood,
    "y_warm_blood": _warm_blood,
    "y_pain_to_power": _pain_to_power,
    "pay_up_front": _costly_strike,
    "glare": _glare,
    "radiant_edge": _radiant_edge,
    "x_oathknight_oathbound_strike": _oathbound_strike,
    "cold_hand": _ghost_hand,
    "ghostpalm_strike": _ghostpalm_strike,
    "y_lend_a_spirit": _spirit_guide,
    "aunts_warning": _spirits_warning,
}
