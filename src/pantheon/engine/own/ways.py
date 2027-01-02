"""One way to grow for each of the 27 affinities (MF18.S7e, D-258; docs/specs/affinity-growth.md): what each
does in a fight. What it does outside one is told by the narrator, but for the few rules at the file's end.

A way is a row of `world/data/skill_growth.yaml` with an `affinity`. Its rule here is asked at the same
moments as a skill's own (`parts.Path`), once for each skill that has it, so each skill counts for itself. The
row a rule gets is made from both (`_row`): its id is `<skill>__<way>`, under which it also keeps what
outlasts a fight.

A way works on a Success or a Triumph with its skill (`went`). What it takes is no attack. "The foe" is the
one the skill is used on; for a skill aimed at nobody it is the first foe that attacks this turn, or the one
of those that the player names. What the player says comes with the move, in `fight_move`'s `grown.says`:
words of the row's `says`, foes' ids, or for One Small Thing the thing itself (`check`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache
from typing import TYPE_CHECKING, Any, ClassVar

from pantheon.engine import skill_growth
from pantheon.engine.affinity import on as affinity_on
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import CLEAN
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Path,
    Turn,
    aimed,
    fight_of,
    heal,
    lose_hp,
    may_stop,
    note,
    remember,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill, Way

if TYPE_CHECKING:
    from pantheon.engine.effects import Active
    from pantheon.engine.tools import FightMove

HEAVY, STRIKE, ELITE = "heavy", "strike", "elite"
HANDS = "hands"  # On the fight: the fallen foes that have given their dead hand, for all the skills together.
SCARED = "scared"  # On a foe: the turn a ghost scared it. No other ghost can in this fight.
STOPPED = "stopped"  # On a foe: `parts.may_stop` reads it.
THING = 40  # The most letters of a small thing's name.


@lru_cache(maxsize=256)
def _made(
    skill_id: str, way_id: str, name: str, affinity: str, params: tuple[tuple[str, int], ...]
) -> OwnThing:
    return OwnThing(
        id=f"{skill_id}__{way_id}",
        affinity=affinity,
        name=name,
        skills=(skill_id,),
        params=dict(params),
        text=name,
    )


def _row(skill_id: str, way: Way) -> OwnThing:
    return _made(skill_id, way.id, way.name, str(way.affinity), tuple(way.params.items()))


def of_skill(state: GameState, data: GameData, skill_id: str) -> Way | None:
    """The affinity's way this skill has, if it has one."""
    grown = state.skill_growth.get(skill_id)
    if grown is None or data.skill_growth is None:
        return None
    return next((w for i in grown.ways if (w := data.skill_growth.way(i)).affinity is not None), None)


def running(state: GameState, data: GameData) -> list[tuple[Path, OwnThing]]:
    """The affinities' ways that the held skills have, each with its row."""
    if not state.skill_growth or data.skill_growth is None or not affinity_on(state):
        return []
    found: list[tuple[Path, OwnThing]] = []
    for skill_id in state.skill_growth:
        if skill_id in state.skills and (mine := rule_of(state, data, skill_id)) is not None:
            found.append(mine)
    return found


def rule_of(state: GameState, data: GameData, skill_id: str) -> tuple[GrownWay, OwnThing] | None:
    """The rule and the row of a held skill's own way."""
    way = of_skill(state, data, skill_id) if skill_id in state.skills else None
    return (RULES[way.id], _row(skill_id, way)) if way is not None else None


type Ruled = tuple[GrownWay, OwnThing, Way]


def rules_of(state: GameState, data: GameData, skill_id: str) -> list[Ruled]:
    """Every way with a rule here that a held skill has: its affinity's own, and those written for the skill
    alone (`own/skill_ways.py`), each with its row."""
    from pantheon.engine.own import evolutions, skill_ways

    if not affinity_on(state):
        return []
    found, way = rule_of(state, data, skill_id), of_skill(state, data, skill_id)
    mine: list[Ruled] = [(*found, way)] if found is not None and way is not None else []
    return [
        *mine,
        *skill_ways.rules_of(state, data, skill_id),
        # No growth, but its words are said the same way (D-327).
        *evolutions.rules_of(state, data, skill_id),
    ]


def _fights(state: GameState, data: GameData, skill_id: str) -> list[Ruled]:
    """Those of its ways that do something in a fight for this skill."""
    from pantheon.engine.traits import plain_skill

    skill = plain_skill(state, data, skill_id)
    if skill is None:
        return []
    return [r for r in rules_of(state, data, skill_id) if skill_growth.in_fights(data, skill, r[2])]


# What the rules read ----------------------------------------------------------------------------------------


def _key(row: OwnThing, what: str) -> str:
    return f"{what}:{row.id}"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _turn_key(row: OwnThing, what: str, turn: int) -> str:
    """Where what is there for one turn stands. A skill used every turn sets the next one while this one's is
    still to come, so odd and even turns are kept apart."""
    return _key(row, f"{what}{turn % 2}")


def _set_next(sim: Simulation, row: OwnThing, what: str, tag: str, foe: Foe | None = None) -> None:
    """It is there through the next turn, on the fight or on a foe."""
    turn = _now(sim.state) + 1
    note(sim, _turn_key(row, what, turn), turn, foe, tag=tag)


def _is_set(state: GameState, row: OwnThing, what: str, foe: Foe | None = None, ahead: int = 0) -> bool:
    """Whether it is there this turn, or so many turns ahead."""
    if state.fight is None:
        return False
    turn = _now(state) + ahead
    return (state.fight.own if foe is None else foe.own).get(_turn_key(row, what, turn)) == turn


def _said(state: GameState, row: OwnThing) -> list[str]:
    """What the player said about it with this move."""
    use = state.fight.way_use if state.fight is not None else None
    return use.says.get(row.skills[0], []) if use is not None else []


def _word(state: GameState, row: OwnThing, *of: str) -> str | None:
    return next((w for w in _said(state, row) if w in of), None)


def _named(state: GameState, row: OwnThing, among: Iterable[Foe] | None = None) -> Foe | None:
    """The foe the player named, if it is one of these."""
    said = _said(state, row)
    return next((f for f in (fight_of(state).standing if among is None else among) if f.id in said), None)


def _points(state: GameState, data: GameData, foe: Foe) -> int:
    from pantheon.engine import combat  # It is built on this package.

    return combat.blow_percent(state, data, foe)


def _attackers(state: GameState, data: GameData) -> list[Foe]:
    return [f for f in fight_of(state).standing if _points(state, data, f) > 0]


def _first(state: GameState, data: GameData, row: OwnThing) -> Foe | None:
    """The foe that attacks first this turn, or the one of them the player counts as the first."""
    coming = _attackers(state, data)
    return _named(state, row, coming) or next(iter(coming), None)


def _lowest(foes: Iterable[Foe]) -> Foe | None:
    return min(foes, key=lambda f: f.hp, default=None)


