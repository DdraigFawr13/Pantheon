"""What the skills of the affinity paths and the joined skills do, for their cards (D-211 S3,
docs/specs/ability-text.md): one row for each thing an `own` effect does (`params.does`).

`skill_cards.LINES` calls `own_lines` for the kind `own`. A new `does` needs a row in `OWN` and in `FOR`;
until then its skill keeps its old line (`skill_cards.by_hand`). The rules are in `engine/own/`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from pantheon.engine import own, own_paths
from pantheon.engine.effects import Active
from pantheon.engine.state import GameState
from pantheon.ui.cli import new_cards
from pantheon.ui.cli.cards import adds, adds_with, count, listed
from pantheon.ui.cli.path_cards import FIRST, NO_LOCK, PATHS
from pantheon.world.schemas import GameData, OwnThing, Skill

if TYPE_CHECKING:
    from pantheon.ui.cli.skill_cards import Use

type Says = Callable[["Use", Active], list[str]]

# What happens even when a blocking foe loses no HP; the rest needs a hit that did something.
WITHOUT_A_HIT = frozenset({"drop", "every", "stop", "scatter_marks", "haunt", "pin", "chain", "nightmare",
                           "hallway", "hide", "deepen"})  # fmt: skip
# What makes the foe lose more HP, and when, for the first line of the card.
MORE_WHEN = {
    "from_hiding": "you are Hidden",
    "thaw": "it has conditions",
    "harvest": "your seed is big",
    "strangle": "your vine on it is strong",
    "burst": "you have enough heat",
    "rouse": "it has embers in it",
    "pull": "it is magnetised",
    "waited": "you blocked in the turns before",
    "surge": "you have heartbeats",
    "spill": "you have extra life",
    "every_colour": "you used other affinities in this fight",
    "exhale": "you have breaths",
    "snap": "it is tied and your knot is tight",
    "call_in": "you kept to your rule for some turns",
    "ring": "your note is big",
    "near": "it is far away",
    "cold_arc": "it is cold",
    "reap": "it is Bleeding or Withered",
}


# What a path does for one of its skills by the skill's id, which no effect of the skill says.
BY_SKILL: dict[str, list[str]] = {
    "slip_away": ["You are [[path_hidden|Hidden]] from next turn."],
    "push_away": [
        "Foes that are [[path_magnet|magnetised]] are thrown back.",
        "You choose one of two things. Keep the magnet: they stay magnetised. Let it go: they can't attack "
        "you next turn either, and they are no longer magnetised.",
        "A foe that was stopped in the last 3 turns can still attack you next turn.",
        "You can use this skill only while at least one foe is magnetised.",
    ],
    "leave_the_ground": [
        "While it lasts, blocking doesn't make you lose [[path_momentum|momentum]], if you carry that path."
    ],
    "turn_the_tide": [
        "If you carry the path, your gathered water is the [[path_tide|water]] that is with you, and what "
        "you use up goes to the foes."
    ],
}
# What an `own` effect that may stop a foe is under (`parts.can_stop`).
STOPS = frozenset({"call", "roll", "push", "plant_thought", "snap", "root", "pin", "nightmare", "hallway"})
for _words in new_cards.ALL:  # MF15 (D-247); `OWN` and `FOR` take theirs in below.
    WITHOUT_A_HIT |= _words.without_a_hit
    MORE_WHEN.update(_words.more_when)
    BY_SKILL.update(_words.by_skill)
    STOPS |= _words.stops


def known(data: GameData, skill: Skill) -> bool:
    """Whether every `own` effect of a skill, and the path it belongs to, has its words."""
    found = [e for i in skill.effects if (e := data.effect_of(i)) is not None and e.kind == "own"]
    path = own_paths.path_of(data, skill)
    return all(e.params["does"] in OWN for e in found) and (path is None or path.id in PATHS)


def own_lines(use: Use, a: Active) -> list[str]:
    """What an `own` effect does; nothing for one whose skill has a whole card of its own."""
    says = OWN.get(str(a.params["does"]))
    return says(use, a) if says is not None else []


def needs_a_hit(a: Active) -> bool:
    """Whether an `own` effect here does nothing to a blocking foe that loses no HP."""
    return a.kind == "own" and a.params["does"] in OWN and a.params["does"] not in WITHOUT_A_HIT


def _span(n: int) -> str:
    return {1: "this turn", 2: "this turn and next turn"}.get(n, f"this turn and the next {n - 1} turns")


def _n(a: Active, key: str) -> int:
    return int(a.params[key])


def _word(use: Use, name: str) -> str:
    known_as = use.data.condition_of(name)
    return f"[[{name}|{(known_as.name if known_as else name).capitalize()}]]"


def _path(path_id: str, shown: str) -> str:
    return f"[[path_{path_id}|{shown}]]"


def _thing(use: Use, kind: str, many: bool = True) -> str:
    row = use.data.counts[kind]
    return f"[[count_{kind}|{row.name.lower() if many else row.one}]]"


def _if(use: Use, path_id: str, also: str = "") -> str:
    """The start of what a joined skill does only for a path."""
    name = next(t.name for t in use.data.own_things if t.id == path_id)
    return f"If you carry the path {_path(path_id, name)}{also}, "


def _row(use: Use, path_id: str) -> dict[str, int]:
    return next(t for t in use.data.own_things if t.id == path_id).params


def _title(use: Use, path_id: str) -> str:
    return next(t.name for t in use.data.own_things if t.id == path_id)


def _spend_all(use: Use, a: Active) -> list[str]:
    least, kind = _n(a, "least"), str(a.params["count"])
    have = f"{least} or more {_thing(use, kind)}" if least > 1 else f"any {_thing(use, kind)}"
    also = ""
    if name := a.params.get("condition"):
        also = f", and every foe is {_word(use, str(name))} {_span(_n(a, 'exchanges'))}"
    return [f"If you have {have}, this uses all of it. The foe then loses "
            f"{use.more(_n(a, 'hits'))}{also}."]  # fmt: skip


def _every(use: Use, a: Active) -> list[str]:
    name, n = str(a.params["condition"]), use.longer(_n(a, "exchanges"))
    said = [f"Every foe is {_word(use, name)} {_span(n)}."]
    if more := a.params.get("longer"):
        ground = f"[[ground_{more['ground']}|{use.data.grounds[more['ground']].name.lower()}]]"
        said.append(f"On {ground}, this lasts {count(int(more['exchanges']), 'more turn')}.")
    return said


def _harvest(use: Use, a: Active) -> list[str]:
    sizes, heals = (1, 2, 4, 8), [str(use.hp(_n(a, "heal") * n)) for n in (1, 2, 4, 8)]
    return [
        f"This uses up your {_path('seed', 'seed')}. The foe loses {use.more(1)} for each "
        f"{a.params['per']} of its size, up to {use.damage(3)} more.",
        f"You also heal. A seed of size {listed([str(n) for n in sizes], 'or')} heals "
        f"{listed(heals, 'or')} HP.",
    ]


def _forge(gives: Callable[[Use, int], str], whole: Callable[[Use, int], str] | None = None) -> Says:
    """`whole` words what all the metal gives, where one is not worth a third of three (D-259)."""

    def says(use: Use, a: Active) -> list[str]:
        each, most = _n(a, "each"), _row(use, "metal")["most"]
        given = whole(use, each) if whole else f"For each metal, {gives(use, each)}"
        return [
            f"This uses all your {_path('metal', 'metal')}. {given} for the rest of the fight.",
            f"If you do this more than once, it adds up. At the very most, {gives(use, most)}.",
            "You need at least 1 metal to use this skill.",
        ]

    return says


def _tighten(use: Use, a: Active) -> list[str]:
    n = _n(a, "by")
    return [
        f"If no foe is tied, {FIRST} is now tied to you for the rest of the fight. Each turn an attack takes "
        f"HP from you, that foe loses {use.takes(1, later=True)}.",
        f"Your {_path('knot', 'knot')} gets {n} tighter.",
    ]


def _swear(use: Use, a: Active) -> list[str]:
    return [
        "You choose one rule to follow for the rest of the fight: never block after this turn, attack only "
        f"one foe, or use no skill that costs mana, except {_name(use, 'call_in_the_oath')}.",
        f"While you follow it, your {_path('oath', 'oath')} makes you stronger each turn.",
        "You can have one rule at a time. If you choose to attack only one foe, it is the first one you "
        "attack, until it falls.",
    ]


def _predict(use: Use, a: Active) -> list[str]:
    will, then = {
        "strike": ("attack you", "its attack does nothing"),
        "guard": ("block", "blocking doesn't protect it"),
    }[str(a.params["what"])]
    who = "the foe" if use.skill.form in ("bolt", "strike") else "a foe"
    return [
        f"You say that {who} will {will} next turn.",
        f"If it does, {then}, and your next [[good_hit|good hit]] makes the foe you hit lose "
        f"{use.more(1)}. If it doesn't, nothing happens.",
    ]


def _root(use: Use, a: Active) -> list[str]:
    return [f"Each foe that attacks you this turn is {_word(use, 'held')} next turn."]


def _hide(use: Use, a: Active) -> list[str]:
    return [f"{_if(use, 'hidden')}you are Hidden from next turn."]


def _deepen(use: Use, a: Active) -> list[str]:
    if use.skill.joins is None:
        return [f"The foe gets {a.params['cold']} {_path('cold', 'cold')} instead of 1."]
    return [
        f"The foe is {_word(use, 'held')} {_span(_n(a, 'exchanges'))}.",
        f"{_if(use, 'cold')}it is Frozen: your next [[good_hit|good hit]] on it in that time makes it lose "
        f"{use.more(_row(use, 'cold')['hits'])}.",
    ]


def _dawn(use: Use, a: Active) -> list[str]:
    low = -(-use.state.max_hp * _n(a, "under") // 100)
    return [f"You heal {use.hp(a.params['heal'])} HP. If you have less than {low} HP, you heal "
            f"{use.hp(a.params['dawn'])} HP instead."]  # fmt: skip


def _heals(use: Use, a: Active) -> list[str]:
    return [f"You heal {use.hp(a.params['heal'])} HP."]


def _circle(use: Use, a: Active) -> list[str]:
    return [
        f"Three {_path('wishes', 'spirits')} stand with you for the rest of the fight. From next turn, one "
        "of them at a time asks you for something, and helps you when you do it.",
        "You can't use this again in the same fight.",
    ]


def _every_wish(use: Use, a: Active) -> list[str]:
    p = _row(use, "wishes")
    return [f"If your {_path('wishes', 'three spirits')} are with you, they all help you this turn: {FIRST} "
            f"loses {use.takes(p['hits'], later=True)}, attacks do {p['block']} % less damage to you on "
            "top of what you "
            f"block, and you heal {use.hp(p['heal'])} HP."]  # fmt: skip


def _shine(use: Use, a: Active) -> list[str]:
    return [f"{_if(use, 'wishes', ' and the three spirits are with you')}they all help you "
            f"{_span(_n(a, 'exchanges'))}, whatever you do."]  # fmt: skip


def _wake(use: Use, a: Active) -> list[str]:
    p = _row(use, "shadow_self")
    return [
        f"Your {_path('shadow_self', 'shadow')} does what you did the turn before, for the rest of the "
        "fight.",
        f"If you had a [[good_hit|good hit]] last turn, {FIRST} loses {use.takes(p['hits'], later=True)}. "
        f"If you blocked last turn, attacks do {p['block']} % less damage to you.",
        "You can't use this again in the same fight.",
    ]


OWN: dict[str, Says] = {
    # Wind and Shadow
    "spend_all": _spend_all,
    "catch": lambda use, a: [
        f"Every [[condition|condition]] on every foe ends, and you {_path('carried_marks', 'carry')} them "
        "all."
    ],
    "drop": lambda use, a: [
        f"The foe loses {use.more(_n(a, 'hits'))} and gets every [[condition|condition]] you "
        f"{_path('carried_marks', 'carry')}, for {_span(_n(a, 'exchanges'))}. You then carry none.",
        "If the foe falls from this attack, you keep them.",
        "You can use this skill only while you carry one.",
    ],
    "from_hiding": lambda use, a: [
        f"If you are {_path('hidden', 'Hidden')}, the foe loses {use.more(_n(a, 'hits'))} instead "
        f"of {use.damage(1)}."
    ],
    "wake": _wake,
    "swap": lambda use, a: [
        f"If your {_path('shadow_self', 'shadow')} makes a foe lose HP this turn, it makes it lose twice "
        "as much."
    ],
    # Storm and Frost
    "call": lambda use, a: [
        f"{_path('thunder', 'Thunder')} comes at the end of this turn. The foe that you last hit with a "
        f"Storm attack is {_word(use, 'held')} next turn. If you haven't hit one, it is {FIRST}.",
    ],
    "roll": lambda use, a: [
        f"{_path('thunder', 'Thunder')} comes at the end of each of the next {a.params['exchanges']} turns. "
        f"Each time, the foe is {_word(use, 'held')} on the turn after. If you had a [[good_hit|good hit]] "
        f"with a Storm skill on that turn, every foe loses {use.takes(1, later=True)} instead.",
    ],
    "deepen": _deepen,
    "spread_cold": lambda use, a: [f"Every other foe gets {a.params['cold']} {_path('cold', 'cold')} too."],
    "keep": lambda use, a: [
        f"No [[condition|condition]] on a foe gets shorter {_span(_n(a, 'exchanges'))}. This doesn't work on "
        f"conditions that stop a foe from attacking, such as {_word(use, 'held')}."
    ],
    "thaw": lambda use, a: [
        f"The foe loses {use.more(1)} for each different [[condition|condition]] it has, up to "
        f"{use.damage(_n(a, 'most'))} more."
    ],
    # Growth and Water
    "plant": lambda use, a: [
        f"If you have no {_path('seed', 'seed')}, you plant one, of size {a.params['seed']}.",
        "If you have one, it doubles, as with any Growth skill.",
    ],
    "harvest": _harvest,
    "vine": lambda use, a: [
        f"Your {_path('vine', 'vine')} is now on this foe. If it was there already, nothing changes."
    ],
    "strangle": lambda use, a: [
        f"If your {_path('vine', 'vine')} is on this foe, the foe loses {use.more(1)} for each time the vine "
        "got stronger. The vine stays, but has to get stronger again from 0."
    ],
    "recall": lambda use, a: [
        f"In each fight, your path gives you {use.data.counts['tide'].max} {_path('tide', 'water')}. In "
        "each turn you have a [[good_hit|good hit]] with a Water skill, 1 of it goes from you to the foes.",
        "This skill brings back all the water that the foes have. You heal "
        f"{use.hp(a.params['heal'])} HP for each one that comes back.",
        "You can't use it while all your water is with you.",
    ],
    # Flame and Iron
    "burst": lambda use, a: [
        f"If you have {a.params['least']} or more {_path('fire', 'heat')}, this uses all of it. The foe "
        f"loses {use.more(_n(a, 'hits'))}, and every other foe loses {use.takes(_n(a, 'others'))}."
    ],
    "scatter": lambda use, a: [
        f"This attack puts 1 {_path('embers', 'ember')} in the foe, as other Flame attacks do, and "
        f"{a.params['embers']} in every other foe too."
    ],
    "rouse": lambda use, a: [
        f"Every foe loses {use.takes(1)} for each {_path('embers', 'ember')} in it. The embers are then gone."
    ],
    "edge": _forge(
        lambda use, n: f"your attacks get {adds(n)} to hit",
        lambda use, n: f"Your attacks get {adds_with(n, use.data.counts['metal'].max, 'metal')}",
    ),
    "plate": _forge(lambda use, n: f"each attack does about {use.blow_hp(n)} HP less damage to you"),
    "pull": lambda use, a: [
        f"If the foe is already {_path('magnet', 'magnetised')}, it loses {use.more(_n(a, 'hits'))}.",
        f"If another foe is magnetised too, the two crash. That other foe loses {use.takes(1)} and is "
        f"{_word(use, 'prone')} this turn and next turn.",
    ],
    # Stone, Beast and Life
    "firm": lambda use, a: [
        f"While it lasts, all the attacks in one turn together take at most {use.hp(a.params['cap'])} HP "
        "from you."
    ],
    "waited": lambda use, a: [
        f"The foe loses {use.more(1)} for each turn in a row that you blocked just before this one, up "
        f"to {use.damage(_n(a, 'most'))} more."
    ],
    "enrage": lambda use, a: [f"You get {a.params['gain']} {_path('frenzy', 'frenzy')} instead of 1."],
    "devour": lambda use, a: [
        f"You eat a foe that fell in this fight. You heal {use.hp(a.params['heal'])} HP and get a "
        f"{_path('hunger', 'meal')}.",
        "You can use this skill only when there is such a foe. You can eat each one once.",
    ],
    "bite": lambda use, a: [
        f"You heal {use.hp(a.params['heal'])} HP.",
        f"If the foe falls from this, you also get a {_path('hunger', 'meal')}.",
    ],
    "steady": lambda use, a: [
        "This turn always counts as different from your last turn, so it heals you and gives you a "
        f"{_path('beat', 'heartbeat')}. It doesn't if you used this skill last turn too."
    ],
    "surge": lambda use, a: [
        f"The foe loses {use.more(1)} for each {_path('beat', 'heartbeat')} you have. This uses them up, but "
        "never more than it takes to put the foe out of the fight.",
        f"You heal {use.hp(a.params['heal'])} HP for each heartbeat it uses.",
    ],
    "fill": lambda use, a: [
        f"You heal {use.hp(a.params['heal'])} HP. If you don't need all of it, you get 1 "
        f"{_path('overflow', 'extra life')}."
    ],
    "spill": lambda use, a: [
        f"This uses all your {_path('overflow', 'extra life')}. The foe loses {use.more(1)} for each."
    ],
    # Light and Mind
    "reveal": lambda use, a: [f"You see the {_path('weak_spot', 'weak spot')} of every foe."],
    "see_blow": lambda use, a: ["Next turn, attacks do no damage to you."],
    "every_colour": lambda use, a: [
        f"The foe loses {use.more(1)} for each other affinity whose skills you have used in this fight, "
        f"up to {use.damage(3)} more.",
        "You can use this skill only after you have used a skill of another affinity in this fight.",
    ],
    "white": lambda use, a: [
        f"You heal {use.hp(a.params['heal'])} HP, and about as much again for each other affinity whose "
        "skills you have used in this fight, up to 3."
    ],
    "plant_thought": lambda use, a: [
        f"You put a {_path('thought', 'thought')} in the foe. At the end of the second turn after this "
        f"one, the foe loses {use.takes(1, later=True)} and is then {_word(use, 'held')} for a turn.",
    ],
    "spread_thought": lambda use, a: [
        f"Every {_path('thought', 'thought')} in a foe works 1 turn sooner.",
        "The first foe on the list that has none gets one.",
    ],
    "predict": _predict,
    # Death and Blood
    "inhale": lambda use, a: [
        f"This uses all your {_path('breath', 'breaths')}. You heal {use.hp(a.params['heal'])} HP for each.",
        "You need at least 1 breath to use this skill.",
    ],
    "exhale": lambda use, a: [
        f"The foe loses {use.more(1)} for each {_path('breath', 'breath')} you have. This uses them up, but "
        "never more than it takes to put the foe out of the fight."
    ],
    "hour": lambda use, a: [
        f"You set a {_path('hour', 'time')} on the foe. At the end of the turn {_n(a, 'turns') - 1} turns "
        f"from now, the foe loses {use.takes(3, later=True)}. Each [[good_hit|good hit]] on it brings "
        "that 1 turn closer.",
        "If the foe has a time set already, this brings it 1 turn closer instead.",
    ],
    "hasten": lambda use, a: [
        f"If the foe has a {_path('hour', 'time')} set on it, this brings it {a.params['closer']} turns "
        "closer instead of 1."
    ],
    "lend": lambda use, a: [
        f"You lose {use.hp(a.params['pay'])} HP, but never your last HP. You can get this HP back with "
        f"{_name(use, 'collect_debt')} later in the fight."
    ],
    "collect": lambda use, a: [
        f"You get back the HP that you {_path('debt', 'paid')} with {_name(use, 'blood_debt')}: all of it if "
        f"the foe was already {_word(use, 'bleeding')}, or half if it wasn't. You can't get the other half "
        "back later."
    ],
    "cut": lambda use, a: [f"You lose {use.hp(a.params['pay'])} HP, but never your last HP."],
    "brink": lambda use, a: [
        f"Attacks can't take you below {use.hp(a.params['floor'])} HP {_span(_n(a, 'exchanges'))}."
    ],
    # Binding and Song
    "tighten": _tighten,
    "snap": lambda use, a: [
        f"If the foe is tied, it loses {use.more(1)} for each time your {_path('knot', 'knot')} got tighter.",
        f"Every tied foe is then {_word(use, 'held')} {_span(_n(a, 'exchanges'))}, and all the ties end.",
    ],
    "swear": _swear,
    "call_in": lambda use, a: [
        f"The foe loses {use.more(1)} for each turn you kept to your {_path('oath', 'rule')}, up to "
        f"{use.damage(3)} more.",
        "You no longer have to follow the rule, and it no longer makes you stronger.",
        "You need to have kept to it for at least 1 turn.",
    ],
    "resound": lambda use, a: [
        f"If you have {a.params['least']} or more {_path('verse', 'verses')}, this uses all of them, and "
        f"every other foe loses {use.takes(_n(a, 'others'))}."
    ],
    "hold_note": lambda use, a: [
        f"You start a {_path('note', 'note')}. It gets bigger each turn you use no skill. While you hold it, "
        "you heal each turn and your attacks are surer."
    ],
    "ring": lambda use, a: [
        f"The foe loses {use.more(1)} for each time your {_path('note', 'note')} got bigger.",
        "Like any skill, this ends the note, even on a Failure.",
    ],
    # Spirit and Space
    "circle": _circle,
    "every_wish": _every_wish,
    "leave": lambda use, a: [
        f"Your {_path('out_of_body', 'spirit')} steps out of your body from next turn. Each "
        f"[[good_hit|good hit]] then makes the foe lose {use.more(1)}, and [[blocking|blocking]] "
        "doesn't protect a foe from you.",
        "This ends when you block.",
    ],
    "snap_back": lambda use, a: [
        f"Your {_path('out_of_body', 'spirit')} goes back into your body. You heal "
        f"{use.hp(a.params['heal'])} HP for each full turn it was out, for {a.params['most']} turns at most.",
        "You can use this skill only while your spirit is out.",
    ],
    "open": lambda use, a: [
        f"You open 1 {_path('portal', 'portal')}. From next turn, it takes the next attack that would hurt "
        "you and turns it back on the foe that made it."
    ],
    "step": lambda use, a: [
        f"This uses up 1 {_path('portal', 'portal')}. The foe loses {use.more(_n(a, 'hits'))}.",
        "Attacks do no damage to you this turn.",
        "You need an open portal to use this skill.",
    ],
    "push": lambda use, a: [
        f"A foe is {_path('far', 'far away')} {_span(_n(a, 'turns') + 1)}. It can't attack you, and you "
        "can't attack it.",
    ],
    "near": lambda use, a: [
        f"You can attack a foe that is {_path('far', 'far away')} with this. If you do, it loses "
        f"{use.more(_n(a, 'hits'))} and is no longer far away."
    ],
    # The joined skills
    "every": _every,
    "scatter_marks": lambda use, a: [
        f"Every other foe gets each [[condition|condition]] that this foe already had, for "
        f"{_span(_n(a, 'exchanges'))}. If it had none, the others are {_word(use, 'bleeding')} "
        f"{_span(_n(a, 'bare'))}.",
        f"The foe itself is {_word(use, 'bleeding')} {_span(_n(a, 'bleeds'))}.",
    ],
    "cold_arc": lambda use, a: [
        f"If the foe is {_word(use, 'chilled')} or {_word(use, 'held')}, or has {_path('cold', 'cold')} on "
        f"it, it loses {use.more(_n(a, 'hits'))}.",
        f"Every other foe like that loses {use.takes(_n(a, 'others'))}. On "
        f"[[ground_icy|{use.data.grounds['icy'].name.lower()}]], every other foe does, cold or not.",
    ],
    "mend": _heals,
    "root": _root,
    "pack": lambda use, a: [
        f"A ghost pack comes. At the end of each of the next {a.params['exchanges']} turns, the last foe "
        f"on the list loses {use.takes(_n(a, 'hits'), later=True)}.",
        "You can't use this again while the pack is here.",
    ],
    "stop": lambda use, a: [
        f"The foe is {_word(use, str(a.params['condition']))} {_span(use.longer(_n(a, 'exchanges')))}."
    ],
    "dawn": _dawn,
    "hide": _hide,
    "pin": lambda use, a: [
        f"The foe is {_word(use, 'held')} {_span(use.longer(_n(a, 'exchanges')))}.",
        f"Each other [[condition|condition]] it already had lasts {a.params['longer']} turns longer, up to "
        f"{a.params['most']} turns.",
    ],
    "haunt": lambda use, a: [
        f"The foe is {_word(use, 'confused')} {_span(use.longer(_n(a, 'exchanges')))}.",
        f"At the end of the second turn after this one, it loses {use.takes(_n(a, 'hits'), later=True)}, "
        "and the tune moves to another foe and does the same there. This goes on for the rest of the fight.",
    ],
    "reap": lambda use, a: [
        f"If the foe is already {_word(use, 'bleeding')} or {_word(use, 'withered')}, it loses "
        f"{use.more(_n(a, 'hits'))}.",
        f"If the foe falls from this, you heal {use.hp(a.params['heal'])} HP.",
    ],
    "chain": lambda use, a: [
        f"Both foes are {_word(use, str(a.params['condition']))} {_span(use.longer(_n(a, 'exchanges')))}.",
        f"{_if(use, 'knot')}your knot goes up to {a.params['knot']}. If it was there already, it gets 1 "
        "tighter.",
    ],
    "water": lambda use, a: [
        f"{_if(use, 'seed')}your seed doubles twice this turn.",
        f"{_if(use, 'tide')}1 water goes to the foes at the end of this turn.",
    ],
    "draw": lambda use, a: [
        f"{_if(use, 'charge')}each attack aimed at you gives you 1 charge {_span(_n(a, 'exchanges'))}, and "
        "blocking doesn't take any away."
    ],
    "lens": lambda use, a: [
        f"{_if(use, 'weak_spot')}you see the weak spot of every foe that was already {_word(use, 'chilled')} "
        f"or {_word(use, 'held')}, or had {_path('cold', 'cold')} on it."
    ],
    "trade": lambda use, a: [
        f"You heal {use.hp(a.params['heal'])} HP. If the foe falls from this, you heal "
        f"{use.hp(_n(a, 'heal') + _n(a, 'more'))} HP instead."
    ],
    "nightmare": lambda use, a: [
        f"The foe is {_word(use, 'frightened')} {_span(use.longer(_n(a, 'exchanges')))}.",
        f"If you are {_path('hidden', 'Hidden')}, every foe is Frightened instead, and you are no longer "
        "Hidden.",
    ],
    "tune": lambda use, a: [
        f"{_if(use, 'charge')}you get 1 charge for each {_path('verse', 'verse')} you have, and keep the "
        f"verses. If you don't carry the path {_title(use, 'verse')}, you get 1 charge.",
        "Blocking takes no charge away this turn.",
    ],
    "get_up": lambda use, a: [
        f"When it goes, {FIRST} loses {use.takes(_n(a, 'hits'), later=True)}.",
    ],
    "stay_wild": lambda use, a: [f"{_if(use, 'frenzy')}you keep your frenzy this turn."],
    "mountain": lambda use, a: [
        f"{_if(use, 'rooted')}this counts as 2 turns of blocking.",
        f"{_if(use, 'metal')}you get 2 metal at the end of this turn.",
    ],
    "rise": lambda use, a: [
        "The next time in this fight that an attack would take you to [[zero_hp|0 HP]], you have "
        f"{use.hp(a.params['percent'])} HP instead, and every foe is {_word(use, 'burning')} "
        f"{_span(use.longer(_n(a, 'exchanges')))}.",
        "This works once in a fight.",
    ],
    "howl": lambda use, a: [
        f"{_if(use, 'frenzy')}you get {a.params['gain']} frenzy and don't lose any this turn."
    ],
    "temper": lambda use, a: [
        f"{_if(use, 'metal', ' and have metal')}this uses all of it. You lose {use.hp(a.params['pay'])} "
        f"HP. For the rest of the fight, your attacks get "
        f"{adds_with(_n(a, 'each'), use.data.counts['metal'].max, 'metal')}, and for each metal, each "
        f"attack does about {use.blow_hp(a.params['each'])} HP less damage to you."
    ],
    "truth": lambda use, a: [
        f"{_if(use, 'weak_spot', ' and the foe is tied')}you see the weak spot of every tied foe."
    ],
    "blood_oath": lambda use, a: [
        f"You lose {use.hp(a.params['pay'])} HP, but never your last HP.",
        f"If no foe is tied, {FIRST} is now tied to you for the rest of the fight. Each turn an attack takes "
        f"HP from you, that foe loses {use.takes(1, later=True)}.",
        f"If an attack takes HP from you {_span(_n(a, 'exchanges')).replace(' and ', ' or ')}, foes that are "
        f"tied only to each other lose {use.takes(_n(a, 'hits'), later=True)} each too.",
    ],
    "elsewhere": lambda use, a: [
        f"{_if(use, 'portal')}you also open 1 portal. It can take an attack this turn already.",
        "You can't use this as your second move.",
    ],
    "shine": _shine,
    "hallway": lambda use, a: [
        f"The foe is far away {_span(_n(a, 'turns') + 1)}. It can't attack you, and you can't attack it.",
        f"After that it is {_word(use, 'confused')} for {count(use.longer(_n(a, 'exchanges')), 'turn')}.",
        "You can't use this while a foe is far away.",
    ],
}


def _name(use: Use, skill_id: str) -> str:
    return next(s.name for s in use.data.skills if s.id == skill_id)


# What each is for, for the first line of the card, after "attack one foe" or "block".
FOR: dict[str, str] = {
    "catch": "collect the conditions on every foe",
    "drop": "give it the conditions you carry",
    "wake": "make your shadow fight with you",
    "swap": "make your shadow hit harder",
    "call": "stop a foe from attacking next turn",
    "roll": "stop it from attacking on later turns",
    "deepen": "freeze it",
    "spread_cold": "make every other foe colder",
    "keep": "make conditions on foes last longer",
    "plant": "grow a seed for later",
    "harvest": "heal",
    "vine": "put a vine on it that heals you",
    "recall": "heal with the water you sent to the foes",
    "burst": "hit the other foes",
    "scatter": "put an ember in every foe",
    "rouse": "hit every foe that has embers in it",
    "edge": "make your attacks surer",
    "plate": "take less damage for the rest of the fight",
    "firm": "limit how much HP a turn can cost you",
    "enrage": "make your next attacks surer",
    "devour": "eat a fallen foe",
    "bite": "heal",
    "steady": "heal",
    "surge": "heal",
    "fill": "heal",
    "reveal": "see the weak spot of every foe",
    "see_blow": "take no damage next turn",
    "white": "heal",
    "plant_thought": "hurt and stop it 2 turns later",
    "spread_thought": "make your thoughts in foes work sooner",
    "predict": "guess what a foe will do next turn",
    "inhale": "heal",
    "hour": "make it lose a lot of HP on a later turn",
    "hasten": "make the time you set on it come sooner",
    "lend": "pay HP",
    "collect": "get back HP you paid",
    "cut": "pay some HP",
    "brink": "stay alive",
    "tighten": "tie a foe to you",
    "snap": "stop every tied foe from attacking",
    "swear": "choose a rule that makes you stronger",
    "resound": "hit the other foes",
    "hold_note": "start healing over the next turns",
    "circle": "call three spirits that help you",
    "every_wish": "get help from all three spirits",
    "leave": "hit harder on later turns",
    "snap_back": "heal",
    "open": "open a portal that turns an attack back",
    "step": "take no damage",
    "push": "send a foe away for a short while",
    "scatter_marks": "pass its conditions on to every other foe",
    "cold_arc": "hit every other cold foe",
    "mend": "heal",
    "root": "stop foes that attack you",
    "pack": "call a ghost pack that hits for you",
    "dawn": "heal, more if you are badly hurt",
    "hide": "hide",
    "pin": "stop it from attacking",
    "haunt": "send a tune from foe to foe",
    "reap": "heal if it falls",
    "chain": "weaken how two foes block",
    "water": "grow your seed faster",
    "draw": "get charges from the foes' attacks",
    "lens": "see the weak spots of cold foes",
    "trade": "heal",
    "nightmare": "stop it from attacking",
    "tune": "get charges",
    "stay_wild": "keep your frenzy",
    "mountain": "build up your paths faster",
    "rise": "survive the next attack that would take you to 0 HP",
    "howl": "get frenzy",
    "temper": "make your metal into attack and protection",
    "truth": "see the weak spots of tied foes",
    "blood_oath": "make tied foes lose HP when you are hurt",
    "elsewhere": "open a portal",
    "shine": "get help from all three spirits",
    "hallway": "send it away for a short while",
}

for _words in new_cards.ALL:
    OWN.update(_words.own)
    FOR.update(_words.purpose)


def _stops(use: Use, a: Active) -> bool:
    if a.kind != "own":
        return False
    named = use.data.condition_of(str(a.params.get("condition", "")))
    joined_freeze = a.params["does"] == "deepen" and use.skill.joins is not None
    return a.params["does"] in STOPS or joined_freeze or (named is not None and named.effect == "no_blow")


def _when_swapped(state: GameState, skill: Skill, what: str) -> str:
    """When the player can carry the skill's path: now or once they know it, or after a full rest (D-320)."""
    if not state.rest_over:
        return f"You can choose {what} after your next full rest."
    known = "You" if skill.id in state.skills else "Once you know the skill, you"
    return f"{known} can choose {what}, until your next fight or the next day."


