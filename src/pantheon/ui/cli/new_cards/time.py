"""What the cards say of Time (MF15.S9, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/time.py`; every number comes from `world/data/affinities/time.yaml`. What an
order given with a move does is said by the rules themselves (`Path.choice_words`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

ALWAYS = "It always works. You don't roll for it."
GOOD = "[[good_hit|good hit]]"
OWE = "[[path_borrowed_turns|owe a turn]]"
WHATEVER = "even if it is [[blocking|blocking]]"
HP_ONLY_ON_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest still happens."
)


def _numbers(use: Use) -> dict[str, Any]:
    """The numbers of all its own effects."""
    return {k: n for a in use.acts if a.kind == "own" for k, n in a.params.items()}


# Whole cards ------------------------------------------------------------------------------------------------

type _Lines = Callable[[Use, dict[str, Any]], list[str]]


def _attack(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import attack_card

        return attack_card(use, lead, does(use, _numbers(use)))

    return made


def _block(lead: str, does: _Lines) -> Callable[[Use], Card]:
    def made(use: Use) -> Card:
        from pantheon.ui.cli.skill_cards import block_card

        return block_card(use, lead, does(use, _numbers(use)))

    return made


def _unrolled(lead: str, does: _Lines, keeps_move: bool = False) -> Callable[[Use], Card]:
    """One that needs no roll."""

    def made(use: Use) -> Card:
        from pantheon.ui.cli.cards import MOVE_COST, card
        from pantheon.ui.cli.skill_cards import facts_of

        when = "In a fight. It leaves you your move." if keeps_move else MOVE_COST
        return card(lead, [*does(use, _numbers(use)), ALWAYS], None, facts_of(use, when))

    return made


def _slow_motion(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The foe's next attack after this turn does nothing when it should. It comes together with the "
        f"attack after it, and adds {p['late']} % of its damage to that one.",
        f"A {GOOD} on either of those two turns stops both attacks. So does anything that keeps the second "
        "one from reaching you.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _too_late(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The foe loses {use.more(p['hits'])}.",
        "But the foe acts first: this attack doesn't stop its attack this turn, unless the foe falls.",
    ]


def _skip_ahead(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import count

    return [
        "No attack reaches you this turn.",
        f"Each other skill you are waiting for is ready {count(p['sooner'], 'turn')} sooner.",
        "You stay in the fight.",
    ]


def _days(use: Use, p: dict[str, Any]) -> list[str]:
    each, most = p["percent"], p["percent"] * p["most"]
    return [
        "Days of rest start to gather. You still make your move this turn.",
        "On any later turn, you can take them together with your move. You then heal "
        f"{use.hp(each)} HP for each turn you waited, up to {use.hp(most)} HP after {p['most']} turns.",
        "Then they are gone. They are also gone when the fight ends.",
        "You can't use this again while days are gathering.",
    ]


def _slow_air(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [f"Every attack on you does {p['less']} % less damage, {span(p['turns'])}."]


def _not_yet(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Damage that gets through your block doesn't reach you now. You lose that HP at the end of next "
        "turn.",
        "If the foe that did it is down by then, you don't lose it at all.",
    ]


def _stand_still(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import bind_card, span

    p = _numbers(use)
    made = bind_card(use, "Stop a foe in time, and let your hits on it land all at once.")
    return {
        **made,
        "does": [
            f"The foe you choose stands outside time {span(p['exchanges'])}. It can't attack or block.",
            "What hits it in that time does nothing yet. When its time comes back, all of it counts at once, "
            f"and the foe loses {use.more(p['hits'], later=True)}.",
            "If nothing hits it in that time, nothing happens then.",
        ],
    }


def _try_again(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The next time one of your attacks misses in this fight, you roll once more. The new roll counts.",
        "An attack that hits doesn't use this up.",
    ]


def _already_there(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "A block doesn't protect the foe.",
        "That foe's attack misses you this turn, whatever you roll.",
    ]


def _lightning(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"On a {GOOD}, lightning comes down on the same foe at the end of next turn. It then loses "
        f"{use.takes(p['hits'], later=True)}, {WHATEVER}.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _heal_ahead(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import mend_card

    turns = _numbers(use)["turns"]
    after = f"For the {turns} turns after this one, nothing can heal you."
    return mend_card(use, "Heal a lot now, and not at all for some turns.", [after])


def _early_grave(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"If you have set an [[path_hour|hour]] on it, that hour comes {p['sooner']} turns sooner.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _seen_it(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"You see what every foe does in the next {p['moves']} turns.",
        "Attacks on you next turn do half damage.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _borrowed(p: Of) -> list[str]:
    return [
        f"{p.skill('borrow_a_turn')} gives you a second move in the same turn, and you owe a turn.",
        "You can pay it on one of the next two turns: you do nothing for that whole turn, not even block.",
        "If you don't pay, you lose the turn after those two in the same way.",
        f"You can owe {p['most']} turns at most. Once you have paid one, the next one gets two turns too.",
        f"{p.skill('buy_time')} lets you pay later. {p.skill('steal_time')} does more damage for each turn "
        "you owe.",
        "What you owe when a fight ends, you still owe in the next one. A full rest clears it.",
    ]


def _loop(p: Of) -> list[str]:
    return [
        f"A {GOOD} with a Time skill makes the foe do the same thing again next turn.",
        f"An attack that it repeats does {p['cut']} % less damage. A block that it repeats doesn't protect "
        "it.",
        f"It can repeat an attack {p['most']} times in a row, and a block once.",
        f"{p.skill('once_more')} does this even if you don't attack. "
        f"{p.skill('break_the_loop')} ends it, and does more damage the longer it has lasted.",
    ]


def _borrow(use: Use, a: Active) -> list[str]:
    return [
        f"Hit or miss, you make a second move this turn, before the foes attack. Then you {OWE}.",
        "You can't use this as your second move, or while you owe 2 turns.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _buy(use: Use, a: Active) -> list[str]:
    return [
        f"You can pay the turn you owe up to {a.params['turns']} turns later than before.",
        f"You can use this only while you {OWE}.",
    ]


def _steal(use: Use, a: Active) -> list[str]:
    return [
        f"The foe loses {use.more(1)} for each turn you [[path_borrowed_turns|owe]].",
        "If the foe falls, you owe nothing. If it doesn't, you still owe them.",
    ]


def _repeat(use: Use, a: Active) -> list[str]:
    return [
        "The foe you choose does the same thing again next turn: it is in a [[path_time_loop|loop]].",
    ]


def _break(use: Use, a: Active) -> list[str]:
    return [
        f"The foe loses {use.more(1)} for each turn in a row in which it has repeated itself, this one too.",
        "Then its [[path_time_loop|loop]] ends.",
    ]


WORDS = Words(
    paths={"borrowed_turns": _borrowed, "time_loop": _loop},
    leads={
        "borrowed_turns": "Act twice in one turn, and do nothing in a later one.",
        "time_loop": "Make a foe do the same thing again, but weaker.",
    },
    both={
        "time": lambda p: (
            "When you pay or lose a turn, no foe in a [[path_time_loop|loop]] attacks you in it."
        )
    },
    own={"borrow": _borrow, "buy": _buy, "steal": _steal, "repeat": _repeat, "break": _break},
    purpose={
        "borrow": "make a second move now, for a later turn",
        "buy": "pay a turn later",
        "steal": "hit harder the more turns you owe",
        "repeat": "make a foe repeat what it does",
        "break": "hit harder the longer a foe has repeated itself",
    },
    without_a_hit=frozenset({"borrow", "buy", "repeat"}),
    says={
        "tell_the_time": ("Know the exact time.", "You also know how long a task will take."),
        "catch_it": ("Stop one small thing in the air for a breath.", "A dropped cup, for example."),
        "how_old": (
            "Touch a thing, and learn how old it is.",
            "You also learn when someone last touched it.",
        ),
        "quick_work": (
            "Do a small chore in a blink.",
            "Packing a bag or washing a pot, for example.",
        ),
        "as_it_was": (
            "Make a broken thing whole for an hour.",
            "You have to touch it. After the hour it is broken again.",
        ),
        "let_it_age": (
            "Let years pass for one thing you touch.",
            "A lock rusts, wood rots, wine gets better. It doesn't work on anything alive.",
        ),
        "look_back": (
            "See what happened in the place where you stand.",
            "You can look up to a day back. You can't hear it or change it.",
        ),
        "extra_hour": ("Do an hour of work in a minute.", "It counts as work, not as rest."),
    },
    marks={
        "loop": ("repeats what it did", "no longer repeats itself"),
        "slowed attack": ("is slowed: its next attack comes a turn late", "is no longer slowed"),
        "late attack": ("has a late attack that comes with its next one", "has no late attack any more"),
        "outside time": ("stands outside time", "is back in time"),
        "hits to come": ("has hits waiting for it", ""),
        "lightning to come": ("has lightning coming down on it next turn", ""),
    },
    written={
        "slow_motion": _attack("Attack, and make the foe's next attack come late.", _slow_motion),
        "too_late": _attack("Hit twice, but let the foe act first.", _too_late),
        "skip_ahead": _unrolled("Take no damage this turn, and get your skills back sooner.", _skip_ahead),
        "days_of_healing": _unrolled("Heal later: the longer you wait, the more.", _days, keeps_move=True),
        "slow_air": _block("Block, and slow every attack on you.", _slow_air),
        "not_yet": _block("Block, and put off the damage that gets through.", _not_yet),
        "stand_still": _stand_still,
        "try_again": _block("Block, and get a second try for your next miss.", _try_again),
        "already_there": _attack("Attack past a block, and be gone when the foe attacks.", _already_there),
        "lightning_twice": _attack("Attack, and let lightning come down on the foe next turn.", _lightning),
        "heal_ahead": _heal_ahead,
        "early_grave": _attack("Attack, and wither the foe.", _early_grave),
        "seen_it_before": _block("Block, and see what comes.", _seen_it),
    },
)
