"""Water's one path (MP3.S4, D-199).

A tide that moves: 3 water, never used up. What is held is around you and softens blows; the rest is around
the foes and makes attacks surer.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active
from pantheon.engine.own.parts import Blow, Path, Turn, doing, fight_of, heal, mark, marked, move_stock
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

SENT = "sent_water"  # Marked by a clean Water hit, or by Water the Seed: 1 goes out at the exchange's end.


def _held(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


def _out(state: GameState, data: GameData, row: OwnThing) -> int:
    """The water around the foes: all there is, less what is held."""
    return data.counts[row.stock or ""].max - _held(state, row)


class Tide(Path):
    fed = True

    def started(self, sim: Simulation, row: OwnThing) -> None:
        move_stock(sim, row, sim.rules.data.counts[row.stock or ""].max)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "recall_the_tide" and not _out(state, data, row):
            return "all your water is with you already"
        return None

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * _out(state, data, row)

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] * _held(state, row)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Release the Flood sends out all of it: what its `release` spent, then the rest."""
        if blow.feeds(row):
            mark(sim, SENT)
            flood = any(a.kind == "release" and a.params["count"] == row.stock for a in blow.acts)
            if flood and _held(sim.state, row):
                move_stock(sim, row, 0)
                return ["The rest of the water goes out with it."]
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
        if doing(acts, "water") is not None:  # Water the Seed, a joined skill: this guard draws none back.
            mark(sim, SENT)
        recall = doing(acts, "recall")
        if recall is None:
            return []
        back = _out(sim.state, sim.rules.data, row)
        move_stock(sim, row, _held(sim.state, row) + back)
        healed = heal(sim, int(recall.params["heal"]) * back, skill.name, skill=True)
        return ["All the water comes back.", *([f"{skill.name} heals {healed} HP."] if healed else [])]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, SENT):
            move_stock(sim, row, _held(sim.state, row) - 1)
        elif turn.guarded:
            move_stock(sim, row, _held(sim.state, row) + 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        out = _out(state, data, row)
        return [f"Water around the foes {out}"] if out else []

    def starts(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return data.counts[row.stock or ""].max


RULES: dict[str, Path] = {"tide": Tide()}
