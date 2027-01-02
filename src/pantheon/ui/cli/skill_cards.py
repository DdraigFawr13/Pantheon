"""The cards for skills and spells, written from the rule data (D-211 S2, docs/specs/ability-text.md).

Each effect kind has one sentence pattern here (`LINES`), filled with the numbers `effects.active` sizes for
this character, so a card can't drift from the rule. When an effect works follows `combat.resolve_exchange`:
the move, the foes' attacks, then the turn's end, where every span counts down once. A skill whose words
can't come from data alone takes them from `story_text.py`; one with neither keeps its old text (`by_hand`).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache
from typing import Any

from pantheon.engine import (
    affinity,
    effects,
    in_hand,
    lessons,
    own_paths,
    skill_growth,
    talents_held,
    weapon_magic,
)
from pantheon.engine.branches import added_condition
from pantheon.engine.effects import Active
from pantheon.engine.loot import format_cp
from pantheon.engine.magic import MEND_CAP, extra_count, hit_conditions, hit_length, size_of, strike_plus
from pantheon.engine.oaths import strongest
from pantheon.engine.state import AWAY, STATS, GameState
from pantheon.engine.traits import can_do, rolled_stat, skill_cost, skill_data
from pantheon.ui.cli import growth_cards, move_cards, new_cards, own_lines
from pantheon.ui.cli.cards import (
    ATTACKER,
    LIMIT,
    MOVE_COST,
    OUTCOME_NAMES,
    Card,
    Fighter,
    Sized,
    adds,
    card,
    count,
    listed,
    once,
    plain,
)
from pantheon.ui.cli.glossary import blow_hp, hp
from pantheon.ui.cli.story_text import HELPS, SAYS
from pantheon.ui.cli.words import limit_words, sheet_words, skill_words
from pantheon.world.schemas import PLAIN, GameData, Skill

ATTACKS, BLOCKS = effects.HIT_FORMS, ("ward", "guard", "wall")
LONG = 15  # A span no fight lasts reads as the rest of the fight.
OUTCOMES = ("triumph", "success", "success_at_cost", "failure")


@cache
def whole_cards() -> Mapping[str, Callable[[Use], Card]]:
    """What writes the whole card of each skill that has one of its own, by id (MF7, a file a slice).
    Shared: a caller only reads it."""
    from pantheon.ui.cli import adapted_cards_s1 as s1  # They are built with what is here.
    from pantheon.ui.cli import adapted_cards_s2 as s2
    from pantheon.ui.cli import adapted_cards_s3 as s3
    from pantheon.ui.cli import adapted_cards_s4 as s4
    from pantheon.ui.cli import adapted_cards_s6 as s6
    from pantheon.ui.cli import adapted_cards_s7 as s7
    from pantheon.ui.cli import adapted_cards_s8 as s8
    from pantheon.ui.cli import adapted_cards_s9 as s9
    from pantheon.ui.cli import adapted_cards_s11 as s11
    from pantheon.ui.cli import adapted_cards_s12 as s12
    from pantheon.ui.cli import joined_new_cards as mf15
    from pantheon.ui.cli import promise_cards, tide_cards
    from pantheon.ui.cli import varied_cards_s6 as v6  # MF16.
    from pantheon.ui.cli import varied_cards_s7 as v7
    from pantheon.ui.cli import varied_cards_s8 as v8
    from pantheon.ui.cli import varied_cards_s9 as v9
    from pantheon.ui.cli import varied_cards_s10 as v10
    from pantheon.ui.cli import varied_cards_s11 as v11
    from pantheon.ui.cli import varied_cards_s12 as v12
    from pantheon.ui.cli import varied_cards_s13 as v13
    from pantheon.ui.cli import varied_cards_s14 as v14

    mine = (
        s1,
        s2,
        s3,
        s4,
        s6,
        s7,
        s8,
        s9,
        s11,
        s12,
        promise_cards,
        tide_cards,
        mf15,
        v6,
        v7,
        v8,
        v9,
        v10,
        v11,
        v12,
        v13,
        v14,
    )
    cards = {skill: write for part in mine for skill, write in part.WRITTEN.items()}
    return cards | {skill: write for words in new_cards.ALL for skill, write in words.written.items()}


def written(state: GameState, skill: Skill) -> Callable[[Use], Card] | None:
    """The skill's own writer, if it has one. The class rules keep a changed skill as it was, card and all; so
    does a change that is switched off, as the skill then has no effects; and a small use of it leaves its own
    rule out (D-258)."""
    from pantheon.ui.cli.promise_cards import RULED_ELSEWHERE

    ruled = (skill.effects or skill.id in RULED_ELSEWHERE) and not skill_growth.small(state, skill)
    return whole_cards().get(skill.id) if affinity.on(state) and ruled else None


def by_hand(state: GameState, data: GameData, skill: Skill) -> str:
    """Why this skill has no card yet, in a word; empty when it has one."""
    if written(state, skill) is not None:
        return ""
    if skill.form in (None, "sense", "shape") and skill.id not in SAYS:
        return "no fight rule and no words"  # Its words are a row of `story_text.SAYS`.
    if not own_lines.known(data, skill):
        return "own effect"  # Its words are rows of `own_lines.OWN` and `path_cards.PATHS`.
    if not skill.effects and skill.id in state.invented:
        return "text beyond the rules"
    return ""


# Times and amounts ------------------------------------------------------------------------------------------


def _long(n: int) -> bool:
    return n >= LONG


def span(n: int) -> str:
    """Turns that start with this one."""
    if _long(n):
        return "for the rest of the fight"
    return {1: "this turn", 2: "this turn and next turn"}.get(n, f"this turn and the next {n - 1} turns")


def _after(n: int) -> str:
    """The turns after this one, of a span that counts this one too."""
    if _long(n):
        return "for the rest of the fight"
    return "next turn" if n <= 2 else f"for the {n - 1} turns after this one"


def _first(text: str) -> str:
    return text[0].upper() + text[1:]


def companion_hits(n: int) -> str:
    """A companion's health, which still counts in hits (D-222)."""
    return count(n, "[[companion_hits|hit]]", "[[companion_hits|hits]]")


def condition_word(data: GameData, name: str) -> str:
    known = data.condition_of(name)
    return f"[[{name}|{(known.name if known else name).capitalize()}]]"


def _costs_hits(data: GameData, name: str) -> bool:
    known = data.condition_of(name)
    return known is not None and known.effect == "lose_hit"


def _at_the_end(data: GameData, name: str, n: int) -> str:
    """How long a condition put on at a turn's end works. That end already counts one turn off it, so one of
    1 turn is over before it does anything; one that costs hits still takes its hit there. Empty: no use."""
    if _costs_hits(data, name):
        return span(n)
    return _after(n) if n > 1 else ""


# One pattern for each effect kind ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Use(Sized):
    """A skill in this character's hands, for the patterns; `stat` is what the move rolls, once chosen."""

    state: GameState
    data: GameData
    skill: Skill
    acts: list[Active]
    stat: str | None = None

    @property
    def edged(self) -> bool:
        return weapon_magic.is_attack(self.skill)

    def has(self, kind: str) -> bool:
        return any(a.kind == kind for a in self.acts)

    def longer(self, n: Any) -> int:
        """The turns a condition lasts on a foe, with what a Talent adds (`magic.apply_condition`)."""
        longer = talents_held.working(self.state, self.data, "lingering")
        return int(n) + sum(int(t.params["exchanges"]) for t in longer)

    def hp(self, percent: Any) -> int:
        return hp(self.state, int(percent))

    def blow_hp(self, points: Any) -> int:
        return blow_hp(self.state, self.data, int(points))


def _when(use: Use, a: Active) -> str:
    """What must be true of the foe before the skill is used, as the start of a sentence."""
    when = a.params.get("when") or {}
    names = [use.data.affinities.label(e) for e in when.get("foe_element", [])]
    said = [
        *(
            [f"the foe is already {condition_word(use.data, when['target_has'])}"]
            if "target_has" in when
            else []
        ),
        *(["the foe is [[blocking|blocking]]"] if when.get("target_guarding") else []),
        *(["the foe is about to make a [[heavy|heavy attack]]"] if "foe_intent" in when else []),
        *(["the foe is already tied to another foe"] if when.get("target_tied") else []),
        *([f"your {a.params['noun']} is with you"] if "body_stands" in when else []),
        *([f"the fight is on {_ground(use.data, str(when['ground']))}"] if "ground" in when else []),
        *([f"the foe's [[affinity|affinity]] is {listed(names, 'or')}"] if names else []),
    ]
    return f"If {' and '.join(said)}, " if said else ""


