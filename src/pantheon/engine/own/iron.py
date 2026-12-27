"""Iron's two paths (MP3.S5, D-199).

Metal you forge: blows landed and blocked hammer it, and it is made into an edge or armour for the fight.
Magnet: a clean Iron hit magnetises a foe, which can then be pulled in or pushed away.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome, adds
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    burn,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    met,
    move_stock,
    note,
    on_foes,
    put,
    turns_left,
)
from pantheon.engine.own.shared import stop_until
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

LANDED = "landed"  # Marked by a clean hit of any kind: it hammers the metal at the exchange's end.
EDGE, PLATE = "edge", "plate"  # What is forged, in `Fight.own`: attack, and defence.
FORGED = {EDGE: "Forged edge", PLATE: "Forged armour"}


def _worth(what: str, amount: int) -> str:
    """An edge adds to the roll, armour takes that many percent off a blow (D-259)."""
    return adds(amount) if what == EDGE else f"+{amount}"


MAGNET = "magnet"  # On a foe, in its `own`, for the fight.
HAMMERED = "hammered"  # Marked by Iron Mountain: this turn adds 2.
PULLED = "pulled"  # Marked by Pull In on a foe that was magnetised already.
PUSH = "push_away"
KEEP, LET_GO = "keep the magnet", "let it go"  # What Push Away asks (MF16.S7b).
FLUNG = "flung"  # On a foe: the last turn it can't attack in, thrown back by a magnet that was let go.


def _metal(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


class Metal(Path):
    any_hit = True

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if _metal(state, row) else "you have no metal to forge"

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return fight_of(state).own.get(EDGE, 0)

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return fight_of(state).own.get(PLATE, 0)

    def _forge(self, sim: Simulation, row: OwnThing, acts: list[Active], what: str) -> list[str]:
        """All the metal goes into an edge or armour, also what passes its most. Returns the words."""
        forge, metal = doing(acts, what), _metal(sim.state, row)
        if forge is None or not metal:
            return []
        move_stock(sim, row, 0)
        return [self._add(sim, row, what, int(forge.params["each"]) * metal)]

    def _add(self, sim: Simulation, row: OwnThing, what: str, more: int) -> str:
        to = min(row.params["most"], fight_of(sim.state).own.get(what, 0) + more)
        said = f"{FORGED[what]}: {_worth(what, to)}"
        note(sim, what, to, tag=said)
        return f"{said}."

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        mark(sim, LANDED)
        if (temper := doing(blow.acts, "temper")) is not None:
            return self._temper(sim, row, temper)
        return self._forge(sim, row, blow.acts, EDGE)

    def _temper(self, sim: Simulation, row: OwnThing, temper: Active) -> list[str]:
        """Iron in the Blood: HP is paid, and all the metal goes into an edge and into armour. With no metal
        there is nothing to pay for."""
        metal = _metal(sim.state, row)
        if not metal:
            return []
        paid = burn(sim, int(temper.params["pay"]), temper.effect.name, price=True)
        made = [self._add(sim, row, what, int(temper.params["each"]) * metal) for what in FORGED]
        move_stock(sim, row, 0)
        return [f"{temper.effect.name} costs the character {paid} HP.", *made]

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
            mark(sim, HAMMERED)
        return self._forge(sim, row, acts, PLATE)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Once a turn, after any forging: a clean hit, or a guard that a blow came at. Iron Mountain hammers
        it twice, blow or none."""
        if marked(sim.state, HAMMERED):
            move_stock(sim, row, _metal(sim.state, row) + 2)
        elif marked(sim.state, LANDED) or (turn.guarded and turn.hitters):
            twice = marked(sim.state, PULLED) and met(sim.state, sim.rules.data, row.affinity)
            move_stock(sim, row, _metal(sim.state, row) + row.params["pulled" if twice else "gain"])

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = fight_of(state).own
        return [f"{name} {_worth(what, held[what])}" for what, name in FORGED.items() if held.get(what)]


class Magnet(Path):
    fed = True
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (KEEP, LET_GO) if skill.id == PUSH else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == KEEP:
            return ["The foes stay magnetised."]
        return ["Magnetised foes can't attack next turn either, and are magnetised no more."]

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
        if skill.id != PUSH or choice != LET_GO:
            return []
        fight, words = fight_of(sim.state), []
        for foe in [f for f in fight.standing if f.own.get(MAGNET)]:
            note(sim, MAGNET, None, foe)
            if stop_until(sim, foe, FLUNG, fight.exchange + 1):
                words.append(f"{foe.name} flies far back, and can't attack next turn.")
            else:
                words.append(f"{foe.name} is magnetised no more.")
        return words

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(FLUNG)) else percent

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == PUSH and not any(f.own.get(MAGNET) for f in fight_of(state).standing):
            return "no foe is magnetised"
        return None

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return skill is not None and skill.id == "pull_in" and bool(foe.own.get(MAGNET))

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        pull = doing(acts, "pull")
        if pull is None or not foe.own.get(MAGNET):
            return []
        return [Spend(pull.effect.name, "", 0, int(pull.params["hits"]))]

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> bool:
        return doing(acts, "pull") is not None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Pull In crashes a foe that was magnetised before this hit into the next one that is."""
        foe, words = blow.foe, []
        if not blow.hits:
            return []
        if doing(blow.acts, "pull") is not None and foe.own.get(MAGNET):
            mark(sim, PULLED)
            near = fight_of(sim.state).others(foe.id, sim.also)
            other = next((f for f in near if f.own.get(MAGNET)), None)
            if other is not None:
                words.append(f"{foe.name} crashes into {other.name}.")
                lose(sim, other, row.params["crash"], "the crash")
            if other is not None and other.hp:
                turns = row.params["prone"]
                words.append(put(sim, other, "prone", turns, f"The crash: prone ({turns})"))
        fresh = foe.hp and not foe.own.get(MAGNET)
        if fresh and blow.feeds(row):
            note(sim, MAGNET, 1, foe, tag=f"{foe.name} is magnetised")
            words.append(f"{foe.name} is magnetised.")
        return words

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        flung = turns_left(state, foe.own.get(FLUNG))
        return {"magnetised": 1} if foe.own.get(MAGNET) else {"thrown far back": flung} if flung else {}

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        if foe is None or not foe.hp or foe.own.get(MAGNET):
            return []
        note(sim, MAGNET, 1, foe, tag=f"{foe.name} is magnetised")
        return [f"{foe.name} is magnetised."]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, MAGNET)


RULES: dict[str, Path] = {"metal": Metal(), "magnet": Magnet()}
