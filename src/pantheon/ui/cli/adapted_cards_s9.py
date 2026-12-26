"""The cards of the twelve Rares of MF7.S9 (D-216), whose rules are in `engine/own/adapted_s9.py`, and the
words of what a player may choose with them in a fight.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN, HELD, size_of
from pantheon.engine.own import adapted_s9 as rules
from pantheon.engine.own.joined import BLEEDING
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import new_cards
from pantheon.ui.cli.adapted_cards_s8 import ANSWERS, BOSS, SAY, STOPS, THROUGH, _attack, _own, _turns
from pantheon.ui.cli.cards import ATTACKER, LIMIT, MOVE_COST, Card, also, card, chances
from pantheon.ui.cli.skill_cards import (
    Use,
    bind_card,
    block_card,
    companion_hits,
    condition_word,
    facts_of,
    healing,
)
from pantheon.world.schemas import Skill

type Lines = Callable[[Use, dict[str, Any]], list[str]]

NO_ROLL = "You don't roll for this."


def _see_all(use: Use) -> Card:
    rule = use.data.effect_of(use.skill.effects[0])  # A Sense carries no effect into a fight's own steps.
    assert rule is not None
    p, bonus = rule.params, size_of(use.state, use.data, use.skill.id)["sense_bonus"]
    does = [
        f"For {p['minutes']} minutes, you see through every lie, disguise, illusion and hidden door near "
        "you. You don't roll to notice them.",
        "In that time, you can't tell a lie yourself.",
        f"In a fight, your [[roll|rolls]] against every foe also get {chances(bonus)}, until the fight ends.",
        "In a fight, you still make your move this [[turn|turn]], whatever you roll.",
    ]
    rolls = {o.value: "All of it" for o in CLEAN} | {
        "success_at_cost": "Nothing happens",
        "failure": "Nothing happens",
    }
    made = card(
        "See through every lie and disguise for an hour.",
        does,
        ("In a fight, your roll decides if this happens:", rolls),
        facts_of(use, "In a fight, or outside one."),
    )
    return also(made, f"Outside a fight, it always works. {NO_ROLL}")


def _end_all_curses(use: Use) -> Card:
    full, part = healing(use)
    ends = "you are no longer [[exhausted|Exhausted]] or [[strained|Strained]]"
    rolls = {
        "triumph": f"You heal {full} HP, and {ends}",
        "success": f"You heal {full} HP, and {ends}",
        "success_at_cost": f"You heal {part} HP, and {ends}",
        "failure": "Nothing happens",
    }
    made = card(
        "End everything bad that magic did to you or to someone else.",
        ["Everything bad that magic put on you ends."],
        ("In a fight, your [[roll|roll]] decides what happens:", rolls),
        facts_of(use, MOVE_COST),
    )
    return also(
        made,
        "Outside a fight, instead of healing, use it on yourself or on one person you touch: everything bad "
        f"that magic did to them ends, and you learn who did it. {NO_ROLL}",
    )


def _fear(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For {_turns(p['turns'])}, the foe fights something that only it can see. It doesn't attack you.",
        f"At the end of each of those turns, there is 1 chance in {p['free']} that it sees that nothing is "
        "there. Then this ends.",
        f"If it doesn't see that, it loses {use.takes(p['hits'], later=True)}.",
        THROUGH,
    ]


def _call_them_back(use: Use) -> Card:
    p, (full, part) = _own(use), healing(use)
    up = "Your companion gets up"
    tired = "You are [[exhausted|Exhausted]] until your next [[full_rest|full rest]], whatever you roll."
    rolls = {
        "triumph": f"{up}, and you heal {full} HP",
        "success": f"{up}, and you heal {full} HP",
        "success_at_cost": f"Your companion stays down. You heal {part} HP",
        "failure": "Nothing happens",
    }
    made = card(
        "Bring back someone who has just died.",
        [
            f"In a fight, you can only use this if your [[companion|companion]] is down. They get up with "
            f"{companion_hits(1)}. This works once in each fight.",
            tired,
        ],
        ("In a fight, your [[roll|roll]] decides what happens:", rolls),
        facts_of(use, MOVE_COST),
    )
    return also(
        made,
        "Outside a fight, instead of healing, bring back someone who died less than a minute ago. They have "
        f"an injury that takes {p['hurt']} days to heal. {NO_ROLL}",
    )


def _grave(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        STOPS,
        f"The foe loses all its HP but {use.foes(1)}. {LIMIT}",
        f"An {BOSS} foe loses half of the HP it has left instead.",
        "This never puts a foe out of the fight, and you can't use it on a foe that has no more HP than "
        "that.",
        THROUGH,
    ]


def _control(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The foe is on your side for the rest of the fight. It doesn't attack you, and you can't attack it.",
        f"At the end of each turn, from this one on, it takes {use.foes(p['hits'])} from another foe. "
        f"{ATTACKER}",
        "When every foe left is on your side, they run away and the fight is won. One of them may come back "
        "later to fight you.",
        "On the last floor of a [[rift|rift]], the foe doesn't run. When it is the only one left, it is "
        "against you again.",
        f"An {BOSS} foe is not on your side for the fight. It makes one attack now, and you choose at whom "
        f"after your roll: another foe or itself. That foe loses {use.foes(p['elite'])}.",
    ]


def _discord(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        STOPS,
        f"For {_turns(p['turns'])}, each foe that is about to attack you attacks the next foe on the list "
        f"instead, 1 time in {p['chance']}, at random.",
        f"A foe that is attacked this way loses {use.foes(p['hits'])}. {ATTACKER}",
        f"If only one foe is left, it does nothing instead of its attack, 1 time in {p['chance']}.",
    ]


def _set_a_task(use: Use) -> Card:
    days = _own(use)["days"]
    return also(
        {**bind_card(use), "lead": "Hold a foe, or make someone do one thing for you."},
        "Outside a fight, choose someone you beat in a fight today, or someone who agrees. They must do one "
        f"thing that you name, within {days} days. Each day they put it off, they get weaker. They know it "
        f"was you. Only one person can have a task from you at a time. {NO_ROLL}",
    )


def _shut(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"For {_turns(p['turns'])}, nothing can pass between you and the foes. No attack reaches you.",
        "You can't attack the foes either, or use a skill on them.",
        "You can still heal, block, use an item or [[calm|talk to a foe]].",
        "From next turn until this ends, if you [[get_away|run away]], it always works, with no roll.",
    ]


def _nothing(use: Use) -> Card:
    return also(
        card(
            "Stop everything between you and the foes.",
            _shut(use, _own(use)),
            ("You also block. Your roll changes nothing:", {o.value: "You take no damage" for o in Outcome}),
            facts_of(use, MOVE_COST),
        ),
        f"Outside a fight, you can close one way for one minute. Nothing can pass. {NO_ROLL}",
    )


def _strings(use: Use) -> Card:
    p = _own(use)
    bleeding, prone = (condition_word(use.data, c) for c in (BLEEDING, rules.PRONE))
    does = [
        f"You can only use this on a foe that is {bleeding}.",
        "Roll first. On a Triumph or a Success, you then choose what the foe does.",
        f"Attack: it attacks a foe you choose, or itself. That foe loses {use.foes(p['hits'])}, even if it "
        f"is [[blocking|blocking]]. {ATTACKER}",
        f"Fall: it is {prone} for {_turns(p['exchanges'])}.",
        "Either way, it doesn't attack you this turn.",
        f"When it works, you lose {use.hp(p['pays'])} HP, but never your last HP.",
    ]
    rolls = {
        "triumph": "You choose",
        "success": "You choose",
        "success_at_cost": "Nothing happens",
        "failure": "Nothing happens",
    }
    return card("Make a bleeding foe do what you choose.", does, (SAY, rolls), facts_of(use, MOVE_COST))


def _ancestor_does(use: Use, p: dict[str, Any]) -> dict[str, str]:
    return {
        rules.SOLDIER: f"once every {p['every']} turns, this one counted, the first foe on the list that "
        f"you can reach loses {use.takes(p['hits'], later=True)} at the end of the turn.",
        rules.HEALER: f"at the end of each turn, you heal {use.hp(p['heal'])} HP.",
        rules.LIAR: f"each attack on you misses 1 time in {p['misses']}, at random.",
    }


def _ancestor(use: Use) -> Card:
    each = _ancestor_does(use, _own(use))
    does = [
        "One of your dead comes and stays until the fight ends. Choose who comes.",
        *(f"The {who}: {does}" for who, does in each.items()),
    ]
    return block_card(use, "Block, and call one of your dead to help.", does)


def _home(use: Use, p: dict[str, Any]) -> list[str]:
    turns = _turns(p["exchanges"])
    return [
        STOPS,
        "If the foe's [[affinity|affinity]] is Death or Spirit, it is out of the fight.",
        f"An {BOSS} foe of these, or one on the last floor of a [[rift|rift]], loses half of the HP it has "
        "left instead.",
        f"Any other foe loses {use.takes(p['hits'])}, and its spirit steps out of its body: it is "
        f"{condition_word(use.data, HELD)} for {turns}. It can't attack or block.",
    ]


def _send_it_home(use: Use) -> Card:
    return also(
        _attack("Send away a spirit or one of the dead, or stop any other foe.", _home)(use),
        f"Outside a fight, one spirit or one of the dead leaves the place you are in. {NO_ROLL}",
    )


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "see_all": _see_all,
    "end_all_curses": _end_all_curses,
    "its_worst_fear": _attack("Make one foe fight something that isn't there.", _fear),
    "call_them_back": _call_them_back,
    "touch_of_the_grave": _attack("Leave one foe with very little HP.", _grave),
    "take_control": _attack("Make one foe fight on your side.", _control),
    "turn_them_on_each_other": _attack("Make foes attack each other.", _discord),
    "set_a_task": _set_a_task,
    "nothing_gets_through": _nothing,
    "pull_the_strings": _strings,
    "call_an_ancestor": _ancestor,
    "send_it_home": _send_it_home,
}


# What is chosen in a fight ----------------------------------------------------------------------------------


def answer_words(state: GameState, foe: Foe, choice: str) -> str:
    """What the player chooses after a roll, in words. `foe` is the one the skill was used on."""
    does, _, at = choice.partition(" ")
    if does == rules.FALL:
        return "It falls"
    if does != rules.ATTACK or state.fight is None:
        return (
            next((w.answers[choice] for w in new_cards.ALL if choice in w.answers), None) or ANSWERS[choice]
        )
    name = next(f.name for f in state.fight.foes if f.id == at)
    return "It attacks itself" if at == foe.id else f"It attacks {name}"


def ancestor_words(sim: Simulation, skill: Skill | None, choice: str) -> list[str] | None:
    """What the ancestor chosen does, as a fight choice shows it."""
    if skill is None or skill.id != "call_an_ancestor":
        return None
    from pantheon.ui.cli.skill_cards import in_use

    use = in_use(sim.state, sim.rules.data, skill)
    return [f"You chose the {choice}: {_ancestor_does(use, _own(use))[choice]}"]