def _ground(data: GameData, name: str) -> str:
    return f"[[ground_{name}|{data.grounds[name].name.lower()}]]" if name in data.grounds else "plain ground"


def _put_on(use: Use, a: Active) -> list[str]:
    n, name = use.longer(a.params["exchanges"]), condition_word(use.data, str(a.params["condition"]))
    if use.skill.form == "bind" and a.params["condition"] == "held" and not _when(use, a):
        return []  # The Bind's own line says it, with the longer of the two.
    if use.skill.form in effects.SELF_FORMS:
        return [f"Each foe that is about to attack you becomes {name} before it attacks, {_lasting(n)}."]
    who = "every foe is" if a.params.get("all") else "the foe is"
    if any(b.kind == "detonate" and b.params["condition"] == a.params["condition"] for b in use.acts):
        who = "either way, the foe is then"
    return [_first(f"{_when(use, a)}{who} {name} {span(n)}.")]


def _lasting(n: int) -> str:
    return "for the rest of the fight" if _long(n) else f"for {span(n)}"


def _more_hits(use: Use, a: Active) -> list[str]:
    when = _when(use, a)
    return [f"{when}it loses {use.more(int(a.params['hits']))}."] if when else []


def _bonus_line(use: Use, stat: str, amount: int, n: int) -> str:
    if stat == "defence":
        return _first(f"{span(n)}, each attack does about {use.blow_hp(amount)} HP less damage to you.")
    if stat == "mend":
        return _first(f"{_after(n)}, skills that heal you heal {use.hp(amount)} HP more.")
    time = span(max(n, 2)) if use.has("extra_move") else _after(n)
    gets = adds(amount)
    rolls = f"your attacks get {gets} to hit" if stat == "attack" else f"all your [[roll|rolls]] get {gets}"
    return _first(f"{time}, {rolls}.")


def _bonus(use: Use, a: Active) -> list[str]:
    stat, n = str(a.params["stat"]), int(a.params["exchanges"])
    if stat not in effects.STATS or (stat == "mend" and use.skill.form == "mend" and n < 2):
        return []  # A Mend's own bonus is already in what it heals.
    return [_bonus_line(use, stat, int(a.params["amount"]), n)]


def _steal(use: Use, a: Active) -> list[str]:
    if use.skill.form == "bind" and a.params["condition"] == "held":
        return _bonus(use, a)  # As in `_put_on`.
    n = use.longer(a.params["exchanges"])
    return [f"The foe is {condition_word(use.data, str(a.params['condition']))} {span(n)}.", *_bonus(use, a)]


def _field(use: Use, a: Active) -> list[str]:
    said, n = [], int(a.params["exchanges"])
    if a.params.get("condition"):
        name = condition_word(use.data, str(a.params["condition"]))
        time = "from next turn until the fight ends" if _long(n) else _after(1 + n)
        said.append(_first(f"{time}, every foe is {name}."))
    return said + (_bonus(use, a) if a.params.get("stat") else [])


def _trigger(use: Use, a: Active) -> list[str]:
    p, time = a.params, span(int(a.params["window"]))
    if p.get("on") == "downed":
        left = max(1, use.hp(p["heal_percent"]))
        when = time.replace(" and ", " or ")
        return [f"If an attack would take you to [[zero_hp|0 HP]] {when}, you are left with {left} HP "
                "instead, or with what you had if that was less. This works once."]  # fmt: skip
    said = [f"loses {use.takes(int(p['hits']), later=True)}"] if p.get("hits") else []
    n, name = use.longer(p.get("exchanges", 0)), condition_word(use.data, str(p.get("condition", "")))
    if p.get("condition") and _costs_hits(use.data, str(p["condition"])):
        said.append(f"is {name} for {count(n, 'turn')}, starting with the turn of its attack")
    elif p.get("condition") and n > 1:  # Put on at the turn's end: one of 1 turn is over at once.
        turns = f"{n - 1} turns" if n > 2 else "turn"
        said.append(
            f"is {name} for the rest of the fight"
            if _long(n)
            else f"is {name} for the {turns} after its attack"
        )
    first = f"The first foe that attacks you {time.replace(' and ', ' or ')} {' and '.join(said)}."
    return [f"{first} This happens even if its attack does no damage. It works once."]


def _slip(use: Use, a: Active) -> list[str]:
    return [_first(f"{span(int(a.params['blows']))}, attacks do no damage to you.")]


def _retaliate(use: Use, a: Active) -> list[str]:
    time, does = span(int(a.params["exchanges"])), []
    if a.params["hits"]:
        does.append(f"loses {use.takes(int(a.params['hits']), later=True)}")
    if name := str(a.params.get("condition", "")):
        turns = _at_the_end(use.data, name, use.longer(a.params["turns"]))
        does += [f"is {condition_word(use.data, name)} {turns}"] if turns else []
    return [_first(f"{time}, each foe that attacks you {listed(does)}, even if its attack does no damage.")]


def _narrow(use: Use, a: Active) -> list[str]:
    return [_first(f"{span(int(a.params['exchanges']))}, only the first foe on the list that attacks can "
                   f"reach you.")]  # fmt: skip


def _deflect(use: Use, a: Active) -> list[str]:
    n, hits = int(a.params["blows"]), use.foes(int(a.params["hits"]))
    which = "each attack" if _long(n) else "the first attack" if n == 1 else f"each of the first {n} attacks"
    each = "" if _long(n) else " each turn"
    return [_first(f"{span(int(a.params['exchanges']))}, {which} on you{each} hits another foe instead, "
                   f"which loses {hits}. If there is no other foe, the attacker loses it. "
                   f"{ATTACKER}")]  # fmt: skip


def _tether(use: Use, a: Active) -> list[str]:
    return [f"For the rest of the fight, the foe loses {use.takes(int(a.params['hits']), later=True)} "
            "at the end of each turn in which an attack takes HP from you."]  # fmt: skip


def _regrow(use: Use, a: Active) -> list[str]:
    n = int(a.params["exchanges"])
    when = "each turn, for the rest of the fight" if _long(n) else span(n)
    per = f" for each foe that is {condition_word(use.data, a.params['per'])}" if a.params.get("per") else ""
    said = [f"You heal {use.hp(a.params['percent'])} HP{per} at the end of {when}."]
    if a.params.get("ally"):
        said.append(f"Your companion gets {companion_hits(int(a.params['ally']))} back each time too.")
    return said


def _sustain(use: Use, a: Active) -> list[str]:
    return ["If an attack would take you to [[zero_hp|0 HP]] later in this fight, you are left with 1 HP "
            "instead. This works once in each fight."]  # fmt: skip


def _cleanse(use: Use, a: Active) -> list[str]:
    if int(a.params["count"]) == 1:
        return ["If you are [[exhausted|Exhausted]], you no longer are. If you are not, but are "
                "[[strained|Strained]], one of your stats no longer is."]  # fmt: skip
    return [f"If you are [[exhausted|Exhausted]] or [[strained|Strained]], this ends it. It ends up to "
            f"{a.params['count']} of these at once; each Strained stat counts as one."]  # fmt: skip


def _summon(use: Use, a: Active) -> list[str]:
    n, foe = int(a.params["exchanges"]), "the first foe on the list that is still in the fight"
    return [f"At the end of {span(n)}, {foe} loses {use.takes(int(a.params['hits']), later=True)}."
            .replace("At the end of for the rest", "At the end of each turn, for the rest")]  # fmt: skip


def _spread(use: Use, a: Active) -> list[str]:
    n, name = int(a.params["foes"]), condition_word(use.data, str(a.params["condition"]))
    others = "one other foe" if n == 1 else f"up to {n} other foes"
    verb = "becomes" if n == 1 else "become"
    return [f"If the foe is {name} after your attack, {others} {verb} {name} too, for as many turns."]


def _chain(use: Use, a: Active) -> list[str]:
    n = int(a.params["foes"])
    who = "One other foe that has" if n == 1 else f"Up to {n} other foes that have"
    same = "It" if n == 1 else "One of them"
    both = f" {same} can be the other foe above, which then loses {use.takes(2)}." if _others(use) else ""
    lose = f"loses {use.takes(1)}" if n == 1 else f"lose {use.takes(1)} each"
    return [f"{who} a [[condition|condition]] {lose}.{both}"]


def _drain(use: Use, a: Active) -> list[str]:
    heal = f"you heal {use.hp(a.params['percent'])} HP for every {use.damage(1)} HP, or part of it, that "
    heal += "the foe you choose loses."
    return [_first(f"{_when(use, a)}{heal}")]


def _detonate(use: Use, a: Active) -> list[str]:
    name, per = condition_word(use.data, str(a.params["condition"])), int(a.params["hits_per"])
    return [f"If the foe is already {name}, it loses {use.more(per)} for each turn it would still "
            f"have been {name}, counting this turn, up to {use.damage(int(a.params['max']))} more. It "
            f"is then no longer {name}."]  # fmt: skip


