"""The cards of MF7.S11 (D-216), plays for any mix of affinities: the skill's, whose rule is in
`engine/own/adapted_s11.py`, and those of the two Talents (`engine/mix_talents.py`)."""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import mix_talents
from pantheon.ui.cli.adapted_cards_s6 import numbers
from pantheon.ui.cli.cards import Card, card
from pantheon.ui.cli.skill_cards import Use, attack_card, condition_word
from pantheon.ui.cli.talent_cards import Held

_COUNT = {2: "two", 3: "three"}


def _needs(n: int) -> tuple[str, str]:
    return ("Needs", f"{_COUNT[n][0].upper()}{_COUNT[n][1:]} [[affinity|affinities]] that are awake.")


def _set_them_off(use: Use) -> Card:
    burning, most = condition_word(use.data, "burning"), numbers(use)["most"]
    made = attack_card(use, "Attack one foe, and turn what your skills left on every foe into damage.", [
        f"A mark is anything your skills have put on a foe that you see beside its name, such as {burning}.",
        "Every mark your skills left is gone, from every foe you can reach.",
        f"Each foe loses {use.takes(1)} for each different affinity among its marks, {use.damage(most)} at "
        "most. Two marks of the same affinity count once. The mark of a skill made from two affinities "
        "counts as both.",
        "What a Talent, an item, a companion or a plain attack put there stays, and counts for nothing. If "
        "two skills put the same mark on a foe, the last one counts.",
        "Every foe's marks go off, whichever foe you choose. You can use it only if a foe has a mark that "
        "counts.",
    ])  # fmt: skip
    return {**made, "facts": [*made["facts"], _needs(use.skill.mix)]}


def _moving_spark(t: Held) -> Card:
    at = mix_talents.sits(t.state, t.data)
    now = [f"Now it is in {t.data.affinities.label(at)}."] if at is not None else []
    return card(
        "Use a skill again without waiting for it, by turns of your affinities.",
        [
            "Some skills make you [[wait|wait]] a few turns before you can use them again.",
            "A spark sits in one of your [[affinity|affinities]]. At first it is in your strongest one. You "
            "can use a skill of that affinity at once, though you should still wait for it.",
            "You pay its cost and [[roll|roll]] for it as usual.",
            "Then the spark goes to another of your affinities. If you have more than two, you choose which. "
            "It stays there until you use this again, also after the fight.",
            "A skill made from two affinities works if the spark is in either.",
            "A skill that you can use only once in a fight or a day stays used.",
            *now,
        ],
        facts=[t.limit(), _needs(int(t.p["mix"]))],
    )


def _three_in_a_row(t: Held) -> Card:
    return card(
        "Use three affinities in three turns, and the third skill works perfectly.",
        [
            "Use a skill of a different [[affinity|affinity]] on each of three turns, one right after the "
            "other. It doesn't matter if the first two work.",
            "The third one is a [[roll|Triumph]], and you don't roll for it.",
            "This happens by itself. A turn with no skill, or with a skill of no affinity, breaks the "
            "row, and you can start again.",
            "A skill made from two affinities counts as either one.",
            "If the third skill never needs a roll, this isn't used up.",
        ],
        facts=[t.limit(), _needs(int(t.p["mix"]))],
    )


WRITTEN: dict[str, Callable[[Use], Card]] = {"set_them_off": _set_them_off}
TALENTS: dict[str, Callable[[Held], Card]] = {"moving_spark": _moving_spark, "three_in_row": _three_in_a_row}
