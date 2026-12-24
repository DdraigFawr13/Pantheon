"""The cards of the twelve plays of MF7.S3 (D-216), whose rules are in `engine/own/adapted_s3.py`.

Each is written by hand to the standard of docs/specs/ability-text.md, with its numbers from the effect rows.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pantheon.engine.own.adapted_s3 import BLEEDING, DISARMED, HostATeacher
from pantheon.ui.cli.cards import MOVE_COST, Card, also, card, chances, listed
from pantheon.ui.cli.skill_cards import (
    Use,
    attack_card,
    block_card,
    condition_word,
    facts_of,
    hits_word,
    move_card,
)

type Lines = Callable[[Use, dict[str, Any]], list[str]]

NO_ROLL = "It always works. You don't roll for it."
OUTSIDE = "Outside a fight."
OTHERS = f"{MOVE_COST} The other foes still attack you."


def _own(use: Use) -> dict[str, Any]:
    """The numbers of the skill's own rule; none on the class rules, whose Marching Song has no such rule."""
    row = use.data.effect_of(f"own_mf7_{use.skill.id}")
    return row.params if row is not None and row.id in use.skill.effects else {}


def _turns(n: int) -> str:
    return f"{n} turns (this turn and the next {n - 1})"


def _mark(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The foe glows for the next {p['turns']} turns. While it glows, your attacks on it get "
        f"{chances(p['bonus'])}, and it can't hide.",
    ]


def _unseen(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The foe you choose can't see you for {_turns(p['turns'])}. While it can't see you, it can't attack "
        "you.",
        f"If you attack that foe in this time, it loses {p['hits']} more [[hits|hit]] on a Triumph or a "
        "Success. After that attack it can see you again, even if you rolled a Failure.",
        f"{NO_ROLL} You stay in the fight.",
    ]


def _no_harm(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"From this turn on, each attack on you misses 1 time in {p['chance']}, at random.",
        f"From this turn on, your rolls to [[calm|get a foe to give in]] get {chances(p['settle'])}.",
        "Both end when you make a foe lose a hit, with an attack or with a [[condition|condition]] such as "
        "Burning. Getting a foe to give in doesn't end them, and your [[companion|companion's]] attacks "
        "don't either.",
    ]


def _mercy(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You can only use this on a foe with {hits_word(p['left'])} left.",
        f"That foe is out of the fight, even if it is [[blocking|blocking]]. {NO_ROLL}",
        f"You heal {use.hp(p['heals'])} HP.",
    ]


def _thought(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The foe you choose is {condition_word(use.data, DISARMED)} this turn: something loose is pulled "
        "out of its hands or thrown at it.",
    ]


def _march(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "You make a second move this turn, before the foes attack.",
        "If that second move is to [[get_away|run away]], it always works, with no roll.",
        "You don't roll for this skill. You stay in the fight unless you run away.",
    ]


def _finish(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The next time you roll a Failure in this fight, you roll again, and the new result counts.",
        "This needs one of three things at that moment: a Song skill of yours that is still working, a "
        "[[count_note|note]] that you are holding, or at least 1 [[count_verse|verse]]. Without one, the "
        "Failure stands, and this waits for your next one.",
        "After the move you rolled again for, the Song skill ends. If you had none, the note ends. If you "
        "had neither, you lose all your verses.",
    ]


def _luck(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Your next {p['rolls']} rolls in this fight are each rolled twice, and the better result counts. "
        "The roll for this block isn't one of them.",
    ]


def _boil(use: Use, p: dict[str, Any]) -> list[str]:
    turns = _turns(p["turns"])
    return [
        f"You can only use this on a foe that is {condition_word(use.data, BLEEDING)}.",
        f"For {turns}, the foe loses {hits_word(p['hits'])} at the end of each turn in which it attacks.",
        f"In the same turns, its attacks do {p['more']} % more damage to you.",
        "The skill takes no hits by itself, and it doesn't stop the foe from attacking this turn.",
    ]


