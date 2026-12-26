"""What the cards say of Sand (MF15.S5, D-247), to the standard of docs/specs/ability-text.md.

The rules are in `engine/own/sand.py`; every number comes from `world/data/affinities/sand.yaml`.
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
HEAVY = "[[heavy|heavy attack]]"
IF_BLOCKED = "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
SINKS, SUNK = "[[path_sinking|sinks]]", "[[path_sinking|sunk]]"
WEARS = "[[path_worn|wear away]]"


def _numbers(use: Use) -> dict[str, Any]:
    return next(a.params for a in use.acts if a.kind == "own")


def _sinking_row(use: Use) -> dict[str, int]:
    return next(t.params for t in use.data.own_things if t.id == "sinking")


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


def _sand_spray(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.cards import chances

    return [
        f"Sand also gets into the foe's eyes. Its attacks then do about {use.blow_hp(p['less'])} HP less "
        f"damage to you, and all your rolls against it get {chances(p['surer'])}.",
        "This lasts until the end of the next turn in which the foe [[blocking|blocks]]. It wipes its eyes "
        "in that turn, so the block doesn't protect it.",
        "If the foe is blocking when you use this, the sand gets into its eyes too, but the foe loses HP "
        "only on a Triumph.",
        "Using it again changes nothing while there is sand in its eyes.",
    ]


def _grit_strike(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Each time the foe makes a {HEAVY} on you, it loses "
        f"{use.takes(p['hits'], later=True)} at the end of that turn. This lasts for the whole fight.",
        "It works even if you block that attack or it misses you. It doesn't work if something stops the foe "
        "from attacking.",
        "Using it on the same foe again doesn't add to this.",
    ]


def _dust_cloak(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"Next turn, all attacks on you do {p['less']} % less damage for each foe that attacks you this "
        f"turn, up to {p['less'] * p['most']} %.",
        "It doesn't matter if those attacks do damage. What you do next turn doesn't matter either.",
    ]


def _shifting_step(use: Use) -> Card:
    from pantheon.ui.cli.cards import MOVE_COST, card
    from pantheon.ui.cli.skill_cards import facts_of

    does = [
        "No attack reaches you this turn.",
        "You also choose a foe. Next turn, only that foe can attack you.",
        "If that foe falls, or is out of reach, the others can attack you again.",
        f"{ALWAYS} You stay in the fight.",
    ]
    lead = "Take no damage this turn, and face only one foe next turn."
    return card(lead, does, None, facts_of(use, MOVE_COST))


def _whirling_sand(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The whirl then moves on. At the end of each of the next {p['turns']} turns it goes to another foe, "
        f"and that foe loses {use.takes(p['hits'], later=True)}, even if it is [[blocking|blocking]]. If "
        "there is only one foe, the whirl stays with it.",
        IF_BLOCKED,
        "A new whirl replaces the old one.",
    ]


def _storm_of_grit(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    long = span(p["turns"])
    return [
        f"There is a sandstorm {long}. While it lasts, every foe's attacks do about "
        f"{use.blow_hp(p['less'])} HP less damage to you.",
        f"At the end of the last of those turns, every foe loses {use.takes(p['hits'], later=True)}.",
    ]


def _desert_floor(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK
    from pantheon.ui.cli.skill_cards import condition_word, span

    row = _sinking_row(use)
    buried = condition_word(use.data, "buried")
    return [
        f"The ground is deep sand {span(p['turns'])}. At the end of each of those turns, every foe sinks "
        "1 step. It doesn't matter if it attacked you.",
        f"For each step a foe has sunk, its attacks do about {use.blow_hp(row['cut'])} HP less damage to "
        "you.",
        f"A foe that has sunk {row['most']} steps is {buried} next turn: it can't attack or block. Then it "
        "is back at 0 steps.",
        NO_LOCK,
        "You don't need the path [[path_sinking|Sinking]] for this. With it, foes also sink for each turn "
        "they attack you.",
    ]


def _body_of_sand(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    return [f"All attacks do {p['cut']} % less damage to you {span(p['turns'])}. You can do anything else in "
            "that time, such as attack."]  # fmt: skip


def _swallow(use: Use, p: dict[str, Any]) -> list[str]:
    return [
        f"The sand also takes the foe's weapon. Its attacks do {p['cut']} % less damage for the rest of the "
        "fight. This works on a foe without a weapon too: the sand clogs its claws or fists.",
        "After the fight, you can dig up the weapon.",
        IF_BLOCKED,
    ]


def _glass(use: Use, p: dict[str, Any]) -> list[str]:
    return []


def _wet_sand(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import span

    many = p["sinks"]
    return [
        "This works only with the path [[path_sinking|Sinking]]. Without it, you only block.",
        f"Each foe that attacks you {span(p['turns'])} sinks {many} step more at the end of the turn.",
    ]


def _sandblast(use: Use, _: dict[str, Any]) -> list[str]:
    p = next(a.params for a in use.acts if a.kind == "own" and a.params["does"] == "rule")
    return [
        f"In that time, each foe that tries to block loses {use.takes(p['hits'], later=True)} at the end of "
        "the turn. It doesn't matter who it wanted to protect itself from.",
        "This works even if the foe you choose is [[blocking|blocking]]. That foe loses HP from the attack "
        "only on a Triumph.",
    ]


def _bite(use: Use) -> Card:
    from pantheon.ui.cli.skill_cards import attack_card

    made = attack_card(use, "Attack from under the ground, where no foe can reach you.", [])
    more = [
        "If the foe is [[blocking|blocking]], that doesn't protect it.",
        "No attack reaches you this turn. If you roll a Failure, attacks do "
        f"{_numbers(use)['cut']} % less damage to you instead.",
    ]
    return {**made, "does": [*made["does"], *more]}


def _shallow_grave(use: Use, p: dict[str, Any]) -> list[str]:
    from pantheon.ui.cli.skill_cards import condition_word

    return [
        f"If the foe is {condition_word(use.data, 'buried')}, [[held|Held]] or can't act for another reason, "
        f"it loses {use.more(p['hits'])}.",
    ]


# The paths and their skills ---------------------------------------------------------------------------------


def _sinking(p: Of) -> list[str]:
    from pantheon.ui.cli.path_cards import NO_LOCK

    return [
        "Each turn a foe attacks you, it sinks 1 step at the end of the turn. It doesn't matter if the "
        f"attack does damage. It can sink {p['most']} steps at most, and stays there until the fight ends.",
        f"For each step a foe has sunk, its attacks do {p.less(p['cut'])} to you.",
        f"A foe that has sunk {p['most']} steps is [[buried|buried]] next turn: it can't attack or block. "
        "Then it is back at 0 steps.",
        f"{NO_LOCK} Such a foe stays at {p['most']} steps until it can be buried.",
        f"{p.skill('quicksand')} makes foes sink faster, {p.skill('drag_down')} uses the steps to do more "
        f"damage, and {p.skill('sinkhole')} makes every foe sink.",
    ]


def _worn(p: Of) -> list[str]:
    from pantheon.ui.cli.cards import chances

    return [
        "Your Sand skills wear away three things on a foe. They stay worn away for the whole fight, from the "
        "turn after.",
        f"Its block: a {GOOD} with a Sand skill wears it away. Blocking then doesn't protect the "
        "foe from you.",
        "Its weapon: a block with a Sand skill wears away the weapon of each foe that attacks you that "
        f"turn. Its attacks then do {p['dull']} % less damage.",
        "Its footing: a [[move_skill|Move skill]] of Sand wears away the footing of each foe that attacks "
        f"you that turn. Your attacks on it then get {chances(p['slip'])}.",
        f"When all three are worn away, each {GOOD} on that foe makes it lose {p.more(p['hits'])}.",
    ]


def _quicksand(use: Use, a: Active) -> list[str]:
    return [f"Each foe that attacks you this turn {SINKS} {a.params['sinks']} steps instead of 1."]


def _drag(use: Use, a: Active) -> list[str]:
    return [
        f"It also loses {use.more(1)} for each step it has {SUNK}. Then it is back at 0 steps.",
    ]


def _sinkhole(use: Use, a: Active) -> list[str]:
    return [f"Every foe {SINKS} {a.params['sinks']} step, also the one you hit."]


def _scour(use: Use, a: Active) -> list[str]:
    return [f"You choose what you {WEARS}: its block, its weapon or its footing. You choose before you roll."]


def _grind(use: Use, a: Active) -> list[str]:
    return [
        f"It also loses {use.more(1)} for each of the three things that are already [[path_worn|worn away]]: "
        "its block, its weapon and its footing.",
    ]


WORDS = Words(
    paths={"sinking": _sinking, "worn": _worn},
    leads={
        "sinking": "Foes that attack you sink into sand, until they are buried for a turn.",
        "worn": "Wear away what a foe protects itself and attacks you with.",
    },
    both={"sand": lambda p: "A foe that is buried also loses one more thing to the sand: its block first, "
                            "then its weapon, then its footing."},
    own={"quicksand": _quicksand, "drag": _drag, "sinkhole": _sinkhole, "scour": _scour, "grind": _grind},
    purpose={
        "quicksand": "make foes sink faster",
        "drag": "do more damage to a foe that has sunk",
        "sinkhole": "make every foe sink",
        "scour": "wear away what you choose",
        "grind": "do more damage to a worn foe",
    },
    without_a_hit=frozenset({"quicksand"}),
    says={
        "shape_sand": (
            "Make sand or dust stand up in a simple shape.",
            "It can be a step, a bowl, a model of a house or anything else no bigger than you. It falls "
            "apart when you let go.",
        ),
        "footprints": (
            "See every footprint of the last day in this place.",
            "They show again in the dust. You see how many people walked here and which way they went.",
        ),
        "hide_tracks": ("Leave no footprints for an hour.", "It works for you and everyone with you."),
        "smother_flames": (
            "Put out one small fire with sand.",
            "It can be as big as a campfire. It goes out at once and leaves no smoke.",
        ),
        "sand_map": (
            "Make a small model of the place around you out of sand.",
            "It shows the ground or the building as far as you could shout.",
        ),
        "wear_through": (
            "Grind through a rope, a bar or a lock with sand.",
            "It takes ten minutes and is as quiet as a whisper.",
        ),
        "catching_sand": (
            "Pile up sand in one place to catch what falls there.",
            "For ten minutes, anyone or anything that falls or is thrown there isn't hurt, doesn't break and "
            "makes no sound.",
        ),
        "bury_it": (
            "Hide one thing under the ground.",
            "It must be something you could carry. Only you can find the place, and it comes up when you "
            "call it.",
        ),
        "sink_through": (
            "Sink into the ground and come up somewhere near.",
            "It works in sand, soil or a dirt floor, up to twenty steps away. You can come up on the other "
            "side of a wall.",
        ),
    },
    marks={
        "sunk": ("has {n} steps [[path_sinking|sunk]]", "has no steps sunk any more"),
        "block worn away": ("can't protect itself by blocking from next turn on", "can block again"),
        "weapon worn away": ("has a duller weapon from next turn on", "has its weapon back"),
        "footing worn away": ("loses its footing from next turn on", "has its footing back"),
        "sand in its eyes": ("has sand in its eyes", "has no sand in its eyes any more"),
        "grit in its joints": ("has grit in its joints", "has no grit in its joints any more"),
        "without its weapon": ("has lost its weapon to the sand", "has its weapon back"),
    },
    written={
        "sand_spray": _attack("Attack, and throw sand into the foe's eyes.", _sand_spray),
        "grit_strike": _attack("Attack, and make the foe's own heavy attacks hurt it.", _grit_strike),
        "dust_cloak": _block("Block, and take less damage next turn from many foes.", _dust_cloak),
        "shifting_step": _shifting_step,
        "whirling_sand": _attack("Attack, and hit more foes in the next turns.", _whirling_sand),
        "storm_of_grit": _block("Block, and start a storm that weakens and hurts every foe.", _storm_of_grit),
        "desert_floor": _block("Block, and make every foe sink into the ground.", _desert_floor),
        "body_of_sand": _block("Block, and take half damage for a few turns.", _body_of_sand),
        "swallow_a_weapon": _attack("Attack, and take the foe's weapon away.", _swallow),
        "wet_sand": _block("Block, and make foes that attack you sink faster.", _wet_sand),
        "sandblast": _attack("Attack, and hurt every foe that tries to block.", _sandblast),
        "bite_from_below": _bite,
        "shallow_grave": _attack("Attack, very hard if the foe can't act.", _shallow_grave),
    },
)  # fmt: skip