def _execute(use: Use, a: Active) -> list[str]:
    left = use.foes(int(a.params["at_most"]))
    return [f"If that leaves the foe with {left} or less, it is out of the fight. {LIMIT}"]


def _things(use: Use, a: Active, n: int) -> str:
    row = use.data.counts[str(a.params["count"])]
    return f"{n} [[count_{a.params['count']}|{_noun(row, n)}]]"


def _noun(row: Any, n: int) -> str:
    return str(row.one if n == 1 else row.name.lower())


def _charge(use: Use, a: Active) -> list[str]:
    thing = _things(use, a, int(a.params["add"]))
    if a.params.get("on") == "hurt":
        return [
            f"For the rest of the fight, each turn in which an attack takes HP from you gives you {thing}."
        ]
    return [f"You get {thing}. You can have {a.params['limit']} at most."]


def _release(use: Use, a: Active) -> list[str]:
    row = use.data.counts[str(a.params["count"])]
    each = f"[[count_{a.params['count']}|{row.one}]]"
    return [f"The foe loses {use.more(1)} for each {each} you have. This uses them up, but never more "
            "than it takes to put the foe out of the fight."]  # fmt: skip


def _side(use: Use, side: dict[str, Any], first: str) -> list[str]:
    """What one side of a stance does each turn, as parts of a sentence."""
    data, gives = use.data, side.get("gives", {})
    said = []
    if n := gives.get("defence"):
        said.append(
            f"each attack does about {use.blow_hp(abs(n))} HP {'less' if n > 0 else 'more'} damage to you"
        )
    if n := gives.get("attack"):
        said.append(f"your attacks get {adds(n)} to hit")
    if climb := side.get("climbs"):
        by, to, attack = climb["by"], climb["to"], climb["stat"] == "attack"
        said.append(
            f"your attacks get {adds(by)} to hit, and {adds(by)} more after each turn, up to {adds(to)}"
            if attack else
            f"each attack does about {use.blow_hp(by)} HP less damage to you, and this grows after each "
            f"turn, up to {use.blow_hp(to)} HP"
        )  # fmt: skip
    if put := side.get("strikers"):
        time = _at_the_end(data, put["condition"], int(put["exchanges"]))
        said.append(f"each foe that attacks you is {condition_word(data, put['condition'])} {time}")
    if side.get("pays"):
        said.append(f"you lose {use.hp(side['pays'])} HP at the end of each turn, but never your last HP")
    if side.get("heals"):
        said.append(f"you heal {use.hp(side['heals'])} HP at the end of each turn")
    if side.get("no_heal"):
        said.append("nothing can heal you")
    if stock := side.get("gain"):
        word = f"[[count_{stock}|{data.counts[stock].one}]]"
        said.append(f"you get 1 {word} at the end of each turn, up to {data.counts[stock].max}")
    if stock := side.get("spend"):
        word, hit = data.counts[stock].one, "a [[good_hit|good hit]]"
        said.append(f"{hit} uses up 1 {word} to make the foe lose {use.more(1)}, if the foe is still "
                    f"in the fight. When you have none left, you change back to {first}")  # fmt: skip
    if side.get("sure_flee"):
        said.append("you can [[get_away|run away]] without a roll")
    bars = {
        "mana": "you can't use any other skill that costs mana",
        "guard": "you can't block on later turns",
    }
    return said + [bars[b] for b in side.get("bars", [])]


def _stance(use: Use, a: Active) -> list[str]:
    sides = [(s["name"], _side(use, s, str(a.params["sides"][0]["name"]))) for s in a.params["sides"]]
    ends = "use another skill that changes how you fight, or the fight ends."
    if len(sides) == 1:
        name, does = sides[0]
        return [
            f"You change how you fight. This is called {name}.",
            f"While it lasts: {'; '.join(does)}.",
            f"It lasts until you use this skill again, {ends}",
        ]
    one, two = sides
    return [
        f"You change how you fight. Use the skill once for {one[0]}, and again for {two[0]}. Each use after "
        "that switches between them.",
        *(f"{name}: {'; '.join(does)}." for name, does in sides),
        f"It lasts until you {ends}",
    ]


def _shell(use: Use, a: Active) -> list[str]:
    p, shell = a.params, "[[shell|shell]]"
    if p.get("overheal"):
        return [f"If it heals more than you need, the rest becomes a {shell} of up to {use.hp(p['to'])} HP."]
    said = [f"You get a {shell} of {use.hp(p['percent'])} HP."]
    if int(p.get("to", 0)) > int(p["percent"]):
        said.append(f"Use the skill again to add {use.hp(p['percent'])} HP to it, up to {use.hp(p['to'])}.")
    if p.get("regrow"):
        said.append(f"It gets {use.hp(p['regrow'])} HP back at the end of each turn, until it is used up.")
    if p.get("fallen"):
        said.append(f"Each time a foe falls, it gets {use.hp(p['fallen'])} HP more.")
    if burst := p.get("burst"):
        n = int(burst["exchanges"])
        when = "that turn" + (f" and the next{f' {n - 1} turns' if n > 2 else ''}" if n > 1 else "")
        said.append(f"When attacks use it up, each foe that attacked you that turn is "
                    f"{condition_word(use.data, burst['condition'])} {when}.")  # fmt: skip
    return said


def _shed(use: Use, a: Active) -> list[str]:
    more = use.more(int(a.params["hits"]))
    return [f"If you have a [[shell|shell]], you lose it and the foe loses {more}. If the foe is out of the "
            "fight without that, you keep the shell."]  # fmt: skip


def _answer(use: Use, a: Active) -> list[str]:
    kind = "a [[heavy|heavy attack]]" if a.params["intent"] == "heavy" else "an attack"
    return [f"The first foe that makes {kind} on you this turn does no damage with it and loses "
            f"{use.takes(int(a.params['hits']), later=True)}."]  # fmt: skip


def _foresee(use: Use, a: Active) -> list[str]:
    return [f"You see the next {a.params['intents']} moves of every foe."]


def _tie(use: Use, a: Active) -> list[str]:
    n, shares = int(a.params["foes"]), a.params["shares"]
    others = "one other foe" if n == 2 else f"up to {n - 1} other foes"
    rest, get, are = ("the other", "the other gets", "the other is") if n == 2 else (
        "each of the others", "the others get", "the others are"
    )  # fmt: skip
    passes = {
        "hits": f"Once in each turn, when your attack makes one of them lose HP, {rest} loses "
                f"{use.takes(1)}. This attack counts too.",
        "conditions": f"When you give one of them a [[condition|condition]], {get} it too, for as "
                      "many turns.",
        "bleeding": f"When you make one of them {condition_word(use.data, 'bleeding')}, {are} too, "
                    "for as many turns.",
    }[str(shares)]  # fmt: skip
    return [f"The foe is tied to {others} for the rest of the fight. {passes}"]


def _later(use: Use, a: Active) -> list[str]:
    p, turns = a.params, int(a.params["turns"])
    when = f"{turns} turns from now, at the end of the turn" if turns > 1 else "At the end of next turn"
    if p["does"] == "heal":
        return [f"{when}, you heal {use.hp(p['amount'])} HP."]
    if p["does"] == "pay":
        return [f"{when}, or when the fight ends, you lose {use.hp(p['amount'])} HP, but never your last HP."]
    who = "every foe" if p.get("all") else "the first foe on the list that is still in the fight"
    said = [f"{when}, {who} loses {use.takes(int(p['amount']), later=True)}, even if it is blocking."]
    if p.get("per_guard"):
        said.append("Each turn you block until then makes it "
                    f"{use.damage(int(p['per_guard']), later=True)} HP more, up to "
                    f"{use.damage(int(p['to']), later=True)} HP.")  # fmt: skip
    return [*said, "You can't use this skill again until that happens."]


def _hasten(use: Use, a: Active) -> list[str]:
    return ["Skills you used earlier that will make foes lose HP or heal you on a later turn do it now."]


def _pass_debt(use: Use, a: Active) -> list[str]:
    return ["If one of your skills will take HP from you on a later turn, it no longer does, and the foe "
            f"loses {use.more(int(a.params['hits']))}."]  # fmt: skip


def _away(use: Use, a: Active) -> list[str]:
    back = use.data.condition_of(AWAY)
    said = [f"The foe is {condition_word(use.data, AWAY)} {span(use.longer(a.params['exchanges']))}."]
    if back is not None and back.then:
        said.append(f"When it comes back, it is {condition_word(use.data, back.then)} for "
                    f"{count(back.then_exchanges, 'turn')}.")  # fmt: skip
    return said


