"""The cards of the 18 Talents of MF18.S3c (D-257, `engine/new_talents.py`, `talents_on_talents.py`). See
`talent_cards.py`."""

from __future__ import annotations

from collections.abc import Callable

from pantheon.engine import new_talents
from pantheon.ui.cli.cards import Card, card
from pantheon.ui.cli.talent_cards import LIMIT, Held

_ITSELF = "This happens by itself."
_TOP = "It goes on top of your move: you still make your normal move this turn."
_WAIT = "Some skills make you [[wait|wait]] a few turns before you can use them again."


def _pay_double(t: Held) -> Card:
    return card(
        "Pay for a skill twice, and get a second try at the roll.",
        [
            "Say that you use it with an attack, a spell or an escape that uses a skill with a price.",
            "You pay the price two times. The game [[roll|rolls]] twice and keeps the better result.",
            "You can't use it with a move that needs no roll, or one that is rolled twice already.",
        ],
        facts=[t.limit()],
    )


def _all_mana(t: Held) -> Card:
    return card(
        "Put all your mana into one skill that can't fail.",
        [
            "Say that you use it with a skill. The skill is a [[roll|Success]], and you don't roll for it.",
            "It uses up all the [[mana|mana]] you have left, in place of the skill's own price.",
            f"You need at least {int(t.p['percent'])} % of your full mana.",
        ],
        facts=[t.limit()],
    )


def _keep_guarding(t: Held) -> Card:
    return card(
        "Pay for a skill that protects you again, and it protects you for a second turn.",
        [
            "First use a skill that protects you, and roll a [[roll|Triumph or a Success]].",
            "On the next turn, say that you use this with any move. You pay that skill's price again.",
            "It stops as much of each attack as it did before, while you attack or do something else.",
            "If you protect yourself in another way as well, both count.",
        ],
        facts=[t.limit()],
    )


def _skip_wait(t: Held) -> Card:
    return card(
        "Use a skill again without waiting for it, for twice the price.",
        [
            _WAIT,
            "Say that you use this with such a skill. You can use it at once, and it costs twice its price.",
            "You [[roll|roll]] for it as usual, and then you wait for it again.",
        ],
        facts=[t.limit()],
    )


