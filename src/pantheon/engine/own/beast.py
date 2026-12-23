"""Beast's two paths (MP3.S6, D-199).

Frenzy: clean hits build it, and it makes attacks surer; one turn without an attack loses it all.
Hunger: a foe brought down can be eaten, and each meal makes attacks surer until the next full rest.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.companion import SOURCE as COMPANION
from pantheon.engine.effects import Active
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
from pantheon.world.schemas import GameData, OwnThing, Skill

DEVOUR = "devour"
ATE = "ate"  # Marked by Devour.
KEPT_UP = "kept_up"  # Marked by a joined skill whose turn does not cost the frenzy.
PREY = "prey"  # On a fallen foe: 1 while it can be eaten, 0 once it was or if it is not yours to eat.


class Frenzy(Path):
    any_hit = True

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * fight_of(state).counts.get(row.stock or "", 0)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Any clean hit adds to it, but one that has just spent it."""
        if not blow.hits or any(s.kind == row.stock and s.spent for s in blow.spends):
            return []
        more = doing(blow.acts, "enrage")
        held = fight_of(sim.state).counts.get(row.stock or "", 0)
        move_stock(sim, row, held + (int(more.params["gain"]) if more is not None else row.params["gain"]))
        rule = sim.rules.data.counts[row.stock or ""]
        return [f"{rule.name}: {fight_of(sim.state).counts[row.stock or '']} of {rule.max}."]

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
        howl = doing(acts, "howl")
        if howl is not None or doing(acts, "stay_wild") is not None:
            mark(sim, KEPT_UP)
        if howl is not None:
            held = fight_of(sim.state).counts.get(row.stock or "", 0)
            move_stock(sim, row, held + int(howl.params["gain"]))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, KEPT_UP):
            return
        eating = marked(sim.state, ATE) and met(sim.state, sim.rules.data, row.affinity)
        if "attack" not in turn.acts and not eating:
            move_stock(sim, row, 0, "A turn without an attack. ")


def _find_prey(sim: Simulation) -> None:
    """Note which of the fallen can be eaten: all but those the companion brought down, or who were talked
    down. The blow that felled one is among this command's events."""
    for foe in fight_of(sim.state).foes:
        if foe.hits_left or foe.settled or PREY in foe.own:
            continue
        blows = [p for t, p in sim.events if t == "foe_hit" and p["foe"] == foe.id]
        note(sim, PREY, int(not blows or blows[-1].get("source") != COMPANION), foe)


def _prey(state: GameState) -> Foe | None:
    """The first fallen foe there is still to eat."""
    return next((f for f in fight_of(state).foes if f.own.get(PREY)), None)


def _eat(sim: Simulation, row: OwnThing, foe: Foe) -> str:
    """A meal, up to the most. Returns the words."""
    note(sim, PREY, 0, foe)
    if sim.state.meals >= row.params["most"]:
        return f"{foe.name} is eaten."
    to = sim.state.meals + 1
    sim.emit("meal_eaten", {"to": to, "tag": f"{foe.name} is eaten. Meals: {to} of {row.params['most']}"})
    return f"{foe.name} is eaten. Meals: {to} of {row.params['most']}."


class Hunger(Path):
    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * state.meals

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == DEVOUR and _prey(state) is None:
            return "there is no foe you brought down left to eat"
        return None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Savage Bite heals, and eats what it fells."""
        _find_prey(sim)
        bite = doing(blow.acts, "bite")
        if bite is None or not blow.hits:
            return []
        heal(sim, int(bite.params["heal"]), bite.effect.name, skill=True)
        return [_eat(sim, row, blow.foe)] if blow.felled else []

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
        devour, foe = doing(acts, "devour"), _prey(sim.state)
        if devour is None or foe is None:
            return []
        mark(sim, ATE)
        healed = heal(sim, int(devour.params["heal"]), skill.name, skill=True)
        return [_eat(sim, row, foe), *([f"{skill.name} heals {healed} HP."] if healed else [])]

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        _find_prey(sim)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        _find_prey(sim)
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        """One who holds Devour eats once after a fight won, or a lone foe could never be eaten."""
        _find_prey(sim)
        foe = _prey(sim.state)
        if DEVOUR in sim.state.skills and foe is not None:
            _eat(sim, row, foe)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        meals = [f"Meals {state.meals} of {row.params['most']}"] if state.meals else []
        return [*meals, *(["A fallen foe to eat"] if _prey(state) is not None else [])]

    def lasts(self, state: GameState, row: OwnThing) -> str:
        return f"Meals: {state.meals} of {row.params['most']}, until a full rest." if state.meals else ""


RULES: dict[str, Path] = {"frenzy": Frenzy(), "hunger": Hunger()}
