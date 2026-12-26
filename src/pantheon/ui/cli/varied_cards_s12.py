"""The cards of the rarer skills of Stone, Growth, Beast, Life, Death and Light with a new rule (MF16.S12b,
D-251). Their rules are in `engine/own/varied_s12.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pantheon.engine.magic import HELD
from pantheon.engine.own import varied_s12 as rules
from pantheon.engine.own.joined import BLEEDING, WITHERED, row_of
from pantheon.engine.state import GameState
from pantheon.ui.cli.adapted_cards_s6 import no_hit, numbers
from pantheon.ui.cli.cards import Card, chances
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    bind_card,
    block_card,
    condition_word,
    span,
)

ELITE = "[[elite|elite]]"
FIGHT = "for the rest of the fight"
HEAVY = "[[heavy|heavy attack]]"
LATER = "If it works, you choose one of these after your roll:"
SOON = "This doesn't stop a foe that was stopped in the last 3 turns."
EVEN = "even if it is [[blocking|blocking]]"
HP_ON_A_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest happens all the same."
)


def _bind(use: Use, lead: str, does: Sequence[str]) -> Card:
    """A Bind that says itself whom it stops."""
    return {**bind_card(use), "lead": lead, "does": [*does]}


def _long(n: int) -> str:
    """The turns from this one on, at the start of a sentence."""
    said = span(n)
    return f"{said[0].upper()}{said[1:]}"


# Stone ------------------------------------------------------------------------------------------------------


def _earthen_rampart(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and split the foes with a long bank of earth.", [
        f"{_long(p['turns'])}, half of the foes are on each side of the bank. Only the foes on your side can "
        "attack you.",
        "When you attack a foe, you go to its side. With any other move, you choose your side.",
        "If only one foe is left, or all of them are on one side, the bank is cover: their attacks do "
        f"{p['percent']} % less damage in that time.",
    ])  # fmt: skip


def _granite_skin(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and let attacks crack stone and not you.", [
        "Your skin turns to granite. An attack that your block doesn't stop fully does no damage, and makes "
        f"1 crack in it. A {HEAVY} makes {p['heavy']}.",
        f"At {p['cracks']} cracks the granite breaks, and every foe loses "
        f"{use.takes(p['hits'], later=True)}.",
        "Until then, you can't run away or use a Move skill.",
    ])  # fmt: skip


def _statue_breaker(use: Use) -> Card:
    p, one = numbers(use), use.takes(numbers(use)["hits"])
    return attack_card(use, "Attack a foe that can't move, and hurt all the others with it.", [
        f"If the foe is {condition_word(use.data, HELD)}, it is free again, and every other foe loses {one} "
        f"for each turn it would still have been so, this one too. That counts for {p['most']} turns at "
        "most.",
        "The others lose this HP even if they are [[blocking|blocking]].",
    ])  # fmt: skip


def _avalanche(use: Use) -> Card:
    p = numbers(use)
    caught = ", ".join(condition_word(use.data, c) for c in (rules.PRONE, HELD, rules.BLINDED))
    return block_card(use, "Block, and bring a slope down on every foe later.", [
        f"The avalanche comes at the end of the turn that is {p['turns']} turns from now. Every foe loses "
        f"{use.takes(p['hits'], later=True)}, {EVEN}.",
        f"A foe that is {caught} or asleep then can't get away: it loses "
        f"{use.takes(p['caught'], later=True)}, or {use.takes(p['elite'], later=True)} if it is an {ELITE}.",
    ])  # fmt: skip


# Growth -----------------------------------------------------------------------------------------------------


def _grasping_roots(use: Use) -> Card:
    p, held = numbers(use), condition_word(use.data, HELD)
    deep, elite = use.longer(p["deep"]), use.longer(p["elite"])
    return _bind(use, "Stop one foe for long, or every foe for a turn.", [
        "You choose one of these as you use it:",
        f"Deep roots: one foe is {held} {span(deep)}. It can't attack. An {ELITE} is so only {span(elite)}.",
        f"Wide roots: every foe is {held} {span(use.longer(p['wide']))}.",
        SOON,
    ])  # fmt: skip


def _bramble_hedge(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and grow a hedge that you can keep growing.", [
        f"{_long(p['turns'])}, attacks do {p['percent']} % less damage to you.",
        "Each later turn in which you use another Growth skill, whatever you roll, makes this last 1 turn "
        f"longer. It lasts {p['most']} turns at most.",
    ])  # fmt: skip


def _sting(use: Use) -> Card:
    p, more = numbers(use), use.more(numbers(use)["hits"])
    return attack_card(use, "Attack one foe so lightly that it doesn't notice.", [
        f"The foe is {condition_word(use.data, rules.POISONED)} {span(use.longer(p['exchanges']))}.",
        f"If it is asleep, it doesn't wake up, and it loses {more}.",
        f"If you are hidden, you stay hidden, and it loses {more}.",
    ])  # fmt: skip


def _heartwood(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and get tougher each time you are hurt.", [
        f"Your skin turns to wood with 1 ring in it, {FIGHT}. Attacks do {p['percent']} % less damage to you "
        "for each ring.",
        "You get 1 more ring at the end of each turn in which attacks cost you HP, up to "
        f"{p['most']} rings: {p['most'] * p['percent']} % less damage.",
    ])  # fmt: skip


def _constrict(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Squeeze a foe that can't move, harder every turn.", [
        f"You can use this only on a foe that is {condition_word(use.data, HELD)}. It loses "
        f"{use.more(p['hits'])}, and stays so next turn too.",
        f"If you use this on it again next turn, it loses {use.more(p['hits'] + p['more'])}, and the turn "
        f"after that {use.more(p['hits'] + 2 * p['more'])}.",
        "If you do something else, or your attack doesn't work, it is free at the end of that turn.",
        f"It can't be kept this way for more than {p['turns']} turns, or {p['elite']} if it is an {ELITE}.",
    ])  # fmt: skip


def _sharp_thorns(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and grow thorns that hurt foes or can be thrown.", [
        f"You have {p['thorns']} thorns, {FIGHT}. Each time a foe attacks you, it loses "
        f"{use.takes(p['hits'], later=True)} and you lose 1 thorn.",
        "You can also throw 1 thorn along with an attack of yours. If the attack works, the foe loses "
        f"{use.more(p['hits'])}. The thorn is gone either way.",
        f"If you use this again, you have {p['thorns']} thorns again.",
    ])  # fmt: skip


# Beast ------------------------------------------------------------------------------------------------------


def _pack_hold(use: Use) -> Card:
    p = numbers(use)
    long, elite = use.longer(p["turns"]), use.longer(p["elite"])
    return _bind(use, "Have a beast hold one foe and draw the attacks of others.", [
        "Your companion, or a wolf if you have none, bites the foe and hangs on. The foe is "
        f"{condition_word(use.data, HELD)} {span(long)}: it can't attack. An {ELITE} is so only "
        f"{span(elite)}.",
        f"Each other foe that attacks goes at the beast and not at you 1 time in {p['chance']}. You take no "
        "damage from that attack, but the beast lets go at the end of the turn.",
        SOON,
    ])  # fmt: skip


def _circling_pack(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and let wolves bite the foe you leave alone.", [
        f"{_long(p['turns'])}, wolves bite one foe at the end of each turn. It loses "
        f"{use.takes(p['hits'], later=True)}, {EVEN}.",
        "They choose the foe with the most HP left among those that you didn't attack that turn. If you "
        "attacked the only foe there is, they wait.",
    ])  # fmt: skip


def _ripping_bite(use: Use) -> Card:
    p, bleeding = numbers(use), condition_word(use.data, BLEEDING)
    turns = use.longer(p["bleeds"])
    return attack_card(use, "Bite one foe, then let go or hang on.", [
        LATER,
        f"Let go: the foe is {bleeding} {span(turns)}.",
        "Hang on: next turn the foe can't block, and you can't block, run away or use a Move "
        f"skill. At the end of that turn, it loses {use.takes(p['hits'], later=True)}. Then it is {bleeding} "
        f"for {turns} turns.",
    ])  # fmt: skip


def _hackles(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and keep foes from attacking with all they have.", [
        f"You can use this only while you have more than {use.hp(p['above'])} HP, half of your full HP.",
        f"A {HEAVY} on you does only as much damage as a plain attack.",
        f"This ends at the end of a turn in which you have {use.hp(p['above'])} HP or less. For an {ELITE}, "
        f"it lasts {p['elite']} turns, this one too.",
    ])  # fmt: skip


def _tusk(use: Use) -> Card:
    p, prone = numbers(use), condition_word(use.data, rules.PRONE)
    return attack_card(use, "Attack one foe, and pay it back for hurting you.", [
        "If that foe attacked you last turn, and attacks cost you HP in that turn, it loses "
        f"{use.more(p['hits'])}. It is also {prone} {span(use.longer(p['prone']))}: its "
        "attacks do half damage.",
    ])  # fmt: skip


def _maul_the_fallen(use: Use) -> Card:
    p, prone = numbers(use), condition_word(use.data, rules.PRONE)
    return attack_card(use, "Attack a foe on the ground, and fight it alone.", [
        f"If the foe is already {prone}, it loses {use.more(p['hits'])}, and you drag it away from the "
        f"others: no other foe can attack you {span(p['turns'])}, and you can't attack them.",
        "The others are back at once if that foe is out of the fight.",
    ])  # fmt: skip


def _ninth_life(use: Use) -> Card:
    p, left = numbers(use), rules.NinthLife().lives(use.state, row_of(use.data, use.skill))
    return block_card(use, "Block, and spend a life when an attack would bring you down.", [
        f"Once {FIGHT}, an attack that would take you to 0 HP does nothing, and you are hidden until your "
        f"next hit: attacks do about {use.blow_hp(p['defence'])} HP less damage to you, and that hit makes "
        f"the foe lose {use.more(p['hits'])}.",
        f"That costs you 1 of your {p['lives']} lives. You have {left} now. You get 1 back each time you "
        "gain a Level. With none left, this is only a block.",
    ])  # fmt: skip


def _reckless_bite(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack harder, and pay if the foe is still there.", [
        f"The foe loses {use.more(p['hits'])}. The results don't count this HP.",
        f"If this puts the foe out of the fight, you heal {use.hp(p['heal'])} HP.",
        f"If it doesn't, or if your attack doesn't work, you lose {use.hp(p['pay'])} HP. This never takes "
        "your last HP.",
    ])  # fmt: skip


# Life -------------------------------------------------------------------------------------------------------


def _sanctuary(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and let nobody be brought down for some turns.", [
        f"{_long(p['turns'])}, nobody can be brought to 0 HP by damage: not you, not your companion, and no "
        "foe. Each is left with 1 HP.",
        f"In that time, talking a foe with 1 HP into giving in gets {chances(p['bonus'])}. It can still give "
        "in.",
    ])  # fmt: skip


def _last_breath(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and get one last turn if you are brought down.", [
        f"Once {FIGHT}, an attack that would take you to 0 HP leaves you with 1 HP, and next turn is your "
        "last one. Nothing brings you down before its end, and you can't run away.",
        f"An attack of yours in that turn can't fail, and the foe loses {use.more(p['hits'])}.",
        f"If any foe is out of the fight by the end of it, you heal to {use.hp(p['heal'])} HP. If not, you "
        "are brought down.",
    ])  # fmt: skip


def _fast_recovery(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and get back part of the HP you just lost.", [
        "At the end of this turn, you heal half of the HP that attacks cost you this turn and in the last "
        f"{p['turns'] - 1} turns. That is {use.hp(p['most'])} HP at most.",
    ])  # fmt: skip


# Death ------------------------------------------------------------------------------------------------------


def _hands_of_the_dead(use: Use) -> Card:
    p, held = numbers(use), condition_word(use.data, HELD)
    return _bind(use, "Stop a foe, and one more for each that has fallen.", [
        f"The foe is {held} {span(use.longer(p['exchanges']))}: it can't attack.",
        f"For each foe that was brought down in this fight, one more foe is {held} as well, up to "
        f"{p['most']} foes in all. A foe that gave in doesn't count.",
        SOON,
    ])  # fmt: skip


def _barrow_wall(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and let foes attack only if all of them do.", [
        f"{_long(p['turns'])}, foes attack you only if all of them do. If any foe blocks or can't attack "
        "that turn, the attacks of the others miss.",
        f"This doesn't stop an {ELITE}, or the last foe left.",
    ])  # fmt: skip


def _grave_wrappings(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and wrap yourself in layers that foes tear off.", [
        f"You have {p['layers']} layers, {FIGHT}. Attacks do {p['percent']} % less damage to you "
        "for each one.",
        "Each foe that attacks you in a turn in which you don't block tears off 1 layer. It is then "
        f"{condition_word(use.data, WITHERED)} next turn.",
        f"If you use this again, you have {p['layers']} layers again.",
    ])  # fmt: skip


def _throw_bones(use: Use) -> Card:
    p, one = numbers(use), use.takes(1, later=True)
    return attack_card(use, "Attack one foe, and gamble with a handful of bones.", [
        f"Right after your attack, you throw {p['bones']} bones. Each has 1 chance in {p['sharp']} to make "
        f"the foe lose {one}, {EVEN}.",
        f"If you have a [[shell|shell]], you can throw it too. You then throw 1 more bone for each "
        f"{use.hp(p['each'])} HP in it, up to {p['most']} more. The shell is gone.",
    ])  # fmt: skip


# Light ------------------------------------------------------------------------------------------------------


def _judgement(use: Use) -> Card:
    p = numbers(use)
    one, two, three = (use.takes(n) for n in (1, 2, 3))
    return no_hit(use, "Punish a foe for all it has done in this fight.", [
        f"The foe loses {two} for one of these, or {three} for two or more: it attacked you in a turn in "
        f"which attacks cost you HP, it made a {HEAVY}, or its [[affinity|affinity]] is Shadow or Death.",
        f"If it is [[blocking|blocking]], it loses {one} less.",
        "If none of these is true, it loses no HP, and talking it into giving in gets "
        f"{chances(p['bonus'])} {FIGHT}.",
    ])  # fmt: skip


def _accusation(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and use what you know about it.", [
        "You need to know something about the foe: a Sense skill of yours worked on it in this "
        "fight, or its [[path_weak_spot|weak spot]] shows.",
        f"If you do, it is {condition_word(use.data, rules.SHAKEN)} {span(use.longer(p['turns']))}, so it "
        f"can't block. Talking it into giving in gets {chances(p['bonus'])} {FIGHT}.",
        HP_ON_A_TRIUMPH,
    ])  # fmt: skip


def _conviction(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and say what you will do next turn.", [
        "You choose one of these as you use it. If you then do it next turn:",
        f"Attack: if it works, the foe loses {use.more(p['hits'])}.",
        "Block: your block can't fail, and each foe that attacks you is "
        f"{condition_word(use.data, rules.BLINDED)} on the turn after, so its attacks do half damage.",
        f"Talk: getting a foe to give in gets {chances(p['bonus'])}.",
        "If you do anything else next turn, you can't use this skill again in this fight.",
    ])  # fmt: skip


def _censure(use: Use) -> Card:
    p = numbers(use)
    return no_hit(use, "Tell a foe what it has done until it gives up.", [
        f"The first time this works on a foe, it is {condition_word(use.data, rules.BLINDED)} "
        f"{span(use.longer(p['blind']))}: its attacks do half damage.",
        f"The second time, it can't attack {span(p['stop'])}, unless it was stopped in the last 3 turns.",
        "The third time, it gives up. It is out of the fight, alive, and counts as beaten. "
        f"An {ELITE} loses {p["elite"]} % of the HP it has left instead.",
    ])  # fmt: skip


def _unbowed(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and take less damage the more you are hurt.", [
        f"{FIGHT[0].upper()}{FIGHT[1:]}, attacks do less damage to you when your HP is low:",
        f"At {use.hp(75)} HP or less: {p['first']} % less.",
        f"At {use.hp(50)} HP or less: {p['second']} % less.",
        f"At {use.hp(25)} HP or less: {p['third']} % less.",
    ])  # fmt: skip


def answered(state: GameState, choice: str) -> str | None:
    """What is chosen after a roll of one of these skills, in words."""
    return choice.capitalize() if choice in (rules.LET_GO, rules.HANG_ON) else None


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "earthen_rampart": _earthen_rampart,
    "t2_elementalist_statue": _granite_skin,
    "last_expression": _statue_breaker,
    "avalanche": _avalanche,
    "grasping_roots": _grasping_roots,
    "bramble_hedge": _bramble_hedge,
    "t2_greenwarden_nettle": _sting,
    "t2_greenwarden_heartwood": _heartwood,
    "t2_greenwarden_constrict": _constrict,
    "bristle": _sharp_thorns,
    "pack_hold": _pack_hold,
    "circling_pack": _circling_pack,
    "t2_wildkin_harry": _ripping_bite,
    "t2_wildkin_hackles": _hackles,
    "t2_skinchanger_tusk": _tusk,
    "t2_skinchanger_worry": _maul_the_fallen,
    "t2_skinchanger_ninth_life": _ninth_life,
    "taste_of_it": _reckless_bite,
    "sanctuary": _sanctuary,
    "t2_votary_last_breath": _last_breath,
    "back_on_your_feet": _fast_recovery,
    "hands_of_the_dead": _hands_of_the_dead,
    "barrow_wall": _barrow_wall,
    "t2_gravewalker_cerements": _grave_wrappings,
    "rattle": _throw_bones,
    "searing_truth": _judgement,
    "t2_inquisitor_accusation": _accusation,
    "t2_inquisitor_conviction": _conviction,
    "t2_oathknight_censure": _censure,
    "t2_oathknight_unbowed": _unbowed,
}
