"""The cards of the Common skills of Mind, Song, Shadow, Binding and Space with a new rule (MF16.S9b, D-251).
Their rules are in `engine/own/varied_s9.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pantheon.engine.magic import HELD
from pantheon.engine.own import varied_s9 as rules
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import ATTACKER, MOVE_COST, Card, card, chances
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    bind_card,
    block_card,
    condition_word,
    facts_of,
    healing,
    span,
)

HEAVY = "[[heavy|heavy attack]]"
THROUGH = "If the foe is [[blocking|blocking]], that doesn't protect it."
NOT_AGAIN = "This does nothing to a foe that was stopped in the last 3 turns."
SURE = "It always works. You don't roll for it."


def _bind(use: Use, lead: str, own: Sequence[str]) -> Card:
    """A Bind that also holds its foe, with what its own rule adds on a good roll."""
    made = bind_card(use)
    return {**made, "lead": lead, "does": [*made["does"], *own]}


# Mind -------------------------------------------------------------------------------------------------------


def _dread_word(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe, and scare the others if it falls.", [
        "If this attack puts the foe out of the fight, your rolls to [[calm|get other foes to give in]] get "
        f"{chances(p['bonus'])}, for the rest of the fight.",
    ])  # fmt: skip


def _foreseen_blow(use: Use) -> Card:
    most = numbers(use)["turns"]
    return block_card(use, "Block, and choose a later turn in which an attack misses.", [
        f"Choose next turn, or 2 or {most} turns from now. The first attack on you in that turn misses, "
        "whatever you do then.",
        "You can't use this again until that turn is over.",
    ])  # fmt: skip


def _fates_thread(use: Use) -> Card:
    return block_card(use, "Block, and see how good your next roll will be.", [
        "You see now what your next roll in this fight is good enough for.",
        "With your next move, you can cut the thread: that roll is thrown away, and you make a new one that "
        "you don't see first.",
    ])  # fmt: skip


def _suggestion(use: Use) -> Card:
    return _bind(use, "Stop one foe from attacking, and choose what it does next.", [
        "Also choose what it does on its next turn: attack or block.",
        f"If you choose attack, it is a plain one, not a {HEAVY}.",
        "This doesn't work on a foe that is casting a long spell, or that you have insulted.",
    ])  # fmt: skip


def _mind_blank(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and roll better until an attack hurts you.", [
        "At the end of this turn, and of each later turn, if no attack cost you HP in it, all your rolls get "
        f"{chances(p['bonus'])}, up to {p['most']} more.",
        "The first attack that costs you HP ends this.",
    ])  # fmt: skip


def _mindsight_parry(use: Use) -> Card:
    less = 100 - numbers(use)["percent"]
    made = block_card(use, "Block, and learn the attacks that you stop.")
    return {**made, "does": [
        "On a Triumph or a Success, you learn the attack of each foe that attacks you this turn: a plain "
        f"attack or a {HEAVY}.",
        f"For the rest of the fight, that foe's attacks of that kind do {less} % less damage to you.",
    ]}  # fmt: skip


def _confusing_aura(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and make two foes take each other for you.", [
        f"Choose two foes. Neither of them can attack you, {span(p['turns'])}.",
        f"If one of them is about to make a {HEAVY} this turn, the other loses "
        f"{use.foes(p['hits'])}. {ATTACKER}",
        "If you make one of the two lose HP, that one can attack you again.",
        f"{NOT_AGAIN} Against one foe alone, this is only a block.",
    ])  # fmt: skip


# Song -------------------------------------------------------------------------------------------------------


def _lullaby(use: Use) -> Card:
    p = numbers(use)
    full, part = healing(use)
    more = f"you heal {use.hp(p['percent'])} HP if no foe attacked you in it"
    does = [f"You heal {full} HP.", f"At the end of each turn, {span(p['exchanges'])}, {more}."]
    rolls = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": f"All of it, but you heal {part} HP instead of {full} now",
        "failure": "Nothing happens",
    }
    say = "Your [[roll|roll]] decides how much of this happens:"
    facts = facts_of(use, f"{MOVE_COST} The foes still attack you.")
    return card("Heal now, and more in each turn that no foe attacks you.", does, (say, rolls), facts)


def _command_voice(use: Use) -> Card:
    p, data = numbers(use), use.data
    made = bind_card(use)
    return {**made, "lead": "Say one word that a foe must obey.", "does": [
        "Choose the word:",
        f"Halt: the foe is {condition_word(data, HELD)} {span(use.longer(1))}: it can't attack or block.",
        f"Drop: the foe is {condition_word(data, rules.DISARMED)} {span(use.longer(p['turns']))}: its "
        "attacks do half damage.",
        f"Speak: the foe tells you what it is weak to, and you see its next {p['ahead']} moves.",
        "Each word works once a fight on each foe.",
    ]}  # fmt: skip


def _bellsong_blow(use: Use) -> Card:
    return attack_card(use, "Attack one foe. If it is blocking, hurt every foe.", [
        THROUGH,
        f"If it is blocking, every other foe loses {use.takes(numbers(use)['hits'], later=True)} too.",
    ])  # fmt: skip


def _strike_the_bell(use: Use) -> Card:
    p = numbers(use)
    return attack_card(use, "Attack one foe and leave it ringing.", [
        THROUGH,
        f"The foe rings {span(p['exchanges'])}. If you make another foe lose HP with a Song skill in that "
        f"time, the foe that rings loses {use.takes(p['hits'], later=True)} too, and stops ringing.",
    ])  # fmt: skip


# Shadow -----------------------------------------------------------------------------------------------------


def _fistful_of_dusk(use: Use) -> Card:
    return attack_card(use, "Attack one foe, and make its next attack weaker.", [
        f"The foe's next attack on you does {numbers(use)['percent']} % less damage, however many turns "
        "later it comes.",
        "You can do this to several foes at once.",
        "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. Its next attack is weaker all "
        "the same.",
    ])  # fmt: skip


def _smoke_veil(use: Use) -> Card:
    return block_card(use, "Block, and hide from the foes that don't attack you now.", [
        "Each foe that doesn't attack you this turn can't attack you next turn.",
        NOT_AGAIN,
    ])  # fmt: skip


def _silent_steps(use: Use) -> Card:
    p = numbers(use)
    rolls = dict.fromkeys(("triumph", "success", "success_at_cost"), "You get away")
    does = [
        f"You [[get_away|run away]] from the fight. Your roll gets {chances(p['bonus'])}.",
        "If you get away, no foe attacks you on the first turn of your next fight. A "
        "[[full_rest|full rest]] ends this.",
    ]
    say = "Your [[roll|roll]] decides if you get away:"
    lead = "Run away, and start your next fight unnoticed."
    failed = {"failure": "You don't get away, and the foes attack you"}
    return card(lead, does, (say, rolls | failed), facts_of(use, MOVE_COST))


# Binding ----------------------------------------------------------------------------------------------------


def _returned_in_kind(use: Use) -> Card:
    most = numbers(use)["most"]
    return block_card(use, "Block, and give the hardest attack back to its maker.", [
        "The foe that makes the hardest attack on you this turn loses as much HP as that attack would cost "
        f"you with no block, but never more than {use.takes(most, later=True)}.",
        "It doesn't matter if the foe is [[blocking|blocking]].",
    ])  # fmt: skip


def _loosen_and_tie(use: Use) -> Card:
    does = [
        "Choose a condition that one foe has, and the foe that gets it. The first foe loses it, and the "
        "other has it for the turns that were left.",
        "A condition that stops a foe can't go to a foe that was stopped in the last 3 turns.",
        "You still make a move this turn, before the foes attack.",
        f"{SURE} You stay in the fight.",
    ]
    return card("Move a condition from one foe to another.", does, None, facts_of(use, "In a fight."))


def _hex(use: Use) -> Card:
    p = numbers(use)
    return _bind(use, "Stop one foe from attacking, and make it pay for what it does later.", [
        "Also choose one thing: attack or block.",
        f"For the rest of the fight, the foe loses {use.takes(p['hits'], later=True)} each time it does "
        f"that, the first {p['times']} times.",
    ])  # fmt: skip


def _lucky_charm(use: Use) -> Card:
    return block_card(use, "Block, and tie a charm that saves a later roll.", [
        f"If a roll of yours fails, and {numbers(use)['near']} more chances in 100 would have saved it, it "
        "is a Success at a cost instead. The charm then breaks.",
        "This works in a fight and outside one. It lasts until then, and you can have one charm at a time.",
        f"Outside a fight, you can tie it too. {SURE}",
    ])  # fmt: skip


def _chainbound_parry(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and chain a foe that attacks you.", [
        f"The first foe that attacks you this turn is chained for the next {p['turns']} turns. An "
        "[[elite|elite]] is chained for next turn only.",
        "In those turns it can attack you only if you attack, and it can't block your attacks.",
        NOT_AGAIN,
    ])  # fmt: skip


def _binding_seal(use: Use) -> Card:
    held = condition_word(use.data, HELD)
    return block_card(use, "Block, and draw a trap that you close on a later turn.", [
        "Each foe that attacks you, this turn or later, steps on the seal.",
        "On a later turn, you can close the seal along with your move. Every foe on it is then "
        f"{held} {span(use.longer(numbers(use)['exchanges']))}: it can't attack or block.",
        "The seal is gone once you close it. You can have one seal at a time.",
    ])  # fmt: skip


# Space ------------------------------------------------------------------------------------------------------


def _blink(use: Use) -> Card:
    does = [
        "Choose one of two things:",
        "Out: you leave the fight.",
        "Behind a foe: its attack misses you this turn, and it can't block if you attack it next turn. The "
        "other foes still attack you.",
        SURE,
    ]
    return card("Leave the fight, or step behind one foe.", does, None, facts_of(use, MOVE_COST))


def _crooked_space(use: Use) -> Card:
    share = numbers(use)["half"]
    return block_card(use, "Block, and take less damage next turn too.", [
        f"Next turn, attacks on you do less damage too: by {share} % of what this block takes off now. If "
        f"it takes off all of it, they do {share} % less damage.",
        "This works whatever you do next turn. It doesn't add up if you use it twice.",
    ])  # fmt: skip


def _folded_edge(use: Use) -> Card:
    return attack_card(use, "Attack one foe from out of reach.", [
        THROUGH,
        f"Whatever you roll, attacks on you this turn do {numbers(use)['percent']} % less damage.",
        "The foe you attack can still attack you this turn.",
    ])  # fmt: skip


def _counterspell(use: Use) -> Card:
    does = [
        "Choose a foe that has an [[affinity|affinity]]. Its attack does nothing to you this turn.",
        "You also keep its magic: your next attack that makes a foe lose HP counts as that affinity too. A "
        "foe that is [[weakness|weak to it]] loses more.",
        "The other foes still attack you, and you don't block them.",
    ]
    rolls = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": "Its attack does nothing, but you don't keep its magic",
        "failure": "Nothing happens",
    }
    say = "Your [[roll|roll]] decides how much of this happens:"
    lead = "Undo one foe's attack, and use its magic in yours."
    return card(lead, does, (say, rolls), facts_of(use, MOVE_COST))


def _portal_guard(use: Use) -> Card:
    p = numbers(use)
    return block_card(use, "Block, and catch the arm of the first foe that attacks you.", [
        "Choose what happens to the first foe that attacks you this turn:",
        f"Shut: it loses {use.takes(p['hits'], later=True)}, even if it is [[blocking|blocking]].",
        f"Hold: it is {condition_word(use.data, HELD)} next turn: it can't attack or block. {NOT_AGAIN}",
    ])  # fmt: skip


def _spread_the_pain(use: Use) -> Card:
    turns = numbers(use)["turns"]
    return block_card(use, "Block, and lose the HP later, or not at all.", [
        "In each turn in which you make a foe lose HP with an attack, you don't lose the HP that was due at "
        f"the end of that turn. Hit in all {turns} turns, and you lose none of it.",
    ])  # fmt: skip


WRITTEN: dict[str, Callable[[Use], Card]] = {
    "dread_word": _dread_word,
    "foreseen_blow": _foreseen_blow,
    "x_seer_fate_s_thread": _fates_thread,
    "y_suggestion": _suggestion,
    "y_mind_blank": _mind_blank,
    "mindsight_parry": _mindsight_parry,
    "crowded_room": _confusing_aura,
    "mending_hum": _lullaby,
    "x_cantor_command_voice": _command_voice,
    "bellsong_blow": _bellsong_blow,
    "strike_the_bell": _strike_the_bell,
    "pinch_of_night": _fistful_of_dusk,
    "veil_of_soot": _smoke_veil,
    "y_silent_steps": _silent_steps,
    "debt_ward": _returned_in_kind,
    "slip_the_knot": _loosen_and_tie,
    "x_hexer_hex": _hex,
    "y_lucky_charm": _lucky_charm,
    "chainbound_parry": _chainbound_parry,
    "sealed_step": _binding_seal,
    "short_fold": _blink,
    "bent_path": _crooked_space,
    "edge_of_the_fold": _folded_edge,
    "x_arcanist_counterspell": _counterspell,
    "bad_door": _portal_guard,
    "spread_the_pain": _spread_the_pain,
}
