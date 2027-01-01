"""Mind's two paths (MP3.S7, D-199).

A thought that grows on its own: planted in a foe, it breaks it two turns later.
A step ahead: say what a foe will do next; if it does, that fails, and your next clean hit does more.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    doing,
    fight_of,
    lose,
    met,
    note,
    on_foes,
    put,
)
from pantheon.engine.state import FOILED, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

THOUGHT = "thought"  # On a foe, in its `own`: the turns' ends until it breaks it.

GUESS, ABOUT = "guess", "guess_about"  # What was said, `strike` or `guard`, and of which foe.
SURE = "foresaw"  # A guess was right: the next clean hit does more.
READ = "A step ahead"


def _plant(sim: Simulation, row: OwnThing, foe: Foe) -> str:
    said = f"A thought is planted in {foe.name}"
    note(sim, THOUGHT, row.params["turns"], foe, tag=said)
    return f"{said}."


class Thought(Path):
    waits_down = "thought, turns left"

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        planted = blow.hits and doing(blow.acts, "plant_thought") is not None
        if not planted or blow.felled or blow.foe.own.get(THOUGHT):
            return []
        return [_plant(sim, row, blow.foe)]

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
        if doing(acts, "spread_thought") is None:
            return []
        foes = fight_of(sim.state).reachable
        held = [f for f in foes if f.own.get(THOUGHT)]
        for foe in held:
            note(sim, THOUGHT, max(1, foe.own[THOUGHT] - 1), foe)
        words = ["Every thought comes due a turn sooner."] if held else []
        fresh = next((f for f in foes if f not in held), None)
        return [*words, *([_plant(sim, row, fresh)] if fresh is not None else [])]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Each comes one turn closer, the turn it was planted in too. One in a foe out of reach waits."""
        for foe in [f for f in fight_of(sim.state).reachable if f.own.get(THOUGHT)]:
            left = foe.own[THOUGHT] - 1
            if left:
                note(sim, THOUGHT, left, foe)
                continue
            lose(sim, foe, row.params["hits"], "the thought in it")
            said = put(sim, foe, "held", row.params["hold"], "The thought: held") if foe.hp else ""
            note(sim, THOUGHT, None, foe, tag=f"The thought breaks {foe.name}. {said}".rstrip(". "))

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"thought, turns left": foe.own[THOUGHT]} if foe.own.get(THOUGHT) else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        if foe is None or not foe.hp or foe.own.get(THOUGHT):
            return []
        return [_plant(sim, row, foe)]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, THOUGHT)


class StepAhead(Path):
    def _say(self, sim: Simulation, acts: list[Active], foe: Foe | None) -> list[str]:
        """Say what a foe will do. The last thing said in a turn counts."""
        said = doing(acts, "predict")
        if said is None or foe is None or not foe.hp:
            return []
        what = str(said.params["what"])
        note(sim, GUESS, what, tag=f"{foe.name} will {what} next, the character says")
        note(sim, ABOUT, foe.id)
        return [f"The character says that {foe.name} will {what} next."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(READ, "", 0, row.params["hits"])] if fight_of(state).own.get(SURE) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, SURE, None)
        return self._say(sim, blow.acts, blow.foe) if blow.hits else []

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
        foes = fight_of(sim.state).reachable
        aimed = next((f for f in foes if f.id == target), next(iter(foes), None))
        return self._say(sim, acts, aimed)

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """The foes show their next moves: what was foreseen for the last turn is over, and what was said in
        it is right or wrong."""
        fight, data = fight_of(sim.state), sim.rules.data
        for old in [f for f in fight.standing if f.foiled]:
            note(sim, FOILED, None, old)
        said, about = fight.own_words.get(GUESS), fight.own_words.get(ABOUT)
        foe = next((f for f in fight.standing if f.id == about), None)
        note(sim, GUESS, None)
        note(sim, ABOUT, None)
        if said is None or foe is None:
            return
        intent = next(i for i in data.combat.intents if i.id == foe.intent)
        if not (intent.guards if said == "guard" else intent.damage_percent):
            note(sim, "guessed", fight.exchange, tag=f"{foe.name} does not {said}: the guess was wrong")
            return
        note(sim, SURE, 1)
        note(sim, FOILED, 1, foe, tag=f"The character was right: {foe.name}'s {said} will fail")
        if foe.own.get(THOUGHT) and met(sim.state, data, row.affinity):
            note(sim, THOUGHT, 1, foe, tag=f"The thought in {foe.name} comes due")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{READ}: your next clean hit does more"] if fight_of(state).own.get(SURE) else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"foreseen, its move fails": 1} if foe.foiled else {}


RULES: dict[str, Path] = {"thought": Thought(), "foretold": StepAhead()}