def _reclaim_power(t: Held) -> Card:
    return card(
        "Beat a foe with a skill, and the skill was free.",
        [
            f"{_ITSELF} When your skill brings a foe to 0 HP, you get back the [[mana|mana]] or "
            "[[stamina|stamina]] you paid for it.",
            "It counts for any foe the skill beats, not only the one you aimed at.",
            "A foe that burning or your [[companion|companion]] beats doesn't count.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _mix_magic(t: Held) -> Card:
    return card(
        "Use a different affinity each time, and pay half.",
        [
            f"{_ITSELF} In a fight, a skill costs half its price if its [[affinity|affinity]] differs from "
            "that of the last skill you used in this fight.",
            "A skill made from two affinities must share none with the last skill.",
            "A skill with no affinity pays its full price, and the skill before it still counts.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _mana_from_pain(t: Held) -> Card:
    return card(
        "Get mana when a foe hurts you.",
        [
            f"{_ITSELF} When a foe's attack takes HP from you, you get back half as much [[mana|mana]].",
            "You never have more than your full mana.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _magic_weapon(t: Held) -> Card:
    at = new_talents.weapon_of(t.state, t.data)
    now = [f"Now your plain attacks are {t.data.affinities.label(at)}."] if at is not None else []
    return card(
        "Your plain attacks carry your strongest affinity.",
        [
            f"{_ITSELF} An attack with no skill counts as your strongest [[affinity|affinity]]. It does more "
            "to a foe that is weak to it, and less to a foe that resists it.",
            "On a [[roll|Triumph or a Success]] it also leaves that affinity's mark on the foe.",
            *now,
        ],
        facts=[(LIMIT, "None.")],
    )


def _one_for_all(t: Held) -> Card:
    return card(
        "Mark one foe, and every other foe gets the mark too.",
        [
            f"{_ITSELF} The first time in a fight that you put a mark on a foe while others are there, each "
            "of the others gets the same mark for as many turns.",
            "A mark is anything you put on a foe that you see beside its name, such as burning.",
            "A foe that has the mark already for as long doesn't get it twice.",
        ],
        facts=[t.limit()],
    )


def _parting_sting(t: Held) -> Card:
    share = int(t.p["percent"])
    return card(
        "A mark hurts the foe when it runs out.",
        [
            f"{_ITSELF} When a mark on a foe runs out, that foe takes {share} % of the damage of a plain "
            "attack.",
            "A mark is anything you put on a foe that you see beside its name, such as burning.",
            "If two marks run out on one foe in the same turn, it takes the damage once.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _set_up_first(t: Held) -> Card:
    return card(
        "Use a skill that does no damage first, and still make your move.",
        [
            "On the first turn of a fight, say that you use it with a skill that protects you, holds "
            "a foe, heals, hides or finds.",
            "You pay for that skill and [[roll|roll]] for it as usual.",
            _TOP,
            "What a skill that protects you stops counts for the whole turn.",
        ],
        facts=[t.limit(), ("When", "The first turn of a fight.")],
    )


def _learn_blow(t: Held) -> Card:
    return card(
        "A heavy attack hurts you only once.",
        [
            f"{_ITSELF} When a foe's heavy attack hurts you, you learn how it moves.",
            "The next heavy attack of that foe misses you.",
            "It can still hit your [[companion|companion]], and then it isn't used up.",
        ],
        facts=[(LIMIT, "Once for each foe.")],
    )


def _follow_trick(t: Held) -> Card:
    return card(
        "Trick a foe, and your next attack on it can't fail.",
        [
            f"{_ITSELF} When a trick works on a foe, your next attack on that foe is a [[roll|Success]], and "
            "you don't roll for it.",
            "A trick is a clever idea with the place, a thing or a skill.",
            "It also counts when another feat, or your Talent, tricks the foe, as Party Tricks, Cutting "
            "Words and Second Thoughts do.",
        ],
        facts=[(LIMIT, "None.")],
    )


def _talk_fight(t: Held) -> Card:
    return card(
        "Try to talk a foe into giving up, and still make your move.",
        [
            "Say that you use it, which foe you talk to and what you say.",
            "You [[roll|roll]] as usual when you talk to a foe in a fight.",
            _TOP,
        ],
        facts=[t.limit()],
    )


def _quick_drink(t: Held) -> Card:
    return card(
        "Use a tonic or a tool, and still make your move.",
        ["Say that you use it, and what you take from your bag.", _TOP],
        facts=[t.limit()],
    )


def _talent_and_spell(t: Held) -> Card:
    return card(
        "Call on another feat or your Talent, and your skill is free.",
        [
            f"{_ITSELF} When you call on another feat, or on your Talent, the skill you use on that "
            "turn costs nothing.",
            "It works the first time you do both on one turn.",
            "It does nothing for All My Mana, or for a spell you kept ready.",
        ],
        facts=[t.limit()],
    )


def _save_talent(t: Held) -> Card:
    return card(
        "Save a feat or your Talent, and use it twice in the next fight.",
        [
            f"{_ITSELF} It counts for each of your feats, and for your Talent, if you can call on it "
            "once in a fight.",
            "If you win a fight and didn't call on it, you may call on it two times in the next fight.",
            "If you saved more than one, only one of them works twice: the first you use a second time.",
        ],
        facts=[(LIMIT, "The next fight only.")],
    )


def _borrowed_talent(t: Held) -> Card:
    return card(
        "Try a feat or Talent you turned down, for one day.",
        [
            "After each full rest, choose a feat or Talent you were offered and didn't take.",
            "It works like your own until your next full rest.",
            "You can't choose the same one two times in a row.",
            "You can't borrow a Legendary Talent, or one with a choice that is for good.",
        ],
        facts=[(LIMIT, "One choice after each full rest."), ("Can't use", "In a fight, you can't choose.")],
    )


S3C: dict[str, Callable[[Held], Card]] = {
    "pay_double": _pay_double,
    "all_mana": _all_mana,
    "keep_guarding": _keep_guarding,
    "skip_wait": _skip_wait,
    "reclaim_power": _reclaim_power,
    "mix_magic": _mix_magic,
    "mana_from_pain": _mana_from_pain,
    "magic_weapon": _magic_weapon,
    "one_for_all": _one_for_all,
    "parting_sting": _parting_sting,
    "set_up_first": _set_up_first,
    "learn_blow": _learn_blow,
    "follow_trick": _follow_trick,
    "talk_fight": _talk_fight,
    "quick_drink": _quick_drink,
    "talent_and_spell": _talent_and_spell,
    "save_talent": _save_talent,
    "borrowed_talent": _borrowed_talent,
}