def _hold(use: Use, a: Active) -> list[str]:
    turns = a.params["turns"]
    said = [f"You lose no HP to this turn's attacks now. You lose that HP over the next {turns} turns "
            "instead, in about equal parts, at the end of each."]  # fmt: skip
    if a.params.get("companion"):
        said.insert(0, "Attacks on your companion this turn hit you instead.")
    return said


def _ease(use: Use, a: Active) -> list[str]:
    return ["If one of your skills has put off HP that you will lose on later turns, you lose "
            f"{a.params['percent']} % less of it."]  # fmt: skip


def _undo(use: Use, a: Active) -> list[str]:
    return ["You get back the HP that you lost last turn. This works once in each fight."]


def _body(use: Use, a: Active) -> list[str]:
    p, name = a.params, a.params["name"]
    said = [f"A {name} stands with you. It takes the first attack on you each turn that you don't block "
            f"fully, so that attack does no damage to you. After {count(int(p['blows']), 'attack')}, it is "
            "gone."]  # fmt: skip
    if p["every"]:
        often = {
            1: "each turn",
            2: "every second turn, counting this one",
            3: "every third turn, counting this one",
        }.get(p["every"], f"every {p['every']} turns")
        said.append(
            "While it is there, the first foe on the list that is still in the fight loses "
            f"{use.takes(1, later=True)} at the end of {often}."
        )
    if p.get("fallen"):
        said.append("You can't use this until a foe has fallen in the fight.")
    return [*said, "You can have one helper like this at a time."]


def _mend_body(use: Use, a: Active) -> list[str]:
    n = int(a.params["blows"])
    return [f"If your {a.params['noun']} is with you, it can take {count(n, 'more attack')}, up to "
            f"{a.params['most']}."]  # fmt: skip


def _spend_body(use: Use, a: Active) -> list[str]:
    who = "every other foe" if a.params.get("others") else "the foe"
    n = int(a.params["hits"])
    lost = use.takes(n) if a.params.get("others") else use.more(n)
    return [f"If your {a.params['noun']} is with you, it is gone and {who} loses {lost}."]


def _lay(use: Use, a: Active) -> list[str]:
    to = str(a.params["to"])
    if to == PLAIN:
        return [_first(f"{_when(use, a)}the ground turns back to normal.")]
    return [_first(f"{_when(use, a)}the fight is now on {_ground(use.data, to)}, for the rest of the fight "
                   "or until something changes it.")]  # fmt: skip


def _worst(use: Use, a: Active) -> list[str]:
    name, n = str(a.params["condition"]), use.longer(a.params["exchanges"])
    said = [f"The foe is {condition_word(use.data, name)} {span(n)}."]
    other = [
        f"On {_ground(use.data, g)}, it is {condition_word(use.data, row.worst.condition)} instead."
        for g, row in use.data.grounds.items()
        if row.worst is not None and row.worst.condition != a.params["condition"]
    ]
    return said + other


def _throw(use: Use, a: Active) -> list[str]:
    return [f"The foe is thrown into the next foe, which loses {use.takes(int(a.params['hits']))}, even if "
            "it is blocking."]  # fmt: skip


def _nothing(use: Use, a: Active) -> list[str]:
    """Said elsewhere on the card: in the first line, the roll's results or the cost."""
    return []


LINES: dict[str, Callable[[Use, Active], list[str]]] = {
    "condition": _put_on,
    "extra_hit": _more_hits,
    "ignore_guard": _nothing,
    "slip": _slip,
    "retaliate": _retaliate,
    "drain": _drain,
    "regrow": _regrow,
    "sustain": _sustain,
    "cleanse": _cleanse,
    "bonus": _bonus,
    "extra_move": _nothing,
    "spread": _spread,
    "chain": _chain,
    "tether": _tether,
    "blood_price": _nothing,
    "sure_flee": _nothing,
    "detonate": _detonate,
    "execute": _execute,
    "steal": _steal,
    "trigger": _trigger,
    "field": _field,
    "summon": _summon,
    "overdrive": _nothing,
    "charge": _charge,
    "release": _release,
    "stance": _stance,
    "shell": _shell,
    "shed": _shed,
    "answer": _answer,
    "foresee": _foresee,
    "tie": _tie,
    "later": _later,
    "hasten": _hasten,
    "pass_debt": _pass_debt,
    "away": _away,
    "hold": _hold,
    "ease": _ease,
    "undo": _undo,
    "body": _body,
    "mend_body": _mend_body,
    "spend_body": _spend_body,
    "ground": _lay,
    "worst": _worst,
    "throw": _throw,
    "own": own_lines.own_lines,  # By what it `does`.
    "story": _nothing,  # No rule runs it.
    "narrow": _narrow,
    "deflect": _deflect,
}


# The lead: what it is for -----------------------------------------------------------------------------------

_FOR_FOE = {  # What a condition is for, by its rule.
    "no_blow": "stop it from attacking",
    "lose_hit": "make it lose HP each turn",
    "half_blow": "weaken its attacks",
    "no_guard": "stop it from blocking well",
    "slowed": "weaken its attacks",
    "weakened": "weaken its attacks",
    "strays": "make it miss",
}
_FOR = {
    "slip": "take no damage",
    "retaliate": "make foes that attack you lose HP",
    "drain": "heal",
    "regrow": "heal over time",
    "sustain": "survive an attack that would take you to 0 HP",
    "cleanse": "stop being Exhausted or Strained",
    "extra_move": "make a second move",
    "chain": "hit other foes that have a condition",
    "tether": "make it lose HP when you are hurt",
    "execute": "finish it if it is nearly out",
    "summon": "call something that makes foes lose HP",
    "charge": "build up for a later attack",
    "stance": "change how you fight",
    "shell": "protect yourself from later attacks",
    "answer": "turn a foe's attack against it",
    "foresee": "see what the foes will do",
    "tie": "tie foes together",
    "hasten": "make waiting skills work now",
    "hold": "put off the damage",
    "ease": "lose less of the HP you put off",
    "undo": "get back lost HP",
    "body": "call a helper that takes attacks for you",
    "mend_body": "repair your helper",
    "ground": "change the ground",
    "throw": "throw it into another foe",
    "narrow": "let only one foe reach you",
    "deflect": "turn attacks on you against other foes",
}
_BONUS_FOR = {
    "attack": "make your next attacks surer",
    "defence": "take less damage",
    "check": "make your next moves surer",
    "mend": "heal more",
}


def _purposes(use: Use) -> list[str]:
    """What the skill is for beyond its kind, for the lead, each once."""
    data, found = use.data, []
    for a in use.acts:
        p = a.params
        foe = use.skill.form not in effects.SELF_FORMS
        if a.kind in ("condition", "steal", "worst", "field") and p.get("condition"):
            known = data.condition_of(str(p["condition"]))
            effect = _FOR_FOE[known.effect] if known is not None else ""
            found.append(effect if foe and a.kind != "field" and not p.get("all") else _of_all(effect))
        elif a.kind == "later":
            found.append({"hits": "make a foe lose HP later", "heal": "heal later"}.get(p["does"], ""))
        elif a.kind == "trigger":
            found.append(_FOR["sustain" if p["on"] == "downed" else "retaliate"])
        elif a.kind == "spread":
            found.append("pass a condition on to other foes")
        elif a.kind == "own" and p["does"] in ("every", "stop"):
            known = data.condition_of(str(p["condition"]))
            effect = _FOR_FOE[known.effect] if known is not None else ""
            found.append(effect if p["does"] == "stop" else _of_all(effect))
        elif a.kind == "own":
            found.append(own_lines.FOR.get(p["does"], ""))
        else:
            found.append(_FOR.get(a.kind, ""))
        if a.kind in ("bonus", "field", "steal") and p.get("stat") in _BONUS_FOR:
            found.append(_BONUS_FOR[p["stat"]])
    return list(dict.fromkeys(f for f in found if f))


def _of_all(effect: str) -> str:
    many = f"{effect} ".replace(" from it ", " from foes ").replace(" its ", " the foes' ")
    return many.replace(" it ", " foes ").strip()


def _more_when(use: Use, a: Active) -> str:
    """When an attack takes more HP than the card's number, for the lead."""
    if a.kind == "extra_hit":
        return (
            plain(_when(use, a))
            .removeprefix("If ")
            .replace("the foe is", "it is")
            .replace("the foe's", "its")
            .removesuffix(", ")
        )
    if a.kind == "detonate":
        return f"it is already {plain(condition_word(use.data, str(a.params['condition'])))}"
    if a.kind == "own" and a.params["does"] == "spend_all":
        return f"you have {_noun(use.data.counts[str(a.params['count'])], 2)}"
    if a.kind == "own":
        return own_lines.MORE_WHEN.get(str(a.params["does"]), "")
    if a.kind == "release":
        return f"you have {_noun(use.data.counts[str(a.params['count'])], 2)}"
    if a.kind == "spend_body" and not a.params.get("others"):
        return f"your {a.params['noun']} is with you"
    return {"shed": "you have a shell", "pass_debt": "you owe HP"}.get(a.kind, "")


