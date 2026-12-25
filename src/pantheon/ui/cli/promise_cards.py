"""The cards of the skills whose promises have rules now (D-218), whose rules are in `engine/own/promises.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
Hasten Rot and Flare need none: their cards come from their rules.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine.magic import size_of
from pantheon.engine.own.joined import CONFUSED, SUNDERED
from pantheon.engine.own.promises import BLEEDING, BURNING, CHILLED, DISARMED
from pantheon.ui.cli.adapted_cards_s3 import NO_ROLL, OUTSIDE, _own
from pantheon.ui.cli.cards import MOVE_COST, Card, also, card, chances, count, listed
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    bind_card,
    block_card,
    companion_hits,
    condition_word,
    facts_of,
    healing,
    span,
)

type Lines = Callable[[Use, dict[str, Any]], list[str]]

REST = "It lasts until your next [[full_rest|full rest]]."
LEAVES = (
    "It doesn't use your move: after it you still make your move for the [[turn|turn]], whatever you roll."
)
WEAPON = (
    "An attack with your weapon is a plain attack or a [[strike|Strike]] skill. Your bare hands count too."
)


def _words(use: Use, *names: str) -> str:
    return listed([condition_word(use.data, name) for name in names])


def _times(n: int) -> str:
    return "once" if n == 1 else f"{n} times"


def _first(turns: int) -> str:
    return "turn" if turns == 1 else f"{turns} turns"


def _later(turns: int) -> str:
    return "next turn" if turns == 1 else f"for the next {turns} turns"


# Senses -----------------------------------------------------------------------------------------------------


def _case(use: Use, p: dict[str, Any]) -> list[str]:
    more = p["hits"] + p["ambush"]
    return [
        f"The next time your attack on it gets a Triumph or a Success, it loses {use.more(p['hits'])}.",
        f"If that attack is a [[surprise|surprise attack]], it loses {use.more(more)} "
        f"instead of {use.damage(p['hits'])}.",
    ]


def _flaw(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The next time your attack on it gets a Triumph or a Success, its weapon and armour break. It is "
        f"{_words(use, DISARMED, SUNDERED)} for the {p['turns']} turns after that one.",
    ]


def _blood(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For the rest of the fight, when you attack a {condition_word(use.data, BLEEDING)} foe, it loses "
        f"{use.more(p['hits'])} on a Triumph or a Success.",
    ]


def _charge(use: Use, p: dict[str, Any]) -> list[str]:
    return ["If that foe attacks you this turn, its attack misses."]


def _space(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For the rest of the fight, your attacks with [[bolt|Bolt]] skills get {chances(p['bonus'])}, on "
        "every foe.",
        "Your Bolts can also hit foes that are too far away for other attacks.",
    ]


def _mind(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"You see the next {p['moves']} moves of that foe."]


def _omens(use: Use, p: dict[str, Any]) -> list[str]:
    return []


def _mark(use: Use, p: dict[str, Any]) -> list[str]:
    burning = condition_word(use.data, BURNING)
    return [
        f"When you make another foe {burning}, the marked foe also burns, for the {p['turns']} turns "
        "after this one.",
        f"When you make the marked foe Burning yourself, it lasts {count(p['longer'], 'turn')} "
        "longer than it would.",
    ]


def _name(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Your skills of the affinity Binding get {chances(p['bonus'])} on that foe, on top of "
        "the bonus above."
    ]


def _glimpse(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The next time you roll a Failure against that foe, you roll again, and the new result counts.",
    ]


def _sense(lead: str, does: Lines, outside: str, every: bool = False) -> Callable[[Use], Card]:
    """A Sense that leaves the turn's move. `outside` says what it does outside a fight, with a roll."""

    def made(use: Use) -> Card:
        bonus = chances(size_of(use.state, use.data, use.skill.id)["sense_bonus"])
        lines = [
            f"For the rest of the fight, all your rolls against every foe get {bonus}."
            if every
            else f"You choose one foe. For the rest of the fight, all your rolls against it get {bonus}.",
            *does(use, _own(use)),
        ]
        rolls = dict.fromkeys(("triumph", "success"), "All of it") | dict.fromkeys(
            ("success_at_cost", "failure"), "Nothing happens"
        )
        when = f"In a fight. {LEAVES}"
        return also(
            card(lead, lines, ("Your [[roll|roll]] decides if this happens:", rolls), facts_of(use, when)),
            f"In the story, {outside}. If it could go wrong and that would matter, you roll for it.",
        )

    return made


