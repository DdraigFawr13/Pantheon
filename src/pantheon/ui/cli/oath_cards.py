"""The cards for Oaths (D-211 S4, docs/specs/ability-text.md): what a god gives, the rule, and how it rises.

A gift is worded from its kind and `params`. A gift of the story (a sense, a right) has its own line below,
since no rule runs it. Canon's own words stay in `oaths.yaml`, for the narrator.
"""

from __future__ import annotations

from collections.abc import Sequence

from pantheon.engine import oaths
from pantheon.engine.state import GameState
from pantheon.ui.cli.cards import Card, card, chances, count
from pantheon.ui.cli.glossary import blow_hp, hp, share
from pantheon.world.schemas import GameData, Gift, Oath

_RULE = {  # Each Oath's Burden: what the character must or must not do. Assumed wording (D-211).
    "open_hand": "Don't lie on purpose, and don't break a promise.",
    "held_line": "Don't leave someone or something you agreed to protect. Don't give up a place you were "
    "told to defend, unless you are ordered to.",
    "turning_tide": "Don't stay in one place for more than 30 days.",
    "last_rest": "Don't bring the dead back or control them. When someone dies near you, see that they get a "
    "proper burial.",
    "kept_light": "When you have seen a danger that is coming, don't hide it from others.",
    "fair_wager": "Keep every bet you accept. Don't cheat someone who doesn't know they are in a game.",
    "long_hunt": "Don't hunt for fun, and don't put fences around wild places.",
}
_STORY = {  # Gifts that are true in the story, with no roll.
    "lie_sense": "When someone lies to you on purpose, you know it.",
    "sworn_testimony": "In a court, what you swear to counts as proof.",
    "truth_measure": "When someone tells you something, you know how much of it is false.",
    "ironmarch_officer": "The soldiers of the Ironmarch treat you as an officer.",
    "league_passage": "You can travel on any ship of the League.",
    "dead_speech": "You can talk with people who died a short time ago.",
    "grave_speech": "At a grave, you can talk for a short time with the person buried there.",
    "dark_sight": "You can see in the dark.",
    "true_sight": "You can tell when something you see is an illusion.",
    "traders_favour": "Traders offer you better prices and rare goods.",
    "tracker": "You can follow the trail of anyone or anything.",
}
_CHECK = {
    "search": "to search for something hidden",
    "wilds": "to track, find food or read signs in the wild",
}


def gift_line(state: GameState, data: GameData, gift: Gift) -> str:
    """One gift, as the rules give it."""
    p = gift.params
    match gift.kind:
        case "item":
            return _boon(state, data, gift)
        case "regen":
            return (
                f"At the end of each [[turn|turn]] in a fight, you heal {hp(state, int(p['percent']))} HP, "
                "unless you are at [[zero_hp|0 HP]]."
            )
        case "harvest":
            return _harvest(state, gift)
        case "mend_boost":
            return "Your skills that heal you heal twice as much."
        case "check_bonus":
            return (
                f"When you roll {_CHECK[str(p['flag'])]}, you get {chances(int(p['amount']))}. If one of "
                "your moves needs two such rolls, only one of them gets it."
            )
        case "intent_sight":
            return (
                f"Once in each fight, you can choose a foe and see its next {p['intents']} moves, after "
                "the one it already shows."
            )
        case "reroll":
            often = {1: "Once", 2: "Twice"}[int(p["count"])]
            return (
                f"{often} a day, when a [[roll|roll]] outside a fight is a Failure, you can roll again. "
                "The new result counts."
            )
        case "first_strike":
            return (
                "Once a day, when you fight something you tracked down, your first [[attack|attack]] that is "
                "a Triumph or a Success takes twice as many [[hits|hits]] from the foe."
            )
        case "companion":
            return "In the story, you can meet a beast that becomes your [[companion|companion]]."
        case "skill_line" | "class_option":
            what = "New skills" if gift.kind == "skill_line" else "A new class"
            return f"{what} from your god. This is not in the game yet, so for now you get nothing here."
    return _STORY[gift.id]