def _lead(use: Use, hits: int = 0, others: int = 0) -> str:
    """What the skill is for, in one line, and when an attack does better."""
    form, wants = use.skill.form, _purposes(use)
    first, last, when = {"mend": "heal", "move": "" if wants else "get out of the fight"}.get(
        str(form), "block"
    ), "", ""  # fmt: skip
    if form in ATTACKS:
        first = "attack one foe"
        first += " for more damage than usual" if hits > use.data.combat.attack_hits["success"] else ""
        last = "hit others too" if others else ""
        when = next((w for a in use.acts if (w := _more_when(use, a))), "")
    elif form == "bind":
        first = (
            "send one foe out of the fight for a while" if use.has("away") else "stop one foe from attacking"
        )
        wants = [w for w in wants if w != "stop it from attacking"]
    elif form == "mend":
        wants = [w for w in wants if not w.startswith("heal")]
    if last and "hit other foes that have a condition" in wants[:2]:
        last = ""
    said = f"{_first(listed([w for w in (first, *wants[:2], last) if w]))}."
    more = "even more" if hits > use.data.combat.attack_hits["success"] else "more"
    return f"{said} It loses {more} HP if {when}." if when else said


# The whole card ---------------------------------------------------------------------------------------------


def skill_card(state: GameState, data: GameData, skill_id: str) -> Card | None:
    """The card of a skill as this character would use it, with how it has grown (D-258); None for one that
    has no words yet."""
    made = _ungrown_card(state, data, skill_id)
    return growth_cards.with_growth(state, data, skill_id, made) if made is not None else None


def _ungrown_card(state: GameState, data: GameData, skill_id: str) -> Card | None:
    skill = skill_data(state, data, skill_id)
    if skill is None or by_hand(state, data, skill):
        return None
    use, own = in_use(state, data, skill), written(state, skill) is not None
    can = can_do(state, data, skill_id)
    if skill.form in ("sense", "shape") and not own:
        return _with_can(can, _with_stat(use, _story_card(use)))
    made = rule_card(state, data, skill)
    made = _with_story(use, made) if skill.id in SAYS and not own else made
    return _with_can(can, _with_weapon(use, _with_stat(use, made)))


ROLLS = "You roll"
WORKS_WITH = "Works with"
HELD = "In your hand now"


def _with_stat(use: Use, made: Card) -> Card:
    """The card with the stat that a roll with the skill uses, after its price (MF20.S5): the affinity sets
    it, not the character's best (`traits.rolled_stat`). A fight's choice names it among the parts of its
    modifier. The class rules let the narrator pick, so their cards say nothing."""
    outside = bool(_outside(use)) and use.skill.form != "mend"  # A Mend outside one never rolls.
    if not affinity.on(use.state) or not ("rolls" in made or outside):
        return made
    said = f"{'' if 'rolls' in made else 'Outside a fight, '}{_stat_words(use)}"
    facts = list(made.get("facts", []))
    after = next((i for i, (name, _) in enumerate(facts, 1) if name == "Cost"), 0)
    return {**made, "facts": [*facts[:after], [ROLLS, said], *facts[after:]]}


def _with_weapon(use: Use, made: Card) -> Card:
    """The card of a skill that works with the weapon in hand, with which weapons will do (D-316)."""
    if not in_hand.works_with_weapon(use.data, use.skill):
        return made
    now = in_hand.holds(use.state, use.data)
    said = f"Any weapon you hold, your own or a conjured one. A hammer works as well as a blade. {HELD}: "
    said += f"{now}." if now else "nothing."
    if not now:
        said += f" {in_hand.lies(use.state, use.data)}".rstrip()
    return {**made, "facts": [*made.get("facts", []), [WORKS_WITH, said]]}


def _stat_words(use: Use) -> str:
    if (magic := use.skill.weapon) is not None:
        stat, what = magic.grows_with, "weapon" if magic.makes else "edge"
        return (
            f"Vigor for a strong attack or Agility for a quick one. Your {use.state.stats[stat]} "
            f"{stat.capitalize()} adds {weapon_magic.grown(use.state, magic)} to the damage of the {what}: 1 "
            f"at {magic.grows_from}, and 1 more for every {magic.grows_each} after that, up to "
            f"{magic.grows_most}."
        )
    of = use.data.affinity_rules.stat_of
    mine = {a: of[a] for a in use.skill.affinities if a in of}
    if not mine or use.stat is None:
        return "the stat that fits how you use it, such as Vigor for force or Agility for speed."
    now = f"{use.stat.capitalize()}. Yours is {use.state.stats[use.stat]}."
    names = {a: use.data.affinities.label(a) for a in mine}
    if len(set(mine.values())) > 1:
        each = listed([f"{stat.capitalize()} for {names[a]}" for a, stat in mine.items()])
        return f"{now} This skill uses the higher of two stats: {each}."
    if set(mine) & {"arcane", "conjuring"}:
        own = [s.name for s in use.data.skills if s.weapon is not None and set(s.affinities) & set(mine)]
        return f"{now} {listed(own)}, a weapon attack, uses Vigor or Agility."
    return f"{now} All {listed(list(names.values()))} skills use it."


CAN = "What it can do"
# A reader took "When: In a fight" to forbid the ideas that the line above it gives (D-251, D-254).
IDEAS = "To try another idea with it, in a fight or outside one, type it."


def _with_can(can: str, made: Card) -> Card:
    """The card with what the skill does to the world and what to try it on, if it has a line (D-251)."""
    if not can:
        return made
    facts = [[k, _at_any_time(v) if k == "When" else v] for k, v in made.get("facts", [])]
    return {**made, "facts": [[CAN, can], *facts]}


def _at_any_time(when: str) -> str:
    """When the rule on the card works, and that an idea is not held to it. A skill nobody uses stays so."""
    if when.startswith("You don't use"):
        return when
    return f"{when.replace('Outside fights only.', 'Outside fights.')} {IDEAS}"


def rule_card(state: GameState, data: GameData, skill: Skill, stat: str | None = None) -> Card:
    """What the rules alone say of a skill with a use in a fight; `stat` is what the move rolls, if known."""
    use = in_use(state, data, skill, stat)
    build = {"mend": mend_card, "bind": bind_card, "move": _move_card}
    form = attack_card if skill.form in ATTACKS else build.get(str(skill.form), block_card)
    made = (written(state, skill) or form)(use)
    branch = _from_branch(use, made["does"])  # An attack with a card of its own has not said this.
    return once({**made, "does": [*made["does"], *branch, *long_lines(use)]})


def in_own_hp(state: GameState, data: GameData, text: str, stat: str | None = None) -> str:
    """The text with each percent of the character's full HP, of what sizes a blow, and each hit of a foe's,
    as HP, as a card names it."""
    less = r"(\d+) % of the HP usual for your Tier"
    text = re.sub(less, lambda m: f"about {blow_hp(state, data, int(m[1]))} HP", text)
    text = re.sub(r"(\d+) % of your max HP", lambda m: f"about {hp(state, int(m[1]))} HP", text)
    return _hits_in_hp(Fighter(state, data, stat), text).replace(" %", "\u00a0%")


def _hits_in_hp(hers: Sized, text: str) -> str:
    """A long version's text from the data, which counts hits, with what each foe loses in HP. What comes at a
    turn's end or answers an attack is `later` (`Sized`); a hit by another foe is that foe's size."""
    text = text.replace("fewest hits left", "least HP left")
    text = text.replace("The first hit it loses does not", "The first time it loses HP does not")
    text = re.sub(r"(\d+) hits? back", lambda m: f"{companion_hits(int(m[1]))} back", text)
    if "hits another foe" in text:
        stray = r"(another foe.*?, which loses) (\d+) hits?"
        text = re.sub(stray, lambda m: f"{m[1]} {hers.foes(int(m[2]))}", text) + f" {ATTACKER}"
    later = r"((?:each foe that attacks you|each turn one foe)[^.:]*? loses) (\d+) hits?"
    text = re.sub(later, lambda m: f"{m[1]} {hers.takes(int(m[2]), later=True)}", text, flags=re.I)
    text = re.sub(
        r"(\d+) hits?( at the end of)", lambda m: f"{hers.takes(int(m[1]), later=True)}{m[2]}", text
    )
    text = re.sub(r"\b(\d+) hits?\b", lambda m: hers.takes(int(m[1])), text)
    return re.sub(r"(loses) (\d+) more\b", lambda m: f"{m[1]} {hers.more(int(m[2]))}", text)


