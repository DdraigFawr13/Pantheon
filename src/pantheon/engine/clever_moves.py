"""The clever things that worked in a fight (MF19.S3b, D-265): a trick, or one skill leaving something on a
foe or on the ground that another skill then did more because of.

Whether a skill did more is measured, not listed by hand: the same move is played a second time on a copy of
the turn without what the other skill left (`watch`). So it changes no roll and no reward, and the narrator is
not told. `state.py` folds the events through here. The words are in `ui/cli/move_cards.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from copy import copy
from typing import TYPE_CHECKING, Any, NamedTuple

from pydantic import BaseModel

from pantheon.engine.weapon_history import Spot, spot_of

if TYPE_CHECKING:
    from pantheon.engine.state import EventRecord, GameState
    from pantheon.engine.timeline import Simulation

PAIR = "skills_paired"
YOURS = "you"  # As `fight_tricks.YOURS`.


class Pair(BaseModel):
    """What the second skill did more, because of what the first had left."""

    mark: str = ""  # The condition it left; empty for a mark of its own rule.
    ground: str = ""  # Or the ground it laid.
    on: str = ""  # Who had the mark.
    foe: str = ""  # Who lost more HP, or got `leaves`; empty for healing.
    hp: int = 0  # The HP lost, or healed when there is no `foe`.
    without: int = 0  # And what it would have been.
    leaves: str = ""  # A condition that would not have come.


class Trick(BaseModel):
    result: str
    then: str | None = None
    thing: str = ""
    whose: str = ""  # `YOURS`, or the name of the foe it belongs to.
    foe: str = ""  # Empty in a save from before S3b, and for a trick on no foe.
    grounds: list[str] = []
    before: bool = False  # A cast from just before the fight.


class Move(BaseModel):
    """One clever move, as it went the last time."""

    skills: list[str]  # Of a pair, who left something and who did more; of a trick its skill, or none.
    pair: Pair | None = None
    trick: Trick | None = None
    spot: Spot
    times: int = 1

    @property
    def key(self) -> tuple[str, ...]:
        """What makes it the same move again: the skills, and a trick's result and thing."""
        if self.trick is None:
            return ("pair", *self.skills)
        thing = self.trick.thing.casefold().split()[-1:]  # As `fight_tricks._same_thing` compares them.
        return ("trick", *self.skills, self.trick.result, *thing)


# The fold ---------------------------------------------------------------------------------------------------


def _note(state: GameState, move: Move) -> None:
    """The newest comes first. The same move again takes the place of the old, and counts."""
    old = next((m for m in state.moves if m.key == move.key), None)
    if old is not None:
        move.times += old.times
    state.moves = [move, *(m for m in state.moves if m is not old)]


def paired(state: GameState, payload: dict[str, Any]) -> None:
    said = {k: v for k, v in payload.items() if k in Pair.model_fields}
    skills = [payload["first"], payload["skill"]]
    _note(state, Move(skills=skills, pair=Pair(**said), spot=spot_of(state)))


def tricked(state: GameState, payload: dict[str, Any]) -> None:
    """A trick that worked. A save from before S3b does not say on whom, or what the ground became."""
    trick, foes = payload["trick"], state.fight.foes if state.fight is not None else []
    whose = next((f.name for f in foes if f.id == trick["whose"]), trick["whose"])
    did = Trick(
        result=trick["result"],
        then=trick.get("then"),
        thing=trick.get("thing", ""),
        whose=whose,
        foe=payload.get("on", ""),
        grounds=payload.get("grounds", []),
        before=payload.get("left", False),
    )
    skills = [trick["skill"]] if trick.get("skill") else []
    _note(state, Move(skills=skills, trick=did, spot=spot_of(state)))


# Seeing that a skill did more because of another ------------------------------------------------------------


class _Left(NamedTuple):
    """Something another skill left: on every foe that has it from that skill, or on the ground."""

    by: str
    mark: str  # A key of `Foe.left_by`, or "" for the ground.


def _lefts(state: GameState, skill: str) -> list[_Left]:
    from pantheon.engine.state import GROUND, OWN  # It reads this module.

    fight, found = state.fight, dict[_Left, None]()
    if fight is None:
        return []
    for foe in fight.standing:
        for mark, by in foe.left_by.items():
            held = foe.own.get(mark.removeprefix(OWN)) if mark.startswith(OWN) else foe.conditions.get(mark)
            if by != skill and held:
                found[_Left(by, mark)] = None
    if fight.ground is not None and fight.left_by.get(GROUND, skill) != skill:
        found[_Left(fight.left_by[GROUND], "")] = None
    return list(found)


