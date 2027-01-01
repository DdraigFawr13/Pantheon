"""Death's two paths (MP3.S8, D-199).

Last breaths: caught when a foe falls and while a withered one stands, and spent to heal or to strike.
The hour: set on a foe, it comes closer each turn and with each clean hit, and then costs it dearly.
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
    doing,
    fight_of,
    heal,
    lose,
    met,
    move_stock,
    note,
    on_foes,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

HOUR = "hour"  # On a foe: the turns until it comes.
ON_TIME = "on_time"  # On a foe that its hour brought down, with both paths carried.


def _breaths(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


class Breath(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you hold no breath" if skill.id == "inhale" and not _breaths(state, row) else None

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        exhale, held = doing(acts, "exhale"), _breaths(state, row)
        if exhale is None or not held:
            return []
        return [Spend(exhale.effect.name, row.stock or "", held, held, as_needed=True)]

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
        inhale, held = doing(acts, "inhale"), _breaths(sim.state, row)
        if inhale is None or not held:
            return []
        move_stock(sim, row, 0)
        healed = heal(sim, int(inhale.params["heal"]) * held, skill.name, skill=True)
        return [f"{skill.name} heals {healed} HP."] if healed else []

    def _catch(self, sim: Simulation, row: OwnThing, fell: list[Foe]) -> None:
        """A breath for each foe that fell, whatever felled it; more for one that died at its hour."""
        more = sum(row.params["on_time" if f.own.get(ON_TIME) else "fell"] for f in fell)
        if more:
            move_stock(sim, row, _breaths(sim.state, row) + more)

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._catch(sim, row, found.fell)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """One for a withered foe still standing, read before the conditions tick."""
        if any(f.conditions.get("withered", 0) > 0 for f in fight_of(sim.state).standing):
            move_stock(sim, row, _breaths(sim.state, row) + row.params["withered"])

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._catch(sim, row, found.fell)
        return []


def _hour_words(foe: Foe, turns: int) -> str:
    return f"{foe.name}'s hour is {turns} turn{'' if turns == 1 else 's'} away"


class Hour(Path):
    waits_down = "its hour"

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Set the Hour sets it on a foe without one. Any clean hit on a foe with one brings it closer, but
        never takes the last turn."""
        foe, left = blow.foe, blow.foe.own.get(HOUR)
        if not blow.hits or blow.felled:
            return []
        if left is None:
            sets = doing(blow.acts, "hour")
            if sets is None:
                return []
            to = int(sets.params["turns"])
        else:
            hasten = doing(blow.acts, "hasten")
            to = max(1, left - (int(hasten.params["closer"]) if hasten else row.params["closer"]))
        if to == left:
            return []
        said = _hour_words(foe, to)
        note(sim, HOUR, to, foe, tag=said)
        return [f"{said}."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Each hour comes a turn closer. One of a foe that is out of the world waits for it."""
        both = met(sim.state, sim.rules.data, row.affinity)
        for foe in fight_of(sim.state).standing:
            left = foe.own.get(HOUR)
            if left is None or foe.away:
                continue
            if left > 1:
                note(sim, HOUR, left - 1, foe)
                continue
            note(sim, HOUR, None, foe, tag=f"{foe.name}'s hour has come")
            lose(sim, foe, row.params["toll"], "its hour")
            if both and not foe.hp:
                note(sim, ON_TIME, 1, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = foe.own.get(HOUR)
        return {"its hour": left} if left is not None else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """Set as Set the Hour sets it, or brought 1 closer, never to its last turn's end."""
        sets = sim.rules.data.effect_of("own_set_the_hour")
        if foe is None or not foe.hp or sets is None:
            return []
        left = foe.own.get(HOUR)
        to = int(str(sets.params["turns"])) if left is None else max(1, left - 1)
        if to == left:
            return []
        said = _hour_words(foe, to)
        note(sim, HOUR, to, foe, tag=said)
        return [f"{said}."]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, HOUR)


RULES: dict[str, Path] = {"breath": Breath(), "hour": Hour()}