def long_lines(use: Use) -> list[str]:
    """A skill's long version (D-210): one line on what it is, and one for each of its turns."""
    state, data, skill = use.state, use.data, use.skill
    if skill.long is None:
        return []
    return [
        "Once a fight you can cast the long version instead, for the same cost. It takes 2 turns.",
        f"Long version, turn 1: you don't roll. {in_own_hp(state, data, skill.long.casting.says)} {RUSH}",
        "Long version, turn 2: you roll. On a Triumph or a Success: "
        f"{in_own_hp(state, data, skill.long.lands.says, use.stat)} {_at_a_cost(use)}On a Failure you "
        "can try again next turn.",
        "You can put off turn 2 by blocking, for up to 2 turns. A heavy attack that costs you HP on a turn "
        "you don't block ends it, and you get half its cost back.",
    ]


def _at_a_cost(use: Use) -> str:
    """What a Success at a cost takes off a long version: a hit from what it does at once, and a turn."""
    assert use.skill.long is not None
    part, one = use.skill.long.lands, use.damage(1)
    less = [f"a foe that would lose more than {one} HP at once loses {one} HP less"] * (
        part.hits + part.aimed > 1
    )
    return f"On a Success at a cost, {listed([*less, 'each number of turns is 1 smaller, but never 0'])}. "


RUSH = "The next attack of one foe becomes a [[heavy|heavy attack]]."


def in_use(state: GameState, data: GameData, skill: Skill, stat: str | None = None) -> Use:
    if skill.weapon is not None and weapon_magic.makes(skill):  # Its own hits are the new weapon's.
        made = {"conjured": skill.weapon.makes[0], "conjured_by": skill.id, "edge_attacks": 0}
        state = state.model_copy(update=made)
    acts = [a for a in effects.active(state, data, skill) if effects.carries(skill, a.kind)]
    if skill.weapon is not None:
        stat = rolled_stat(state, data, skill.id, stat or "", "attack")
    elif stat is None and affinity.on(state) and skill.affinities:  # What it always rolls (MF11.S5b).
        stat = rolled_stat(state, data, skill.id, "")
    return Use(state, data, skill, acts, stat)


def _added_up(acts: Sequence[Active]) -> list[Active]:
    """The effects with two equal bonuses as one of twice the size: both work at once (`effects.bonus_of`),
    and two lines with the same words read as one said twice (MF20.S5)."""
    found: list[Active] = []
    for a in acts:
        same = [i for i, b in enumerate(found) if a.kind == b.kind == "bonus" and a.params == b.params]
        twin = next(iter(same), None)
        if twin is None:
            found.append(a)
        else:
            more = {**a.params, "amount": int(a.params["amount"]) + int(found[twin].params["amount"])}
            found[twin] = replace(a, params=more)
    return found


def lines(use: Use) -> list[str]:
    """What the skill's effects do, in the order they are written."""
    said = [line for a in _added_up(use.acts) for line in LINES[a.kind](use, a)]
    return said + own_lines.BY_SKILL.get(use.skill.id, [])


def _others(use: Use) -> int:
    """The other foes an attack reaches for one hit each, as `combat._bolt_extras` counts them."""
    size = size_of(use.state, use.data, use.skill.id)
    return (size["extra_targets"] if use.skill.form == "bolt" else 0) + extra_count(
        use.state, use.data, use.skill
    )


def _from_branch(use: Use, said: Sequence[str]) -> list[str]:
    """What the Tier 2 branch adds to a good hit, as `combat._attack` puts it on (D-232), if the lines `said`
    don't have it: the skill may do the same by itself."""
    if (name := added_condition(use.state, use.data, use.skill)) is None:
        return []
    turns = use.longer(size_of(use.state, use.data, use.skill.id)["condition_exchanges"])
    line = f"The foe is {condition_word(use.data, name)} {span(turns)}."
    return [] if plain(line) in map(plain, said) else [line]


def attack_card(use: Use, lead: str = "", own: Sequence[str] = ()) -> Card:
    """An attack's card. `own` are lines for a rule of its own, which works on a Triumph or a Success."""
    state, data, skill = use.state, use.data, use.skill
    table = data.combat.attack_hits
    always = [a for a in use.acts if a.kind == "blood_price" or (a.kind == "extra_hit" and not _when(use, a))]
    hits = table["success"] + strike_plus(state, data, skill) + sum(int(a.params["hits"]) for a in always)
    through = (skill.form == "strike" and not own_paths.guard_stops(data, skill)) or use.has("ignore_guard")
    others, mine = _others(use), lines(use)
    more = [
        *(
            f"The foe is {condition_word(data, c)} {span(use.longer(hit_length(data, c)))}."
            for c in hit_conditions(state, data, skill)
        ),
        *_from_branch(use, mine),
        *mine,
        *(
            [
                f"{others} other foes lose {use.takes(1)} each."
                if others > 1
                else f"One other foe loses {use.takes(1)}."
            ]
            * bool(others)
        ),
        *own,
    ]
    grows = len(always) > 0 or any(
        a.kind in ("detonate", "release", "shed", "pass_debt", "spend_body", "extra_hit") for a in use.acts
    )
    if through:
        past = "If the foe is [[blocking|blocking]], that doesn't protect it."
        more = [past, *(line for line in more if plain(line) != plain(past))]  # Its own lines may say it too.
    elif any(own_lines.needs_a_hit(a) for a in use.acts):
        more.append(
            "If the foe is [[blocking|blocking]], it loses HP, and the rest happens, only on a Triumph."
        )
    elif grows and not any(
        "only on a Triumph" in line for line in own
    ):  # A hit the block takes away brings none of the skill's extra ones either.
        more.append("If the foe is [[blocking|blocking]], it loses HP only on a Triumph.")
    does = [f"The foe you choose loses {use.takes(hits)}.", *more]
    plus, cost = table["triumph"] - table["success"], table["success_at_cost"]
    but = ", or none if it is blocking" if through else ""
    if len(more) > int(through):
        rolls = {
            "triumph": f"All of it, and the foe you choose loses {use.damage(plus)} more HP",
            "success": "All of it",
            "success_at_cost": f"The foe you choose loses {use.damage(cost)} HP{but}. Nothing else happens",
            "failure": "Nothing happens",
        }
        say = "Your [[roll|roll]] decides how much of this happens:"
    else:
        rolls = {
            "triumph": f"The foe loses {use.damage(hits + plus)} HP",
            "success": f"The foe loses {use.damage(hits)} HP",
            "success_at_cost": f"The foe loses {use.damage(cost)} HP{but}",
            "failure": "The foe loses no HP",
        }
        say = "Your [[roll|roll]] decides how much HP it loses:"
    return card(lead or _lead(use, hits, others), does, (say, rolls), facts_of(use, MOVE_COST))


def _less(percent: int) -> str:
    if percent >= 100:
        return "You take no damage"
    return f"You take {percent} % less damage" if percent else "You take full damage"


def blocked(state: GameState, data: GameData, skill: Skill | None) -> dict[str, int]:
    """The percent that each result of a block takes off this turn's attacks, as `combat._guard_form` does."""
    base = {o: data.combat.block_percent[o] for o in OUTCOMES}
    if skill is None:
        return base
    more = size_of(state, data, skill.id)["ward_bonus"]
    if skill.form == "wall":
        base["success_at_cost"] = base["success"]
    return {o: min(100, n + more) for o, n in base.items()}


def block_results(state: GameState, data: GameData, skill: Skill | None) -> dict[str, str]:
    return {o: _less(n) for o, n in blocked(state, data, skill).items()}


def block_card(use: Use, lead: str = "", own: Sequence[str] = ()) -> Card:
    """A block's card. `own` are lines for a rule of its own, which works on any roll."""
    does, stops = [*lines(use), *own], use.has("slip")
    if any(a.kind == "own" and a.params["does"] == "open" for a in use.acts):  # A portal (D-266).
        does.append("This happens on any roll except a Failure.")
    elif own and not stops:
        does.append("You get this whatever you roll for the block.")
    elif does and not own:
        does.append(f"{'This' if len(does) == 1 else 'All of this'} happens on any roll, even a Failure.")
    if use.skill.form == "wall":
        less = use.blow_hp(size_of(use.state, use.data, use.skill.id)["ward_bonus"])
        does.append(
            f"Unless you roll a Failure, each attack next turn does about {less} HP less damage to you."
        )
    if stops:
        return card(lead or _lead(use), does, None, facts_of(use, MOVE_COST))
    say = "You block this turn's attacks. Your [[roll|roll]] decides how much:"
    results = block_results(use.state, use.data, use.skill)
    return card(lead or _lead(use), does, (say, results), facts_of(use, MOVE_COST))