def _without(sim: Simulation, left: _Left) -> Simulation:
    """A copy of the turn so far, dice and all, in which the other skill never left this."""
    from pantheon.engine.rng import RngStreams
    from pantheon.engine.state import OWN, own_copy

    other = copy(sim)
    for name, value in vars(sim).items():
        if isinstance(value, BaseModel):
            setattr(other, name, own_copy(value))
        elif isinstance(value, dict | list | set):
            setattr(other, name, copy(value))
    other.rng = RngStreams.from_state(sim.rng.state())
    other.forget = None  # It asks the player.
    fight = other.state.fight
    assert fight is not None
    if not left.mark:
        fight.ground = None
    for foe in fight.foes:
        if left.mark and foe.left_by.get(left.mark) == left.by:
            del foe.left_by[left.mark]
            foe.own.pop(left.mark.removeprefix(OWN), None)
            foe.conditions.pop(left.mark, None)
    return other


class _Did(NamedTuple):
    """What a move did: the HP each foe lost by it, what it healed, and the conditions it left."""

    lost: dict[str, int]
    healed: int
    left: set[tuple[str, str]]


def _did(events: Sequence[EventRecord]) -> _Did:
    lost: dict[str, int] = {}
    healed, left = 0, set[tuple[str, str]]()
    for type_, p in events:
        if type_ == "foe_hit":
            lost[p["foe"]] = lost.get(p["foe"], 0) + p.get("damage", 0)
        elif type_ == "effect_applied" and p["kind"] == "heal":
            healed += p["amount"]
        elif type_ == "condition_applied":
            left.add((p["foe"], p["condition"]))
    return _Did(lost, healed, left)


def _more(names: dict[str, str], now: _Did, was: _Did, had: set[tuple[str, str]]) -> dict[str, Any] | None:
    """What it did more than without the mark: HP first, then healing, then a condition that
    a foe did not have yet (`had`). None for nothing."""
    if sum(now.lost.values()) > sum(was.lost.values()):
        foe = max(now.lost, key=lambda f: now.lost[f] - was.lost.get(f, 0))
        return {"foe": names[foe], "hp": now.lost[foe], "without": was.lost.get(foe, 0)}
    if now.healed > was.healed:
        return {"hp": now.healed, "without": was.healed}
    for foe, condition in sorted(now.left - was.left - had):
        return {"foe": names[foe], "leaves": condition}
    return None


def _on(state: GameState, left: _Left, target: str | None) -> str:
    """The name of the foe that has the mark, the target if it is one of them."""
    assert state.fight is not None
    having = [f for f in state.fight.foes if f.left_by.get(left.mark) == left.by]
    return next((f.name for f in having if f.id == target), having[0].name if having else "")


def _best(found: Iterator[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Of several things one skill left, the one that did the most."""
    best: dict[str, dict[str, Any]] = {}
    for one in found:
        old = best.get(one["first"])
        gain = one.get("hp", 0) - one.get("without", 0)
        if old is None or gain > old.get("hp", 0) - old.get("without", 0):
            best[one["first"]] = one
    return best


def watch[T](sim: Simulation, skill: str | None, target: str | None, move: Callable[[Simulation], T]) -> T:
    """Play this part of a move, and note each other skill it did more because of (D-265)."""
    from pantheon.engine.state import OWN

    lefts = _lefts(sim.state, skill) if skill is not None else []
    if not lefts:
        return move(sim)
    fight = sim.state.fight
    assert fight is not None
    begun, ground = len(sim.events), fight.ground
    had = {(f.id, c) for f in fight.foes for c, left in f.conditions.items() if left}
    others = [(left, _on(sim.state, left, target), _without(sim, left)) for left in lefts]
    result = move(sim)
    now, names = _did(sim.events[begun:]), {f.id: f.name for f in fight.foes}

    def found() -> Iterator[dict[str, Any]]:
        for left, on, other in others if any(now) else ():
            move(other)
            more = _more(names, now, _did(other.events[begun:]), had)
            if more is None:
                continue
            what = {"on": on} if left.mark else {"ground": ground.id if ground else ""}
            named = {"mark": left.mark} if left.mark and not left.mark.startswith(OWN) else {}
            yield {"first": left.by, "skill": skill, **what, **named, **more}

    done = {(p["first"], p["skill"]) for t, p in sim.events if t == PAIR}  # Once a turn.
    for by, payload in _best(found()).items():
        if (by, skill) not in done:
            sim.emit(PAIR, payload)
    return result


# The one line in the Ledger ---------------------------------------------------------------------------------


def keys(state: GameState) -> frozenset[tuple[str, ...]]:
    return frozenset(m.key for m in state.moves)


def settle(sim: Simulation) -> None:
    """At a turn's end: a line for each move that was noted in it for the first time."""
    from pantheon.engine.traits import skill_data  # It reads the timeline, which reads this module.

    for move in reversed(sim.state.moves):
        if move.key in sim.noted:
            continue
        rows = [skill_data(sim.state, sim.rules.data, s) for s in reversed(move.skills)]
        names = [r.name for r in rows if r is not None and r.id in sim.state.usable_skills]
        thing = move.trick.thing if move.trick is not None and not move.skills else ""
        if names or thing:
            sim.emit("move_noted", {"skills": names, "thing": thing})
