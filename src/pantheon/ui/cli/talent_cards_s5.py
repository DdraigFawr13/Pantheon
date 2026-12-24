"""The cards of the Talents of MF7.S5 (D-216, `engine/adapted_talents.py`). See `talent_cards.py`."""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import adapted_talents
from pantheon.ui.cli.cards import MOVE_COST, Card, card, chances, count
from pantheon.ui.cli.glossary import hp
from pantheon.ui.cli.talent_cards import LIMIT, Held
from pantheon.ui.cli.talent_cards_more import _every

_WITH = "You choose this together with your normal move for the turn, so it costs no move."
_NO_ROLL = "It always works. You don't [[roll|roll]] for it."


def _half_right(t: Held) -> Card:
    return card(
        "When you fail to find something out, you still learn two things, and one of them is false.",
        [
            "This happens by itself when you roll a [[roll|Failure]] to notice, remember or find something "
            "out, or to ask around, outside a fight.",
            "You are told two things. One is true and one is false.",
            "You are not told which is which.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _win_room(t: Held) -> Card:
    return card(
        "Persuade one person, and everyone who was listening agrees too.",
        [
            "Say that you use it when you try to persuade someone in front of other people you have met.",
            "If you roll a [[roll|Triumph or a Success]], everyone you know who was listening takes it the "
            "same way: they agree to what you asked.",
            "If that person now likes you more, each of the others does too, unless they already like you "
            "as much as talking can do, or you won them over once today.",
            "If you roll anything else, it does nothing, and you can still use it today.",
        ],
        facts=[_every(t), ("Can't use", "In a fight.")],
    )


def _knows_someone(t: Held) -> Card:
    return card(
        "In any town, you know someone who does one thing for you.",
        [
            "Say who they are and how you met. If you have not met them in the game before, they are now a "
            "real person there, and they are friendly to you.",
            "They do one of three things: get you a meeting with someone, tell you one piece of news, or "
            "give you one place to hide.",
            _NO_ROLL,
            "The news is true.",
        ],
        facts=[_every(t), ("When", "You are in a town."), ("Can't use", "In a fight.")],
    )


def _battle_medic(t: Held) -> Card:
    share = int(t.p["percent"])
    return card(
        f"{t.often()}, heal yourself or your companion.",
        [
            f"You heal {hp(t.state, share)}, or your [[companion|companion]] gets back 1 [[hits|hit]] or "
            f"more: {share} % of theirs, rounded up.",
            _NO_ROLL,
            "The foes can still attack you this turn.",
        ],
        facts=[
            ("Cost", "No [[mana|mana]] and no [[stamina|stamina]]."),
            ("When", MOVE_COST),
            t.limit(),
        ],
    )


def _cutting_words(t: Held) -> Card:
    return card(
        f"{t.often()}, insult a foe so that it attacks you next turn.",
        [
            _WITH + " It works with any move but running away or trying to get a foe to give in.",
            "Choose one foe that can understand you. An animal can't.",
            "On the next [[turn|turn]], that foe can't [[block|block]]. It attacks you, and not your "
            "[[companion|companion]].",
            "What it does this turn stays the same.",
            _NO_ROLL,
        ],
        facts=[t.limit()],
    )


def _second_target(t: Held) -> Card:
    return card(
        f"{t.often()}, an attack skill that fails takes 1 hit from another foe.",
        [
            "This happens by itself when you roll a [[roll|Failure]] with an [[attack_skill|attack skill]].",
            "Another foe loses 1 [[hits|hit]]. The game picks one that isn't [[block|blocking]].",
            "The foe you attacked still loses nothing, and the foes can still attack you.",
            "If no other foe can lose a hit, it isn't used up.",
        ],
        facts=[t.limit()],
    )


def _push_luck(t: Held) -> Card:
    n = int(t.p["one_in"])
    return card(
        "Use a skill again without waiting for it, at a risk.",
        [
            "Some skills make you [[wait|wait]] a few turns before you can use them again. With this Talent "
            "you can use one of those at once.",
            "You pay its cost and [[roll|roll]] for it as usual.",
            f"Each time, 1 time in {n}, the skill burns out: this use still works, but then you can't use "
            "it again until your next [[full_rest|full rest]].",
        ],
        facts=[(LIMIT, "None. You can do it every turn, until the skill burns out.")],
    )


def _know_outcome(t: Held) -> Card:
    return card(
        f"{t.often()}, see how good your next roll is before you choose your move.",
        [
            "Look before you choose. It costs no move.",
            "You are told what your next [[roll|roll]] is good enough for, such as an easy move only, or "
            "even a hard one.",
            "Then choose any move. The next move that rolls uses that roll. A move that doesn't roll keeps "
            "it for later in the same fight.",
            "If you don't use it, it is gone when the fight ends.",
        ],
        facts=[t.limit()],
    )


def _make_weakness(t: Held) -> Card:
    return card(
        f"{t.often()}, make one foe weak to one of your affinities.",
        [
            _WITH + " It works with any move but running away or trying to get a foe to give in.",
            "Choose a foe and one of your [[affinity|affinities]].",
            "For the rest of the fight, that foe is [[weakness|weak to]] it: each of your attack skills of "
            "that affinity that takes [[hits|hits]] from the foe takes 1 more.",
            "It counts at once, for the move you make this turn.",
            _NO_ROLL,
        ],
        facts=[t.limit()],
    )


def _distrust_magic(t: Held) -> Card:
    part = {2: "half", 3: "a third"}.get(int(t.p["part"]), f"1 part in {t.p['part']}")
    return card(
        f"Magic attacks do {part} less damage to you, and healing skills heal you {part} less.",
        [
            f"A foe that belongs to an [[affinity|affinity]], such as a fire creature, does {part} less "
            "damage to you with every [[attack|attack]].",
            f"A [[skill|skill]] that heals you gives back {part} less HP. This counts for your own skills "
            "and for your [[companion|companion]]'s.",
            "Potions, food and rest heal you as usual.",
            "Attacks that take HP from a foe and give it to you also heal you as usual.",
        ],
    )


def _useful_curse(t: Held) -> Card:
    turns = count(int(t.p["turns"]), "[[turn|turn]]")
    return card(
        "Choose one of three flaws. You keep it for good, with what is good about it.",
        [
            f"Limp: your rolls to [[get_away|run away]] get {chances(-int(t.p['flee']))}. In return, the "
            "ground can never make you fall or hold you, such as ice, mud or a trap.",
            "Pale eyes: you can't read in daylight. In return, nothing can hide from you in the dark.",
            "Loud blood: you can't sneak, and you can't make a [[surprise|surprise attack]]. In return, "
            f"every fight starts with all foes [[frightened|frightened]] for {turns}.",
            "Choose it after you take this Talent, when you are not in a fight. You can't change it later.",
        ],
    )


def _small_companion(t: Held) -> Card:
    skill = adapted_talents.animal_skill(t.state, t.data)
    mine = next((s.name for s in t.data.skills if s.id == skill), None)
    return card(
        "A small animal travels with you. It runs errands, and it can use one of your skills.",
        [
            "Once a day it carries one message, or goes to look at one place. Nobody sees it, and it "
            "always comes back safe.",
            "It holds one of your [[rarity|Common]] fight skills. You choose which, when you are not in a "
            "fight, and you can change it later." + (f" Now it holds {mine}." if mine else ""),
            f"{t.often()}, it uses that skill for you. {_WITH}",
            "Its skill always works like a [[roll|Success]], and it costs you nothing. An attack only takes "
            "[[hits|hits]] from a foe. It does nothing else to it.",
            "Foes don't attack the animal, and it doesn't take the place of a [[companion|companion]].",
        ],
        facts=[t.limit()],
    )


S5: dict[str, Callable[[Held], Card]] = {
    "half_right": _half_right,
    "win_room": _win_room,
    "knows_someone": _knows_someone,
    "battle_medic": _battle_medic,
    "cutting_words": _cutting_words,
    "second_target": _second_target,
    "push_luck": _push_luck,
    "know_outcome": _know_outcome,
    "make_weakness": _make_weakness,
    "distrust_magic": _distrust_magic,
    "useful_curse": _useful_curse,
    "small_companion": _small_companion,
}
