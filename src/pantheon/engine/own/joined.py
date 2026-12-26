"""Joined skills (MP3.S11, D-199; docs/specs/affinity-own.md, "Joined skills"): each needs two affinities and
counts as both. A skill of one affinity or of none may have a rule of its own in the same way (MF7, D-216;
`adapted_s1.py` and its kin, docs/specs/pathfinder.md, "Adding one").

A joined skill's rule is asked at the same moments as a path's, so it is a `Path` too: but it is there for
whoever can use the skill, whichever paths are carried, and its `row` is made from the skill (`row_of`). What
several of them do by the same `own` effect is in `SHARED`; a skill that needs more has a class in `RULES`.

What touches a path (cold, hiding, a knot) is done only while that path runs, and by the path's own module.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

from pantheon.engine import own_paths
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend, helped_at
from pantheon.engine.magic import HELD
from pantheon.engine.own.binding import tighten
from pantheon.engine.own.frost import is_cold
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    fight_of,
    heal,
    lengthen,
    lose,
    mark,
    marked,
    note,
    put,
    running,
)
from pantheon.engine.state import AWAY, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.lookup import once_for
from pantheon.world.schemas import Effect, GameData, OwnThing, Skill

BLEEDING, CONFUSED, SUNDERED, WITHERED = "bleeding", "confused", "sundered", "withered"


def on_ground(state: GameState, ground: str) -> bool:
    up = fight_of(state).ground
    return up is not None and up.id == ground


def _put(sim: Simulation, a: Active, foe: Foe) -> str:
    name, turns = str(a.params["condition"]), int(a.params["exchanges"])
    return put(sim, foe, name, turns, f"{a.effect.name}: {name} ({turns})")


def _every(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    """Puts its condition on every foe within reach, for longer on a ground that helps it (MP2.S12)."""
    name, turns = str(a.params["condition"]), int(a.params["exchanges"])
    longer = a.params.get("longer")
    if longer is not None and on_ground(sim.state, str(longer["ground"])):
        turns += int(longer["exchanges"])
    return [
        put(sim, f, name, turns, f"{a.effect.name}: {name} ({turns})") for f in fight_of(sim.state).reachable
    ]


def _stop(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    """Puts a condition that stops a foe on the one that was hit, under the rule against locking one."""
    return [_put(sim, a, foe)] if foe is not None and foe.hp else []


def _mend(sim: Simulation, a: Active, foe: Foe | None) -> list[str]:
    healed = heal(sim, int(a.params["heal"]), a.effect.name, skill=True)
    return [f"{a.effect.name} heals {healed} HP."] if healed else []


# What an `own` effect does by the same words for several skills. `foe` is the one hit, None for a cast.
SHARED: dict[str, Callable[[Simulation, Active, Foe | None], list[str]]] = {
    "every": _every,
    "stop": _stop,
    "mend": _mend,
}
AFTER_A_HIT = ("mend",)  # Those that need a hit that did something, not only a clean roll.


class Joined(Path):
    """The rule of a skill, joined or not. `hit`, `cast` and `use` are called for its own skill only."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return []

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        return []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.skill is None or blow.skill.id != row.id:
            return []
        words = []
        for a in _shared(blow.acts):
            if blow.hits or a.params["does"] not in AFTER_A_HIT:
                words += SHARED[str(a.params["does"])](sim, a, blow.foe)
        return words + self.hit(sim, row, blow)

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
        if skill.id != row.id:
            return []
        words = [w for a in _shared(acts) for w in SHARED[str(a.params["does"])](sim, a, None)]
        return words + self.cast(sim, row, acts, target)


class Mine(Joined):
    """A skill's rule that often asks whether it is this skill that is being used."""

    def is_mine(self, skill: Skill | None, row: OwnThing) -> bool:
        return skill is not None and skill.id == row.id


class NextHit(Mine):
    """One more hit with the next attack that hits, once `key` is on the fight."""

    key = ""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(self.key) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and any(s.by == row.name and s.hits for s in blow.spends):
            note(sim, self.key, None)
        return super().after_hit(sim, row, blow)


