"""Stone's one path (MP3.S6, D-199).

Rooted: turns in a row spent guarding pay back in one strike, and a stance caps what a turn can cost.
"""

from __future__ import annotations

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import Path, Turn, doing, fight_of, mark, marked, note
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

GUARDS = "guards"  # Turns in a row on guard, just before this one.
MOUNTAIN = "mountain"  # Marked by Iron Mountain.
FIRM = "own_hold_firm"  # The stance.
CAP = "own_hold_firm_2"  # What it does to the blows.


class Rooted(Path):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        waited, guards = doing(acts, "waited"), fight_of(state).own.get(GUARDS, 0)
        if waited is None or not guards:
            return []
        return [Spend(waited.effect.name, "", 0, min(guards, int(waited.params["most"])))]

    def cap(self, state: GameState, data: GameData, row: OwnThing, amount: int) -> int:
        """While Firm, one exchange's blows cost no more than this, before a shell takes its part."""
        now, effect = effects.stance_of(state.fight), data.effect_of(CAP)
        if now is None or now.effect != FIRM or effect is None:
            return amount
        percent = effect.params["cap"]
        assert isinstance(percent, int)
        return -(-state.max_hp * percent // 100)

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
        if doing(acts, "mountain") is not None:
            mark(sim, MOUNTAIN)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """An attack this turn has read the count already, so it is lost only now, hit or miss. Iron Mountain
        counts as two turns."""
        guards, more = fight_of(sim.state).own.get(GUARDS, 0), 2 if marked(sim.state, MOUNTAIN) else 1
        note(sim, GUARDS, min(row.params["most"], guards + more) if turn.guarded else None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        guards = fight_of(state).own.get(GUARDS, 0)
        return [f"{row.name}: {guards} turn{'s' if guards > 1 else ''} on guard"] if guards else []


RULES: dict[str, Path] = {"rooted": Rooted()}
