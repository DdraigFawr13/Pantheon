"""Flame's two paths (MP3.S5, D-199).

A fire you feed: clean Flame hits make it grow, and at its most it runs wild, on the foes and on you.
Embers: clean Flame hits leave them in a foe, where they wait until they are woken.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Later,
    Path,
    Turn,
    burn,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    met,
    move_stock,
    note,
    on_foes,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

FED = "fed"  # Marked by a clean Flame hit: the fire grows at the exchange's end.
KEPT = "kept"  # Marked by Build Heat, which has added its own: the fire does not shrink.
EMBERS = "embers"  # How many are in a foe, in its `own`.


def _heat(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


def _lets_go(row: OwnThing, acts: list[Active]) -> bool:
    """Whether a skill is Release Heat or Heat Burst, which spend the fire and never feed it."""
    releases = any(a.kind == "release" and a.params["count"] == row.stock for a in acts)
    return releases or doing(acts, "burst") is not None


class Fire(Path):
    fed = True

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        burst, heat = doing(acts, "burst"), _heat(state, row)
        if burst is None or heat < int(burst.params["least"]):
            return []
        return [Spend(burst.effect.name, row.stock or "", heat, int(burst.params["hits"]))]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Release Heat lets out all of it: what its `release` spent, then the rest."""
        if not blow.feeds(row):
            return []
        if not _lets_go(row, blow.acts):
            mark(sim, FED)
            return []
        burst = doing(blow.acts, "burst")
        if burst is None and _heat(sim.state, row):
            move_stock(sim, row, 0)
            return ["The rest of the fire goes out with it."]
        if burst is not None and any(s.kind == row.stock and s.spent for s in blow.spends):
            for foe in [f for f in fight_of(sim.state).reachable if f is not blow.foe]:
                lose(sim, foe, int(burst.params["others"]), burst.effect.name)
        return []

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
        if any(a.kind == "charge" and a.params["count"] == row.stock for a in acts):
            mark(sim, KEPT)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        heat, fed = _heat(sim.state, row), marked(sim.state, FED)
        if fed:
            move_stock(sim, row, heat + row.params["gain"])
        elif not marked(sim.state, KEPT):
            move_stock(sim, row, heat - row.params["shrink"])
        if _heat(sim.state, row) < sim.rules.data.counts[row.stock or ""].max:
            return
        wakes = met(sim.state, sim.rules.data, row.affinity)
        for foe in fight_of(sim.state).reachable:
            woken = foe.own.get(EMBERS, 0) if wakes else 0
            if woken:
                note(sim, EMBERS, None, foe)
            lose(
                sim, foe, row.params["hits"] + woken, "your wild fire" + (" and its embers" if woken else "")
            )
        burn(sim, row.params["burn"], row.name)

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """The fire was fed, so it does not shrink in this turn."""
        mark(sim, KEPT)
        return super().step(sim, row, foe, start)


def _add(sim: Simulation, row: OwnThing, foe: Foe, more: int, why: str = "") -> str:
    """Put embers in a foe, up to the most it holds. Returns the words."""
    to = min(row.params["most"], foe.own.get(EMBERS, 0) + more)
    said = f"{why}Embers in {foe.name}: {to} of {row.params['most']}"
    note(sim, EMBERS, to, foe, tag=said)
    return f"{said}."


def _jump(sim: Simulation, row: OwnThing) -> list[str]:
    """The embers of each foe that has fallen go to the first one standing. Returns the words."""
    fight, words = fight_of(sim.state), []
    for foe in [f for f in fight.foes if not f.hits_left and f.own.get(EMBERS)] if fight.standing else []:
        left = foe.own[EMBERS]
        note(sim, EMBERS, None, foe)
        words.append(_add(sim, row, fight.standing[0], left, f"{foe.name}'s embers jump. "))
    return words


class Embers(Path):
    fed = True

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        wake, glowing = doing(acts, "rouse"), foe.own.get(EMBERS, 0)
        return [Spend(wake.effect.name, "", 0, glowing)] if wake is not None and glowing else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A foe the hit felled catches its ember too, and they all jump."""
        fight, scatter = fight_of(sim.state), doing(blow.acts, "scatter")
        if not blow.hits:
            return []
        if doing(blow.acts, "rouse") is not None:
            for foe in [
                f for f in fight.foes if (f is blow.foe or f in fight.reachable) and f.own.get(EMBERS)
            ]:
                glowing = foe.own[EMBERS]
                note(sim, EMBERS, None, foe)
                if foe is not blow.foe:
                    lose(sim, foe, glowing, "its embers")
            return []
        words = []
        if blow.feeds(row):
            words.append(_add(sim, row, blow.foe, 1))
        if scatter is not None:
            for foe in [f for f in fight.reachable if f is not blow.foe]:
                words.append(_add(sim, row, foe, int(scatter.params["embers"])))
        return words + _jump(sim, row)

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        _jump(sim, row)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        _jump(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        _jump(sim, row)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"embers": foe.own[EMBERS]} if foe.own.get(EMBERS) else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        return [_add(sim, row, foe, 1)] if foe is not None and foe.hits_left else []

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, EMBERS)


RULES: dict[str, Path] = {"fire": Fire(), "embers": Embers()}
