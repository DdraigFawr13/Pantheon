"""Draft rules for the copied skills of MF16.S13 (D-251; s13.yaml, s13.md). Not part of the game: S13b moves
them to `engine/own/` with their tests. They use only hooks that `engine/own/parts.py` has today."""

from __future__ import annotations

from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import apply_condition
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Turn,
    chosen,
    fight_of,
    lose,
    mark,
    marked,
    note,
    put,
    turns_left,
)
from pantheon.engine.state import AWAY, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

ALWAYS = 99  # Turns that stand for the rest of the fight.
BLEEDING, BURNING, HELD, PRONE = "bleeding", "burning", "held", "prone"
SUNDERED, DISARMED, CONFUSED = "sundered", "disarmed", "confused"


def _now(sim: Simulation) -> int:
    return fight_of(sim.state).exchange


def _mine(row: OwnThing, skill: Skill | None) -> bool:
    return skill is not None and skill.id == row.id


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(sim.state).reachable if f is not foe]


def _off(sim: Simulation, foe: Foe, condition: str) -> None:
    if foe.conditions.get(condition):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})


def _weight(state: GameState, data: GameData, foe: Foe) -> int:
    """How much damage the foe's shown move does, before anything of the character's."""
    return data.combat.shown_blow(foe.intent, foe.threat, foe.tier)


# Blood ------------------------------------------------------------------------------------------------------


