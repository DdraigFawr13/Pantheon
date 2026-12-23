"""Life's two paths (MP3.S6, D-199).

A heartbeat: a turn of another kind than the last one keeps the beat, which heals and builds a count.
Life that spills over: what a skill heals past full health is held, softens blows, and can be thrown.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    OVERFLOW,
    SPILLED,
    Blow,
    Path,
    Turn,
    can_heal,
    doing,
    fight_of,
    heal,
    mark,
    marked,
    met,
    move_stock,
    note,
    running,
    spill,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

LAST = "beat_kind"  # What the turn before was, in `Fight.own_words`.
STEADY = "steady"  # Marked by Steady Heartbeat, a kind of its own.
KINDS = {"attack": "a strike", "guard": "a guard", "other": "neither", STEADY: "Steady Heartbeat"}


def _held(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


class Beat(Path):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        surge, held = doing(acts, "surge"), _held(state, row)
        if surge is None or not held:
            return []
        return [Spend(surge.effect.name, row.stock or "", held, held, as_needed=True)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        surge, spent = doing(blow.acts, "surge"), sum(s.spent for s in blow.spends if s.kind == row.stock)
        if surge is not None and spent:
            heal(sim, int(surge.params["heal"]) * spent, surge.effect.name, skill=True)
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
        if doing(acts, "steady") is not None:
            mark(sim, STEADY)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """The first turn only sets the kind. At full health a beat kept spills over, with both paths."""
        state = sim.state
        kind = "attack" if "attack" in turn.acts else "guard" if turn.guarded else "other"
        kind = STEADY if marked(state, STEADY) else kind
        last = fight_of(state).own_words.get(LAST)
        note(sim, LAST, kind)
        if last is None:
            return
        if last == kind:
            move_stock(sim, row, 0, "The same again breaks the beat. ")
            return
        if met(state, sim.rules.data, row.affinity) and not state.wounds and can_heal(state):
            over = running(state, sim.rules.data)[OVERFLOW]
            move_stock(sim, over, _held(state, over) + 1)
        heal(sim, row.params["heal"], row.name)
        move_stock(sim, row, _held(state, row) + 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        last = fight_of(state).own_words.get(LAST)
        return [f"Last turn: {KINDS[last]}"] if last is not None else []


class Overflow(Path):
    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] * _held(state, row)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        over, held = doing(acts, "spill"), _held(state, row)
        if over is None or not held:
            return []
        return [Spend(over.effect.name, "", 0, held, as_needed=True)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Spill Over uses up all of it, needed or not."""
        if not blow.hits or doing(blow.acts, "spill") is None or not _held(sim.state, row):
            return []
        move_stock(sim, row, 0)
        return ["All the life held past full goes into it."]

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
        fill = doing(acts, "fill")
        if fill is None:
            return []
        healed = heal(sim, int(fill.params["heal"]), skill.name, skill=True)
        return [f"{skill.name} heals {healed} HP."] if healed else []

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return True

    def healed(self, sim: Simulation, row: OwnThing, skill: Skill | None, asked: int, given: int) -> None:
        spill(sim, asked, given)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, SPILLED):
            move_stock(sim, row, _held(sim.state, row) + 1)


RULES: dict[str, Path] = {"beat": Beat(), "overflow": Overflow()}
