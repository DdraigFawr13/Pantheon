"""Wind's two paths (MP3, D-199).

Momentum: a turn in motion builds it, and each makes blows hurt less; stopping loses it.
On the wind: what comes off a foe is caught, and can be set down on another.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend, stance_of
from pantheon.engine.own.parts import (
    Blow,
    Found,
    Later,
    Path,
    Turn,
    doing,
    fight_of,
    met,
    move_stock,
    note,
    put,
    running,
    stops,
)
from pantheon.engine.state import AWAY, Fight, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

CAUGHT = "caught"  # The condition ids held, in `Fight.own_words`, in the order they were caught.


class Momentum(Path):
    any_hit = True

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        less = row.params["soften"] * fight_of(state).counts.get(row.stock or "", 0)
        if not less:
            return percent, ""
        return percent * (100 - less) // 100, f"{row.name}: blows hurt {less} % less."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """An attack or a step in the turn is motion, and adds. A turn on guard or standing still loses it
        all, unless a stance `keeps` it on guard. A plain flight that failed does neither. Then a blow that
        cost HP takes its part."""
        fight = fight_of(sim.state)
        assert row.stock is not None
        most, stance = sim.rules.data.counts[row.stock].max, stance_of(fight)
        keeps = stance is not None and stance.params.get("keeps") == row.stock
        to, why = fight.counts.get(row.stock, 0), ""
        if turn.acts & {"attack", "step"}:
            to = min(most, to + row.params["gain"])
        elif "still" in turn.acts or ("guard" in turn.acts and not keeps):
            to, why = 0, "You lose your speed. "
        if turn.damage and to:
            to, why = max(0, to - row.params["drop"]), "The blow slows you. "
        move_stock(sim, row, to, why)


def caught(fight: Fight) -> list[str]:
    held = fight.own_words.get(CAUGHT, "")
    return held.split(",") if held else []


def _named(data: GameData, conditions: list[str]) -> str:
    return ", ".join(c.name if (c := data.condition_of(i)) else i for i in conditions)


def _full_speed(state: GameState, data: GameData) -> bool:
    """The meet rule: both paths carried, and all the momentum there is."""
    speed = running(state, data).get("momentum")
    if speed is None or speed.stock is None or not met(state, data, "wind"):
        return False
    return fight_of(state).counts.get(speed.stock, 0) >= data.counts[speed.stock].max


class OnTheWind(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "wind_drop" and not caught(fight_of(state)):
            return "the wind carries nothing to set down"
        return None

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        drop = doing(acts, "drop")
        return [Spend(drop.effect.name, "", 0, int(drop.params["hits"]))] if drop is not None else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Wind Drop sets it all down, also when a guard took the hit; if its foe fell it all stays, unless at
        full momentum, when every foe standing gets it."""
        drop, fight, data = doing(blow.acts, "drop"), fight_of(sim.state), sim.rules.data
        held = caught(fight)
        on = fight.reachable if _full_speed(sim.state, data) else [] if blow.felled else [blow.foe]
        if drop is None or not held or not on:
            return []
        words = []
        for foe in on:
            for condition in held:
                turns = int(drop.params["stop" if stops(data, condition) else "exchanges"])
                words.append(put(sim, foe, condition, turns, f"{drop.effect.name}: {condition} ({turns})"))
        note(sim, CAUGHT, None)
        return words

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
        if doing(acts, "catch") is None:
            return []
        taken = []
        for foe in fight_of(sim.state).standing:
            for condition in sorted(c for c, left in foe.conditions.items() if left > 0 and c != AWAY):
                sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})
                taken.append(condition)
        said = _named(sim.rules.data, list(dict.fromkeys(taken)))
        return (
            [f"The wind takes {said} off the foes."] if taken else ["There is nothing for the wind to take."]
        )

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._catch(sim, row, found)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._catch(sim, row, found)
        return []

    def _catch(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        """Whatever came off a foe, and whatever one that fell still had, each once."""
        had = [c for foe in found.fell for c, left in sorted(foe.conditions.items()) if left > 0]
        held = caught(fight_of(sim.state))
        new = [c for c in dict.fromkeys([*(c for _, c in found.ended), *had]) if c != AWAY and c not in held]
        if new:
            said = _named(sim.rules.data, [*held, *new])
            note(sim, CAUGHT, ",".join([*held, *new]), tag=f"{row.name}: {said}")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = caught(fight_of(state))
        return [f"{row.name}: {_named(data, held)}"] if held else []


RULES: dict[str, Path] = {"momentum": Momentum(), "carried_marks": OnTheWind()}
