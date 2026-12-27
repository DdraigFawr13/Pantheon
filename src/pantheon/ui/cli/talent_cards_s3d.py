"""The cards of the 6 feats for outside fights of MF18.S3d (D-257, `engine/outside_feats.py`). See
`talent_cards.py`."""

from __future__ import annotations

from collections.abc import Callable

from pantheon.ui.cli.cards import Card, card
from pantheon.ui.cli.talent_cards import LIMIT, Held
from pantheon.ui.cli.talent_cards_more import _every

_NO_ROLL = "It always works. You don't [[roll|roll]] for it."
_NOT_IN_FIGHTS = ("Can't use", "In a fight.")


def _take_time(t: Held) -> Card:
    return card(
        "Outside a fight, a skill can cost you an hour instead of mana or stamina.",
        [
            "Say that you take your time when you use a skill. One hour passes, and you pay nothing else.",
            "You still [[roll|roll]] for the skill as usual.",
        ],
        facts=[(LIMIT, "None."), ("Can't use", "In a fight or a [[trial|Trial]].")],
    )


def _quick_recovery(t: Held) -> Card:
    return card(
        "Right after a fight, get what a short rest gives, in no time at all.",
        [
            "You get back [[hits|HP]], [[mana|mana]] and [[stamina|stamina]], as much as a short rest gives.",
            "Do it within half an hour of the fight's end.",
            "It doesn't count as one of your short rests for the day.",
        ],
        facts=[_every(t), _NOT_IN_FIGHTS],
    )


def _rumour(t: Held) -> Card:
    return card(
        "Say something about anyone or anything, and soon a whole town believes it.",
        [
            "Say what the rumour is. Within three days, people in that town believe it and act on it.",
            "Nobody finds out that it came from you.",
            _NO_ROLL,
        ],
        facts=[_every(t), ("When", "You are in a town."), _NOT_IN_FIGHTS],
    )


def _want(t: Held) -> Card:
    return card(
        "Look at a person, and know the one thing they want most right now.",
        [
            "Say who you look at. What you learn is always true.",
            "You can use it to make them an offer, to ask for a favour or to find a weak spot.",
            _NO_ROLL,
        ],
        facts=[_every(t), _NOT_IN_FIGHTS],
    )


def _friend(t: Held) -> Card:
    return card(
        "When you are in trouble, a friend turns up and helps.",
        [
            "Say that you use it when something has gone wrong outside a fight.",
            "Someone you have met who is friendly to you or trusts you turns up. You don't choose who.",
            "They get you out of it, or help you with one thing. " + _NO_ROLL,
        ],
        facts=[_every(t), ("When", "At least one person is friendly to you."), _NOT_IN_FIGHTS],
    )


def _leave_spell(t: Held) -> Card:
    return card(
        "Leave one of your skills somewhere, and it goes off when the time comes.",
        [
            "Choose a skill, and a door, an object or a place to leave it on. Say what sets it off, such as "
            "someone who opens the door.",
            "You pay the skill's price now. When that happens, it goes off, even if you are far away.",
            _NO_ROLL,
            "Only one can wait at a time. If you leave another, the first one is gone.",
        ],
        facts=[_every(t), _NOT_IN_FIGHTS],
    )


S3D: dict[str, Callable[[Held], Card]] = {
    "take_time": _take_time,
    "quick_recovery": _quick_recovery,
    "rumour": _rumour,
    "want": _want,
    "friend": _friend,
    "leave_spell": _leave_spell,
}
