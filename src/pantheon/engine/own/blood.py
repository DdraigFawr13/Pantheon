"""Blood's two paths (MP3.S8, D-199).

A debt: health borrowed for surer attacks, which a foe has to pay back before the fight ends.
On the edge: under half health the attacks are surer and Blood skills strike harder.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import Blow, Path, burn, doing, fight_of, mend, met, note, running
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

OWED = "debt"  # The HP owed, in `Fight.own`.
BRINK = "brink"  # The last exchange that Hold the Edge covers.
FLOOR = "own_hold_the_edge"  # What it does to the blows.
EDGE = "edge_of_death"


def _on_edge(state: GameState, row: OwnThing) -> bool:
    return state.hp * 100 < state.max_hp * row.params["under"]


def _price(state: GameState) -> str | None:
    """Why a skill that is paid in HP can't be used now."""
    return "you have no health left to pay with" if state.hp <= 1 else None


class Debt(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "blood_debt":
            return _price(state)
        return None if fight_of(state).own.get(OWED) else "you are owed nothing"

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
        lend = doing(acts, "lend")
        if lend is None:
            return []
        paid = burn(sim, int(lend.params["pay"]), skill.name, price=True)
        owed = fight_of(sim.state).own.get(OWED, 0) + paid
        note(sim, OWED, owed, tag=f"Owed: {owed} HP")
        return [f"{skill.name} costs the character {paid} HP."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Collect Debt: a foe that bled before the hit pays all of it, as any does on the edge."""
        state, collect = sim.state, doing(blow.acts, "collect")
        owed = fight_of(state).own.get(OWED, 0)
        if collect is None or not blow.hits or not owed:
            return []
        edge = met(state, sim.rules.data, row.affinity) and _on_edge(
            state, running(state, sim.rules.data)[EDGE]
        )
        full = edge or "bleeding" in blow.seen.conditions
        said = "The debt is paid in full" if full else "Half the debt is paid, and the rest is lost"
        note(sim, OWED, None, tag=said)
        mend(sim, owed if full else -(-owed // 2), collect.effect.name, skill=True)
        return [f"{said}."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        owed = fight_of(state).own.get(OWED)
        return [f"Owed: {owed} HP"] if owed else []


class Edge(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return _price(state) if skill.id == "cut_deep" else None

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] if _on_edge(state, row) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        cut, found = doing(acts, "cut"), []
        if cut is not None:
            found.append(Spend(cut.effect.name, "", 0, int(cut.params["hits"])))
        if skill is not None and row.affinity in skill.affinities and _on_edge(state, row):
            found.append(Spend(row.name, "", 0, row.params["hits"]))
        return found

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Cut Deep is paid for once it has landed, so its own price never adds the edge's hit."""
        cut = doing(blow.acts, "cut")
        if cut is not None and blow.hits:
            burn(sim, int(cut.params["pay"]), cut.effect.name, price=True)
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
        hold = doing(acts, "brink")
        if hold is not None:
            note(sim, BRINK, fight_of(sim.state).exchange + int(hold.params["exchanges"]) - 1)
        return []

    def cap(self, state: GameState, data: GameData, row: OwnThing, amount: int) -> int:
        """While the edge is held, blows cost no more than what is over the floor, before a shell's part."""
        fight, effect = fight_of(state), data.effect_of(FLOOR)
        if effect is None or fight.exchange > fight.own.get(BRINK, 0):
            return amount
        percent = effect.params["floor"]
        assert isinstance(percent, int)
        return max(0, state.hp - -(-state.max_hp * percent // 100))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight, effect = fight_of(state), data.effect_of(FLOOR)
        held = [effect.name] if effect is not None and fight.exchange <= fight.own.get(BRINK, 0) else []
        return [*([row.name] if _on_edge(state, row) else []), *held]


RULES: dict[str, Path] = {"debt": Debt(), "edge_of_death": Edge()}