def missing_path(state: GameState, data: GameData, skill: Skill) -> str:
    """What an offer says first of a skill that can't be used as its path is not carried; empty for any other
    one (D-320)."""
    path, up = own_paths.path_of(data, skill), own_paths.carried(state, data)
    if path is None or skill.id in path.older or path in up or len(up) < own_paths.CARRIED:
        return ""
    lead = "To use this, change your paths." if state.rest_over else "You can't use this at first."
    return (
        f"{lead} It needs the [[path|path]] [[path_{path.id}|{path.name}]], and you carry {len(up)} others, "
        f"the most you can. {_when_swapped(state, skill, 'it in place of one of them')}"
    )


def _carrying(use: Use, path: OwnThing) -> list[str]:
    """Whether the character carries the path of a skill that works only with it, or would by learning the
    skill, and what learning it does to the affinity's other path (`own_paths.is_open`)."""
    state, data = use.state, use.data
    up, most, started = own_paths.carried(state, data), own_paths.CARRIED, own_paths.started(state, data)
    begun = path in started
    if path in up:
        said = ["You carry this [[path|path]], so you can use the skill."]
    elif begun or len(up) >= most:
        said = [
            f"You can use the skill only while you carry this [[path|path]]. You carry {most} others now, "
            f"the most you can. {_when_swapped(state, use.skill, 'this one in place of one of them')}"
        ]
    else:
        said = ["You start this [[path|path]] when you learn the skill, and you carry it from then on."]
    other = next((t for t in data.own_things if t.affinity == path.affinity and t.id != path.id), None)
    if other is not None and other not in started and not begun and own_paths.is_open(state, data, other):
        name = f"{data.affinities.label(path.affinity)}'s other path, {other.name}"
        said.append(
            f"You then can't learn skills of {name}, until you know {own_paths.OPENS} skills of this path."
        )
    return said