def _shared(acts: list[Active]) -> list[Active]:
    return [a for a in acts if a.kind == "own" and a.params["does"] in SHARED]


# The skills -------------------------------------------------------------------------------------------------

PLAIN = Joined()  # The rule of a joined skill with none of its own: what is `SHARED`.
HAUNTS = "tune"  # Haunting Tune, on a foe: the turns until it takes its hit and moves on.
PACK = "pack"  # Ghost Pack: its turns left, the one it is cast in too.


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(sim.state).reachable if f is not foe]


class ScatterSeeds(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """What the foe had before the hit goes on every other one; the bleeding of the hit is its own."""
        had = [c for c in sorted(blow.seen.conditions) if c != AWAY]
        marks = [(c, row.params["exchanges"]) for c in had] or [(BLEEDING, row.params["bare"])]
        words = [
            put(sim, f, c, turns, f"{row.name}: {c} ({turns})")
            for f in _others(sim, blow.foe)
            for c, turns in marks
        ]
        turns = row.params["bleeds"]
        return [*words, put(sim, blow.foe, BLEEDING, turns, f"{row.name}: {BLEEDING} ({turns})")]


class FrozenLightning(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = skill is not None and skill.id == row.id and is_cold(foe)
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        icy = blow.seen.ground == "icy"  # The hit itself may have broken the ice (MP2.S12).
        cold = [f for f in _others(sim, blow.foe) if icy or is_cold(f)]
        for foe in cold:
            lose(sim, foe, row.params["others"], row.name)
        through = "over the ice" if icy else "through the cold"
        return [f"{row.name} runs {through} to {f.name}." for f in cold]


class DeadlyFrost(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Cold that deepens freezes the foe itself, by `deepen`; without it, this only holds it."""
        if "cold" in running(sim.state, sim.rules.data) or blow.felled:
            return []
        turns = row.params["exchanges"]
        return [put(sim, blow.foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]


class WallOfRoots(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        turns = row.params["exchanges"]
        for foe in turn.hitters if marked(sim.state, row.id) else ():
            if foe.hp > 0:
                put(sim, foe, HELD, turns, f"{row.name}: {HELD} ({turns})")


class GhostPack(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "the pack is already here" if fight_of(state).own.get(PACK) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, PACK, row.params["exchanges"] + 1)
        return ["The ghost pack gathers behind the character."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        left = fight_of(sim.state).own.get(PACK, 0)
        if not left:
            return
        foe = helped_at(fight_of(sim.state), last=True)
        if left <= row.params["exchanges"] and foe is not None:
            lose(sim, foe, row.params["hits"], "your ghost pack")
        note(sim, PACK, left - 1 or None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = min(fight_of(state).own.get(PACK, 0), row.params["exchanges"])
        return [f"{row.name}: {left} turn{'s' if left > 1 else ''}"] if left else []


class SecondDawn(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        p, state = row.params, sim.state
        low = state.hp * 100 < state.max_hp * p["under"]
        healed = heal(sim, p["dawn" if low else "heal"], row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []


class PinInPlace(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        p, foe = row.params, blow.foe
        kept = [
            c for c in sorted(blow.seen.conditions) if lengthen(sim, foe, c, p["longer"], p["most"], row.name)
        ]
        named = [c.name if (c := sim.rules.data.condition_of(i)) else i for i in kept]
        longer = [f"{foe.name} stays {' and '.join(named)} for longer."] if named else []
        return [put(sim, foe, HELD, p["exchanges"], f"{row.name}: {HELD} ({p['exchanges']})"), *longer]


class HauntingTune(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return [] if blow.felled else [self._land(sim, row, blow.foe, row.params["turns"])]

    def _land(self, sim: Simulation, row: OwnThing, foe: Foe, turns: int) -> str:
        note(sim, HAUNTS, turns, foe)
        confused = row.params["exchanges"]
        return put(sim, foe, CONFUSED, confused, f"{row.name}: {CONFUSED} ({confused})")

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """At 0 it takes its hit and moves on. The turn it moves in is the first of the next foe's. In a foe
        out of reach it waits, as a thought does."""
        due = []
        for foe in fight_of(sim.state).reachable:
            if foe.own.get(HAUNTS):
                note(sim, HAUNTS, foe.own[HAUNTS] - 1 or None, foe)
                due += [] if foe.own.get(HAUNTS) else [foe]
        for foe in due:
            lose(sim, foe, row.params["hits"], row.name)
            free = [f for f in _others(sim, foe) if not f.own.get(HAUNTS)]
            if free:
                self._land(sim, row, free[0], row.params["turns"] - 1)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"haunting tune": foe.own[HAUNTS]} if foe.own.get(HAUNTS) else {}


class LifeHarvest(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        ripe = any(foe.conditions.get(c, 0) > 0 for c in (BLEEDING, WITHERED))
        mine = skill is not None and skill.id == row.id and ripe
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        healed = heal(sim, row.params["heal"], row.name, skill=True) if blow.felled else 0
        return [f"{row.name} heals {healed} HP."] if healed else []


class ChainTwoFoes(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Its tie went up before the hit. The other foe is sundered too if this one fell to it."""
        fight, p = fight_of(sim.state), row.params
        made = {a.effect.id for a in blow.acts if a.kind == "tie"}
        pair = set(fight.tie.foes) if fight.tie is not None and fight.tie.effect in made else set()
        both = [f for f in fight.standing if f is blow.foe or (blow.foe.id in pair and f.id in pair)]
        tag = f"{row.name}: {SUNDERED} ({p['exchanges']})"
        words = [put(sim, f, SUNDERED, p["exchanges"], tag) for f in both]
        knot = running(sim.state, sim.rules.data).get("knot")
        if knot is not None:
            tighten(sim, knot, max(1, p["knot"] - fight.counts.get(knot.stock or "", 0)))
        return words


RULES: dict[str, Joined] = {  # The others, by skill id.
    "scatter_seeds": ScatterSeeds(),
    "frozen_lightning": FrozenLightning(),
    "deadly_frost": DeadlyFrost(),
    "wall_of_roots": WallOfRoots(),
    "ghost_pack": GhostPack(),
    "second_dawn": SecondDawn(),
    "pin_in_place": PinInPlace(),
    "haunting_tune": HauntingTune(),
    "life_harvest": LifeHarvest(),
    "chain_two_foes": ChainTwoFoes(),
}


def row_of(data: GameData, skill: Skill) -> OwnThing:
    """The row its rule reads: its own name and the numbers of its `own` effects."""
    kept = _rows(data.effects)
    if kept.get(skill.id, (None, None))[0] is not skill:
        kept[skill.id] = (skill, _row(data, skill))
    return kept[skill.id][1]


@once_for
def _rows(effects: tuple[Effect, ...]) -> dict[str, tuple[Skill, OwnThing]]:
    """The rows made so far with these effects, each with the skill it was made from."""
    return {}


def _row(data: GameData, skill: Skill) -> OwnThing:
    params: dict[str, int] = {}
    for effect_id in skill.effects:
        effect = data.effect_of(effect_id)
        if effect is not None and effect.kind == "own":
            params |= {k: n for k, n in effect.params.items() if isinstance(n, int)}
    return OwnThing(
        id=skill.id,
        affinity=skill.affinity or "",
        name=skill.name,
        skills=(skill.id,),
        params=params,
        text=skill.fx,
    )


def rule_of(skill: Skill) -> Path:
    return RULES.get(skill.id, PLAIN)


def rules(state: GameState, data: GameData) -> Iterator[tuple[Path, OwnThing]]:
    """The rule and row of each skill with a rule of its own that the character can use, in the order of the
    data."""
    for skill in own_paths.ruled(state, data):
        yield rule_of(skill), row_of(data, skill)
