"""The words of MF7.S3's twelve plays (D-216, `engine/own/adapted_s3.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pantheon.engine.own.adapted_s3 import DISARMED, HostATeacher
from pantheon.ui.cli.cards import MOVE_COST, chances, count, listed
from pantheon.ui.cli.own_cards.base import Hand, Params

if TYPE_CHECKING:
    from pantheon.ui.cli.skill_cards import Use

NO_ROLL = "It always works. You don't roll for it."
OUTSIDE = "Outside a fight."


def _hits(n: int) -> str:
    return count(n, "[[hits|hit]]", "[[hits|hits]]")


def _turns(n: int) -> str:
    return f"{n} turns (this turn and the next {n - 1})"


def _mark(use: Use, p: Params) -> list[str]:
    return [
        f"The foe glows for the next {p['turns']} turns. While it glows, your attacks on it get "
        f"{chances(p['bonus'])}, and it can't hide.",
    ]


def _unseen(use: Use, p: Params) -> list[str]:
    return [
        f"The foe you choose can't see you for {_turns(p['turns'])}. While it can't see you, it can't attack "
        "you.",
        f"If you attack that foe in this time, it loses {p['hits']} more [[hits|hit]] on a Triumph or a "
        "Success. After that attack it can see you again, even if you rolled a Failure.",
        f"{NO_ROLL} You stay in the fight.",
    ]


def _no_harm(use: Use, p: Params) -> list[str]:
    return [
        f"From this turn on, each attack on you misses 1 time in {p['chance']}, at random.",
        f"From this turn on, your rolls to [[calm|get a foe to give in]] get {chances(p['settle'])}.",
        "Both end when you make a foe lose a hit, with an attack or with a [[condition|condition]] such as "
        "Burning. Getting a foe to give in doesn't end them, and your [[companion|companion's]] attacks "
        "don't either.",
    ]


def _mercy(use: Use, p: Params) -> list[str]:
    return [
        f"You can only use this on a foe with {_hits(p['left'])} left.",
        f"That foe is out of the fight, even if it is [[blocking|blocking]]. {NO_ROLL}",
        f"You heal {use.hp(p['heals'])} HP.",
    ]


def _thought(use: Use, p: Params) -> list[str]:
    return [
        f"The foe you choose is [[{DISARMED}|{DISARMED.capitalize()}]] this turn: something loose is pulled "
        "out of its hands or thrown at it.",
    ]


def _march(use: Use, p: Params) -> list[str]:
    return [
        "You make a second move this turn, before the foes attack.",
        "If that second move is to [[get_away|run away]], it always works, with no roll.",
        "You don't roll for this skill. You stay in the fight unless you run away.",
    ]


def _finish(use: Use, p: Params) -> list[str]:
    return [
        "The next time you roll a Failure in this fight, you roll again, and the new result counts.",
        "This needs one of three things at that moment: a Song skill of yours that is still working, a "
        "[[count_note|note]] that you are holding, or at least 1 [[count_verse|verse]]. Without one, the "
        "Failure stands, and this waits for your next one.",
        "After the move you rolled again for, the Song skill ends. If you had none, the note ends. If you had "
        "neither, you lose all your verses.",
    ]


def _luck(use: Use, p: Params) -> list[str]:
    return [
        f"Your next {p['rolls']} rolls in this fight are each rolled twice, and the better result counts. "
        "The roll for this block isn't one of them.",
    ]


def _boil(use: Use, p: Params) -> list[str]:
    turns = _turns(p["turns"])
    return [
        "You can only use this on a foe that is [[bleeding|Bleeding]].",
        f"For {turns}, the foe loses {_hits(p['hits'])} at the end of each turn in which it attacks.",
        f"In the same turns, its attacks do {p['more']} % more damage to you.",
        "The skill takes no hits by itself, and it doesn't stop the foe from attacking this turn.",
    ]


def _room(use: Use, p: Params) -> list[str]:
    return [
        f"A small room opens, for up to {p['people']} people. Nobody outside can see it or find it.",
        "Nothing can interrupt a short rest or a [[full_rest|full rest]] in it.",
        "It closes at dawn. If dawn is less than half a day away, it stays open until the dawn after that.",
        NO_ROLL,
    ]


def _helper(use: Use, p: Params) -> list[str]:
    return [
        f"A small spirit stays with you for {p['hours']} hours. It fetches and carries things, and opens "
        "doors that are not locked. It can't fight.",
        "It keeps watch while you sleep, so nobody can surprise you.",
        "Once in each fight, it hands you an item. Using that item doesn't use your move for the "
        "[[turn|turn]].",
        f"You can have one spirit at a time. {NO_ROLL}",
    ]


def _teacher(use: Use, p: Params) -> list[str]:
    kinds = listed([f"{kind.capitalize()} (a {who})" for who, kind in HostATeacher.EXPERTS.items()], "or")
    return [
        "A dead expert sits with you until your next [[full_rest|full rest]]. You choose what it knows: "
        f"{kinds}.",
        f"Until then, your rolls of that kind get {chances(p['bonus'])}.",
        "Make at least one roll of that kind before you rest. If you don't, that expert won't come again for "
        f"{p['away']} days.",
        f"You can have one expert at a time. {NO_ROLL}",
    ]


_ALL_OR_NOTHING = dict.fromkeys(("triumph", "success"), "All of it") | dict.fromkeys(
    ("success_at_cost", "failure"), "Nothing happens"
)

HANDS = {  # By effect id.
    "own_mf7_mark_with_light": Hand("Attack one foe, and make your next attacks on it surer.", _mark),
    "own_mf7_unseen_by_one": Hand(
        "Stop one foe from attacking you, and make your next attack on it stronger.", _unseen,
        when=f"{MOVE_COST} The other foes still attack you.",
    ),
    "own_mf7_do_no_harm": Hand("Block, and make attacks miss you until you hurt a foe.", _no_harm),
    "own_mf7_final_mercy": Hand(
        "Finish a foe that has 1 hit left, and heal.", _mercy,
        when=f"{MOVE_COST} The other foes still attack you.",
    ),
    "own_mf7_move_by_thought": Hand(
        "Block, and weaken one foe's attack this turn.", _thought,
        also="Outside a fight, you can move one thing that you can see without touching it. It can weigh as "
        "much as a chair. You don't roll for this.",
    ),
    "own_mf7_marching_song": Hand(
        "Make a second move, or run away for certain.", _march, when="In a fight.",
        also="Outside a fight, once a day, for the rest of that day: you and your companion walk twice as "
        "fast, and walking doesn't make you tired. You don't roll for this.",
    ),
    "own_mf7_big_finish": Hand("Block, and get a second try at a later roll.", _finish),
    "own_mf7_lend_luck": Hand("Block, and make your next rolls better.", _luck),
    "own_mf7_boil_the_blood": Hand(
        "Make a Bleeding foe lose hits when it attacks.", _boil,
        when=f"{MOVE_COST} The foes still attack you.",
        rolls=("Your [[roll|roll]] decides if this happens:", _ALL_OR_NOTHING),
    ),
    "own_mf7_hidden_room": Hand(
        "Open a hidden room where you can rest safely.", _room,
        when="Outside a fight, but not in a [[rift|rift]].",
    ),
    "own_mf7_spirit_helper": Hand("Call a small spirit that helps you for a day.", _helper, when=OUTSIDE),
    "own_mf7_host_a_teacher": Hand(
        "Get better at one kind of roll until your next full rest.", _teacher, when=OUTSIDE
    ),
}  # fmt: skip
