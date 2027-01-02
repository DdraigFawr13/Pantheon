"""The cards for items and titles, and the words for conditions and Injuries (D-211 S4).

The writing standard is in docs/specs/ability-text.md. Every number is read from the engine's data and state
(GAME-02); a new item or title needs no text here unless it helps a kind of check that has no words yet.
"""

from __future__ import annotations

from pantheon.engine import equipment, gear, professions
from pantheon.engine.state import GameState, Injury
from pantheon.ui.cli import improve_words, weapon_cards
from pantheon.ui.cli.cards import Card, adds, card, count, listed
from pantheon.ui.cli.glossary import blow_hp, hp, share
from pantheon.ui.cli.sheet_cards import CHECK_WHEN
from pantheon.world.schemas import Condition, GameData, Item, Title

_COINS = ("large gold", "gold", "large silver", "silver", "large copper", "copper")  # Each is 10 of the next.
CHARM_HELPS = {  # What a charm for each kind of check is for.
    "athletics": "climb, swim, run and keep your balance",
    "stealth": "hide and sneak",
    "perception": "search and notice things",
    "survival": "track, find food and get by in the wild",
    "lore": "know about history, gods and law",
    "streetwise": "deal with a city's streets, thieves and rumours",
    "ritual": "do rituals and deal with shrines, magic barriers and the dead",
    "persuasion": "bargain, lie and get people to agree",
    "craft": "make and repair things",
    "medicine": "treat wounds, poison and sickness",
}


def coins(copper: int) -> str:
    """An amount of money in whole words, largest coin first."""
    parts = []
    for place, name in enumerate(_COINS):
        n, copper = divmod(copper, 10 ** (len(_COINS) - 1 - place))
        if n:
            parts.append(f"{n} {name}")
    return listed(parts) if parts else "0 copper"


def when(check: str) -> str:
    """The kind of check in the middle of a sentence: "when you hide, sneak or ..."."""
    return CHECK_WHEN[check][0].lower() + CHECK_WHEN[check][1:]


def item_card(state: GameState, data: GameData, item: Item) -> Card:
    """One item: what it does for this character, how it is used, and what it is worth."""
    lead, does = {
        "weapon": _weapon,
        "armour": _armour,
        "charm": _charm,
        "consumable": _consumable,
        "material": _material,
        "gear": _gear,
    }[item.kind](state, data, item)
    does += _beside(state, data, item)
    if item.equippable:
        does.append(f"You can use one {_SLOT[item.kind]} at a time, and you can't change it during a fight.")
    if item.oath_item:
        does.append("It belongs to your Oath. You can't sell it or give it away.")
    worth = [("Worth", _priced(coins(item.value_cp)))] if item.value_cp else []
    made = card(lead, does, facts=worth)
    past = weapon_cards.history(state, data, item)
    return made if past is None else {**made, "past": past}


def _beside(state: GameState, data: GameData, item: Item) -> list[str]:
    """What the weapon or armour in use does, on the card of another one (D-230)."""
    in_use = state.equipped.get(item.kind)
    if item.kind == "weapon" and state.conjured:
        from pantheon.engine import weapon_magic

        held = weapon_magic.describe(state, data)
        return [f"In hand now: {held}. If you equip this, that weapon is gone, and its edge with it."]
    if item.kind == "weapon" and state.other_hand and in_use != item.id:
        return ["If you equip this, the shield you conjured is gone."]
    if item.kind not in ("weapon", "armour") or in_use == item.id:
        return []
    worn = data.item_of(in_use or "")
    if worn is None:
        return ["You use no weapon now." if item.kind == "weapon" else "You wear no armour now."]
    does = gear.gives(state, data, worn)
    name = gear.called(state, worn)
    if item.kind == "weapon":
        return [
            f"The one you use now, {name}, gives {adds(does['chance'])} to hit and {does['damage']} damage."
        ]
    return [f"What you wear now, {name}, takes about {does['less_hp']} HP off."]


_SLOT = {"weapon": "weapon", "armour": "piece of armour", "charm": "charm"}


def _priced(words: str) -> str:
    """The amount with its last coin marked, where the popup says what a coin is worth."""
    head, _, last = words.rpartition(" ")
    return f"{head} [[copper|{last}]]"


