"""Joined skills, six more pairs (MF7.S12, D-216; docs/specs/pathfinder.md).

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers."""

from __future__ import annotations

from pantheon.engine import effects
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.adapted_s6 import healed_now
from pantheon.engine.own.adapted_s7 import Lasting, aim, aim_key, aimed, beside
from pantheon.engine.own.joined import SUNDERED, Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Turn,
    can_stop,
    fight_of,
    heal,
    lose,
    mark,
    marked,
    note,
    put,
    turns_word,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BURIED = "buried"
RUST = "rusted"  # On a foe: how often it has attacked in the rain.
SAND = "sand"  # On a foe: how often it has attacked into the sand.
FED = "crows_fed"  # On a foe that has fallen: the crows have had it, or it fell before they came.
COPIES, SHIELDS, MENDED = "thought_attacks", "thought_guards", "thought_heals"  # The exchange it does so in.
SPRING, SUMMER, AUTUMN, WINTER = SEASONS = ("spring", "summer", "autumn", "winter")


class RustRain(Lasting):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = row.params["turns"]
        self.lasts_to(sim, row, turns)
        tag = f"{row.name}: {SUNDERED} ({turns})"
        return ["It rains rust.", *(put(sim, f, SUNDERED, turns, tag) for f in fight_of(sim.state).reachable)]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if self.left(sim.state, row) else ():
            if foe.hp:
                note(sim, RUST, min(row.params["most"], foe.own.get(RUST, 0) + 1), foe)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["part"] * foe.own.get(RUST, 0)) // 100

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {RUST: foe.own[RUST]} if foe.own.get(RUST) else {}


