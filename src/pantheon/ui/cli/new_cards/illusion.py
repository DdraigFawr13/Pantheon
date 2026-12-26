"""What the cards say of Illusion (MF15.S6, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/illusion.py`; every number comes from `world/data/affinities/illusion.yaml`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.state import Foe, GameState
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

ALWAYS = "It always works. You don't roll for it."
GOOD = "[[good_hit|good hit]]"
HEAVY = "[[heavy|heavy attack]]"
DOUBLES = "[[path_doubles|doubles]]"
FOOLED = "[[path_real_or_false|fooled]]"
HP_ONLY_ON_TRIUMPH = (
    "If the foe is [[blocking|blocking]], it loses HP only on a Triumph. The rest still happens."
)
BLIND = "A foe that is [[blinded|Blinded]] can't be fooled, so you can't use this on it."
PICKS = {"back": "Back", "toward you": "Toward you"}  # Where False Pit makes the foe jump.


def _numbers(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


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


def _dodge(lead: str, does: _Lines) -> Callable[[Use], Card]:
    """A move that keeps the character in the fight and out of reach for this turn."""

    def made(use: Use) -> Card:
        from pantheon.ui.cli.cards import MOVE_COST, card
        from pantheon.ui.cli.skill_cards import facts_of

        said = [
            "No attack reaches you this turn.",
            *does(use, _numbers(use)),
            f"{ALWAYS} You stay in the fight.",
        ]
        return card(lead, said, None, facts_of(use, MOVE_COST))

    return made


def _false(lead: str, does: Callable[[dict[str, int]], list[str]]) -> Callable[[Use], Card]:
    """A false attack: no roll and no damage."""

    def made(use: Use) -> Card:
        from pantheon.ui.cli.cards import MOVE_COST, card
        from pantheon.ui.cli.skill_cards import facts_of

        row = next(t.params for t in use.data.own_things if t.id == "real_or_false")
        said = [
            "The foe you choose loses no HP, but it can't attack you this turn.",
            *does(row),
            f"Your next {GOOD} on a foe that was {FOOLED} once makes it lose {use.more(row['first'])}, or "
            f"{use.more(row['second'])} if it was fooled twice.",
            BLIND,
            ALWAYS,
        ]
        return card(lead, said, None, facts_of(use, MOVE_COST))

    return made


def _false_blade(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "Next turn, the foe [[block|blocks]] a second blade that isn't there. It doesn't attack you, and "
        "its block doesn't protect it from you.",
        f"The turn after that, it makes a {HEAVY}, as after any block.",
        "Using this again on the turn it blocks does only the damage.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _false_pit(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "The foe sees a hole beside it and jumps. If there is another foe, you choose where it jumps, after "
        "you see your roll.",
        "Back: next turn it can't attack you, and you can't attack it.",
        f"Toward you: next turn its attack does {p['cut']} % less damage, your {GOOD} on it makes it lose "
        f"{use.more(p['hits'])}, and a block doesn't protect it. This is what happens if there is no other "
        "foe.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _shimmer(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    long = span(p["turns"])
    return [
        f"You are a blur {long}. In that time, each attack on you misses 1 time in {p['one_in']}.",
        "A foe that loses HP from your attack sees you clearly. Its attacks no longer miss because of the "
        "blur, until you use this again.",
        f"The blur does nothing while you have {DOUBLES}.",
    ]


def _play_dead(use: Use, p: dict[str, Any]) -> list[str]:
    return [f"Your next {GOOD} in this fight makes the foe lose {use.more(p['hits'])}."]


def _false_arrows(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Every other foe ducks: its attack does {p['cut']} % less damage to you this turn.",
        HP_ONLY_ON_TRIUMPH,
    ]


def _wrong_face(use: Use) -> Card:
    from pantheon.ui.cli.adapted_cards_s6 import no_hit
    from pantheon.ui.cli.cards import ATTACKER

    return no_hit(use, "Make your foes attack one of their own.", [
        "The foe you choose looks like you this turn. It can't attack you.",
        "Every other foe that is about to attack you attacks that foe instead. It loses "
        f"{use.foes(_numbers(use)['hits'])} for each of those attacks. {ATTACKER}",
        "You do no damage yourself.",
        "You can use this only if another foe is about to attack you.",
    ])  # fmt: skip


def _false_crowd(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import LIMIT

    return [
        "Your foes think that a dozen fighters are running to help you.",
        f"Each foe that has {use.foes(p['left'])} or less left runs away. {LIMIT}",
        f"In the next {p['turns']} turns, no foe makes a {HEAVY}. It makes a normal attack instead.",
    ]


def _nothing_is_real(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import ATTACKER
    from pantheon.ui.cli.skill_cards import span

    long = span(p["turns"])
    return [
        f"{long[0].upper()}{long[1:]}, each attack on you misses 1 time in {p['one_in']}.",
        f"An attack that misses this way hits another foe, if there is one. That foe loses "
        f"{use.foes(p['hits'])}. {ATTACKER}",
    ]


def _see_and_believe(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "If the foe loses HP from this, it also sees a wound that isn't there. At the end of each of the "
        f"next {p['turns']} turns it loses {use.takes(p['hits'], later=True)}, even if it is "
        "[[blocking|blocking]].",
        "Using it again before that is over starts the turns anew. It doesn't add to them.",
        "If the foe is blocking when you use this, it loses HP only on a Triumph.",
    ]


def _hide_among(use: Use, _: dict[str, Any]) -> list[str]:
    return [
        f"With the path [[path_doubles|Which One Is You]], you have two {DOUBLES} at the end of the turn, "
        "unless one still stands.",
        "With Shadow's path [[path_hidden|Hidden]], you are also Hidden from next turn.",
    ]


def _bend_the_light(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import ATTACKER

    return [
        "The first attack on you this turn does no damage to you. It hits another foe instead, and that foe "
        f"loses {use.foes(p['hits'])}. {ATTACKER}",
        "If there is no other foe, the attack misses.",
    ]


def _false_fire(use: Use, _: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK

    return [
        "Every other foe backs away from fire that isn't there, and can't attack you this turn.",
        NO_LOCK,
        "If the foe you choose is [[blocking|blocking]], it loses HP only on a Triumph. The others still "
        "back away.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _doubles(p: Of) -> list[str]:
    return [
        f"{p.skill('make_doubles')} gives you two doubles. They look just like you, and stay until they are "
        "gone or the fight ends.",
        "While you have doubles, each foe that attacks you picks you or one of them at random. If it picks a "
        "double, you take no damage and that double is gone.",
        f"After your {GOOD} on a foe, it knows which one is you. Its next attack is on you.",
        "A foe that is [[blinded|Blinded]] always attacks you.",
        "You can't make new doubles while one still stands.",
        f"{p.skill('strike_together')} makes your doubles attack with you, and uses them up.",
    ]


def _real(p: Of) -> list[str]:
    return [
        f"A false attack, such as {p.skill('false_attack')}, does no damage. The foe can't attack you that "
        "turn, and it is fooled.",
        f"Your next {GOOD} on a foe that was fooled once makes it lose {p.more(p['first'])}. If it was "
        f"fooled twice, it loses {p.more(p['second'])}. Then it is no longer fooled.",
        f"A foe that was fooled {p['most']} times can't be fooled again before that.",
        "A foe that is [[blinded|Blinded]] can't be fooled.",
        f"{p.skill('fool_them_all')} fools every foe at once.",
    ]


def _make(use: Use, a: Active) -> list[str]:
    most = use.data.counts["double"].max
    return [
        f"At the end of the turn, {most} {DOUBLES} stand beside you, and no foe knows which one is you. "
        "Attacks this turn still meet you and your block.",
        "You can't use this while you still have a double.",
    ]


def _together(use: Use, a: Active) -> list[str]:
    most = use.data.counts["double"].max
    return [
        f"The foe also loses {use.more(1)} for each of your {DOUBLES}, {use.damage(most)} at most. Then the "
        "doubles are gone.",
    ]


def _asked(state: GameState, foe: Foe, choice: str) -> str | None:
    return PICKS.get(choice)


WORDS = Words(
    paths={"doubles": _doubles, "real_or_false": _real},
    leads={
        "doubles": "Doubles stand beside you, and foes guess which one is you.",
        "real_or_false": "Fool a foe with attacks that aren't there, then hit it for real.",
    },
    both={"illusion": lambda p: "A foe that attacks a double is also fooled once."},
    own={"doubles": _make, "together": _together},
    purpose={
        "doubles": "have two doubles that foes may attack instead of you",
        "together": "make your doubles attack with you",
    },
    without_a_hit=frozenset({"doubles"}),
    says={
        "small_picture": (
            "Make a still picture in the air.",
            "It can be as big as a door. It lasts 10 minutes and makes no sound.",
        ),
        "new_colour": (
            "Make one thing look another colour, or look new.",
            "You have to touch it. It lasts a day.",
        ),
        "spot_a_fake": (
            "Look at a thing and know if it is a fake.",
            "It works on a coin, a paper, a jewel, a painting or anything else that someone could fake.",
        ),
        "show_what_i_saw": (
            "Show other people something you have seen.",
            "They see it as a picture without sound. It shows only what you really saw.",
        ),
        "dress_the_part": (
            "Make your clothes and gear look like someone else's for an hour.",
            "You can look like a watchman, a beggar or a lord. Your face stays your own.",
        ),
        "hide_a_door": (
            "Make a door or a gap look like plain wall.",
            "It lasts a day, or until someone touches it.",
        ),
        "false_trail": (
            "Make your tracks lead another way for a day.",
            "Whoever follows them goes where you want.",
        ),
        "nobody_there": (
            "Look like a part of the place for 10 minutes.",
            "It works for you and up to 3 others, as long as you all stay still.",
        ),
    },
    asked=_asked,
    marks={
        "knows which one is you": ("knows which one is you", "no longer knows which one is you"),
        "fooled": ("has been fooled {n} times", "is no longer fooled"),
        "blocks a false blade": ("waits for a second blade that isn't there", "no longer waits for a blade"),
        "out of reach": ("is out of reach next turn: neither of you can attack the other", "is near again"),
        "guard open": ("has its guard open: you hit harder next turn, and it does less", "has its guard up"),
        "sees you clearly": ("sees you clearly again", "sees only a blur"),
        "false wound": ("sees a wound that isn't there", "no longer sees a wound"),
    },
    written={
        "false_blade": _attack("Attack, and make the foe block at nothing next turn.", _false_blade),
        "false_pit": _attack("Attack, and make the foe jump away or toward you.", _false_pit),
        "shimmer": _block("Block, and make attacks miss for a few turns.", _shimmer),
        "play_dead": _dodge("Take no damage this turn, and hit harder after.", _play_dead),
        "false_arrows": _attack("Attack one foe, and halve the attacks of the others.", _false_arrows),
        "wrong_face": _wrong_face,
        "false_crowd": _block("Block, and scare your foes.", _false_crowd),
        "nothing_is_real": _block("Block, and turn attacks on other foes for a time.", _nothing_is_real),
        "false_attack": _false(
            "Stop a foe's attack, and hit it harder after.",
            lambda row: [f"It is {FOOLED} once more. You can do this {row['most']} times. Then you have to "
                         "hit it before you can fool it again."],
        ),
        "fool_them_all": _false(
            "Stop one foe's attack, and fool every foe.",
            lambda row: [f"Every foe is {FOOLED} once more, {row['most']} times at most. The others can "
                         "still attack you this turn."],
        ),
        "see_and_believe": _attack("Attack, and hurt the foe again in the next turns.", _see_and_believe),
        "hide_among_doubles": _dodge("Take no damage this turn, and leave doubles behind.", _hide_among),
        "bend_the_light": _block("Block, and turn the first attack on another foe.", _bend_the_light),
        "false_fire": _attack("Attack, and stop every other foe's attack.", _false_fire),
    },
)  # fmt: skip
