"""What the cards say of Conjuring (MF15.S7, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/conjuring.py`; every number comes from `world/data/affinities/conjuring.yaml`.
What a choice does with a move is said by the rules themselves (`Path.choice_words`).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from pantheon.engine import weapon_magic
from pantheon.engine.own.conjuring import PICKED
from pantheon.engine.own.parts import CAP
from pantheon.ui.cli.cards import adds
from pantheon.ui.cli.new_cards.parts import Words

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.ui.cli.cards import Card
    from pantheon.ui.cli.path_cards import Of
    from pantheon.ui.cli.skill_cards import Use

HEAVY = "[[heavy|heavy attack]]"
IF_BLOCKED = "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
THREE = "[[path_things_that_stand|three things]]"
NEEDS = "This works only with the path [[path_things_that_stand|Things That Stand]]. Without it, you only"


def _numbers(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


def _path(use: Use, id: str) -> dict[str, int]:
    return next(t.params for t in use.data.own_things if t.id == id)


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


def _spear(use: Use) -> str:
    less = _path(use, "right_weapon")["spear"]
    return f"if the foe still attacks you this turn, it does {less} % less damage, even if you miss"


def _weapons(use: Use, lead: str, does: list[str], cost: str) -> Card:
    """An attack whose spear works on any roll, so the rows of its rolls speak of the axe alone."""
    from pantheon.ui.cli.skill_cards import attack_card

    made = attack_card(use, lead, does)
    rows = [
        [label, said.replace("Nothing else happens", cost).replace("Nothing happens", "The foe loses no HP")]
        for label, said in made["rolls"]["rows"]
    ]
    return {**made, "rolls": {**made["rolls"], "rows": rows}}


def _two(use: Use) -> str:
    """The Talent that casts two spells at once, if the character has it."""
    from pantheon.engine.unique import parts

    held = parts.held(use.state, use.data)
    return held.label if held is not None and held.row.pair is not None else ""


def _picked(use: Use) -> str | None:
    """The shape the player has chosen for the move this card is for."""
    fight = use.state.fight
    return fight.own_words.get(PICKED) if fight is not None else None


def _conjure_weapon(use: Use) -> Card:
    assert use.skill.weapon is not None
    keeps = f"{adds(use.skill.weapon.hit)} to hit and {weapon_magic.worth(use.state, use.skill)} more damage"
    if shape := _picked(use):  # Under a move: what the chosen one does follows, so not all five again.
        after = [] if shape == weapon_magic.SHIELD else [f"You keep it in hand after the attack: {keeps}."]
        return _weapons(use, "", after, "An axe does no more than that" if shape == "axe" else "")
    does = [
        "You choose the weapon before you roll, but not the one you used last:",
        f"Axe: the foe loses {use.more(_path(use, 'right_weapon')['axe'])}, but attacks on you do "
        f"{_path(use, 'right_weapon')['open']} % more damage this turn, even if you miss.",
        "Hammer: if the foe is [[blocking|blocking]], that doesn't protect it. With another weapon, a "
        "foe that is blocking loses HP only on a Triumph.",
        f"Spear: {_spear(use)}.",
        f"Thin sword: if a foe attacks you this turn, you hit back, even if you miss. The first foe that "
        f"attacks loses {_path(use, 'right_weapon')['sword']} % of a plain attack's damage.",
    ]
    assert use.skill.weapon is not None
    does.append(
        "Round shield: you attack from behind it with the weapon you hold, and keep it in your other hand. "
        f"Attacks on you do {use.skill.weapon.cover} % less damage for as long as you have it."
    )
    does.append(
        f"You keep a weapon in hand after the attack: {adds(use.skill.weapon.hit)} to hit and "
        f"{weapon_magic.worth(use.state, use.skill)} more damage. It takes the place of your own weapon "
        "until you put it away, take another weapon, fall unconscious or take a full rest, and so does the "
        "shield. What the axe, the hammer, the spear or the thin sword does counts only for the attack that "
        "makes it."
    )
    if _two(use):
        does.append(
            f"With {_two(use)} you can make two different weapons with one attack, for twice the mana. Each "
            "one attacks and does what it does. Afterwards you hold both, and your weapon attacks do "
            f"{weapon_magic.worth(use.state, use.skill) * use.skill.weapon.second // 100} more damage for "
            "the second."
        )
    lead = "Attack with a weapon that you make."
    return _weapons(use, lead, does, "An axe does no more than that")


def _every_weapon(use: Use) -> Card:
    does = [
        f"Axe: it loses {use.more(_path(use, 'right_weapon')['axe'])}. It doesn't leave you open this time.",
        "Hammer: if the foe is [[blocking|blocking]], that doesn't protect it.",
        f"Spear: {_spear(use)}.",
        "It doesn't change which weapon you used last.",
    ]
    return _weapons(use, "Attack with axe, hammer and spear at once.", does, "The axe adds nothing")


def _falling_anvil(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word, span

    return [
        f"The foe is {condition_word(use.data, 'prone')} {span(p['exchanges'])}.",
        f"If it was about to make a {HEAVY}, it loses {use.more(p['hits'])}.",
        IF_BLOCKED,
    ]


def _lead_armour(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [
        "Choose who wears a suit of lead: you or a foe.",
        f"You: attacks do about {use.blow_hp(p['defence'])} HP less damage to you {span(p['turns'])}.",
        f"A foe: it is far too heavy. {span(p['turns']).capitalize()}, [[blocking|blocking]] doesn't protect "
        f"the foe, and its {HEAVY}s do {p['less']} % less damage to you.",
    ]


def _scatter_spikes(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word

    return [
        f"There are spikes on the ground this turn and the next {p['turns']} turns.",
        f"From next turn on, the first foe that attacks you loses {use.takes(p['hits'], later=True)} at the "
        "end of that turn. It doesn't matter if the attack did damage. This happens once, until you lay new "
        "spikes.",
        f"A foe that you knock down, so that it is {condition_word(use.data, 'prone')}, also loses "
        f"{use.takes(p['hits'], later=True)}.",
    ]


def _drop_a_cage(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK
    from pantheon.ui.cli.skill_cards import span

    return [
        "Choose where the cage drops: over a foe or over yourself.",
        f"A foe: it can't attack you {span(p['turns'])}. If you attack it, the cage breaks, "
        f"even if you miss. {NO_LOCK}",
        f"Yourself: no attack reaches you {span(p['turns'])}, and you can't attack. What stands beside you "
        "still does its job.",
    ]


def _wall(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [
        f"You also choose a foe. Only that foe can attack you {span(p['turns'])}.",
        "You can still attack any of them. If the foe you chose falls, nobody can attack you until the wall "
        "is gone.",
    ]


def _rain(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Every other foe loses {use.takes(p['hits'], later=True)}, even if it is [[blocking|blocking]].",
        f"The foe you choose loses {use.more(1)} for each thing that stands beside you. Then all of them are "
        "gone.",
        IF_BLOCKED,
    ]


def _ballista(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        "A giant crossbow stands beside you until you fire it or the fight ends. You wind it once in each "
        f"later turn in which you block and lose no HP, but {p['most']} times at most.",
        "Once it is wound, you can fire it together with any move, but not with a skill that asks you to "
        f"choose something else. The foe you fire at loses {use.takes(1, later=True)} for each time "
        "you wound it, even if it is [[blocking|blocking]].",
        f"It isn't one of your {THREE}.",
    ]


def _burning_sword(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word

    row = _path(use, "things_that_stand")
    burns = condition_word(use.data, "burning")
    return [
        f"{NEEDS} block.",
        f"A burning sword stands beside you, as one of your {THREE}. At the end of every fifth turn it "
        f"attacks by itself. The foe loses {use.takes(row['hits'], later=True)} and is {burns} for the next "
        f"{row['burns']} turns.",
    ]


def _sudden_chains(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"{NEEDS} attack.".replace("This works", "The chain works"),
        "The foe is chained to one of your things, to a sword or another weapon if you have one.",
        f"It can't make a {HEAVY} for as long as that thing stands beside you. Its other "
        "attacks still reach you.",
        IF_BLOCKED,
    ]


def _spare_heart(use: Use, p: dict[str, Any]) -> list[str]:
    return ["The next time you would fall to 0 HP in this fight, you stay at 1 HP. Then the heart is gone."]


def _statues(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [
        f"{NEEDS} block.",
        f"What stands beside you is stone {span(p['turns'])}. Each time a foe attacks you, one of your "
        "things takes the whole attack and breaks, the oldest first.",
        "In that time, they do nothing else: swords don't attack and nets don't fall.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _stands(p: Of) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK

    return [
        f"What you make stands beside you until it is used up or the fight ends. You can have {p['most']} "
        "things at most, also of the same kind. One more ends the oldest.",
        f"Sword: at the end of every fourth turn it attacks by itself. The first foe loses "
        f"{p.takes(p['hits'])}, even if it is [[blocking|blocking]].",
        f"Shield: the next attack on you does {p['shield']} % less damage. Then the shield is gone.",
        f"Net: it falls on the next foe that is about to make a {HEAVY}. That foe can't attack this turn, "
        f"and the net is gone. {NO_LOCK}",
        f"{p.skill('all_swords_strike')} does more damage for each sword.",
    ]


def _right(p: Of) -> list[str]:
    return [
        f"With {p.skill('conjure_weapon')} you choose what you make each time. You can't "
        "choose the one you used last. In a new fight, you can choose any of them.",
        f"Axe: on a [[good_hit|good hit]], the foe loses {p.more(p['axe'])}. Attacks on you do {p['open']} % "
        "more damage this turn, even if you miss.",
        "Hammer: [[blocking|blocking]] doesn't protect the foe.",
        f"Spear: if the foe still attacks you this turn, it does {p['spear']} % less damage, "
        "even if you miss.",
        "Thin sword: if a foe attacks you this turn, you hit back, even if you miss. The first foe that "
        f"attacks loses {p['sword']} % of a plain attack's damage.",
        "Round shield: it stays in your other hand, and attacks on you do less damage for as long as you "
        "have it.",
        f"{p.skill('every_weapon')} does what an axe, a hammer and a spear do, all at once.",
    ]


def _thing(use: Use, a: Active) -> list[str]:
    row = _path(use, "things_that_stand")
    says = {
        "sword": "A sword stands beside you, as one of your {three}. At the end of every fourth turn it "
        "attacks by itself, and the first foe loses {hits}.",
        "shield": "A shield stands beside you, as one of your {three}. The next attack on you does "
        "{less} % less damage. Then the shield is gone.",
        "net": "A net stands beside you, as one of your {three}. It falls on the next foe that is about to "
        "make a {heavy}. That foe can't attack that turn, and the net is gone.",
    }
    said = says.get(str(a.params["thing"]))  # A burning sword has a card of its own.
    hits = use.takes(row["hits"], later=True)
    return [said.format(three=THREE, hits=hits, less=row["shield"], heavy=HEAVY)] if said else []


def _all_blades(use: Use, a: Active) -> list[str]:
    return [
        f"It loses {use.more(1)} for each sword or other weapon that stands beside you, but "
        f"{use.more(CAP)} at most. They all stay.",
    ]


WORDS = Words(
    paths={"things_that_stand": _stands, "right_weapon": _right},
    leads={
        "things_that_stand": "Swords, shields and nets stand beside you, and each does one job by itself.",
        "right_weapon": "Make a new weapon for each attack, or a shield.",
    },
    both={
        "conjuring": lambda p: (
            "The weapon you change out of stands beside you, if fewer than three things do, and "
            "attacks as a sword does."
        )
    },
    own={"stand": _thing, "all_blades": _all_blades},
    purpose={
        "stand": "put something beside you that works by itself",
        "all_blades": "do more damage for each of your swords",
    },
    more_when={"all_blades": "a sword stands beside you"},
    without_a_hit=frozenset({"stand"}),
    says={
        "handy_tool": (
            "Make a plain tool that you have used before.",
            "It can be a hammer, a needle, a spoon or anything else as simple. It lasts ten minutes.",
        ),
        "length_of_rope": ("Make ten steps of strong rope.", "It lasts an hour."),
        "floating_lamp": (
            "Make a lamp that hangs in the air.",
            "It follows you for an hour, or stays where you leave it.",
        ),
        "pen_and_paper": (
            "Make a pen, ink and paper.",
            "What you write stays, even when the pen is gone.",
        ),
        "fitting_key": (
            "Look into a plain lock and make the key for it.",
            "The key works once. It doesn't open a lock that magic holds shut.",
        ),
        "tall_ladder": ("Make a ladder as high as a house.", "It lasts ten minutes."),
        "dry_tent": (
            "Make a tent with four beds.",
            "It stands until morning. Rain and wind stay out.",
        ),
        "instant_bridge": ("Make a bridge up to twenty steps long.", "It lasts ten minutes."),
        "make_it_vanish": (
            "End something you made, at the moment you choose.",
            "It works as far as you can see. It can be the bridge someone is standing on, or the wall you "
            "hid behind.",
        ),
    },
    marks={
        "in lead armour": ("wears a suit of lead", "is out of the suit of lead"),
        "in a cage": ("is in a cage", "is out of the cage"),
        "behind your wall": ("is behind your wall", "can reach you again"),
        "chained": ("is chained to something beside you", "is free of the chain"),
    },
    written={
        "conjure_weapon": _conjure_weapon,
        "every_weapon": _every_weapon,
        "falling_anvil": _attack("Attack, and knock the foe down.", _falling_anvil),
        "lead_armour": _block("Block, and put heavy armour on yourself or on a foe.", _lead_armour),
        "scatter_spikes": _block("Block, and hurt foes that come at you or fall.", _scatter_spikes),
        "drop_a_cage": _block("Block, and lock up a foe, or yourself.", _drop_a_cage),
        "wall_from_nothing": _block("Block, and fight only one foe for a while.", _wall),
        "rain_of_swords": _attack("Attack every foe, and use up all that stands beside you.", _rain),
        "standing_ballista": _block("Block, and make a giant crossbow to fire later.", _ballista),
        "burning_sword": _block("Block, and make a sword that sets foes on fire.", _burning_sword),
        "sudden_chains": _attack("Attack, and chain the foe to something you made.", _sudden_chains),
        "spare_heart": _block("Block, and don't fall the next time you would.", _spare_heart),
        "turn_to_statues": _block("Block, and let your things take whole attacks for you.", _statues),
    },
)