def path_facts(use: Use) -> list[tuple[str, str]]:
    """What the card says of the skill's path, or of the two affinities it joins."""
    data, skill = use.data, use.skill
    facts: list[tuple[str, str]] = []
    path = own_paths.path_of(data, skill)
    carried = {t.id for t in own_paths.carried(use.state, data)}
    if path is not None:
        name = f"[[path_{path.id}|{path.name}]]"
        if skill.id in path.older:
            facts.append(("Path", f"{name}. You can use this skill with the path or without it."))
        else:
            facts.append(("Path", f"{name}. {' '.join(_carrying(use, path))}"))
    if skill.joins is not None:
        names = [data.affinities.label(a) for a in skill.affinities]
        facts.append(("Made from", f"{listed(names)}. It counts as a skill of both."))
        if skill.leans is not None and skill.leans not in carried:
            name = next(t.name for t in data.own_things if t.id == skill.leans)
            facts.append(("Path", f"You don't carry {name} now, so the part about it doesn't work."))
    if any(_stops(use, a) for a in use.acts):
        facts.append(("Limit", NO_LOCK))
    if waits := own.shared_wait(use.state, data, skill):
        also = [_name(use, s) for s in waits if s in use.state.skills]
        if also and skill.cooldown:
            facts.append(("Also", f"While you wait for this skill, you can't use {listed(also, 'or')}."))
    return facts