def healing(use: Use) -> tuple[int, int]:
    """HP a Mend heals in a fight on a Success, and at a cost, as `magic.mend_size` works it out."""
    own = sum(int(a.params["amount"]) for a in use.acts if a.kind == "bonus" and a.params["stat"] == "mend")
    percent = min(size_of(use.state, use.data, use.skill.id)["mend_percent"] + own, MEND_CAP)
    times = max(1, strongest(use.state, use.data, "mend_boost", "multiplier"))
    return use.hp(percent) * times, use.hp(percent // 2) * times


def mend_card(use: Use, lead: str = "", own: Sequence[str] = ()) -> Card:
    """A Mend's card. `own` are lines for a rule of its own, which works on all but a Failure."""
    full, part = healing(use)
    does = [f"You heal {full} HP.", *lines(use), *own]
    rolls = {
        "triumph": "All of it" if len(does) > 1 else f"You heal {full} HP",
        "success": "All of it" if len(does) > 1 else f"You heal {full} HP",
        "success_at_cost": f"All of it, but you heal {part} HP instead of {full}" if len(does) > 1
        else f"You heal {part} HP",
        "failure": "Nothing happens",
    }  # fmt: skip
    say = "Your [[roll|roll]] decides how much of this happens:"
    return card(lead or _lead(use), does, (say, rolls), facts_of(use, _STILL))


_STILL = f"{MOVE_COST} The foes still attack you."


def bind_card(use: Use, lead: str = "", own: Sequence[str] = ()) -> Card:
    """A Bind's card. `own` are lines for a rule of its own, which works on a Triumph or a Success."""
    state, data, skill = use.state, use.data, use.skill
    n, more = size_of(state, data, skill.id)["condition_exchanges"], extra_count(state, data, skill)
    longer = [a.params["exchanges"] for a in use.acts if a.params.get("condition") == "held"]
    n = use.longer(max([n, *longer]))
    held = [] if use.has("away") else [f"The foe you choose is [[held|Held]] {span(n)}."]
    does = [*held, *lines(use), *own]
    if more:
        does.append(f"{count(more, 'other foe is', 'other foes are')} Held for as long.")
    rolls = dict.fromkeys(("triumph", "success"), "All of it") | dict.fromkeys(
        ("success_at_cost", "failure"), "Nothing happens"
    )
    say = "Your [[roll|roll]] decides if this happens:"
    others = f"{MOVE_COST} The other foes still attack you."
    return card(lead or _lead(use), does, (say, rolls), facts_of(use, others))


NO_ATTACK = "This is your first move of the turn. It is not an attack: no foe loses HP from it."
NOTHING_GAINED = "By itself it gains you nothing: the second move is the one that you had anyway."


def _to_change(use: Use) -> list[str]:
    """That a move like Tailwind is worth more changed, with the changes of its own affinity that it takes."""
    if not affinity.on(use.state):
        return []
    names = [
        e.name
        for e in use.data.effects
        if e.affinity == use.skill.affinity
        and affinity.signature(e)
        and e.kind not in ("extra_move", "story")
        and effects.carries(use.skill, e.kind)
    ]
    if not names:
        return []
    return [
        "It is made to be changed. In a fight, type what else it should do, such as "
        f"{listed(names, 'or')}. You get that and your second move."
    ]


def _move_card(use: Use) -> Card:
    if use.has("sure_flee"):
        does = ["You get out of the fight.", "It always works. You don't roll for it.", *lines(use)]
        return card("Get out of the fight for certain.", does, None, facts_of(use, "In a fight."))
    if use.acts:  # A step: no roll, and the character stays.
        does = lines(use)
        if use.has("extra_move"):
            does.append(NO_ATTACK)
            does.append("You then make a second move, before the foes attack.")
            if all(a.kind == "extra_move" for a in use.acts):  # Tailwind and its like (D-240).
                does.append(NOTHING_GAINED)
                does += _to_change(use)
            when = "In a fight."
        else:
            when = _STILL if not use.has("slip") else MOVE_COST
        does.append("It always works. You don't roll for it. You stay in the fight.")
        return card(_lead(use), does, None, facts_of(use, when))
    bonus = size_of(use.state, use.data, use.skill.id)["move_bonus"]
    rolls = dict.fromkeys(OUTCOMES[:3], "You get away") | {"failure": "You stay, and the foes attack you"}
    return card(
        "Get out of the fight.",
        [f"You run away. The roll gets {adds(bonus)}."],
        ("Your [[roll|roll]] decides if you get away:", rolls),
        facts_of(use, MOVE_COST),
    )


def cost_words(use: Use) -> str:
    """What the skill costs this character: mana or stamina, or HP."""
    cost, more = (
        skill_cost(use.state, use.data, use.skill),
        effects.overdrive_cost(use.state, use.data, use.skill),
    )
    pool = "HP" if use.has("blood_price") else f"[[{use.skill.pool}|{use.skill.pool}]]"
    said = [f"{cost} {pool}"] if use.skill.pool and cost else []
    return " and ".join([*said, *([f"{more} HP"] if more else [])]) or "Nothing"


_OUTSIDE = {  # What a use outside a fight is for (`purposes.yaml`).
    "open": "to force open a door or another thing that is shut",
    "find": "to find something hidden",
    "cross": "to get past a gap or another thing in your way",
    "persuade": "to make a person like you better, once for each person",
}
_FOOLS = {"illusion", "mind"}  # Affinities that only work on who sees or thinks it: they force no door.
_FOOLED = "to trick someone into letting you through a door that is shut"
_LASTING = {  # The same for a spell that stays until it is used or you rest (`engine/lasting.py`).
    "speak": "ask a question with it. One later roll that uses the answer gets {bonus}",
    "scout": "look ahead with it. One later roll there gets {bonus}, or the next fight shows what the foes "
    "will do in the first {turns}",
    "endure": "choose one danger, such as the cold. It then can't hurt you",
    "pass": "use it to go by unseen, as someone else or with a thing hidden. One later roll to do it gets "
    "{bonus}",
}


def _outside(use: Use) -> list[str]:
    """What the skill does outside a fight by rule."""
    fools = bool(use.skill.affinities) and _FOOLS.issuperset(use.skill.affinities)
    said = _OUTSIDE | ({"open": _FOOLED} if fools else {})
    found = [said[p.id] for p in use.data.purposes if p.id in said and p.serves(use.skill)]
    if use.skill.form == "mend":
        times = max(1, strongest(use.state, use.data, "mend_boost", "multiplier"))
        heals = use.hp(size_of(use.state, use.data, use.skill.id)["mend_percent"]) * times
        often = "" if use.skill.limit == "week" else ", once a day"
        return [f"Outside a fight{often}. Then it only heals, {heals} HP."]
    return [f"Outside a fight, {listed(found, 'or')}."] if found else []


def _stays(use: Use) -> list[str]:
    terms = use.data.affinity_rules.lasting
    words = {"bonus": adds(terms.check_bonus), "turns": count(terms.intents, "turn")}
    return [
        f"Outside a fight, you can {_LASTING[p.id].format(**words)}. This lasts until you take a "
        "[[full_rest|full rest]] or a new day starts, and you can't do it again before then."
        for p in use.data.purposes
        if p.id in _LASTING and p.serves(use.skill)
    ]


def companion_facts(use: Use) -> list[tuple[str, str]]:
    """What the skill also does for a companion in a fight (`ally_skills.yaml`, D-181)."""
    rule = use.data.ally_skills.skills.get(use.skill.id)
    if rule is None or rule.part is None:
        return []
    many = rule.blows != 1
    attacks = f"each of the next {rule.blows} attacks" if many else "the next attack"
    turns = span(rule.exchanges) if rule.exchanges else ""
    said = {
        "mend": f"gets {companion_hits(rule.hits)} back",
        "raise": f"gets up again with {companion_hits(rule.hits)} if it is out of the fight, once in each "
        "fight",
        "shield": f"loses 1 [[companion_hits|hit]] fewer to {attacks} on it",
        "take": f"isn't hurt by {attacks} on it. You take {rule.percent} % of the damage instead",
        "steady": f"gets {adds(rule.amount)} to hit, {turns}",
        "sharpen": f"does twice as much damage with its attacks, {turns}",
        "again": "makes one more move this turn",
    }.get(rule.part)
    if said is None:
        return []
    return [("With a companion", f"On a Triumph or a Success, your [[companion|companion]] {said}.")]


def facts_of(use: Use, when: str) -> list[tuple[str, str]]:
    skill, wait = use.skill, use.skill.cooldown
    named = {str(a.params.get("condition")) for a in use.acts if a.kind != "own"} | set(
        hit_conditions(use.state, use.data, skill)
    )
    facts = [("Cost", cost_words(use)), ("When", when)]
    if wait:
        facts.append(("Wait", f"{count(wait, 'turn')}. If you use it on turn 1, you can use it again on turn "
                      f"{wait + 2}."))  # fmt: skip
    if skill.limit:
        facts.append(("Uses", f"{limit_words(skill)}."))
        if use.state.skill_notes.get(skill.id, {}).get("spent"):
            facts.append(("Now", "Ready in fights, used up outside them until a [[full_rest|full rest]]."))
    if use.has("away"):
        facts.append(
            ("Limit", "This does nothing to a foe on the turn right after it stops being Held or Away.")
        )
    elif skill.form == "bind" or "held" in named:
        facts.append(
            ("Limit", "A foe can't be [[held|Held]] again on the turn right after it stops being Held.")
        )
    facts += own_lines.path_facts(use)
    facts += companion_facts(use)
    if also := _outside(use):
        facts.append(("Also", " ".join(also)))
    return facts


# Skills for life outside fights -----------------------------------------------------------------------------


def _story(use: Use) -> list[str]:
    """What the skill does in the story: its own words, then the uses and the bonus the rules give it."""
    skill, said = use.skill, [*SAYS.get(use.skill.id, ()), *_stays(use)]
    if skill.id in HELPS:  # Any roll that names a held skill gets this for its rank.
        more = adds(5 * use.state.usable_skills.get(skill.id, 1))
        said.append(f"When you roll to {HELPS[skill.id]}, this skill can help. The roll then gets {more}.")
    return said


def _story_card(use: Use) -> Card:
    """A Sense or a Shape: what it does in the story, and for a Sense what it does in a fight."""
    lead, *does = _story(use)
    rolls = {
        "triumph": "It works",
        "success": "It works",
        "success_at_cost": "It works, but it also causes you some trouble. The story shows what",
        "failure": "It doesn't work",
    }
    say = "Outside a fight, if it could go wrong and that would matter, your [[roll|roll]] decides:"
    facts = [("Cost", f"{cost_words(use)}, each time you roll for it."), *companion_facts(use)]
    if use.skill.form == "sense":
        more = adds(size_of(use.state, use.data, use.skill.id)["sense_bonus"])
        facts += [
            ("When", "In a fight or outside one."),
            ("In a fight", "It uses your move for the [[turn|turn]], and the foes still attack you. You "
             "always roll. On a Triumph or a Success, all your later rolls against the foe you choose get "
             f"{more}, for the rest of the fight. On the other results, nothing happens."),
        ]  # fmt: skip
    else:
        facts.append(("When", "Outside fights only."))
    if also := _outside(use):
        facts.append(("Also", " ".join(also)))
    return card(lead, does, (say, rolls), [*facts])


def _with_story(use: Use, made: Card) -> Card:
    """The rule's card with what the skill also does outside fights."""
    facts, rolls = [(k, v) for k, v in made.get("facts", [])], None
    does = list(made["does"])
    if "rolls" in made:
        rolls = (made["rolls"]["say"], unmerged(made["rolls"]["rows"]))
    lead, *more = _story(use) or [made["lead"]]
    if use.skill.id in SAYS:
        does = [*more, *(f"In a fight: {line[0].lower()}{line[1:]}" for line in does)]
        rolls = (f"In a fight: {rolls[0][0].lower()}{rolls[0][1:]}", rolls[1]) if rolls else None
        facts = [("In a fight", v.removeprefix("In a fight. ")) if k == "When" else (k, v) for k, v in facts]
    return card(lead, does, rolls, [*facts])


def unmerged(rows: Sequence[Sequence[str]]) -> dict[str, str]:
    """A card's results, one for each outcome again."""
    return {o: text for names, text in rows for o, name in OUTCOME_NAMES.items() if name in _split(names)}


def _split(names: str) -> list[str]:
    return names.replace(" or ", ", ").split(", ")


def kind_words(state: GameState, data: GameData, skill: Skill) -> str:
    """The line under a skill's name: its rarity, kind and affinities."""
    names = [data.affinities.label(a) for a in skill.affinities]
    rarity = state.skill_rarity.get(skill.id, skill.rarity)
    return " · ".join([rarity.capitalize(), *([skill.form.capitalize()] if skill.form else []), *names])


# Where a card is shown --------------------------------------------------------------------------------------


def offer_text(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """What a pick says of a skill: its card, or its old line while it waits for one (S3)."""
    skill, made = skill_data(state, data, skill_id), skill_card(state, data, skill_id)
    if skill is None or made is None:
        return {"blurb": skill_words(state, data, skill_id)}
    if first := own_lines.missing_path(state, data, skill):
        made = {**made, "does": [first, *made["does"]]}
    return {"about": made, "detail": kind_words(state, data, skill)}


# What a skill is for, as the filter over the skill list asks for it (D-271, D-309 "S7c"); the words
# the player reads are the page's. The purposes that only a few named skills serve have no word there.
_FORM_USE = {
    "bolt": "Attack",
    "strike": "Attack",
    "guard": "Defend",
    "ward": "Defend",
    "wall": "Defend",
    "sense": "Sense",
    "move": "Move",
    "mend": "Heal",
    "bind": "Control",
}
_PURPOSE_USE = {"open": "Open", "mend": "Heal", "find": "Find", "cross": "Cross", "persuade": "Persuade"}
ENDS_ALL = frozenset({"end_all_curses", "freshen"})  # Their own rules end every Exhausted and Strained.


def skill_uses(data: GameData, skill: Skill) -> list[str]:
    """What the skill can be used for, by its rules, whatever it costs and whoever is there now."""
    role = _FORM_USE.get(skill.form or "")
    if role == "Attack" and own_paths.no_hit(data, skill):
        role = "Control"
    ally = data.ally_skills.skills.get(skill.id)
    kinds = {effect.kind for e in skill.effects if (effect := data.effect_of(e)) is not None}
    found = [
        role,
        "Companion" if (ally is not None and ally.part) or skill.id == "side_by_side" else None,
        "Cleanse" if skill.id in ENDS_ALL or "cleanse" in kinds else None,
        *(_PURPOSE_USE.get(p.id) for p in data.purposes if p.serves(skill)),
    ]
    return list(dict.fromkeys(use for use in found if use))


def _would_end(state: GameState, data: GameData, skill: Skill) -> list[str]:
    """The line of a cleansing skill on what it would end if it were used now; none when nothing is wrong."""
    counts = [int(a.params["count"]) for a in effects.active(state, data, skill) if a.kind == "cleanse"]
    most = len(STATS) + 1 if skill.id in ENDS_ALL else sum(counts)
    names = [
        "Exhausted" if s is None else f"Strained {s.capitalize()}" for s in effects.cleansed_now(state, most)
    ]
    return [f"Right now it would end: {listed(names)}."] if names else []


def list_text(state: GameState, data: GameData, skill: Skill) -> dict[str, Any]:
    """What the list of the character's own skills says of one."""
    made = skill_card(state, data, skill.id)
    if made is None:
        return {"fx": sheet_words(state, data, skill)}
    if now := _would_end(state, data, skill):
        made = {**made, "does": [*made.get("does", []), *now]}
    return {"about": {**made, **move_cards.noted(state, data, skill.id)}}


def lessons_card(state: GameState, data: GameData, begun: bool = True) -> dict[str, Any] | None:
    """The page's Lessons card (D-214): what the town here teaches, by affinity, or where to find a town.
    None before the story has `begun`, when nobody can take a lesson yet."""
    if not affinity.on(state) or not begun:
        return None
    terms, why = data.affinity_rules.lessons, lessons.refusal(state, data)
    says = (
        f"Teachers here know every Common skill of your affinities. A lesson costs "
        f"{format_cp(terms.price_cp)}, or {format_cp(terms.everyday_cp)} for everyday magic. No turn passes."
    )
    if why:
        away = "Teachers in towns sell the other Common skills of your affinities, for little coin. "
        return {"says": away + f"Towns: {', '.join(lessons.towns(data))}.", "groups": []}
    return {
        "says": says,
        "groups": [
            {
                "affinity": data.affinities.label(name),
                "skills": [
                    {
                        "id": s.id,
                        "name": s.name,
                        "price": format_cp(cost := lessons.price(data, s)),
                        "can_pay": state.purse_cp >= cost,
                        **offer_text(state, data, s.id),
                    }
                    for s in row
                ],
            }
            for name, row in lessons.taught(state, data).items()
        ],
    }