def _cut(percent: int, less: int) -> int:
    return percent * (100 - less) // 100


def kind_of(foe: Foe) -> str:
    """What a foe is one of: its creature, else its kind, else its name."""
    return foe.creature or foe.kind or foe.name.casefold()


def _kind_name(state: GameState, data: GameData, foe: Foe) -> str:
    known = state.creatures.get(foe.creature or "")
    kind = next((k.name for k in data.foes if k.id == foe.kind), None) if foe.kind else None
    return known.name if known is not None else kind or foe.name


# The rules --------------------------------------------------------------------------------------------------


class GrownWay(Path):
    """One affinity's way. `went` is its skill having worked, `failed` its skill having failed."""

    foes = False  # It lets the player name a foe with any skill, not only with one that is aimed at nobody.
    free_text = False  # What the player says is no word of a list.
    later: tuple[str, ...] = ()  # The words that go with any move, once there is something for them.
    optional: tuple[str, ...] = ()  # The words for what happens only if the player says so.

    def mine(self, skill: Skill | None, row: OwnThing) -> bool:
        return skill is not None and skill.id == row.skills[0]

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        """Its skill has worked. `blow`: as the attack it was. Returns the words, but for HP a foe lost to an
        attack's way: the attack tells that by the event."""
        return []

    def failed(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Its skill has failed, before the foes attack."""
        return []

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        """Why this word can't be said now; None if it can."""
        return None

    def not_at(self, state: GameState, data: GameData, row: OwnThing, word: str, foe: Foe) -> str | None:
        """Why this word can't go with an attack on this foe; None if it can."""
        return None

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        """The words for the card under a move with its skill: what it adds now, if the skill works."""
        return ""

    def tells(self, state: GameState, row: OwnThing) -> str:
        """What only the narrator needs to know of what it holds now, outside a fight."""
        return ""

    def used_on(self, sim: Simulation, row: OwnThing, target: str) -> None:
        """Its skill was used well outside a fight, on what the player said."""

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        """The words for the card under any move: what is there for this turn already."""
        return ""

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.skill is None or not self.mine(blow.skill, row):
            return []
        return self.went(sim, row, blow.skill, blow.foe, blow)

    def after_cast(
        self,
        sim: Simulation,
        row: OwnThing,
        skill: Skill,
        outcome: Outcome,
        acts: list[Active],
        target: str | None,
        choice: str | None,
    ) -> list[str]:
        if not self.mine(skill, row) or outcome not in CLEAN:
            return []
        foe = aimed(sim.state, target) if target is not None else None
        return self.went(sim, row, skill, foe or _first(sim.state, sim.rules.data, row), None)

    def landed(
        self, sim: Simulation, row: OwnThing, skill: Skill, target: str | None, short: int
    ) -> list[str]:
        if not self.mine(skill, row) or short:
            return []
        foe = next((f for f in fight_of(sim.state).foes if f.id == target), None)
        return self.went(sim, row, skill, foe or _first(sim.state, sim.rules.data, row), None)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.outcome is not Outcome.FAILURE or not self.mine(act.skill, row):
            return []
        return self.failed(sim, row, act)

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        lines = [self.holds_now(state, data, row, act)]
        if self.mine(act.skill, row) and act.move != "trick":
            lines.append(self.says(state, data, row, act))
        return " ".join(f"{row.name}: {line}" for line in lines if line)

    def takes(
        self, sim: Simulation, row: OwnThing, foe: Foe | None, percent: int, blow: Blow | None
    ) -> list[str]:
        """The foe loses this much of a plain attack's damage."""
        from pantheon.engine import foe_hp

        if foe is None or foe.hp <= 0 or percent <= 0:
            return []
        size = foe_hp.hit(sim.state, sim.rules.data, sim.rolled)
        had = foe.hp
        lose_hp(sim, foe, skill_growth.part(size, percent), row.name)
        if blow is not None:
            return []
        left = f"and has {foe.hp} left" if foe.hp else "and is down"
        return [f"{row.name}: {foe.name} loses {had - foe.hp} HP {left}."]


def _foe_of(state: GameState, data: GameData, row: OwnThing, act: Act) -> Foe | None:
    """The foe a move on a card would be for."""
    foe = aimed(state, act.target) if act.target is not None else None
    return foe or _first(state, data, row)


def _line(foe: Foe | None, words: str) -> str:
    return words.format(foe=foe.name) if foe is not None else ""


class BurningGround(GrownWay):
    """Flame."""

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        place = _word(sim.state, row, "front", "behind") or "front"
        said = "in front of you" if place == "front" else "behind the foes"
        _set_next(sim, row, place, f"{row.name}: fire stays {said} next turn")
        return [f"{row.name}: fire stays {said} through the next turn."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if _is_set(sim.state, row, "front"):
            self.takes(sim, row, next((f for f in turn.hitters if f.hp), None), row.params["percent"], None)

    def cuts_off(self, state: GameState, row: OwnThing) -> bool:
        return _is_set(state, row, "behind")

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "behind"):
            return "no foe can run away next turn."
        return "the first foe that attacks you next turn is burnt."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [
            *(["Fire in front of you"] if _is_set(state, row, "front") else []),
            *(["Fire behind the foes"] if _is_set(state, row, "behind") else []),
        ]


class NextTurn(GrownWay):
    """Something that is on the foe through its next turn, and what it does to its attack or its block."""

    marks: ClassVar[dict[str, str]] = {}  # What can be on it, and the words for that.
    usual = ""  # Which of them it is, when the player says nothing.
    weaker: tuple[str, ...] = ()  # Those that make its attack smaller, by the way's `less`.
    open: tuple[str, ...] = ()  # Those in which a block doesn't help it.

    def which(self, state: GameState, row: OwnThing) -> str | None:
        return _word(state, row, *self.marks) or self.usual or None

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        mark = self.which(sim.state, row)
        if mark is None or foe is None or not foe.hp:
            return []
        words = f"{foe.name} {self.marks[mark]}"
        _set_next(sim, row, mark, f"{row.name}: {words} next turn", foe)
        return [f"{row.name}: next turn {words}."]

    def on(self, state: GameState, row: OwnThing, foe: Foe, *marks: str) -> bool:
        return any(_is_set(state, row, m, foe) for m in marks)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _cut(percent, row.params["less"]) if self.on(state, row, foe, *self.weaker) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.on(state, row, foe, *self.open)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        mark = self.which(state, row)
        return _line(_foe_of(state, data, row, act), f"next turn {{foe}} {self.marks[mark]}.") if mark else ""

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {words: 1 for mark, words in self.marks.items() if self.on(state, row, foe, mark)}


class LeaveIce(NextTurn):
    """Frost."""

    marks: ClassVar[dict[str, str]] = {"ice": "stands on ice"}
    usual = "ice"
    weaker = open = ("ice",)


class CarriedAlong(NextTurn):
    """Wind."""

    marks: ClassVar[dict[str, str]] = {"near": "is right in front of you", "away": "is out of easy reach"}
    usual = "near"
    weaker = ("away",)

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        return 100 + row.params["more"] if self.on(state, row, foe, "near") else 100


class MakeItForget(NextTurn):
    """Mind."""

    marks: ClassVar[dict[str, str]] = {
        "heavy": "can't make a heavy attack",
        "block": "gets no help from a block",
    }
    usual = "heavy"
    open = ("block",)

    def means(self, state: GameState, row: OwnThing, foe: Foe, intent: str) -> str:
        forgot = _is_set(state, row, "heavy", foe, ahead=1)  # Asked just before the turn is over.
        return STRIKE if intent == HEAVY and forgot else intent


class ChooseTheSickness(NextTurn):
    """Poison."""

    marks: ClassVar[dict[str, str]] = {
        "hands": "has shaking hands",
        "legs": "has weak legs",
        "tongue": "has a loose tongue",
    }
    usual = "hands"
    weaker, open = ("hands",), ("legs",)

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _target(state, check) if check.move == "settle" else None
        return row.params["chances"] if foe is not None and self.on(state, row, foe, "tongue") else 0


class PretendItFailed(NextTurn):
    """Illusion."""

    marks: ClassVar[dict[str, str]] = {"pretend": "is careless"}
    optional = ("pretend",)

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _target(state, check) if check.move == "attack" else None
        return row.params["chances"] if foe is not None and self.on(state, row, foe, "pretend") else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        more = 100 + row.params["more"]
        return percent * more // 100 if self.on(state, row, foe, "pretend") else percent


def _target(state: GameState, check: Check) -> Foe | None:
    if state.fight is None:
        return None
    return next((f for f in state.fight.standing if f.id == check.target), None)


class FindAWay(GrownWay):
    """Tide: what happens when the skill fails."""

    foes = True

    def failed(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        state, data = sim.state, sim.rules.data
        coming = _attackers(state, data)
        at = act.target or (coming[0].id if coming else None)
        others = [f for f in fight_of(state).reachable if f.id != at]
        word = _word(state, row, "hit", "slow") or ("hit" if others else "slow")
        if word == "hit" and others:
            return self.takes(
                sim, row, _named(state, row, others) or _lowest(others), row.params["percent"], None
            )
        foe = _first(state, data, row)
        if foe is None:
            return []
        said = f"{foe.name}'s attack does {row.params['less']} % less damage"
        note(sim, _key(row, "slow"), _now(state), foe, tag=f"{row.name}: {said}")
        return [f"{row.name}: {said}."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        slow = foe.own.get(_key(row, "slow")) == _now(state)
        return _cut(percent, row.params["less"]) if slow else percent

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "slow") or len(fight_of(state).standing) < 2:
            return "if the skill fails, one foe's attack is still weaker."
        return "if the skill fails, another foe still loses HP."


class TallestFirst(GrownWay):
    """Storm."""

    foes = True

    def _jumps(self, state: GameState, row: OwnThing, foe: Foe | None, tallest: bool) -> Foe | None:
        others = [f for f in fight_of(state).reachable if foe is not None and f.id != foe.id]
        if not tallest or not others:
            return None
        least = min(f.hp for f in others)
        return _named(state, row, [f for f in others if f.hp == least]) or _lowest(others)

    def _tallest(
        self, state: GameState, data: GameData, row: OwnThing, skill: Skill, target: Foe | None
    ) -> Foe | None:
        """For a skill that is no attack: the tallest foe, if it is the one aimed at or attacks a block."""
        up = fight_of(state).standing
        most = max((f.hp for f in up), default=0)
        tall = [
            f for f in (_attackers(state, data) if skill.form in skill_growth.BLOCKS else up) if f.hp == most
        ]
        if skill.form in skill_growth.BLOCKS:
            return next(iter(tall), None)
        return target if target in tall else None

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        state = sim.state
        at = foe if blow is not None else self._tallest(state, sim.rules.data, row, skill, foe)
        other = self._jumps(state, row, at, blow is None or blow.seen.tallest)
        return self.takes(sim, row, other, row.params["percent"], blow)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        assert act.skill is not None
        at = self._tallest(state, data, row, act.skill, _foe_of(state, data, row, act))
        if len(fight_of(state).standing) < 2:
            return ""
        if at is None:
            return "no lightning jumps, as this isn't for the foe with the most HP."
        return _line(self._jumps(state, row, at, True), "the lightning also jumps to {foe}.")


class GatherWeight(GrownWay):
    """Stone."""

    def _more(self, state: GameState, row: OwnThing) -> int:
        waited = _now(state) - 1 - fight_of(state).own.get(_key(row, "used"), 0)
        return row.params["percent"] * max(0, min(row.params["turns"], waited))

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        more = self._more(sim.state, row)
        note(sim, _key(row, "used"), _now(sim.state))
        return self.takes(sim, row, foe, more, blow)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return _more_words(self._more(state, row), _foe_of(state, data, row, act))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        more = self._more(state, row)
        return [f"{_skill_name(data, state, row)} has gathered weight: +{more} %"] if more else []


def _more_words(more: int, foe: Foe | None) -> str:
    return _line(foe, f"{{foe}} loses {more} % of a plain attack's damage more.") if more else ""


def _skill_name(data: GameData, state: GameState, row: OwnThing) -> str:
    from pantheon.engine.traits import skill_data

    skill = skill_data(state, data, row.skills[0])
    return skill.name if skill is not None else row.skills[0]


class UntilItBreaks(GrownWay):
    """Iron."""

    optional = ("break",)

    def _pushed(self, state: GameState, row: OwnThing) -> bool:
        return bool(_word(state, row, "break")) and not self._broken(state, row)

    def _broken(self, state: GameState, row: OwnThing) -> bool:
        return state.fight is not None and _key(row, "broken") in state.fight.own

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return "it is broken until the fight is over" if self._broken(state, row) else None

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        pushed = clean and self.mine(skill, row) and self._pushed(state, row)
        return 100 + row.params["more"] if pushed else 100

    def _breaks(self, sim: Simulation, row: OwnThing) -> str:
        said = f"{_skill_name(sim.rules.data, sim.state, row)} breaks, until the fight is over"
        note(sim, _key(row, "broken"), _now(sim.state), tag=f"{row.name}: {said}")
        return f"{row.name}: {said}."

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        return [self._breaks(sim, row)] if blow is not None and self._pushed(sim.state, row) else []

    def failed(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "guard" or not self._pushed(sim.state, row):
            return []
        note(sim, _key(row, "holds"), _now(sim.state))
        return [self._breaks(sim, row)]

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        if fight_of(sim.state).own.get(_key(row, "holds")) != _now(sim.state):
            return 0, ""
        had = next(
            (
                int(p.get("block_percent", 0))
                for t, p in reversed(sim.events)
                if t == "form_applied" and p.get("skill") == row.skills[0]
            ),
            0,
        )
        stops = row.params["stops"]
        return max(0, stops - had), f"{row.name}: the block still stops {max(stops, had)} percent."

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        broken = self.mine(skill, row) and self._broken(state, row)
        return f"{skill.name} is broken until the fight is over" if broken else None

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not self._pushed(state, row):
            return ""
        if act.kind == "guard":
            return f"if the block fails, it still stops {row.params['stops']} %, and the skill breaks."
        return f"if it succeeds, it does {row.params['more']} % more damage, and the skill breaks."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{_skill_name(data, state, row)} is broken"] if self._broken(state, row) else []


def _ally_up(state: GameState) -> bool:
    return state.fight is not None and state.fight.ally is not None and state.fight.ally.hits_left > 0


def _no_ally(state: GameState, data: GameData, row: OwnThing) -> str | None:
    """Why the companion can't be given life now."""
    from pantheon.engine import companion

    if not _ally_up(state):
        return "there is no companion up to give it to"
    if _key(row, "gave") in fight_of(state).own:
        return "the companion has had one in this fight"
    ally = fight_of(state).ally
    assert ally is not None
    return None if ally.hits_left < companion.full_hits(data, ally) else f"{ally.name} is not hurt"


def _mend_ally(sim: Simulation, row: OwnThing) -> list[str]:
    ally = fight_of(sim.state).ally
    assert ally is not None
    note(sim, _key(row, "gave"), _now(sim.state))
    words = f"{ally.name} gets back 1 hit"
    part = {
        "skill": row.skills[0],
        "by": row.name,
        "name": ally.name,
        "part": "mend",
        "hits": 1,
        "words": words,
    }
    sim.emit("ally_part", part)
    return [f"{row.name}: {words}."]


class BearFruit(GrownWay):
    """Growth."""

    later: tuple[str, ...] = ("eat", "give")

    def held(self, state: GameState, row: OwnThing) -> int:
        return int(state.skill_notes.get(row.id, {}).get("fruit", 0))

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        if not self.held(state, row):
            return "there is no fruit to eat"
        if word == "eat":
            return None if state.mendable > 0 else "you are not hurt"
        return _no_ally(state, data, row)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        due = _now(sim.state) + row.params["turns"]
        note(
            sim,
            _key(row, f"ripe{due}"),
            due,
            tag=f"{row.name}: a fruit is ripe in {row.params['turns']} turns",
        )
        return []

    def _ripen(self, sim: Simulation, row: OwnThing, before: int | None) -> None:
        own = fight_of(sim.state).own
        ripe = [k for k, due in own.items() if k.startswith("ripe") and k.endswith(f":{row.id}")]
        for key in [k for k in ripe if before is None or own[k] <= before]:
            note(sim, key, None)
            now = min(row.params["most"], self.held(sim.state, row) + 1)
            if now != self.held(sim.state, row):
                remember(sim, row, tag=f"{row.name}: a fruit is ripe, {now} in all", fruit=now)

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        self._ripen(sim, row, _now(sim.state))

    def won(self, sim: Simulation, row: OwnThing) -> None:
        self._ripen(sim, row, None)

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        word = _word(sim.state, row, *self.later)
        if word is None or self.unready(sim.state, sim.rules.data, row, word) or _heard(sim, row):
            return []
        remember(sim, row, fruit=self.held(sim.state, row) - 1 or None)
        if word == "give":
            return _mend_ally(sim, row)
        return [f"{row.name}: a fruit heals {heal(sim, row.params['heal'], row.name)} HP."]

    def eat(self, sim: Simulation, row: OwnThing) -> str:
        """Outside a fight."""
        remember(sim, row, fruit=self.held(sim.state, row) - 1 or None)
        return f"The fruit heals {heal(sim, row.params['heal'], row.name)} HP."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if self.held(sim.state, row):
            remember(sim, row, tag=f"{row.name}: the fruit is gone", fruit=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        n = self.held(state, row)
        return f"you hold {n} fruit, until your next full rest" if n else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        n = self.held(state, row)
        return [f"Fruit to eat: {n}"] if n else []

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return "you get a fruit in 2 turns."

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        word = _word(state, row, *self.later)
        return {
            "eat": f"you eat a fruit first and heal {row.params['heal']} %.",
            "give": "your companion eats a fruit first.",
        }.get(word or "", "")


def _heard(sim: Simulation, row: OwnThing) -> bool:
    """Whether a word that goes with any move has done its work this turn; notes that it has."""
    key = _key(row, "heard")
    if fight_of(sim.state).own.get(key) == _now(sim.state):
        return True
    note(sim, key, _now(sim.state))
    return False


class ChooseYourPrey(GrownWay):
    """Beast."""

    def prey(self, state: GameState, row: OwnThing) -> Foe | None:
        word = fight_of(state).own_words.get(_key(row, "prey"))
        return next((f for f in fight_of(state).standing if f.id == word), None)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        known = fight_of(sim.state).own_words.get(_key(row, "prey"))
        if foe is None or (self.prey(sim.state, row) is not None and known != foe.id):
            return []
        if known != foe.id:
            note(sim, _key(row, "prey"), foe.id, tag=f"{row.name}: {foe.name} is your prey")
        return self.takes(sim, row, foe, row.params["percent"], blow)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        foe, prey = _foe_of(state, data, row, act), self.prey(state, row)
        if prey is not None and foe is not None and prey.id != foe.id:
            return f"nothing more, as {prey.name} is your prey."
        return _more_words(row.params["percent"], foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {f"prey of {row.skills[0].replace('_', ' ')}": 1} if self.prey(state, row) is foe else {}


class ShowMe(GrownWay):
    """Light."""

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        from pantheon.engine import combat
        from pantheon.engine.magic import weak_to

        if foe is None or not foe.hp:
            return []
        data, word = sim.rules.data, _word(sim.state, row, "next", "weak", "wants") or "next"
        if word == "next":
            return [f"{row.name}: {w}" for w in combat.show_moves(sim, foe, 1, row.name)]
        if word == "weak":
            weak = [data.affinities.label(a) for a in dict.fromkeys(weak_to(data, foe))]
            return [f"{row.name}: {foe.name} is weak to {' and '.join(weak) if weak else 'no affinity'}."]
        return [
            f"{row.name}: tell the player one true thing that {foe.name} wants or needs, by its kind and the "
            "story so far, and that would make it give up. To offer just that is a really good offer."
        ]

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        word = _word(state, row, "next", "weak", "wants") or "next"
        asks = {
            "next": "what {foe} does next turn",
            "weak": "what {foe} is weak to",
            "wants": "what would make {foe} give up",
        }
        return _line(_foe_of(state, data, row, act), f"you learn {asks[word]}.")


class TakeItsShadow(GrownWay):
    """Shadow."""

    def _has(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return fight_of(state).own_words.get(_key(row, "shadow")) == foe.id

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if foe is None or not foe.hp or self._has(sim.state, row, foe):
            return []
        note(sim, _key(row, "shadow"), foe.id, tag=f"{row.name}: you have {foe.name}'s shadow")
        return [f"{row.name}: you take {foe.name}'s shadow."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _cut(percent, row.params["less"]) if self._has(state, row, foe) else percent

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        less = row.params["less"]
        return _line(
            _foe_of(state, data, row, act),
            f"you take {{foe}}'s shadow, and its attacks do {less} % less damage.",
        )

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"without its shadow": 1} if self._has(state, row, foe) else {}


class GiveALittleLife(GrownWay):
    """Life."""

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return _no_ally(state, data, row) if word == "companion" else None

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        word = _word(sim.state, row, "self", "companion", "foe") or "self"
        if word == "companion":
            return _mend_ally(sim, row) if _no_ally(sim.state, sim.rules.data, row) is None else []
        if word == "foe":
            if foe is None or not foe.hp:
                return []
            note(sim, _key(row, "eased"), 1, foe, tag=f"{row.name}: {foe.name} is easier to talk to")
            return [f"{row.name}: {foe.name} feels better, and is easier to talk into giving up."]
        healed = heal(sim, row.params["heal"], row.name)
        return [f"{row.name} heals {healed} HP."] if healed and blow is None else []

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _target(state, check) if check.move == "settle" else None
        return row.params["chances"] if foe is not None and foe.own.get(_key(row, "eased")) else 0

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        word = _word(state, row, "self", "companion", "foe") or "self"
        if word == "foe":
            return _line(_foe_of(state, data, row, act), "{foe} is easier to talk into giving up.")
        return (
            "your companion gets 1 hit back."
            if word == "companion"
            else f"you heal {row.params['heal']} % of your HP."
        )

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"easier to talk to": 1} if foe.own.get(_key(row, "eased")) else {}


class DeadHands(GrownWay):
    """Death."""

    foes = True

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if self._left(state) > 0 else "no foe has fallen that could lend a hand"

    def _left(self, state: GameState) -> int:
        fight = fight_of(state)
        fallen = sum(f.hp <= 0 and not f.settled for f in fight.foes)
        return fallen - fight.own.get(HANDS, 0)

    def _held(self, state: GameState, data: GameData, row: OwnThing) -> Foe | None:
        """Whom a hand would hold: the one the player names, else the strongest that can be."""
        able = [f for f in fight_of(state).reachable if f.threat == ELITE or may_stop(state, data, f)]
        named = _named(state, row, able)
        return named or max(able, key=lambda f: (f.threat != ELITE, f.hp), default=None)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        state = sim.state
        held = self._held(state, sim.rules.data, row)
        if _word(state, row, "wait") or self._left(state) <= 0 or held is None:
            return []
        note(sim, HANDS, fight_of(state).own.get(HANDS, 0) + 1)
        half = held.threat == ELITE
        said = f"{held.name} attacks for half damage" if half else f"{held.name} can't attack"
        _set_next(sim, row, "hand", f"{row.name}: {said} next turn", held)
        if not half:
            note(sim, STOPPED, _now(state) + 1, held)
        return [f"{row.name}: a dead hand takes hold, and next turn {said}."]

    def _holds(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return _is_set(state, row, "hand", foe)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if not self._holds(state, row, foe):
            return percent
        return percent // 2 if foe.threat == ELITE else 0

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if self._left(state) <= 0 or _word(state, row, "wait"):
            return ""
        held = self._held(state, data, row)
        if held is not None and held.threat == ELITE:
            return f"a dead hand holds {held.name}, whose attack next turn does half damage."
        return _line(held, "a dead hand holds {foe}, which can't attack next turn.")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"Dead hands to call up: {left}"] if left > 0 else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"held by a dead hand": 1} if self._holds(state, row, foe) else {}


class OnTheBeat(GrownWay):
    """Song."""

    def _on_it(self, state: GameState, row: OwnThing) -> bool:
        last = fight_of(state).own.get(_key(row, "beat"))
        return last is not None and _now(state) - last == row.params["every"]

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        more = row.params["percent"] if self._on_it(sim.state, row) else 0
        note(sim, _key(row, "beat"), _now(sim.state))
        return self.takes(sim, row, foe, more, blow)

    def failed(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        note(sim, _key(row, "beat"), None)
        return []

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if self._on_it(state, row):
            return _more_words(row.params["percent"], _foe_of(state, data, row, act))
        return "this starts the beat. Use the skill again in 2 turns."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        name, last = _skill_name(data, state, row), fight_of(state).own.get(_key(row, "beat"))
        if self._on_it(state, row):
            return [f"{name} is on the beat now"]
        return [f"{name} is on the beat next turn"] if last == _now(state) - 1 else []


class HardOrSoft(GrownWay):
    """Force. A soft block leaves the skill's own effects out (`only_blocks`)."""

    optional = ("hard", "soft")

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if check.skill != row.skills[0] or check.move not in ("attack", "guard"):
            return 0
        word = _word(state, row, "hard", "soft")
        return {"hard": -row.params["fewer"], "soft": row.params["chances"]}.get(word or "", 0)

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        word = _word(state, row, "hard", "soft") if self.mine(skill, row) else None
        return 100 + {"hard": row.params["more"], "soft": -row.params["less"]}.get(word or "", 0)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if blow is None and skill.form in skill_growth.BLOCKS and _word(sim.state, row, "hard"):
            note(sim, _key(row, "hard"), _now(sim.state))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if fight_of(sim.state).own.get(_key(row, "hard")) == _now(sim.state):
            self.takes(sim, row, next((f for f in turn.hitters if f.hp), None), row.params["percent"], None)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        word, n = _word(state, row, "hard", "soft"), row.params
        if word is None:
            return ""
        if act.kind == "guard":
            return (
                "you go hard. If the block works, the first foe that attacks into it loses "
                f"{n['percent']} % of a plain attack's damage."
                if word == "hard"
                else "you go soft. The skill only blocks."
            )
        return (
            f"you go hard, for {n['more']} % more damage."
            if word == "hard"
            else f"you go soft, for {n['less']} % less damage."
        )


class GrainByGrain(GrownWay):
    """Sand."""

    def _more(self, state: GameState, row: OwnThing) -> int:
        times = fight_of(state).own.get(_key(row, "grains"), 0)
        return min(row.params["most"], row.params["percent"] * times)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        more = self._more(sim.state, row)
        note(sim, _key(row, "grains"), fight_of(sim.state).own.get(_key(row, "grains"), 0) + 1)
        return self.takes(sim, row, foe, more, blow)

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return _more_words(self._more(state, row), _foe_of(state, data, row, act))


class TieTwoSkills(GrownWay):
    """Binding. The bonus is for the second of the two, whichever that is."""

    def _pair(self, state: GameState, row: OwnThing) -> tuple[str, str] | None:
        """The two. When each is tied to the other, one of the two rows does it for both."""
        skill = row.skills[0]
        other = state.skill_growth[skill].tied
        if other is None or other not in state.skills:
            return None
        back = state.skill_growth.get(other)
        return None if back is not None and back.tied == skill and other < skill else (skill, other)

    def _follows(self, state: GameState, row: OwnThing, skill: str | None) -> bool:
        pair = self._pair(state, row)
        if pair is None or skill not in pair:
            return False
        first = pair[1] if skill == pair[0] else pair[0]
        if state.fight is not None:
            return fight_of(state).own.get(_key(row, first)) == _now(state) - 1
        used = state.skill_notes.get(row.id, {}).get(first)
        return used is not None and state.minutes - int(used) <= row.params["minutes"]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return row.params["chances"] if self._follows(state, row, check.skill) else 0

    def note_use(self, sim: Simulation, row: OwnThing, skill: str) -> None:
        if (pair := self._pair(sim.state, row)) is None or skill not in pair:
            return
        if sim.state.fight is not None:
            note(sim, _key(row, skill), _now(sim.state))
        else:
            remember(sim, row, tag="", **{skill: sim.state.minutes})

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is not None and act.outcome in CLEAN:
            self.note_use(sim, row, act.skill.id)
        return []

    def landed(
        self, sim: Simulation, row: OwnThing, skill: Skill, target: str | None, short: int
    ) -> list[str]:
        if not short:
            self.note_use(sim, row, skill.id)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        from pantheon.engine.traits import skill_data

        found = [
            skill_data(state, data, s) for s in self._pair(state, row) or () if self._follows(state, row, s)
        ]
        return [f"{s.name} is likelier to succeed this turn" for s in found if s is not None]


class TradePlaces(GrownWay):
    """Space."""

    optional = ("trade",)

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        done = _key(row, "traded") in fight_of(state).own
        return "you have traded places in this fight already" if done and word == "trade" else None

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        state = sim.state
        if not _word(state, row, "trade") or self.unready(state, sim.rules.data, row, "trade"):
            return []
        if foe is None or not foe.hp:
            return []
        note(sim, _key(row, "traded"), _now(state), tag=f"{row.name}: you and {foe.name} trade places")
        if len(fight_of(state).standing) > 1:
            note(sim, _key(row, "swapped"), _now(state), foe)
            return [f"{row.name}: you and {foe.name} trade places, so the others' attacks hit it."]
        _set_next(sim, row, "turned", "", foe)
        return [f"{row.name}: you and {foe.name} trade places. Its attack next turn does half damage."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        now = _now(sim.state)
        at = next((f for f in fight_of(sim.state).standing if f.own.get(_key(row, "swapped")) == now), None)
        if at is None or at is foe:
            return None
        lost = " ".join(self.takes(sim, row, at, row.params["percent"], None))
        return f"{foe.name}'s attack goes to the wrong place. {lost}"

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent // 2 if _is_set(state, row, "turned", foe) else percent

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not _word(state, row, "trade"):
            return ""
        if len(fight_of(state).standing) > 1:
            return _line(
                _foe_of(state, data, row, act), "the others' attacks this turn hit {foe} instead of you."
            )
        return _line(_foe_of(state, data, row, act), "{foe}'s attack next turn does half damage.")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"turned around": 1} if _is_set(state, row, "turned", foe) else {}


class LearnItsBlood(GrownWay):
    """Blood."""

    def known(self, state: GameState, row: OwnThing) -> dict[str, str]:
        """The kinds it knows, with their names."""
        return dict(state.skill_notes.get(row.id, {}).get("kinds", {}))

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None or check.skill != row.skills[0]:
            return 0
        foe = _target(state, check) or _first(state, data, row)
        return row.params["chances"] if foe is not None and kind_of(foe) in self.known(state, row) else 0

    def _used_on(self, sim: Simulation, row: OwnThing, foe: Foe | None) -> None:
        if foe is not None:
            note(sim, _key(row, "blood"), foe.id)

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        self._used_on(sim, row, foe)
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        state, known = sim.state, self.known(sim.state, row)
        used_on = fight_of(state).own_words.get(_key(row, "blood"))
        foe = next((f for f in fight_of(state).foes if f.id == used_on), None)
        if foe is None or kind_of(foe) in known:
            return
        name = _kind_name(state, sim.rules.data, foe)
        if len(known) < row.params["kinds"]:
            remember(
                sim, row, tag=f"{row.name}: it knows the blood of {name}", kinds={**known, kind_of(foe): name}
            )
            return
        remember(sim, row, tag=f"{row.name}: {name} is a fourth kind", waits={kind_of(foe): name})
        sim.emit("way_asks", {"skill": row.skills[0], "ask": skill_growth.FORGET})

    def lasts(self, state: GameState, row: OwnThing) -> str:
        known = self.known(state, row)
        return f"it knows the blood of {', '.join(known.values())}" if known else ""


class LeaveAGhost(GrownWay):
    """Spirit."""

    later = ("scare",)
    foes = True

    def _waiting(self, state: GameState, row: OwnThing) -> list[Foe]:
        now, key = _now(state), _key(row, "ghost")
        return [f for f in fight_of(state).standing if 0 < f.own.get(key, now) < now and SCARED not in f.own]

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if self._waiting(state, row) else "no ghost is waiting with a foe"

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        if foe is None or not foe.hp or SCARED in foe.own or _key(row, "ghost") in foe.own:
            return []
        note(sim, _key(row, "ghost"), _now(sim.state), foe, tag=f"{row.name}: a ghost waits with {foe.name}")
        return [f"{row.name}: a ghost stays with {foe.name}."]

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        waiting = self._waiting(sim.state, row)
        if _word(sim.state, row, "scare") is None or not waiting or _heard(sim, row):
            return []
        foe = _named(sim.state, row, waiting) or waiting[0]
        note(sim, SCARED, _now(sim.state), foe, tag=f"{row.name}: the ghost scares {foe.name}")
        return [f"{row.name}: the ghost scares {foe.name}, and its attack this turn does half damage."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        mine = foe.own.get(SCARED) == _now(state) and _key(row, "ghost") in foe.own
        others = [
            r for p, r in running(state, data) if isinstance(p, LeaveAGhost) and _key(r, "ghost") in foe.own
        ]
        return percent // 2 if mine and others[0].id == row.id else percent  # Once, whoever left a ghost.

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if _word(state, row, "scare") is None:
            return ""
        waiting = self._waiting(state, row)
        foe = _named(state, row, waiting) or next(iter(waiting), None)
        return _line(foe, "the ghost scares {foe} first, so its attack does half damage.")

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        foe = _foe_of(state, data, row, act)
        if foe is None or SCARED in foe.own or _key(row, "ghost") in foe.own:
            return ""
        return f"a ghost stays with {foe.name}. It can scare it on a later turn."

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"a ghost waits with it": 1} if _key(row, "ghost") in foe.own and SCARED not in foe.own else {}


class RewriteIt(GrownWay):
    """Arcane. What it gives is a shared way, whose rule is that way's own (`GrownSkill.rewritten`)."""

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        sim.emit("way_asks", {"skill": row.skills[0], "ask": skill_growth.REWRITE})


class OneSmallThing(GrownWay):
    """Conjuring."""

    free_text = True

    def thing(self, state: GameState, row: OwnThing) -> str:
        return fight_of(state).own_words.get(_key(row, "thing"), "")

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        thing = " ".join(_said(sim.state, row))
        if not thing:
            return []
        note(sim, _key(row, "thing"), thing, tag=f"{row.name}: you hold {thing}")
        return [f"{row.name}: the character now holds {thing}, for an hour. A trick with it `uses` carried."]

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        thing = " ".join(_said(state, row))
        return f"{thing} falls into your hand. A trick with it is likelier to work." if thing else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        thing = self.thing(state, row)
        return [f"In your hand: {thing}"] if thing else []


class AskItToStay(GrownWay):
    """Summoning. With no word, it bites as the turn ends."""

    later = ("bite", "hinder")
    foes = True

    def _here(self, state: GameState, row: OwnThing) -> bool:
        heard = fight_of(state).own.get(_key(row, "heard")) == _now(state)
        return _is_set(state, row, "stays") and not heard

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        return None if self._here(state, row) else "nothing has stayed with you for this turn"

    def went(
        self, sim: Simulation, row: OwnThing, skill: Skill, foe: Foe | None, blow: Blow | None
    ) -> list[str]:
        _set_next(sim, row, "stays", f"{row.name}: something small stays for a turn")
        return [f"{row.name}: something small stays through the next turn."]

    def begins(self, sim: Simulation, row: OwnThing) -> list[str]:
        state, word = sim.state, _word(sim.state, row, *self.later)
        if word is None or not self._here(state, row) or _heard(sim, row):
            return []
        if word == "bite":
            foe = _named(state, row, fight_of(state).reachable) or _lowest(fight_of(state).reachable)
            return self.takes(sim, row, foe, row.params["percent"], None)
        coming = _attackers(state, sim.rules.data)
        foe = _named(state, row) or max(coming, key=lambda f: _points(state, sim.rules.data, f), default=None)
        if foe is None:
            return []
        said = f"it gets in {foe.name}'s way, whose attack does {row.params['less']} % less damage"
        note(sim, _key(row, "hindered"), _now(state), foe, tag=f"{row.name}: {said}")
        return [f"{row.name}: {said}."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        hindered = foe.own.get(_key(row, "hindered")) == _now(state)
        return _cut(percent, row.params["less"]) if hindered else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self._here(sim.state, row):
            self.takes(sim, row, _lowest(fight_of(sim.state).reachable), row.params["percent"], None)

    def holds_now(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if self._here(state, row):
            return "what stayed bites the foe with the least HP as the turn ends, unless you say more."
        word = _word(state, row, *self.later)
        return {
            "bite": "what stayed bites first.",
            "hinder": "what stayed gets in the way of an attack.",
        }.get(word or "", "")

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return "something small stays with you through the next turn."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["Something small is with you"] if self._here(state, row) else []


class AlreadyDone(GrownWay):
    """Time."""

    optional = ("already",)

    def unready(self, state: GameState, data: GameData, row: OwnThing, word: str) -> str | None:
        if state.skill_notes.get(row.id, {}).get("day") == state.day:
            return "it has worked today already"
        return "this turn has a second move already" if fight_of(state).extra_move else None

    def size(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None, clean: bool
    ) -> int:
        said = self.mine(skill, row) and _word(state, row, "already")
        return 100 - row.params["less"] if said else 100

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        said = self.mine(act.skill, row) and _word(state, row, "already")
        if not said or self.unready(state, data, row, "already") is not None:
            return None
        return f"{row.name}: you still make your move"

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.again == row.id:
            remember(sim, row, day=sim.state.day)
        return []

    def says(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        return (
            "you did this just before the turn, so you still make your move."
            if _word(state, row, "already")
            else ""
        )


RULES: dict[str, GrownWay] = {
    "burning_ground": BurningGround(),
    "leave_ice": LeaveIce(),
    "find_a_way": FindAWay(),
    "tallest_first": TallestFirst(),
    "carried_along": CarriedAlong(),
    "gather_weight": GatherWeight(),
    "until_it_breaks": UntilItBreaks(),
    "bear_fruit": BearFruit(),
    "choose_your_prey": ChooseYourPrey(),
    "show_me": ShowMe(),
    "take_its_shadow": TakeItsShadow(),
    "give_a_little_life": GiveALittleLife(),
    "dead_hands": DeadHands(),
    "make_it_forget": MakeItForget(),
    "on_the_beat": OnTheBeat(),
    "hard_or_soft": HardOrSoft(),
    "choose_the_sickness": ChooseTheSickness(),
    "grain_by_grain": GrainByGrain(),
    "tie_two_skills": TieTwoSkills(),
    "trade_places": TradePlaces(),
    "learn_its_blood": LearnItsBlood(),
    "leave_a_ghost": LeaveAGhost(),
    "rewrite_it": RewriteIt(),
    "pretend_it_failed": PretendItFailed(),
    "one_small_thing": OneSmallThing(),
    "ask_it_to_stay": AskItToStay(),
    "already_done": AlreadyDone(),
}


# What the player says ---------------------------------------------------------------------------------------


def able(state: GameState, data: GameData, skill_id: str) -> dict[str, tuple[str, bool]]:
    """The words that can be said now about a skill's ways: what each does, and whether it goes with any
    move."""
    if state.fight is None:
        return {}
    found: dict[str, tuple[str, bool]] = {}
    for rule, row, way in _fights(state, data, skill_id):
        if rule.free_text:
            found["<the thing, in a few words>"] = (
                "the small thing that falls into the character's hand",
                False,
            )
        for word, does in way.says.items():
            if rule.unready(state, data, row, word) is None:
                found[word] = (does, word in rule.later)
    return found


def told(state: GameState, data: GameData, skill_id: str) -> dict[str, Any]:
    """For the narrator's sheet: in a fight the words a choice takes now, outside one what the ways do."""
    found = rules_of(state, data, skill_id)
    if not found:
        return {}
    if state.fight is None:
        eat = next((r.held(state, row) for r, row, _ in found if isinstance(r, BearFruit)), 0)
        held = [(row.name, r.tells(state, row) or r.lasts(state, row)) for r, row, _ in found]
        known = " ".join(f"{name}: {kept}." for name, kept in held if kept)
        return {
            "outside_fights": " ".join(f"{way.name}: {way.outside}" for _, _, way in found),
            **({"now": known} if known else {}),
            **({"eat": f"cast, purpose use, target fruit: eats one of {eat}"} if eat else {}),
        }
    words = able(state, data, skill_id)
    later = {w: does for w, (does, any_move) in words.items() if any_move}
    now = {w: does for w, (does, any_move) in words.items() if not any_move}
    return {
        **({"says": now} if now else {}),
        **({"any_move": later} if later else {}),
    }


def check(state: GameState, data: GameData, args: FightMove) -> dict[str, list[str]]:
    """What is said with this move, by skill, or Rejected before anything is paid."""
    asked = args.grown.says if args.grown is not None else {}
    if not asked:
        return {}
    if state.fight is None:
        raise Rejected("grown.says is for a move in a fight")
    use = state.fight.way_use
    if use is not None and use.says == {i.lower(): said.lower().split() for i, said in asked.items()}:
        return use.says  # It stands already: the move has begun.
    found = {}
    for skill_id, said in asked.items():
        found[skill_id.lower()] = _checked(state, data, skill_id.lower(), said, args)
    return found


def _checked(state: GameState, data: GameData, skill_id: str, said: str, args: FightMove) -> list[str]:
    mine = _fights(state, data, skill_id)
    if not mine:
        raise Rejected(f"grown.says is for a skill that has grown a way that takes words, not {skill_id}")
    with_it = (args.skill or "").lower() == skill_id and args.trick is None
    words = said.lower().split()
    if named_thing := next((way for rule, _, way in mine if rule.free_text), None):
        thing = re.sub(r"[^\w' -]", "", " ".join(words)).strip()
        if not with_it or not thing or len(thing) > THING:
            raise Rejected(
                f"{named_thing.name} takes the name of a small thing, {THING} letters at most, with its skill"
            )
        return thing.split()
    foes = [f.id for f in fight_of(state).reachable]
    known = [w for _, _, way in mine for w in way.says]
    if not words or not set(words) <= {*known, *foes}:
        raise Rejected(f"grown.says for {skill_id} takes: {', '.join(known) or 'a foe'}, and a foe's id")
    for _, _, way in mine:
        if len([w for w in words if w in way.says]) > 1:
            raise Rejected(f"grown.says for {skill_id} takes one of: {', '.join(way.says)}")
    later = {w for rule, _, _ in mine for w in rule.later}
    aim = next((f for f in fight_of(state).reachable if f.id == args.target), None)
    if not with_it and (not set(words) & later or {*words} & ({*known} - later)):
        raise Rejected(f"grown.says for {skill_id} goes with a move that uses that skill")
    for rule, row, way in mine:
        for word in words:
            if word in way.says and (why := rule.unready(state, data, row, word)) is not None:
                raise Rejected(f"{way.name}: {why}")
            if aim is not None and word in way.says and (why := rule.not_at(state, data, row, word, aim)):
                raise Rejected(f"{way.name}: {why}")
        if args.grown is not None and args.grown.small and "break" in words:
            raise Rejected(f"{way.name} is for the whole skill, not its small version")
        if isinstance(rule, DeadHands) and "wait" not in words:
            named = next((f for f in fight_of(state).reachable if f.id in words), None)
            if named is not None and named.threat != ELITE and not may_stop(state, data, named):
                raise Rejected(f"{named.name} was stopped a short while ago, so no hand can hold it yet")
    return words


def only_blocks(state: GameState, data: GameData, skill: Skill | None, says: dict[str, list[str]]) -> bool:
    """Whether what is said makes this a block and nothing more (Hard or Soft, gone soft)."""
    if skill is None or skill.form not in skill_growth.BLOCKS or "soft" not in says.get(skill.id, ()):
        return False
    way = of_skill(state, data, skill.id)
    return way is not None and way.id == "hard_or_soft"


# Asked from elsewhere ---------------------------------------------------------------------------------------


def no_running(state: GameState, data: GameData) -> str | None:
    """Why the foes can't get away now: fire behind them, or weak legs."""
    for rule, row in running(state, data) if state.fight is not None else ():
        if isinstance(rule, BurningGround) and rule.cuts_off(state, row):
            return f"{row.name}: there is fire behind the foes this turn, so none can run"
        if isinstance(rule, ChooseTheSickness):
            foe = next((f for f in fight_of(state).standing if rule.on(state, row, f, "legs")), None)
            if foe is not None:
                return f"{row.name}: {foe.name} has weak legs this turn and can't run"
    return None


def in_hand(state: GameState, data: GameData) -> list[tuple[str, tuple[str, int]]]:
    """The small things that One Small Thing made, each with what a trick with it gains, by name."""
    if state.fight is None:
        return []
    made = [(r.thing(state, row), row) for r, row in running(state, data) if isinstance(r, OneSmallThing)]
    return [(thing, (row.name, row.params["chances"])) for thing, row in made if thing]


def used_outside(sim: Simulation, skill: Skill, target: str = "") -> None:
    """A skill was used well outside a fight: Tie Two Skills minds when, and a way of its own on what."""
    for rule, row in running(sim.state, sim.rules.data):
        if isinstance(rule, TieTwoSkills):
            rule.note_use(sim, row, skill.id)
    for rule, row, _ in rules_of(sim.state, sim.rules.data, skill.id):
        rule.used_on(sim, row, target)


def fruit(state: GameState, data: GameData, skill_id: str) -> tuple[BearFruit, OwnThing] | None:
    """The skill's rule, if there is a fruit of it to eat."""
    found = ((r, row) for r, row, _ in rules_of(state, data, skill_id) if isinstance(r, BearFruit))
    return next(((r, row) for r, row in found if r.held(state, row)), None)


def forget(sim: Simulation, skill_id: str, kind: str) -> None:
    """Learn Its Blood: the kind that waits takes this one's place, or is let go itself."""
    found = rule_of(sim.state, sim.rules.data, skill_id)
    if found is None or not isinstance(found[0], LearnItsBlood):
        return
    rule, row = found[0], found[1]
    known, waits = rule.known(sim.state, row), sim.state.skill_notes.get(row.id, {}).get("waits", {})
    if kind in known:
        known = {**{k: v for k, v in known.items() if k != kind}, **waits}
    remember(sim, row, tag=f"{row.name}: it knows {', '.join(known.values())}", kinds=known, waits=None)


def blood_kinds(state: GameState, data: GameData, skill_id: str) -> tuple[dict[str, str], dict[str, str]]:
    """The kinds of foe the skill knows, and the one that waits, with their names."""
    found = rule_of(state, data, skill_id)
    if found is None or not isinstance(found[0], LearnItsBlood):
        return {}, {}
    kept: dict[str, Any] = state.skill_notes.get(found[1].id, {})
    return found[0].known(state, found[1]), dict(kept.get("waits", {}))