def _weapon(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    does = gear.gives(state, data, item)
    more = f"Each one that hits takes {does['damage']} more [[hits|HP]] from the foe."
    return (
        "A weapon. Your attacks succeed more often and do more damage.",
        [f"While you use it, each of your [[attack|attacks]] gets {adds(does['chance'])} to hit. {more}"],
    )


def _armour(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    less = blow_hp(state, data, gear.number(state, data, item))
    return (
        (
            f"Armour. Reduces a blow by up to about {less} HP."
            if equipment.bonus(data, item, equipment.copy_at(state, item.id))
            else f"Armour. Each attack on you does about {less} HP less damage."
        ),
        ["This works for as long as you wear it. You don't need to [[block|block]]."],
    )


def _charm(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    assert item.check is not None  # The schema checks that a charm names one.
    total = item.check_bonus + equipment.bonus(data, item, equipment.copy_at(state, item.id))
    does = [f"While you wear it, you get {adds(total)} {when(item.check)}."]
    if item.keepsake:
        does.append("It works only outside fights.")
    return f"A charm. It helps you {CHARM_HELPS[item.check]}.", does


def _consumable(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    gives = []
    if item.heal_percent:
        gives.append(f"heals {hp(state, item.heal_percent)} HP")
    pools = [
        f"{share(most, percent)} {pool}"
        for pool, percent, most in (
            ("mana", item.mana_percent, state.max_mana),
            ("stamina", item.stamina_percent, state.max_stamina),
        )
        if percent
    ]
    if pools:
        gives.append(f"gives you back {listed(pools)}")
    needed = [
        words
        for words, percent in (
            ("HP", item.heal_percent),
            ("[[mana|mana]]", item.mana_percent),
            ("[[stamina|stamina]]", item.stamina_percent),
        )
        if percent
    ]
    return (
        f"Use it once. It {listed(gives)}.",
        [
            "It works at once, and then it is gone.",
            "In a fight, using it is your move for the [[turn|turn]].",
            f"You can't use it while your {listed(needed)} {'is' if len(needed) == 1 else 'are'} full.",
        ],
    )


def _material(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    terms = data.crafts.improve
    if terms is not None and item.id == terms.part:
        return _rare_part(state, data)
    if terms is not None and item.id in (terms.salvage, *terms.counts_as_salvage):
        return _salvage(state, data, item)
    makes: dict[str, list[str]] = {}
    for recipe in data.crafts.recipes:
        output = data.item_of(recipe.output)
        if item.id in recipe.inputs and output is not None:
            names = makes.setdefault(recipe.profession, [])
            if output.name.lower() not in names:
                names.append(output.name.lower())
    if not makes:
        paid = coins(item.value_cp // 2)
        return "A material to sell.", [f"No recipe needs it. In a town, a trader gives you {paid} for it."]
    sold = item.id in data.crafts.town_materials
    return (
        "A material for making things.",
        [
            *(
                f"With the profession {job.capitalize()}, you can use it to make {listed(names, 'or')}."
                for job, names in sorted(makes.items())
            ),
            "When you make something in a town with a job board, you buy what you lack of it there."
            if sold
            else "Towns don't sell it.",
        ],
    )


def _rare_part(state: GameState, data: GameData) -> tuple[str, list[str]]:
    lead = "A rare part from a great deed. It makes one piece of your gear better."
    who = listed(improve_words.trades(data), "or")
    if not gear.works(state, data):
        return lead, [f"Only a {who} can use it."]
    if not (now := improve_words.now(state, data)):
        return lead, [f"Your gear is as good as it gets at Tier {max(1, state.tier)}. Keep it for later."]
    does = [f"With it you can {now}. To do it, say so in the story."]
    return lead, [
        *does,
        *improve_words.needs(state, data),
        "A piece you improve keeps its name. Towns don't sell rare parts.",
    ]


def _salvage(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    terms = data.crafts.improve
    assert terms is not None  # `_material` checked it.
    have = f"You have {professions.salvage_held(state, data)} salvage in all."
    by_tier = listed([f"{n} for Tier {tier} gear" for tier, n in sorted(terms.salvage_by_tier.items())])
    uses = [
        f"With a rare part, a {listed(improve_words.trades(data), 'or')} uses it to improve gear: {by_tier}.",
        f"{listed(improve_words.makers(data), 'or').capitalize()}: add {terms.fine_salvage} to a tonic, "
        "draught or meal, and a [[roll|Success]] makes the [[fine|fine]] one.",
    ]
    if item.id != terms.salvage:
        paid = coins(item.value_cp // 2)
        sells = f"In a town, a trader gives you {paid} for it."
        return "A material. It counts as 1 salvage.", [*uses, have, sells]
    sold = "When you make something in a town with a job board, you buy what you lack of it there."
    return "Useful pieces of beaten foes: hide, shell, bone or metal.", [*uses, have, sold]


def _gear(state: GameState, data: GameData, item: Item) -> tuple[str, list[str]]:
    return (
        "A thing you can use in the story.",
        ["It gives no bonus to your rolls. To use it, say what you do with it."],
    )


# Titles -----------------------------------------------------------------------------------------------------


def title_card(title: Title) -> Card:
    """A title the character has. Only an earned one may be shown: hidden titles stay hidden (D-163)."""
    lead = f"You got this title for {title.deed}." if title.deed else "A title you earned."
    if title.stat is not None:
        gives = (
            f"It makes your {title.stat.capitalize()} {title.stat_bonus} higher. Your stats already show it."
        )
    elif title.check_kind is not None:
        gives = f"You get {adds(title.check_bonus)} {when(title.check_kind)}."
    else:
        gives = "It gives no bonus. People in the story may know you by it."
    return card(lead, [gives])


# Conditions -------------------------------------------------------------------------------------------------

_NOW = {  # What a condition does, in the few words that fit beside a foe. The popup has the numbers.
    "no_blow": "can't attack or block",
    "lose_hit": "loses HP when a turn ends",
    "half_blow": "its attacks do half damage",
    "no_guard": "blocking doesn't protect it",
    "slowed": "its attacks do less damage, and your moves against it succeed more often",
    "weakened": "its attacks do less damage, and your moves against it succeed more often",
    "strays": "misses half of its attacks",
}


def condition_line(row: Condition, left: int) -> str:
    """A foe's condition on the fight panel: its name, which opens its meaning, how long, and what it does."""
    does = "out of the fight for now" if row.id == "away" else _NOW[row.effect]
    turns = "this turn" if left == 1 else f"{left} turns"
    return f"[[{row.id}|{row.name.capitalize()}]] ({turns}): {does}"


def injury_line(injury: Injury, skills: dict[str, str]) -> str:
    """One Injury on the page: what it takes away. `skills` maps ids to names."""
    if injury.skill:
        return f"{skills.get(injury.skill, injury.skill)} is {count(injury.amount, 'rank')} lower"
    return f"{injury.stat.capitalize()} is {injury.amount} lower"