class BuriedInSand(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["Sand whirls around the character."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if self.left(sim.state, row) else ():
            if foe.hp:
                note(sim, SAND, min(row.params["needs"], foe.own.get(SAND, 0) + 1), foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """A foe that was stopped too lately stays covered, and is buried once it can be."""
        turns, needs = row.params["buried"], row.params["needs"]
        due = [f for f in fight_of(sim.state).standing if f.own.get(SAND, 0) >= needs and can_stop(sim, f)]
        for foe in due:
            note(sim, SAND, None, foe)
        return [Later(f, BURIED, turns, f"{row.name}: {f.name} is {BURIED} ({turns})") for f in due]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {SAND: foe.own[SAND]} if foe.own.get(SAND) else {}


class SameThought(Lasting):
    """What it does is read from the turn's moves, in the turns after the one the skill is used in."""

    stretches = False

    def _copies(self, state: GameState, row: OwnThing) -> bool:
        return 0 < self.left(state, row) <= row.params["turns"]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        by = beside(sim.state)
        return [f"{by[0].upper()}{by[1:]} thinks the character's thoughts, and does as they do."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "guard" and self._copies(sim.state, row):
            mark(sim, SHIELDS)
        return []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and self._copies(sim.state, row):
            mark(sim, COPIES)
            aim(sim, row, blow.foe.id)
        return super().after_hit(sim, row, blow)

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not marked(sim.state, SHIELDS):
            return None
        note(sim, SHIELDS, None)  # One attack a turn.
        by = beside(sim.state)
        return f"{by[0].upper()}{by[1:]} meets {foe.name}'s attack for the character."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        foe = aimed(sim.state, row) if marked(sim.state, COPIES) else None
        if foe is not None and foe.id == fight_of(sim.state).own_words.get(aim_key(row)):  # It still stands.
            lose(sim, foe, row.params["hits"], f"{row.name}: {beside(sim.state)}")

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if healed_now(sim):
            mark(sim, MENDED)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        if self._copies(sim.state, row) and (marked(sim.state, MENDED) or healed_now(sim)):
            heal(sim, row.params["heal"], row.name, skill=True)
        return []


class FourSeasons(Lasting):
    """The skill is used with its first season. Each turn after, any move may choose one that has not been;
    with none chosen, the next in the year's order comes."""

    stretches = False

    def _now(self, state: GameState) -> str | None:
        return next((s for s in SEASONS if marked(state, _key(s))), None)

    def _to_come(self, state: GameState) -> tuple[str, ...]:
        return tuple(s for s in SEASONS if _key(s) not in fight_of(state).own)

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return SEASONS

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return self._to_come(state) if self.left(state, row) and self._now(state) is None else ()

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
        if skill.id != row.id or choice is None:
            return []
        self.lasts_to(sim, row, row.params["turns"])
        return self.ordered(sim, row, choice)

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        choice = choice or self._to_come(sim.state)[0]
        mark(sim, _key(choice))
        words = [f"It is {choice}."]
        if choice == SPRING:
            healed = heal(sim, row.params["heal"], f"{row.name}, {SPRING}", skill=True)
            words += [f"{row.name} heals {healed} HP."] if healed else []
        if choice == AUTUMN:
            tag = f"{row.name}, {AUTUMN}: {SUNDERED} (1)"
            words += [put(sim, f, SUNDERED, 1, tag) for f in fight_of(sim.state).reachable]
        return words

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Winter is told here, which has the fight ask again who attacks."""
        return ["No foe attacks in the cold."] if act.last and self._now(sim.state) == WINTER else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        foe = effects.helped_at(fight_of(sim.state)) if self._now(sim.state) == SUMMER else None
        if foe is not None:
            lose(sim, foe, row.params["hits"], f"{row.name}, {SUMMER}")

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._now(state) == WINTER else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        to_come = self.orders(state, row)
        return [f"{row.name}: choose this turn's season, {' or '.join(to_come)}"] if to_come else []


def _key(season: str) -> str:
    return f"season_{season}"


class CirclingCrows(Lasting):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Used again while they circle, it never cuts their stay short."""
        until = fight_of(sim.state).own.get(row.id, 0)
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, row.id, max(until, fight_of(sim.state).own[row.id]))
        return ["Crows circle over the fight."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Whoever falls while none circle is no food for those that come later."""
        if not self.left(sim.state, row):
            self._feed(sim)
        return []

    def _feed(self, sim: Simulation) -> int:
        fallen = self._fresh(sim.state)
        for foe in fallen:
            note(sim, FED, 1, foe)
        return len(fallen)

    def _fresh(self, state: GameState) -> list[Foe]:
        return [f for f in fight_of(state).foes if not f.hp and not f.settled and not f.own.get(FED)]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        foes = fight_of(sim.state).reachable if self.left(sim.state, row) else []
        if foes:
            lose(sim, min(foes, key=lambda f: f.hp), row.params["hits"], row.name)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """Whoever fell this turn, to the crows or to what burned it after them."""
        up, fallen = self.left(sim.state, row), self._feed(sim)
        if up and fallen:
            note(sim, row.id, fight_of(sim.state).own[row.id] + row.params["longer"] * fallen)
        return []


class HalfLight(Lasting):
    """The turns after the one it is used in: light, dark, light, dark."""

    stretches = False

    def _phase(self, state: GameState, row: OwnThing) -> str:
        gone = row.params["turns"] - self.left(state, row)
        if gone < 0 or not self.left(state, row):
            return ""
        return "dark" if gone % 2 else "light"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        return ["Light and dark begin to turn around the character."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._phase(state, row) == "light" else []

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        dark = move == "attack" and self._phase(state, row) == "dark"
        return "it is dark this turn: your attacks don't reach the foes" if dark else None

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._phase(state, row) == "dark" else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        dark = self._phase(sim.state, row) == "dark"
        return ["In the dark, no attack reaches the character."] if dark else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        phase, left = self._phase(state, row), self.left(state, row)
        now = {"light": "light, your attack does 1 more hit", "dark": "dark, no attack reaches either side"}
        return [f"{row.name}: {turns_word(left)}, now {now[phase]}"] if phase else []


RULES: dict[str, Joined] = {  # By skill id.
    "rust_rain": RustRain(),
    "buried_in_sand": BuriedInSand(),
    "same_thought": SameThought(),
    "four_seasons": FourSeasons(),
    "circling_crows": CirclingCrows(),
    "half_light": HalfLight(),
}