def _boon(state: GameState, data: GameData, gift: Gift) -> str:
    """Kaul's forged boon at its bonus now, or both choices before one is made. A later level's gift only
    makes it grow, so that has no line of its own (`gift_lines`)."""
    blade, shield = (data.item_of(str(gift.params[k])) for k in ("weapon", "shield"))
    assert blade is not None and shield is not None
    now = {i.id: oaths.boon_growth(state, data, i.id) for i in (blade, shield)}
    as_blade = (
        f"{blade.name}, a weapon: your [[attack|attacks]] get {chances(blade.attack_bonus + now[blade.id])}"
    )
    less = blow_hp(state, data, shield.block_percent + now[shield.id])
    as_shield = f"{shield.name}: each attack on you does about {less} HP less damage"
    if state.boon_choice in oaths.BOON_CHOICES and "held_line" in state.oaths:
        return (
            f"You have {as_blade if state.boon_choice == 'weapon' else as_shield}. You can't lose or sell it."
        )
    return f"You choose one. {as_blade}. Or {as_shield}."


def _harvest(state: GameState, gift: Gift) -> str:
    percent = int(gift.params["percent"])
    also = (
        f" and get back {share(state.max_mana, percent)} [[mana|mana]] and "
        f"{share(state.max_stamina, percent)} [[stamina|stamina]]"
        if gift.params.get("restores_pools")
        else ""
    )
    return f"Each time your attack takes a foe to 0 [[hits|hits]], you heal {hp(state, percent)} HP{also}."


def gift_lines(state: GameState, data: GameData, gifts: Sequence[Gift]) -> list[str]:
    """The gifts that count now: a later one of the same kind takes the place of the earlier (`strongest`)."""
    replaced = ("harvest", "intent_sight", "reroll")
    kept = [
        g
        for n, g in enumerate(gifts)
        if not (g.kind in replaced and any(x.kind == g.kind for x in gifts[n + 1 :]))
        and not (g.kind == "item" and "weapon" not in g.params)
    ]
    return [gift_line(state, data, g) for g in kept]


def _broken(data: GameData, god: str) -> str:
    terms = data.rewards.oath
    return (
        f"You lose what {god} gives you, and your [[standing|Standing]] with {god} goes down by "
        f"{terms.breach_standing}. To get it back, do the task that {god} gives you within "
        f"{terms.atonement_days} days. If you are too late, {god} may give you a new task."
    )


def oath_card(state: GameState, data: GameData, oath: Oath, facts: Sequence[tuple[str, str]] = ()) -> Card:
    """An Oath with the gifts of the level reached; one not sworn shows what swearing gives, and nothing of
    the later levels (owner, Oath S2 form)."""
    god, sworn = oaths.god_of(data, oath.god).name, oath.id in state.oaths
    gifts = oaths.reached_gifts(state, data, oath) if sworn else list(oath.gifts.sworn)
    return card(
        f"A promise to {god}.",
        gift_lines(state, data, gifts),
        facts=[("Your rule", _RULE[oath.id]), ("If you break it", _broken(data, god)), *facts],
    )


def offer_line(state: GameState, data: GameData, oath: Oath) -> str:
    """Under the offer: what happens later, and when the god takes the offer back."""
    if state.main_oath is None:
        return "This will be your main Oath. Later your god can raise it twice, and each time gives you more."
    return "This will be your second Oath. Only your first one can be raised later."


def refusal_line(data: GameData, god: str) -> str:
    days = data.rewards.oath.refusal_days
    return (
        f"You lose nothing. {god} can offer again after {count(days, 'day')} or more, when someone sees "
        f"you do something {god} wants."
    )


def none_yet(data: GameData) -> str:
    """The Journal's line while the character has no Oath."""
    return (
        "You have no Oath yet. A god offers you one when your Standing with that god is "
        f"{data.rewards.oath.notice_standing} or more and someone sees you do something the god wants."
    )
