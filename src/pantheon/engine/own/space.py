"""Space's two paths (MP3.S10, D-199).

Portals: one left open takes a blow meant for you and brings it out behind the foe.
Near and far: a foe pushed far can neither strike nor be reached, until you pull it near or it comes back.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    can_stop,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    met,
    move_stock,
    note,
)
from pantheon.engine.state import FAR, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

FRESH = "fresh"  # Portals opened this exchange, which take no blow in it.
STEPPED = "stepped"  # Marked by Step Through: no blow lands.
BEHIND = "behind"  # On a foe: how many of its blows come out behind it at the exchange's end.


def _portals(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


def open_portal(sim: Simulation, row: OwnThing, at_once: bool = False) -> list[str]:
    """One more portal, and the words. It takes no blow in this exchange, unless it does so `at_once`."""
    held = _portals(sim.state, row)
    move_stock(sim, row, held + 1)
    if _portals(sim.state, row) == held:
        return ["No more portals can be held open."]
    if not at_once:
        note(sim, FRESH, fight_of(sim.state).own.get(FRESH, 0) + 1)
    return ["A portal opens."]


def put_far(sim: Simulation, foe: Foe, turns: int) -> list[str]:
    """Put a foe far off for this exchange and `turns` after it, under the rule against locking one, and the
    words. Only one foe is far at a time."""
    if not can_stop(sim, foe):
        return [f"{foe.name} can't be stopped again so soon."]
    fight = fight_of(sim.state)
    for other in fight.standing:
        if other.far:
            note(sim, FAR, None, other, tag=f"{other.name} is near again")
    note(sim, FAR, turns + 1, foe, tag=f"{foe.name} is far off")
    note(sim, "stopped", fight.exchange, foe)
    return [f"{foe.name} is far off: it can't strike the character or be reached."]


def come_nearer(sim: Simulation) -> None:
    """At the exchange's end, a far foe is one turn nearer."""
    for foe in fight_of(sim.state).standing:
        if foe.far:
            left = foe.own[FAR] - 1
            note(sim, FAR, left or None, foe, tag="" if left else f"{foe.name} is near again")


def far_marks(foe: Foe) -> dict[str, int]:
    return {"far": foe.own[FAR]} if foe.far else {}


class Portal(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you have no portal open" if skill.id == "step_through" and not _portals(state, row) else None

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
        """A failed roll opens none (D-266); the block it is part of counts on any roll, as every ward's."""
        if doing(acts, "open") is None:
            return []
        return ["No portal opens."] if outcome is Outcome.FAILURE else open_portal(sim, row)

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return skill is not None and skill.id == "step_through"

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        step = doing(acts, "step")
        if step is None:
            return []
        return [Spend(step.effect.name, row.stock or "", 1, int(step.params["hits"]))]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if doing(blow.acts, "step") is not None and blow.hits:
            mark(sim, STEPPED)
        return []

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return "Step Through" if marked(state, STEPPED) else None

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        """Each portal that was open before this exchange takes one blow, in fight order."""
        held = _portals(sim.state, row)
        if held <= fight_of(sim.state).own.get(FRESH, 0):
            return None
        move_stock(sim, row, held - 1)
        note(sim, BEHIND, foe.own.get(BEHIND, 0) + 1, foe)
        return f"{foe.name}'s blow goes into a portal and comes out behind {foe.name}."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        note(sim, FRESH, None)
        for foe in fight_of(sim.state).standing:
            if blows := foe.own.get(BEHIND):
                note(sim, BEHIND, None, foe)
                lose(sim, foe, row.params["hits"] * blows, "its own blow", foe.hit_hp)

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """One opened in the middle of a turn takes no blow in it, as any other."""
        if _portals(sim.state, row) >= sim.rules.data.counts[row.stock or ""].max:
            return []
        return super().step(sim, row, foe, start) if start else open_portal(sim, row)


class Distance(Path):
    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        """Pull Near does, and with both paths any attack does while a portal is open."""
        if skill is not None and skill.id == "pull_near":
            return True
        return bool(fight_of(state).counts.get("portal")) and met(state, data, row.affinity)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        pull = doing(acts, "near")
        return [Spend(pull.effect.name, "", 0, int(pull.params["hits"]))] if pull and foe.far else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if doing(blow.acts, "near") is None or not blow.foe.far or not blow.hits:
            return []
        note(sim, FAR, None, blow.foe)
        return [] if blow.felled else [f"{blow.foe.name} is near again."]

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
        """Push Far: its target, or the last foe within reach. Only one foe is far at a time."""
        push, fight = doing(acts, "push"), fight_of(sim.state)
        if push is None or not fight.reachable:
            return []
        foe = next((f for f in fight.reachable if f.id == target), fight.reachable[-1])
        return put_far(sim, foe, int(push.params["turns"]))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        come_nearer(sim)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return far_marks(foe)


RULES: dict[str, Path] = {"portal": Portal(), "far": Distance()}
