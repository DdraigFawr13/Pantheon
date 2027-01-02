"""Growth's two paths (MP3.S4, D-199).

A seed that doubles: planted once, it doubles in each turn a Growth skill is used, until it is harvested.
A vine that feeds: on one foe, it heals you and grows stronger each turn; when that foe falls it moves on.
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
    mark,
    marked,
    met,
    move_stock,
    note,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

HARVEST = "harvest_growth"
PLANTED = "planted"  # Marked by the hit that plants the seed: it does not double in that turn.
WATERED = "watered"  # Marked by Water the Seed, a joined skill: it doubles twice in that turn.
TENDED = "tended"  # Marked by the first of two moves, if it used a Growth skill that doubles the seed.
VINE = "vine"  # The vine's strength, in the `own` of the foe it is on; 0 is a vine too.
FED = "vine_fed"  # Marked by a way Feeding Vine has grown: the vine has fed something else in this turn.


def vined(state: GameState) -> Foe | None:
    """The foe the vine is on, standing or just fallen."""
    return next((f for f in fight_of(state).foes if f.own.get(VINE) is not None), None)


def set_vine(sim: Simulation, foe: Foe, strength: int, tag: str) -> None:
    """Put the vine on a foe, off any other. There is only ever one."""
    old = vined(sim.state)
    if old is not None and old is not foe:
        note(sim, VINE, None, old)
    note(sim, VINE, strength, foe, tag=tag)


def follow(sim: Simulation) -> None:
    """When its foe has fallen, the vine goes to the first one standing, as strong as it was."""
    old, standing = vined(sim.state), fight_of(sim.state).standing
    if old is not None and not old.hp and standing:
        set_vine(sim, standing[0], old.own[VINE], f"The vine moves on to {standing[0].name}")


class Seed(Path):
    def _tended(self, sim: Simulation, row: OwnThing, found: Found) -> bool:
        """Whether a Growth skill other than Harvest Growth was used, hit or miss."""
        used = [skill_data(sim.state, sim.rules.data, s) for s in found.used if s != HARVEST]
        return any(s is not None and row.affinity in s.affinities for s in used)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        harvest, seed = doing(acts, "harvest"), fight_of(state).counts.get(row.stock or "", 0)
        if harvest is None or not seed:
            return []
        return [Spend(harvest.effect.name, row.stock or "", seed, seed // int(harvest.params["per"]))]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        plant, harvest = doing(blow.acts, "plant"), doing(blow.acts, "harvest")
        if plant is not None and blow.hits and not fight_of(sim.state).counts.get(row.stock or "", 0):
            move_stock(sim, row, int(plant.params["seed"]))
            mark(sim, PLANTED)
            return ["The seed is planted."]
        taken = sum(s.spent for s in blow.spends if s.kind == row.stock)
        if harvest is not None and taken:
            heal(sim, int(harvest.params["heal"]) * taken, harvest.effect.name, skill=True)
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
        if doing(acts, "water") is not None:
            mark(sim, WATERED)
        return []

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if self._tended(sim, row, found):
            mark(sim, TENDED)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Once a turn: by a Growth skill, or, with both paths, by the vine while it has a foe to feed on.
        Water the Seed doubles it twice in place of that."""
        seed = fight_of(sim.state).counts.get(row.stock or "", 0)
        if not seed or marked(sim.state, PLANTED):
            return
        fed = met(sim.state, sim.rules.data, row.affinity) and vined(sim.state) is not None
        if fed or marked(sim.state, TENDED) or self._tended(sim, row, turn.found):
            move_stock(sim, row, (4 if marked(sim.state, WATERED) else 2) * seed)

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        """Planted, or doubled if it is."""
        seed = fight_of(sim.state).counts.get(row.stock or "", 0)
        move_stock(sim, row, 2 * seed or 1)
        if seed:
            return ["The seed grows."]
        if not start:
            mark(sim, PLANTED)
        return ["The seed is planted."]


class Vine(Path):
    def blow_cut(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> int:
        return row.params["cut"] if foe.own.get(VINE) is not None else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        strangle, strength = doing(acts, "strangle"), foe.own.get(VINE, 0)
        if strangle is None or not strength:
            return []
        return [Spend(strangle.effect.name, "", 0, strength, as_needed=True)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Feeding Vine sets it, on a foe that fell too: it moves on at once. On the foe that has it already
        it stays as strong as it is. Strangle uses up its strength, needed or not."""
        foe = blow.foe
        if blow.hits and doing(blow.acts, "vine") is not None and foe.own.get(VINE) is None:
            set_vine(sim, foe, 0, f"A vine takes hold of {foe.name}")
        if blow.hits and doing(blow.acts, "strangle") is not None and foe.own.get(VINE):
            note(sim, VINE, 0, foe)
        follow(sim)
        return []

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        follow(sim)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        follow(sim)
        foe = vined(sim.state)
        if foe is None:
            return
        if not marked(sim.state, FED):
            heal(sim, row.params["heal"], row.name)
        to = min(row.params["most"], foe.own[VINE] + 1)
        note(sim, VINE, to, foe, tag=f"The vine on {foe.name}: {to} of {row.params['most']}")

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        follow(sim)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        strength = foe.own.get(VINE)
        return {"your vine": strength} if strength is not None else {}


RULES: dict[str, Path] = {"seed": Seed(), "vine": Vine()}