def _room(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"A small room opens, for up to {p['people']} people. Nobody outside can see it or find it.",
        "Nothing can interrupt a short rest or a [[full_rest|full rest]] in it.",
        "It closes at dawn. If dawn is less than half a day away, it stays open until the dawn after that.",
        NO_ROLL,
    ]


def _helper(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"A small spirit stays with you for {p['hours']} hours. It fetches and carries things, and opens "
        "doors that are not locked. It can't fight.",
        "It keeps watch while you sleep, so nobody can surprise you.",
        "Once in each fight, it hands you an item. Using that item doesn't use your move for the "
        "[[turn|turn]].",
        f"You can have one spirit at a time. {NO_ROLL}",
    ]


def _teacher(use: Use, p: dict[str, Any]) -> list[str]:
    kinds = listed([f"{kind.capitalize()} (a {who})" for who, kind in HostATeacher.EXPERTS.items()], "or")
    return [
        "A dead expert sits with you until your next [[full_rest|full rest]]. You choose what it knows: "
        f"{kinds}.",
        f"Until then, your rolls of that kind get {chances(p['bonus'])}.",
        "Make at least one roll of that kind before you rest. If you don't, that expert won't come again for "
        f"{p['away']} days.",
        f"You can have one expert at a time. {NO_ROLL}",
    ]


def _attack(lead: str, does: Lines) -> Callable[[Use], Card]:
    return lambda use: attack_card(use, lead, does(use, _own(use)))


def _block(lead: str, does: Lines) -> Callable[[Use], Card]:
    return lambda use: block_card(use, lead, does(use, _own(use)))


def _sure(lead: str, does: Lines, when: str) -> Callable[[Use], Card]:
    """A skill that never rolls."""
    return lambda use: card(lead, does(use, _own(use)), None, facts_of(use, when))


def _move_by_thought(use: Use) -> Card:
    return also(
        _block("Block, and weaken one foe's attack this turn.", _thought)(use),
        "Outside a fight, you can move one thing that you can see without touching it. It can weigh as much "
        "as a chair. You don't roll for this.",
    )


def _marching_song(use: Use) -> Card:
    if not _own(use):
        return move_card(use)
    return also(
        _sure("Make a second move, or run away for certain.", _march, "In a fight.")(use),
        "Outside a fight, once a day, for the rest of that day: you and your companion walk twice as fast, "
        "and walking doesn't make you tired. You don't roll for this.",
    )


def _boil_the_blood(use: Use) -> Card:
    rolls = dict.fromkeys(("triumph", "success"), "All of it") | dict.fromkeys(
        ("success_at_cost", "failure"), "Nothing happens"
    )
    return card(
        "Make a Bleeding foe lose hits when it attacks.",
        _boil(use, _own(use)),
        ("Your [[roll|roll]] decides if this happens:", rolls),
        facts_of(use, f"{MOVE_COST} The foes still attack you."),
    )


WRITTEN: dict[str, Callable[[Use], Card]] = {  # By skill id.
    "mark_with_light": _attack("Attack one foe, and make your next attacks on it surer.", _mark),
    "unseen_by_one": _sure(
        "Stop one foe from attacking you, and make your next attack on it stronger.", _unseen, OTHERS
    ),
    "do_no_harm": _block("Block, and make attacks miss you until you hurt a foe.", _no_harm),
    "final_mercy": _sure("Finish a foe that has 1 hit left, and heal.", _mercy, OTHERS),
    "move_by_thought": _move_by_thought,
    "marching_song": _marching_song,
    "big_finish": _block("Block, and get a second try at a later roll.", _finish),
    "lend_luck": _block("Block, and make your next rolls better.", _luck),
    "boil_the_blood": _boil_the_blood,
    "hidden_room": _sure(
        "Open a hidden room where you can rest safely.", _room,
        "Outside a fight, but not in a [[rift|rift]].",
    ),
    "spirit_helper": _sure("Call a small spirit that helps you for a day.", _helper, OUTSIDE),
    "host_a_teacher": _sure(
        "Get better at one kind of roll until your next full rest.", _teacher, OUTSIDE
    ),
}  # fmt: skip
