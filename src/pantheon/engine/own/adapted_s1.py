"""Groundwork and repairs (MF7.S1, D-216; docs/specs/pathfinder.md): three skills whose hold or fright did
nothing. Seed Pod and Thunderclap Kick, the other two, need only their effect rows."""

from __future__ import annotations

from pantheon.engine import rifts, settle
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import Act, Blow, Check, Found, Later, fight_of, note
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing

JOLTED = "jolted"  # On a foe: the last exchange in which the next attack on it is helped.
FRESH = "jolted_now"  # On a foe: this very move jolted it, so this move does not use it up.
RATTLE = "rattle"  # On the fight: the last exchange that Death Rattle covers.
FRIGHTENED = "frightened"


def _jolted(state: GameState, foe: Foe) -> int:
    """The turns the jolt has left, this one too."""
    last = foe.own.get(JOLTED)
    return max(0, last - fight_of(state).exchange + 1) if last is not None else 0


class StaticDart(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, JOLTED, fight_of(sim.state).exchange + row.params["turns"], blow.foe)
        note(sim, FRESH, 1, blow.foe)
        return [f"{blow.foe.name} is jolted: the next attack on it is easier."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if check.move != "attack" or state.fight is None:
            return 0
        foe = next((f for f in state.fight.standing if f.id == check.target), None)
        return row.params["bonus"] if foe is not None and _jolted(state, foe) else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """An attack on it, hit or miss, uses the jolt up, unless it is the one that brought it."""
        foe = next((f for f in fight_of(sim.state).foes if f.id == act.target), None)
        if act.kind == "attack" and foe is not None:
            note(sim, FRESH if foe.own.get(FRESH) else JOLTED, None, foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = _jolted(state, foe)
        return {"jolted": left} if left else {}


class Snarl(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """It runs from its last hit, but for an elite and a rift's last guardian, which must be beaten."""
        here = rifts.current(sim.state, sim.rules.data)
        guardian = here is not None and here[1].n == here[0].floors[-1].n
        if not 0 < blow.foe.hits_left <= row.params["left"] or blow.foe.threat == "elite" or guardian:
            return []
        settle.give_in(sim, blow.foe)
        return [f"{blow.foe.name} runs away from the snarl, alive, and is out of the fight."]


class DeathRattle(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, RATTLE, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return []

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """Put on once the turn is over, so it lasts through the whole of the next."""
        if not found.fell or not self._left(sim.state):
            return []
        turns = row.params["exchanges"]
        tag = f"{row.name}: {FRIGHTENED} ({turns})"
        return [Later(f, FRIGHTENED, turns, tag) for f in fight_of(sim.state).reachable]

    def _left(self, state: GameState) -> int:
        last = fight_of(state).own.get(RATTLE)
        return max(0, last - fight_of(state).exchange + 1) if last is not None else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: {left} turn{'s' if left > 1 else ''}"] if left else []


RULES: dict[str, Joined] = {  # By skill id.
    "spark_bolt": StaticDart(),
    "y_snarl": Snarl(),
    "y_death_rattle": DeathRattle(),
}