class TearTheWound(Joined):
    def asks_of(self, state: GameState, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return ("tear it wide", "cut it deep")

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not _mine(row, skill) or chosen(state, row.id) == "cut it deep":
            return []
        return [Spend(row.name, "", 0, row.params["open" if foe.conditions.get(BLEEDING) else "wide"])]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        if chosen(sim.state, row.id) == "cut it deep":
            return [apply_condition(sim, blow.foe, BLEEDING, row.params["deep"]) or ""]
        _off(sim, blow.foe, BLEEDING)
        return []


# Mind -------------------------------------------------------------------------------------------------------


class SidestepFate(Joined):
    READY = "sidestep_ready"

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "a sidestep is ready already" if fight_of(state).own.get(self.READY) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.READY, row.params["steps"])
        return ["The character has seen a step that will be needed later."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return ("sidestep",) if fight_of(state).own.get(self.READY) else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != "sidestep":
            return []
        note(sim, self.READY, fight_of(sim.state).own[self.READY] - 1 or None)
        mark(sim, "sidestepping")
        return ["The character is not where fate had put them."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, "sidestepping") else None


class IllPortent(Joined):
    DAY, WAIT = "omen", "omen_wait"  # On a foe: the turn named, and how far off it was.
    WAITS = ("next turn", "in 2 turns", "in 3 turns")

    def asks_of(self, state: GameState, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return self.WAITS

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        wait = self.WAITS.index(chosen(sim.state, row.id) or self.WAITS[0]) + 1
        note(sim, self.DAY, _now(sim) + wait, blow.foe)
        note(sim, self.WAIT, wait, blow.foe)
        return [f"{blow.foe.name} knows which turn to fear."]

    def _today(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(self.DAY) == fight_of(state).exchange

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._today(state, foe) else percent

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        more = foe.own.get(self.WAIT, 0) if self._today(state, foe) else 0
        return [Spend(row.name, "", 0, more)] if more else []


class MirrorImages(Joined):
    LEFT = "images"

    def _left(self, state: GameState) -> int:
        return fight_of(state).own.get(self.LEFT, 0)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "your images are still here" if self._left(state) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.LEFT, row.params["images"])
        return ["Two images of the character stand beside them."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return ("image",) if self._left(state) else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != "image":
            return []
        note(sim, self.LEFT, self._left(sim.state) - 1 or None)
        mark(sim, "image_sent")
        return ["An image attacks first."]

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return marked(state, "image_sent")

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if marked(state, "image_sent") else []

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self._left(sim.state):
            return None
        note(sim, self.LEFT, self._left(sim.state) - 1 or None)
        return f"{foe.name} attacks an image, and it is gone."


# Song -------------------------------------------------------------------------------------------------------


class StillingDirge(Joined):
    UNTIL, BEGUN = "dirge", "dirge_begun"  # On a foe: the last turn it is stilled, and the turn it began.

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, self.UNTIL, _now(sim), blow.foe)
        note(sim, self.BEGUN, _now(sim), blow.foe)
        return [f"{blow.foe.name} forgets to move while the singing goes on."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(self.UNTIL)) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        songs = {s.id for s in sim.rules.data.skills_on(True) if "song" in s.affinities}
        sung = not songs.isdisjoint(turn.found.used)
        for foe in fight_of(sim.state).standing:
            if foe.own.get(self.UNTIL) != _now(sim):
                continue
            most = row.params["elite" if foe.threat == "elite" else "turns"]
            if sung and _now(sim) + 1 < foe.own[self.BEGUN] + most:
                note(sim, self.UNTIL, _now(sim) + 1, foe)


class Discord(Joined):
    UNTIL = "discord"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        if blow.felled or not others:
            turns = row.params["alone"]
            return [] if blow.felled else [apply_condition(sim, blow.foe, CONFUSED, turns) or ""]
        last = _now(sim) + row.params["turns"] - 1
        for foe in (blow.foe, others[0]):
            note(sim, self.UNTIL, last, foe)
        return [f"{blow.foe.name} and {others[0].name} get in each other's way."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        data, near = sim.rules.data, fight_of(sim.state).reachable
        pair = [f for f in near if turns_left(sim.state, f.own.get(self.UNTIL))]
        if foe not in pair or len(pair) < 2:
            return None
        from pantheon.engine.combat import blow_percent  # It is built on this package.

        coming = [f for f in pair if blow_percent(sim.state, data, f) > 0]
        if len(coming) < 2 or foe is max(coming, key=lambda f: _weight(sim.state, data, f)):
            return None
        return f"{foe.name} can't get past the other one to attack."


# Shadow -----------------------------------------------------------------------------------------------------


class ShadowSnare(Joined):
    UNTIL = "snared"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        held = [blow.foe, *_others(sim, blow.foe)][: row.params["foes"]]
        for foe in held:
            note(sim, self.UNTIL, _now(sim) + row.params["turns"] - 1, foe)
        mark(sim, "snaring")
        return [f"{foe.name}'s shadow holds it where it stands." for foe in held]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(self.UNTIL)) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return bool(turns_left(state, foe.own.get(self.UNTIL)))

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        held = turns_left(state, foe.own.get(self.UNTIL)) and not _mine(row, skill)
        return [Spend(row.name, "", 0, row.params["hits"])] if held else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if act.kind != "attack" or foe is None or marked(sim.state, "snaring") or not foe.own.get(self.UNTIL):
            return []
        note(sim, self.UNTIL, None, foe)
        return [f"{foe.name} is free of its shadow."]


class CleanCut(Joined):
    UNTIL = "clean_cut"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, self.UNTIL, _now(sim) + row.params["turns"], blow.foe)
        return [f"{blow.foe.name} hasn't noticed the cut."]

    def _cut(self, state: GameState) -> list[Foe]:
        return [f for f in fight_of(state).reachable if turns_left(state, f.own.get(self.UNTIL))]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return ("open the cut",) if self._cut(state) else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice is None:
            return []
        mark(sim, "opening")
        return ["The character lets the cut open."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        cut = self._cut(sim.state) if marked(sim.state, "opening") and act.last else []
        for foe in cut:  # After the move: a foe that fell to the cut could not be its target.
            note(sim, self.UNTIL, None, foe)
            lose(sim, foe, row.params["hits"], row.name)
        return [f"The cut in {foe.name} opens." for foe in cut]


# Binding ----------------------------------------------------------------------------------------------------


class WitchsKnot(Joined):
    PULLS, SHUT = "knot", "knot_shut"  # On a foe: 1, and 1 more for each attack; the last turn it is shut.

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for foe in fight_of(sim.state).standing:
            note(sim, self.PULLS, 1 if foe is blow.foe else None, foe)
        return [f"The knot sits loose on {blow.foe.name}, and every pull will tighten it."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if turns_left(state, foe.own.get(self.SHUT)):
            return 0
        return percent * (100 - row.params["less"] * foe.own.get(self.PULLS, 0)) // 100

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            pulls = foe.own.get(self.PULLS)
            if pulls is None:
                continue
            shut = pulls >= row.params["pulls"]
            note(sim, self.PULLS, None if shut else pulls + 1, foe)
            if shut:
                note(sim, self.SHUT, _now(sim) + row.params["shut"], foe)


class Reversal(Joined):
    UNTIL = "reversal"

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.UNTIL, _now(sim) + row.params["turns"] - 1)
        return ["The next attack of the character's that fails will turn on its foe."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "attack" or not turns_left(sim.state, fight_of(sim.state).own.get(self.UNTIL)):
            return []
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        rolls = [p for t, p in sim.events if t in ("check_resolved", "check_rerolled")]
        if foe is None or not rolls or rolls[-1]["outcome"] != "failure":
            return []
        note(sim, self.UNTIL, None)
        note(sim, "reversed", _now(sim), foe)
        return [f"The failure is {foe.name}'s now."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get("reversed") == fight_of(state).exchange else percent


class TrippingRope(Joined):
    LAID, FELL = "rope", "over_the_rope"

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "the rope is laid already" if fight_of(state).own.get(self.LAID) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.LAID, 1)
        return ["A rope lies ready for the first foe that charges in."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.intent != "heavy" or not fight_of(sim.state).own.get(self.LAID):
            return None
        note(sim, self.LAID, None)
        note(sim, self.FELL, 1, foe)
        return f"{foe.name} charges into the rope and goes down hard."

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fell = [f for f in fight_of(sim.state).standing if f.own.get(self.FELL)]
        turns = row.params["exchanges"]
        for foe in fell:
            note(sim, self.FELL, None, foe)
            lose(sim, foe, row.params["hits"], "its own charge", foe.hit_hp)
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in fell if f.hp > 0]


class TieThemAll(Joined):
    TIED = "roped"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        tied = [blow.foe, *_others(sim, blow.foe)][: row.params["foes"]]
        for foe in tied:
            note(sim, self.TIED, 1, foe)
        return ["The foes are tied: when one falls, it pulls at the rest."]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        while fallen := [f for f in fight_of(sim.state).foes if f.hp <= 0 and f.own.get(self.TIED)]:
            for foe in fallen:
                note(sim, self.TIED, None, foe)
                for other in [f for f in fight_of(sim.state).standing if f.own.get(self.TIED)]:
                    lose(sim, other, row.params["hits"], f"{foe.name}'s fall")
        return []


# Space ------------------------------------------------------------------------------------------------------


class PocketPrison(Joined):
    IN, UNDER = "pocketed", "under_the_pocket"

    def asks_of(self, state: GameState, skill: Skill, foe: Foe) -> tuple[str, ...]:
        others = tuple(f"onto {f.id}" for f in fight_of(state).reachable if f is not foe)
        return others if len(others) > 1 else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        named = (chosen(sim.state, row.id) or "").removeprefix("onto ")
        below = next((f for f in others if f.id == named), others[0] if others else None)
        note(sim, self.IN, 1, blow.foe)
        if below is not None:
            note(sim, self.UNDER, 1, below)
        return [apply_condition(sim, blow.foe, AWAY, row.params["exchanges"]) or ""]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        out = [f for f, c in found.ended if c == AWAY and f.own.get(self.IN)]
        words: list[Later] = []
        for foe in out:
            note(sim, self.IN, None, foe)
            below = [f for f in fight_of(sim.state).standing if f.own.get(self.UNDER)]
            for f in (foe, *below):
                note(sim, self.UNDER, None, f)
                lose(sim, f, row.params["hits"], "the fall")
            turns = row.params["prone"]
            words += [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in below if f.hp > 0]
        return words


class FoldedWall(Joined):
    UNTIL, TURNED = "folded", "turned_back"  # On the fight, and on a foe: the turn it was turned back in.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.UNTIL, _now(sim) + row.params["turns"] - 1)
        for foe in fight_of(sim.state).foes:
            note(sim, self.TURNED, None, foe)
        return ["The air folds in front of the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not turns_left(sim.state, fight_of(sim.state).own.get(self.UNTIL)) or foe.own.get(self.TURNED):
            return None
        note(sim, self.TURNED, _now(sim), foe)
        return f"{foe.name} walks into the fold and comes out where it started, facing away."

    def _back(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(self.TURNED) == fight_of(state).exchange - 1

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._back(state, foe)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._back(state, foe) else []


class Ripple(Joined):
    BEGUN = "ripple"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.BEGUN, _now(sim))
        return ["The air around the character begins to ripple."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        begun = fight_of(sim.state).own.get(self.BEGUN)
        if begun is None or sim.rng.roll("world", 4) > _now(sim) - begun + 2:
            return None
        return f"{foe.name}'s attack passes through a ripple."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        begun = fight_of(sim.state).own.get(self.BEGUN)
        if begun is not None and (turn.damage or _now(sim) - begun >= row.params["turns"] - 1):
            note(sim, self.BEGUN, None)


class StrikeFromBehind(Joined):
    BEHIND = "behind_it"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for foe in fight_of(sim.state).standing:
            note(sim, self.BEHIND, 1 if foe is blow.foe else None, foe)
        return [f"The character stays behind {blow.foe.name}."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent // 2 if foe.own.get(self.BEHIND) else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        held = [f for f in fight_of(sim.state).standing if f.own.get(self.BEHIND)]
        lost = [f for f in held if act.kind != "attack" or act.target != f.id]
        for foe in lost:
            note(sim, self.BEHIND, None, foe)
        return [f"{f.name} turns round to face the character." for f in lost]


class MazeOfDoors(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        data, foes = sim.rules.data, fight_of(sim.state).reachable
        foes = sorted(foes, key=lambda f: _weight(sim.state, data, f))
        for n, foe in enumerate(foes):
            apply_condition(sim, foe, AWAY, min(n + 1, row.params["turns"]))
        return ["Every foe walks through a door, and none of them comes out in the same place."]


# Spirit -----------------------------------------------------------------------------------------------------


class GhostForm(Joined):
    TAKES = ("its strength", "its guard", "its plan")
    STRONG = "taken_strength"

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return self.TAKES

    def aims(self, skill: Skill) -> bool:
        return True

    def after_cast(self, sim, row, skill, outcome, acts, target, choice):  # type: ignore[no-untyped-def]
        if skill.id != row.id:
            return []
        mark(sim, "ghost")
        foe = next(f for f in fight_of(sim.state).standing if f.id == target)
        if choice == self.TAKES[2]:
            from pantheon.engine import combat  # It draws the foes' moves, and is built on this package.

            note(sim, "plan_known", 1, foe)
            return combat.show_moves(sim, foe, row.params["moves"], row.name)
        if choice == self.TAKES[0]:
            note(sim, self.STRONG, 1)
        taken = DISARMED if choice == self.TAKES[0] else SUNDERED
        return [put(sim, foe, taken, row.params["exchanges"], f"{row.name}: {taken}")]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(self.STRONG) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, self.STRONG, None)
        return []

    def check_bonus(self, state, data, row, check):  # type: ignore[no-untyped-def]
        if state.fight is None or check.move != "attack":
            return 0
        foe = next((f for f in state.fight.standing if f.id == check.target), None)
        return row.params["bonus"] if foe is not None and foe.own.get("plan_known") else 0

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, "ghost") else None


# Joined -----------------------------------------------------------------------------------------------------


class MoltenBlade(Joined):
    METAL = "molten_metal"
    COLD = ("frost", "tide")

    def _sets(self, sim: Simulation, row: OwnThing, foe: Foe) -> str:
        note(sim, self.METAL, None, foe)
        return apply_condition(sim, foe, SUNDERED, ALWAYS, tag=f"{row.name}: the metal sets") or ""

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, turns = blow.foe, row.params["exchanges"]
        if blow.felled:
            return []
        if _mine(row, blow.skill):
            note(sim, self.METAL, 1, foe)
            return [apply_condition(sim, foe, BURNING, turns) or ""]
        cold = blow.skill is not None and not set(self.COLD).isdisjoint(blow.skill.affinities)
        if not foe.own.get(self.METAL) or not cold:
            return []
        _off(sim, foe, BURNING)
        return [self._sets(sim, row, foe), put(sim, foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(self.METAL) and not foe.conditions.get(BURNING):
                self._sets(sim, row, foe)
        return []


class MoltenFloor(Joined):
    UNTIL = "molten_floor"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.UNTIL, _now(sim) + row.params["turns"] - 1)
        return ["The floor under the foes melts: whoever stands still sinks in."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not turns_left(sim.state, fight_of(sim.state).own.get(self.UNTIL)):
            return
        for foe in fight_of(sim.state).reachable:
            if foe not in turn.hitters:
                lose(sim, foe, row.params["hits"], row.name)


RULES: dict[str, Joined] = {  # By skill id.
    "pull_the_thread": TearTheWound(),
    "t2_seer_not_there": SidestepFate(),
    "t2_seer_bad_omen": IllPortent(),
    "three_of_me": MirrorImages(),
    "stilling_dirge": StillingDirge(),
    "t2_cantor_sour_note": Discord(),
    "shadow_snare": ShadowSnare(),
    "one_clean_cut": CleanCut(),
    "witchs_knot": WitchsKnot(),
    "t2_hexer_turnabout": Reversal(),
    "pull_the_knot": TrippingRope(),
    "tie_them_all": TieThemAll(),
    "pocket_prison": PocketPrison(),
    "folded_wall": FoldedWall(),
    "t2_riftwalker_ripple": Ripple(),
    "behind_you": StrikeFromBehind(),
    "maze_of_doors": MazeOfDoors(),
    "thin": GhostForm(),
    "molten_blade": MoltenBlade(),
    "molten_floor": MoltenFloor(),
}