def _glimpse_ahead(use: Use) -> Card:
    made = _sense(
        "Get a second try when a roll fails.", _glimpse, "you can see a moment ahead how something will go"
    )(use)
    return also(
        made,
        "You can also use it outside a fight to be ready, with no roll. The next time you roll a Failure at "
        "anything, in a fight or outside one, you roll again, and the new result counts. This works once "
        "between two "
        "[[full_rest|full rests]].",
    )


# Other skills for a fight -----------------------------------------------------------------------------------


def _judgement(use: Use) -> Card:
    p, made = _own(use), bind_card(use)
    more = [
        "For the rest of the fight, the foe can't hide, run away or lie.",
        f"For the rest of the fight, your rolls to [[calm|get it to give in]] get {chances(p['settle'])}.",
    ]
    return {**made, "lead": "Stop one foe from attacking, and make it easier to talk down.",
            "does": [*made["does"], *more]}  # fmt: skip


def _noon(use: Use) -> Card:
    p = _own(use)
    lines = [
        f"For {p['turns']} turns (this turn and the next {p['turns'] - 1}), every foe of the affinity Shadow "
        f"or Death loses {use.takes(p['hits'], later=True)} at the end of the turn.",
        "Nothing near you can hide.",
    ]
    return block_card(use, "Block, and hurt foes of Shadow and Death.", lines)


def _iron_body(use: Use) -> Card:
    p = _own(use)
    line = f"If you wear no armour, this turn's attacks do {p['percent']} % less damage on top of the block."
    return block_card(use, "Block, and block better without armour.", [line])


def _flash(use: Use) -> Card:
    p = _own(use)
    made = attack_card(use)
    rolls = dict.fromkeys(("triumph", "success"), "All of it") | dict.fromkeys(
        ("success_at_cost", "failure"), "Nothing happens"
    )
    does = [
        f"Every foe is {condition_word(use.data, p['condition'])} {span(p['exchanges'])}.",
        "The foe you choose can't attack you this turn. The others still can. No foe loses HP.",
    ]
    lead = "Blind every foe, so that their attacks do less damage."
    return card(
        lead, does, ("Your [[roll|roll]] decides if this happens:", rolls), [(k, v) for k, v in made["facts"]]
    )


def _second_wind(use: Use) -> Card:
    full, part = healing(use)
    stamina = -(-use.state.max_stamina * _own(use)["percent"] // 100)
    rolls = {
        "triumph": "All of it",
        "success": "All of it",
        "success_at_cost": f"All of it, but you heal {part} HP instead of {full}",
        "failure": "Nothing happens",
    }
    return card(
        "Heal, and get stamina back.",
        [f"You heal {full} HP.", f"You get {stamina} [[stamina|stamina]] back."],
        ("Your [[roll|roll]] decides how much of this happens:", rolls),
        facts_of(use, f"{MOVE_COST} The foes still attack you."),
    )


# Runes, rests and shapes: outside a fight, with no roll -----------------------------------------------------


def _edge(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"In each fight, your first {p['times']} attacks with your weapon make the foe lose "
        f"{use.more(p['hits'])} on a Triumph or a Success. They are used up even when your roll "
        "is not one of the two.",
    ]


def _fire(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "When you roll a Triumph on an attack with your weapon, the foe is "
        f"{condition_word(use.data, BURNING)} for {p['turns']} turns (this turn and the next).",
    ]


def _frost(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The first time an attack with your weapon gets a Triumph or a Success on a foe, that foe is "
        f"{condition_word(use.data, CHILLED)} for the next {p['turns']} turns.",
        f"This works {_times(p['times'])} on each foe.",
    ]


def _storm(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The first {p['times']} times that you are attacked in each fight, whichever foe it is, that foe is "
        f"{condition_word(use.data, CONFUSED)} {_later(p['turns'])}.",
    ]


def _ward(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"On the first {_first(p['times'])} of each fight in which you would lose HP to attacks, they do "
        f"{p['less']} % less damage.",
    ]


def _rune(does: Lines, lead: str, armour: bool = False) -> Callable[[Use], Card]:
    def lines(use: Use) -> list[str]:
        where = "armour or your clothes" if armour else "weapon"
        one = "armour" if armour else "weapon"
        more = [] if armour else [WEAPON]
        return [
            f"You draw a rune on your {where}. {REST}",
            *does(use, _own(use)),
            *more,
            f"You can have one rune on your {one} at a time: a new one takes the place of the old one.",
            NO_ROLL,
        ]

    return lambda use: card(lead, lines(use), None, facts_of(use, OUTSIDE))


def _calm(lead: str, does: Lines) -> Callable[[Use], Card]:
    return lambda use: card(lead, [*does(use, _own(use)), NO_ROLL], None, facts_of(use, OUTSIDE))


def _hearth(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"You make a fire. Your next short rest heals {use.hp(p['hp'])} HP more."]


def _moss(use: Use, p: dict[str, Any]) -> list[str]:
    more = -(-use.state.max_stamina * p["stamina"] // 100)
    return [
        f"You grow a soft bed of moss. Your next short rest heals {use.hp(p['hp'])} HP more and gives you "
        f"{more} more [[stamina|stamina]] back."
    ]


def _freshen(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "You feel as if you had slept well: you are no longer [[exhausted|Exhausted]] or "
        "[[strained|Strained]]. You can only use it when you are one of the two.",
        "It works once between two [[full_rest|full rests]].",
    ]


def _shape(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "You turn into an animal until your next [[full_rest|full rest]]. If you use this skill again, at "
        "its full cost, you turn back.",
        f"As an animal, your Athletics, Stealth, Survival and Perception rolls get {chances(p['bonus'])}.",
        f"Your plain attacks and [[strike|Strike]] skills get {chances(p['attack'])}.",
        "As an animal you can't speak, so you can't talk foes into giving in. You also can't use skills that "
        "cost mana, except Beast skills.",
    ]


def _bonded(use: Use) -> Card:
    hits = use.data.ally_skills.skills[use.skill.id].hits
    does = [
        "In the story, an animal may come to you and offer to stay. You say yes or no.",
        "If you say yes, it is your [[companion|companion]]: it makes a move of its own in each turn of a "
        "fight.",
        f"While you have this skill, the animal can lose {companion_hits(hits)} more before it is out "
        "of a fight.",
    ]
    lead = "Get an animal that stays with you and fights beside you."
    return card(lead, does, None, [("When", "You don't use this skill. It works as long as you have it.")])


RULED_ELSEWHERE = {"x_wildkin_bonded_beast"}  # No effect row: `engine/beasts.py` keeps its promise.

WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "case_the_mark": _sense(
        "See where a foe is weak, so that your next attack does more.", _case,
        "you learn what a person carries and what they are afraid of",
    ),
    "read_the_steel": _sense(
        "Find the flaw in a foe's weapon and armour, and break them with your next attack.", _flaw,
        "you find the weak spot in a weapon, armour or anything of metal",
    ),
    "red_mist": _sense(
        "Smell blood, and do more to foes that bleed.", _blood, "you know of every hurt creature near you"
    ),
    "feel_the_charge": _sense(
        "Feel a foe move before it does, so that its attack misses.", _charge,
        "you feel who near you is about to act",
    ),
    "measured_space": _sense(
        "Know every distance, so that your Bolts succeed more often.", _space,
        "you know exactly how far away everything is",
    ),
    "quiet_word": _sense(
        "Read a foe's mind, so that you know what it will do.", _mind,
        "you read a person's mind and get one true answer"
    ),
    "read_the_omens": _sense(
        "Get better at all your rolls against every foe.", _omens, "you see signs of what is about to happen",
        every=True,
    ),
    "searing_mark": _sense(
        "Mark a foe, so that fire comes to it.", _mark,
        "you put a glowing mark on a person and always know where they are",
    ),
    "t2_hexer_true_name": _sense(
        "Learn a foe's true name, so that your Binding skills work better on it.", _name,
        "you learn a true name",
    ),
    "x_seer_glimpse_ahead": _glimpse_ahead,
    "x_inquisitor_mark_of_judgement": _judgement,
    "wall_of_noon": _noon,
    "x_fistsworn_iron_body": _iron_body,
    "x_gearwright_flash_powder": _flash,
    "x_sellsword_second_wind": _second_wind,
    "x_runesmith_rune_of_edge": _rune(_edge, "Make your weapon sharper until you rest."),
    "y_fire_rune": _rune(_fire, "Make your weapon set foes on fire until you rest."),
    "y_frost_rune": _rune(_frost, "Make your weapon chill foes until you rest."),
    "y_storm_rune": _rune(_storm, "Make your armour shock foes that attack you until you rest.", armour=True),
    "x_runesmith_rune_of_ward": _rune(
        _ward, "Take less damage in the first turn that hurts you, in every fight.", armour=True
    ),
    "warm_hearth": _calm("Heal more from your next short rest.", _hearth),
    "y_moss_bed": _calm("Get more back from your next short rest.", _moss),
    "freshen": _calm("Take away the tiredness of a bad night.", _freshen),
    "x_skinchanger_beast_shape": _calm("Turn into an animal.", _shape),
    "x_wildkin_bonded_beast": _bonded,
}  # fmt: skip
