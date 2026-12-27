"""The rarer skills of Stone, Growth, Beast, Life, Death and Light that were copies (MF16.S12b, D-251;
docs/specs/varied-skills/s12.md). Their numbers are in `world/data/adapted/mf16_s12.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. "Less damage" is a part of the
attack itself (`blow`), as the cards say, and not points off it. What makes a foe unable to attack goes on by
`put` or `stop_until`, so no foe is stopped again too soon; Constrict alone keeps a hold it did not make."""

from __future__ import annotations

from pantheon.engine import settle, skill_growth
from pantheon.engine.checks import adds
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD, apply_condition, guarding
from pantheon.engine.own.adapted_s3 import UnseenByOne
from pantheon.engine.own.adapted_s7 import HEAVY, STALKS, STRIKE, Lasting, beside
from pantheon.engine.own.joined import BLEEDING, WITHERED, Joined, Mine
from pantheon.engine.own.light import SHOWN, SPOT
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    burn,
    chosen,
    fight_of,
    heal,
    lose,
    lose_hp,
    mark,
    marked,
    mend,
    note,
    put,
    remember,
    running,
    share_of,
    turns_left,
)
from pantheon.engine.own.promises import Clean
from pantheon.engine.own.shadow import HIDDEN
from pantheon.engine.own.shared import astray, gives_in, stop_until
from pantheon.engine.own.varied_s7 import _OnFight
from pantheon.engine.state import APART, BANK, HOLY, WALLED, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

ELITE = "elite"
BLINDED, POISONED, PRONE, SHAKEN = "blinded", "poisoned", "prone", "shaken"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    """The other foes within reach, those that the player named first (D-240)."""
    return fight_of(sim.state).others(foe.id, sim.also)


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _later(row: OwnThing, foe: Foe, condition: str, turns: int) -> Later:
    return Later(foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _off(sim: Simulation, foe: Foe, condition: str) -> None:
    if foe.conditions.get(condition):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})


def _less(percent: int, part: int) -> int:
    return percent * (100 - part) // 100


def _span(row: OwnThing, foe: Foe, turns: str = "turns") -> int:
    """How long it lasts on this foe: an elite is free sooner."""
    return int(row.params[ELITE if foe.threat == ELITE else turns])


class _Holds(Clean):
    """A Bind whose own rule says whom it holds, and for how long."""

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        return False


# Stone ------------------------------------------------------------------------------------------------------

SIDES = ("left side", "right side")


class EarthenRampart(Lasting):
    """On each foe that was within reach: its side of the bank, 1 or 2 (`BANK`). Those that are not on the
    character's are kept apart as a wall does it, which `rare_foes.end` counts down. Once the foes are all on
    one side, no side is kept any more, and the bank is only cover."""

    stretches = False
    through_walls = True
    may_leave_out = True
    AT = "bank_at"  # On the fight: the side the character stands on.

    def _across(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(BANK, 0) not in (0, fight_of(state).own.get(self.AT))

    def _splits(self, state: GameState, row: OwnThing) -> bool:
        sides = {f.own.get(BANK) for f in fight_of(state).standing} - {None}
        return self.left(state, row) > 0 and len(sides) > 1

    def _stand(self, sim: Simulation, row: OwnThing, side: int) -> list[str]:
        note(sim, self.AT, side)
        for foe in fight_of(sim.state).standing:
            if foe.own.get(BANK) and not foe.own.get(APART):
                note(sim, WALLED, self.left(sim.state, row) if self._across(sim.state, foe) else None, foe)
        return [f"The character stands on the {SIDES[side - 1]} of the bank."]

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return SIDES if len(fight_of(state).reachable) > 1 else ()

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        foes = fight_of(sim.state).reachable
        if len(foes) < 2:
            return ["A bank of earth stands between the character and the foe."]
        for n, foe in enumerate(foes):
            note(sim, BANK, 1 if n < (len(foes) + 1) // 2 else 2, foe)
        said = self._stand(sim, row, SIDES.index(sim.choice) + 1 if sim.choice in SIDES else 1)
        return ["A bank of earth cuts the fight in two.", *said]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return SIDES if self._splits(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        at_a_foe = move in ("attack", "settle", "study", "cast") and (skill is None or skill.form != "mend")
        return "with a move at a foe you go to the side that foe is on" if at_a_foe else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        side = SIDES.index(choice) + 1
        there = [f.name for f in fight_of(state).standing if f.own.get(BANK) == side]
        if not there:
            half = (len(fight_of(state).reachable) + 1) // 2
            near = fight_of(state).reachable
            there = [f.name for f in (near[:half] if side == 1 else near[half:])]
        return [f"Only {' and '.join(there)} can attack you."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        return self._stand(sim, row, SIDES.index(choice) + 1) if choice in SIDES else []

    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        other = foe.far or foe.under or foe.blown or foe.own.get(APART)
        return foe.walled and not other and self.left(state, row) > 0 and self._across(state, foe)

    def heard(self, state: GameState, row: OwnThing) -> bool:
        return self._splits(state, row)

    def steps_to(self, sim: Simulation, row: OwnThing, foe: Foe) -> None:
        if foe.walled and self._across(sim.state, foe) and self.left(sim.state, row):
            self._stand(sim, row, foe.own[BANK])

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        cover = self.left(state, row) and not any(f.own.get(BANK) for f in fight_of(state).foes)
        return _less(percent, row.params["percent"]) if cover else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self.left(sim.state, row) or self._splits(sim.state, row):
            return
        for foe in fight_of(sim.state).foes:
            if self._across(sim.state, foe):
                note(sim, WALLED, None, foe)
            note(sim, BANK, None, foe)

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        for foe in fight_of(sim.state).foes if not self.left(sim.state, row) else ():
            note(sim, BANK, None, foe)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        side = fight_of(state).own.get(self.AT, 1) if self._splits(state, row) else 0
        where = f", you are on the {SIDES[side - 1]}" if side else ""
        return [f"{t}{where}" for t in super().tags(state, data, row)]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        side = foe.own.get(BANK)
        return {f"on the {SIDES[side - 1]} of the bank": self.left(state, row)} if side else {}


class GraniteSkin(_OnFight):
    """What is kept is the cracks it can still take."""

    SHATTERS = "granite_shatters"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["cracks"])
        return ["The character's skin turns to granite."]

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        up = move == "flee" and self.up(state, row)
        return "your granite skin is too heavy to run or jump with until it shatters" if up else None

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        left = self.up(sim.state, row)
        if not left:
            return None
        left -= row.params["heavy"] if foe.intent == HEAVY else 1
        note(sim, row.id, max(0, left) or None)
        if left > 0:
            return f"{foe.name}'s attack only cracks the granite."
        mark(sim, self.SHATTERS)
        return f"{foe.name}'s attack breaks the granite, and it flies apart."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).reachable if marked(sim.state, self.SHATTERS) else ():
            lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.up(state, row)
        return [f"{row.name}: {left} crack{'s' if left > 1 else ''} until it shatters"] if left else []


class StatueBreaker(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = min(row.params["most"], blow.seen.left.get(HELD, 0))
        if not turns:
            return []
        _off(sim, blow.foe, HELD)
        others = _others(sim, blow.foe)
        for foe in others:
            lose(sim, foe, row.params["hits"] * turns, row.name)
        return [f"Stone flies from {blow.foe.name}." if others else f"{blow.foe.name} is free again."]


class Avalanche(Joined):
    """What is kept is the turn it comes down in."""

    CAUGHT = (PRONE, HELD, BLINDED, "lulled", "fast_asleep")

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        return ["High above, the slope begins to move."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Before the turn's conditions run out, so that one with its last turn still counts."""
        if fight_of(sim.state).own.get(row.id) != _now(sim.state):
            return
        note(sim, row.id, None)
        for foe in fight_of(sim.state).reachable:
            caught = any(foe.conditions.get(c) for c in self.CAUGHT)
            lose(sim, foe, _span(row, foe, "caught") if caught else row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(row.id))
        when = "at the end of this turn" if left == 1 else f"in {left} turns"
        return [f"{row.name}: it comes down {when}"] if left else []


# Growth -----------------------------------------------------------------------------------------------------

DEEP, WIDE = "deep roots", "wide roots"


class GraspingRoots(_Holds):
    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (DEEP, WIDE)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == WIDE:
            return ["No foe can attack this turn."]
        return [f"The foe can't attack for {row.params['deep']} turns, an elite for {row.params[ELITE]}."]

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        if sim.choice != WIDE:
            return [_put(sim, row, foe, HELD, _span(row, foe, "deep"))]
        return [_put(sim, row, f, HELD, row.params["wide"]) for f in fight_of(sim.state).reachable]


class BrambleHedge(Lasting):
    stretches = False
    LAST = "hedge_last"  # The last turn it can stand in, however well it is fed.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, self.LAST, _now(sim.state) + row.params["most"] - 1)
        return ["A hedge of brambles closes around the character."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, row.params["percent"]) if self.left(state, row) else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any other Growth skill feeds it, whatever its roll; two in a turn feed it once."""
        fed, own = f"{row.id}_fed", fight_of(sim.state).own
        feeds = act.skill is not None and act.skill.id != row.id and row.affinity in act.skill.affinities
        if not feeds or not self.left(sim.state, row) or marked(sim.state, fed):
            return []
        if own[row.id] >= own.get(self.LAST, 0):
            return []
        mark(sim, fed)
        note(sim, row.id, own[row.id] + 1)
        return ["The hedge grows on."]


class Sting(Mine):
    """`quiet` in its row: it wakes nobody and gives nobody away, so what hides the character adds no hit of
    its own to it, and stays."""

    def _unseen(self, state: GameState, foe: Foe) -> bool:
        own = fight_of(state).own
        hides = own.get(HIDDEN) or own.get(STALKS) or own.get(NinthLife.HIDES)
        return bool(hides or turns_left(state, foe.own.get(UnseenByOne.BLIND_TO)))

    def _spelled(self, data: GameData, foe: Foe) -> bool:
        found = [data.condition_of(c) for c, left in foe.conditions.items() if left > 0]
        return any(c is not None and c.ends_on_hit for c in found)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not self.is_mine(skill, row):
            return []
        cases = self._unseen(state, foe) + self._spelled(data, foe)
        return [Spend(row.name, "", 0, cases * row.params["hits"])] if cases else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return [] if blow.felled else [_put(sim, row, blow.foe, POISONED, row.params["exchanges"])]


class Heartwood(_OnFight):
    """What is kept is its rings."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["start"])
        return ["The character's skin turns to wood."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, row.params["percent"] * self.up(state, row))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        rings = self.up(sim.state, row)
        if rings and turn.damage:
            note(sim, row.id, min(row.params["most"], rings + 1))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        rings = self.up(state, row)
        less = f"attacks on you do {row.params['percent'] * rings} % less damage"
        return [f"{row.name}: {rings} ring{'s' if rings > 1 else ''}, {less}"] if rings else []


class Constrict(Mine):
    """On the foe: how often it has been squeezed in a row, and in which turn last. Each squeeze keeps the
    hold for the next turn, and no longer; the last one it may have keeps it no more."""

    TIMES, LAST = "squeezed", "squeezed_at"

    def _row(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        """The squeezes that come right before one made now."""
        times = foe.own.get(self.TIMES, 0) if foe.own.get(self.LAST) == _now(state) - 1 else 0
        return times if times < _span(row, foe) else 0

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if foe.conditions.get(HELD) else f"{row.name} needs a foe that is held"

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not self.is_mine(skill, row):
            return []
        return [Spend(row.name, "", 0, row.params["hits"] + row.params["more"] * self._row(state, row, foe))]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, self.TIMES, self._row(sim.state, row, blow.foe) + 1, blow.foe)
        mark_foe(sim, self.LAST, blow.foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        now = _now(sim.state)
        for foe in [f for f in fight_of(sim.state).standing if f.own.get(self.LAST) == now]:
            if foe.own[self.TIMES] < _span(row, foe) and foe.conditions.get(HELD) == 1:
                apply_condition(sim, foe, HELD, 2, tag=f"{row.name}: held for 1 turn more", exact=True)
                note(sim, "stopped", now + 1, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        times = self._row(state, row, foe) if foe.conditions.get(HELD) else 0
        return {"squeezed in a row, times": times} if times else {}


def mark_foe(sim: Simulation, key: str, foe: Foe) -> None:
    note(sim, key, _now(sim.state), foe)


THROW = "throw a thorn"


class SharpThorns(_OnFight):
    """What is kept is the thorns left."""

    THROWN = "thorn_thrown"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["thorns"])
        return ["Long thorns grow from the character's skin."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (THROW,) if self.up(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return None if move == "attack" else "a thorn is thrown only with an attack"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["If your attack succeeds, it does 1 more hit. The thorn is gone either way."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice == THROW:
            note(sim, row.id, self.up(sim.state, row) - 1 or None)
            mark(sim, self.THROWN)
        return []

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if marked(state, self.THROWN) else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in turn.hitters if f.hp][: self.up(sim.state, row)]:
            note(sim, row.id, self.up(sim.state, row) - 1 or None)
            lose(sim, foe, row.params["hits"], "your thorn")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.up(state, row)
        return [f"{row.name}: {left} left"] if left else []


# Beast ------------------------------------------------------------------------------------------------------


class PackHold(_Holds):
    """On the foe: the beast has it. An attack that goes at the beast frees it, at the end of that turn."""

    LETS_GO = "beast_lets_go"

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        said = _put(sim, row, foe, HELD, _span(row, foe))
        if foe.conditions.get(HELD):
            note(sim, row.id, 1, foe)
        return [said]

    def _bitten(self, state: GameState, row: OwnThing) -> list[Foe]:
        return [f for f in fight_of(state).standing if f.own.get(row.id) and f.conditions.get(HELD)]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self._bitten(sim.state, row) or marked(sim.state, self.LETS_GO):
            return None
        if sim.rng.roll("world", row.params["chance"]) != 1:
            return None
        mark(sim, self.LETS_GO)
        return astray(sim, foe, f"{foe.name} attacks {beside(sim.state)}, and it lets go")

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in self._bitten(sim.state, row) if marked(sim.state, self.LETS_GO) else ():
            _off(sim, foe, HELD)
        for foe in fight_of(sim.state).standing:
            if foe.conditions.get(HELD, 0) < 2:  # It runs out now.
                note(sim, row.id, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return (
            {f"in the jaws of {beside(state)}": foe.conditions[HELD]}
            if foe in self._bitten(state, row)
            else {}
        )


class CirclingPack(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["Wolves begin to circle the fight."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if act.kind == "attack" and foe is not None and self.left(sim.state, row):
            mark_foe(sim, row.id, foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        free = [f for f in fight_of(sim.state).reachable if f.own.get(row.id) != _now(sim.state)]
        if free and self.left(sim.state, row):
            lose(sim, max(free, key=lambda f: f.hp), row.params["hits"], "the pack")


LET_GO, HANG_ON = "let go", "hang on"


class RippingBite(Joined):
    """On the foe: the turn in which the character hangs on to it, and then the turn in which it was torn."""

    TORN = "torn"

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return (LET_GO, HANG_ON)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        if chosen(sim.state, row.id) != HANG_ON:
            return [_put(sim, row, blow.foe, BLEEDING, row.params["bleeds"])]
        note(sim, row.id, _now(sim.state) + 1, blow.foe)
        return [f"The character's teeth stay in {blow.foe.name}."]

    def _hangs(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return foe.own.get(row.id) == _now(state) and foe in fight_of(state).reachable

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        on = next((f for f in fight_of(state).foes if self._hangs(state, row, f)), None)
        if on is None or move not in ("guard", "flee"):
            return None
        return f"your teeth are in {on.name} this turn, so you can't block or run"

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._hangs(state, row, foe)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in fight_of(sim.state).standing if self._hangs(sim.state, row, f)]:
            mark_foe(sim, self.TORN, foe)
            lose(sim, foe, row.params["hits"], row.name)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        torn = [f for f in fight_of(sim.state).standing if f.own.get(self.TORN) == _now(sim.state)]
        return [_later(row, f, BLEEDING, row.params["bleeds"]) for f in torn]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"your teeth are in it": left} if left else {}


class Hackles(_OnFight):
    """What is kept is the turn it began in."""

    def _low(self, state: GameState, row: OwnThing) -> bool:
        return state.hp * 100 <= state.max_hp * row.params["above"]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        low = skill.id == row.id and self._low(state, row)
        return f"{row.name}: you look hurt, so no foe would believe it" if low else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state))
        return ["The character looks too dangerous to go all out against."]

    def _awed(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        begun = self.up(state, row)
        return bool(begun) and (foe.threat != ELITE or _now(state) < begun + row.params[ELITE])

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if foe.intent != HEAVY or not self._awed(state, row, foe):
            return percent
        table = data.combat
        plain, heavy = (table.shown_blow(i, foe.threat, foe.tier) for i in (STRIKE, HEAVY))
        return percent * plain // heavy

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.up(sim.state, row) and self._low(sim.state, row):
            note(sim, row.id, None, tag=f"{row.name}: the foes see that you are hurt")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        awed = any(self._awed(state, row, f) for f in fight_of(state).standing)
        return [f"{row.name}: a heavy attack does only as much as a plain one"] if awed else []


class Tusk(Mine):
    """On a foe: the turn in which the character is furious with it."""

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if turn.damage else ():
            note(sim, row.id, _now(sim.state) + 1, foe)

    def _furious(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return foe.own.get(row.id) == _now(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = self.is_mine(skill, row) and self._furious(state, row, foe)
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or not self._furious(sim.state, row, blow.foe):
            return []
        return [_put(sim, row, blow.foe, PRONE, row.params["prone"])]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {f"it hurt you, {row.name} does more": 1} if self._furious(state, row, foe) else {}


class MaulTheFallen(Mine):
    """On the foe: the character has dragged it off. The others are apart as behind a wall (`APART`)."""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = self.is_mine(skill, row) and foe.conditions.get(PRONE)
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        if blow.felled or PRONE not in blow.seen.conditions or not others:
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"] - 1, blow.foe)
        for foe in others:
            note(sim, APART, 1, foe)
            note(sim, WALLED, row.params["turns"], foe)
        return [f"The character drags {blow.foe.name} away from the others."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._together(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._together(sim, row)  # It may have bled to death, or its time is up.
        return []

    def _together(self, sim: Simulation, row: OwnThing) -> None:
        alone = any(turns_left(sim.state, f.own.get(row.id)) for f in fight_of(sim.state).standing)
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(APART)]:
            if not alone or not foe.walled:
                note(sim, WALLED, None, foe)
                note(sim, APART, None, foe)


class NinthLife(Joined):
    """Kept from fight to fight: the lives left when one was last spent, and the Level then (`steps`), as one
    comes back with each Level. While Shadow's own Hidden path is carried it does the hiding."""

    HIDES = "cat_hidden"

    def lives(self, state: GameState, row: OwnThing) -> int:
        kept, most = state.skill_notes.get(row.id, {}), int(row.params["lives"])
        since = state.steps - int(kept.get("level", state.steps))
        return min(most, int(kept.get("lives", most)) + row.params["back"] * max(0, since))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if not self.lives(sim.state, row):
            return ["The character has no life left to spend, so it is only a block."]
        note(sim, row.id, 1)
        return ["The next fall will not be the character's last."]

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        if not fight_of(sim.state).own.get(row.id) or fight_of(sim.state).holy:
            return None
        left = self.lives(sim.state, row) - 1
        note(sim, row.id, None)
        remember(sim, row, f"{row.name}: {left} left", lives=left, level=sim.state.steps)
        path = HIDDEN in running(sim.state, sim.rules.data)
        note(sim, HIDDEN if path else self.HIDES, 1, tag="You are hidden")
        return sim.state.hp

    def _alone(self, state: GameState) -> bool:
        return bool(fight_of(state).own.get(self.HIDES))

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._alone(state) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        up = self._alone(state) and not skill_growth.quiet(state, data, skill)
        return [Spend("From hiding", "", 0, row.params["hits"])] if up else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and not skill_growth.quiet(sim.state, sim.rules.data, blow.skill):
            note(sim, self.HIDES, None)
        return super().after_hit(sim, row, blow)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        left = self.lives(state, row)
        return f"{left} of {row.params['lives']} lives left." if left < row.params["lives"] else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        found = [f"{row.name}: an attack that would take you to 0 HP does nothing"]
        found = found if fight_of(state).own.get(row.id) else []
        return found + (["Hidden: your next hit does 1 more"] if self._alone(state) else [])


class RecklessBite(Mine):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self.is_mine(skill, row) else []

    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        healed = heal(sim, row.params["heal"], row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        up = any(f.id == act.target for f in fight_of(sim.state).standing)
        if not self.is_mine(act.skill, row) or act.kind != "attack" or not up:
            return []
        lost = burn(sim, row.params["pay"], row.name)
        return [f"The foe still stands, and the bite costs the character {lost} HP."] if lost else []


# Life -------------------------------------------------------------------------------------------------------


class Sanctuary(Lasting):
    """That no foe and no companion is brought down is seen to where they lose HP (`Fight.holy`); its span is
    under its own id, which is `HOLY`."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, HOLY, _now(sim.state) + row.params["turns"] - 1)
        return ["The ground is holy: nobody can be brought down on it."]

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        return 1 if fight_of(sim.state).holy else None

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None or check.move != "settle" or not state.fight.holy:
            return 0
        low = any(f.id == check.target and f.hp == 1 for f in state.fight.standing)
        return row.params["bonus"] if low else 0


class LastBreath(_OnFight):
    TURN = "last_breath_turn"  # On the fight: the last turn, once the attack has come.

    def _last(self, state: GameState) -> bool:
        return fight_of(state).own.get(self.TURN) == _now(state)

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        """The last turn itself can't end before its end, whatever comes in it."""
        fight = fight_of(sim.state)
        if self.TURN in fight.own:
            return 1
        if not self.up(sim.state, row) or fight.holy or fight.own.get("t2_skinchanger_ninth_life"):
            return None  # What costs less goes first.
        note(sim, row.id, None)
        note(sim, self.TURN, fight.exchange + 1, tag="You have one last turn")
        return 1

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "attack" and self._last(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._last(state) else []

    def bars_flight(self, state: GameState, row: OwnThing) -> str | None:
        return "this is your last turn: bring down a foe, or fall" if self._last(state) else None

    def _lives(self, sim: Simulation, row: OwnThing) -> None:
        note(sim, self.TURN, None, tag="You breathe again")
        mend(sim, share_of(sim.state.max_hp, row.params["heal"]) - sim.state.hp, row.name, skill=True)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        from pantheon.engine import combat  # It is built on this package.

        if not self._last(sim.state):
            return []
        if found.fell or settle.gave_in(sim):
            self._lives(sim, row)
        else:
            note(sim, self.TURN, None)
            combat.brought_down(sim, row.name)
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        if self.TURN in fight_of(sim.state).own:
            self._lives(sim, row)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if self._last(state):
            return [f"{row.name}: your last turn, unless a foe falls in it"]
        waits = f"{row.name}: an attack that would take you to 0 HP leaves you one last turn"
        return [waits] if self.up(state, row) else []


class FastRecovery(Joined):
    """It heals at the end of its turn, once the attacks have come. What they cost in the two turns before is
    kept on the fight."""

    LOST = ("hurt_last_turn", "hurt_turn_before")

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        last, before = (fight_of(sim.state).own.get(k, 0) for k in self.LOST)
        if marked(sim.state, row.id):
            back = share_of(turn.damage + last + before, row.params["part"])
            mend(sim, min(back, share_of(sim.state.max_hp, row.params["most"])), row.name, skill=True)
        note(sim, self.LOST[1], last or None)
        note(sim, self.LOST[0], turn.damage or None)


# Death ------------------------------------------------------------------------------------------------------


class HandsOfTheDead(_Holds):
    def _hands(self, state: GameState, row: OwnThing) -> int:
        fell = sum(not f.hp and not f.settled for f in fight_of(state).foes)
        return min(row.params["most"], 1 + fell)

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return self._hands(state, row) - 1 if skill.id == row.id else 0

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        foes = [foe, *_others(sim, foe)][: self._hands(sim.state, row)]
        return [_put(sim, row, f, HELD, row.params["exchanges"]) for f in foes]


class BarrowWall(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["A wall of bones rises around the character."]

    def dodges(self, sim: Simulation, row: OwnThing, coming: list[Foe]) -> list[Foe]:
        """They cross it all together or not at all; an elite, and the last one, need nobody."""
        still = [f for f in fight_of(sim.state).standing if f not in coming and not f.ours]
        if not still or not self.left(sim.state, row):
            return []
        return [f for f in coming if f.threat != ELITE]


class GraveWrappings(_OnFight):
    """What is kept is the layers left."""

    TORE = "tore_a_layer"  # On a foe: the turn in which it did.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["layers"])
        return ["Old linen winds itself around the character."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, row.params["percent"] * self.up(state, row))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in () if turn.guarded else turn.hitters[: self.up(sim.state, row)]:
            note(sim, row.id, self.up(sim.state, row) - 1 or None)
            mark_foe(sim, self.TORE, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        tore = [f for f in fight_of(sim.state).standing if f.own.get(self.TORE) == _now(sim.state)]
        return [_later(row, f, WITHERED, row.params["withered"]) for f in tore]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.up(state, row)
        less = f"attacks on you do {row.params['percent'] * left} % less damage"
        return [f"{row.name}: {left} layer{'s' if left > 1 else ''}, {less}"] if left else []


KEEP, SPEND = "keep the shell", "throw the shell"


class ThrowBones(Joined):
    """The bones are rolled for once the attack is done, so a card can't tell how they will fall."""

    may_leave_out = True
    THROWN = "bones_thrown"  # On the foe: how many are in the air.

    def _sharp(self, state: GameState, row: OwnThing) -> int:
        shell = fight_of(state).shell
        size = max(1, share_of(state.max_hp, row.params["each"]))
        return min(row.params["most"], shell.hp // size) if shell is not None else 0

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (KEEP, SPEND) if self._sharp(state, row) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        bones = row.params["bones"] + (self._sharp(state, row) if choice == SPEND else 0)
        gone = " Your shell is gone after it." if choice == SPEND else ""
        return [f"You throw {bones} bones.{gone}"]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        bones, shell = row.params["bones"], fight_of(sim.state).shell
        if sim.choice == SPEND and shell is not None:
            bones += self._sharp(sim.state, row)
            sim.emit("shell_changed", {"shell": None, "tag": f"The {shell.name} shell is thrown"})
        note(sim, self.THROWN, bones, blow.foe)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        words = []
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(self.THROWN)]:
            bones = foe.own[self.THROWN]
            note(sim, self.THROWN, None, foe)
            if not foe.hp:
                continue
            hits = sum(sim.rng.roll("world", row.params["sharp"]) == 1 for _ in range(bones))
            lose(sim, foe, hits, row.name)
            left = f"{foe.name} has {foe.hp} HP left" if foe.hp else f"{foe.name} is down"
            words.append(f"{hits} of {bones} bones do harm: {left}.")
        return words


# Light ------------------------------------------------------------------------------------------------------


class Judgement(Joined):
    """On a foe: what it has done, for the rest of the fight, and that it was found to have done nothing."""

    HURT, HIT_HARD, CLEAR = "has_hurt_you", "has_gone_all_out", "judged_clear"
    DARK = ("shadow", "death")

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            if turn.damage:
                note(sim, self.HURT, 1, foe)
            if foe.intent == HEAVY:
                note(sim, self.HIT_HARD, 1, foe)

    def deeds(self, foe: Foe) -> int:
        return bool(foe.own.get(self.HURT)) + bool(foe.own.get(self.HIT_HARD)) + (foe.affinity in self.DARK)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, deeds = blow.foe, self.deeds(blow.foe)
        if not deeds:
            note(sim, self.CLEAR, 1, foe)
            return [f"{foe.name} has done nothing yet that the light can hold against it."]
        blocked = guarding(sim.rules.data, foe)
        lose(sim, foe, min(row.params["most"], 1 + row.params["each"] * deeds) - blocked, row.name)
        return [f"The light finds what {foe.name} has done."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return _heeds(state, row, check, self.CLEAR)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        deeds = self.deeds(foe)
        return {"deeds to judge": deeds} if deeds else {}


def _heeds(state: GameState, row: OwnThing, check: Check, key: str) -> int:
    """The bonus to talk down a foe that has this key."""
    if state.fight is None or check.move != "settle":
        return 0
    heeds = any(f.id == check.target and f.own.get(key) for f in state.fight.standing)
    return row.params["bonus"] if heeds else 0


class Accusation(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        known = foe.sense_bonus or foe.own.get(SPOT) or any(s.by == SHOWN for s in blow.spends)
        if blow.felled or not known:
            return []
        note(sim, row.id, 1, foe)
        return [f"All can hear it, {foe.name} too.", _put(sim, row, foe, SHAKEN, row.params["turns"])]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return _heeds(state, row, check, row.id)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"accused, easier to talk down": 1} if foe.own.get(row.id) else {}


VOWS = ATTACK, BLOCK, TALK = ("vow to attack", "vow to block", "vow to talk")


class Conviction(Joined):
    """A vow is for the next turn: it is made under one key, and moves to the other once the turn is closed.
    So a vow to block may be kept with Conviction itself, and the next one made in the same turn."""

    MADE, DUE = "vow_made", "vow_due"
    KEPT, BROKEN = "vow_kept", "vow_broken"
    BLINDS = "blinded_by_a_vow"  # On a foe: the turn in which it attacked.

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return VOWS

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            ATTACK: "Next turn your attack does 1 more hit.",
            BLOCK: "Next turn your block can't fail, and each foe that attacks you is blinded.",
            TALK: f"Next turn talking gets {adds(row.params['bonus'])}.",
        }
        return [f"{does[choice]} If you do anything else, you can't use {row.name} again in this fight."]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        broken = skill.id == row.id and fight_of(state).own.get(self.BROKEN)
        return f"{row.name}: you broke your word in this fight" if broken else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.MADE, sim.choice or ATTACK)
        return ["The character says what they will do next."]

    def _due(self, state: GameState) -> str:
        return fight_of(state).own_words.get(self.DUE, "")

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "guard" and self._due(state) == BLOCK

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._due(state) == ATTACK else []

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        talks = state.fight is not None and check.move == "settle" and self._due(state) == TALK
        return row.params["bonus"] if talks else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Of two moves in a turn, either may keep it."""
        due = self._due(sim.state)
        if not due:
            return []
        if {ATTACK: act.kind == "attack", BLOCK: act.kind == "guard", TALK: act.move == "settle"}[due]:
            mark(sim, self.KEPT)
        if not act.last or marked(sim.state, self.KEPT):
            return []
        note(sim, self.BROKEN, 1)
        return ["The character does not do what they said."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        kept = self._due(sim.state) == BLOCK and marked(sim.state, self.KEPT)
        for foe in turn.hitters if kept else ():
            mark_foe(sim, self.BLINDS, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        lit = [f for f in fight_of(sim.state).standing if f.own.get(self.BLINDS) == _now(sim.state)]
        return [_later(row, f, BLINDED, row.params["blind"]) for f in lit]

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        note(sim, self.DUE, fight_of(sim.state).own_words.get(self.MADE))
        note(sim, self.MADE, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        due = self._due(state)
        return [f"{row.name}: you said that you would {due.removeprefix('vow to ')} this turn"] if due else []


class Censure(Joined):
    """On the foe: how often it was told, and the last turn it stands still in."""

    STILL = "censure_still"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, p = blow.foe, row.params
        times = foe.own.get(row.id, 0) + 1
        note(sim, row.id, times, foe)
        if times == 1:
            return [_put(sim, row, foe, BLINDED, p["blind"])]
        if times == 2:
            stilled = stop_until(sim, foe, self.STILL, _now(sim.state) + p["stop"] - 1)
            return [f"{foe.name} {'stands still and listens' if stilled else 'is too angry to stand still'}."]
        if gives_in(sim, foe):
            return [f"{foe.name} gives up."]
        lose_hp(sim, foe, foe.hp * p[ELITE] // 100, row.name)
        return [f"{foe.name} will not give up, but the words go deep."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(self.STILL)) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        times, still = foe.own.get(row.id, 0), turns_left(state, foe.own.get(self.STILL))
        return ({"censured, times": times} if times else {}) | ({"can't attack": still} if still else {})


class Unbowed(_OnFight):
    def _part(self, state: GameState, row: OwnThing) -> int:
        """In percent, by how many quarters of the HP are gone."""
        if not self.up(state, row):
            return 0
        steps = ((25, "third"), (50, "second"), (75, "first"))
        return next((row.params[k] for most, k in steps if state.hp * 100 <= state.max_hp * most), 0)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        super().cast(sim, row, acts, target)
        return ["Nothing will make the character bow."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, self._part(state, row))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        part = self._part(state, row)
        less = f"{part} % less" if part else "less, once you are at three quarters of your HP or lower"
        return [f"{row.name}: attacks on you do {less}"] if self.up(state, row) else []


RULES: dict[str, Joined] = {
    "earthen_rampart": EarthenRampart(),
    "t2_elementalist_statue": GraniteSkin(),
    "last_expression": StatueBreaker(),
    "avalanche": Avalanche(),
    "grasping_roots": GraspingRoots(),
    "bramble_hedge": BrambleHedge(),
    "t2_greenwarden_nettle": Sting(),
    "t2_greenwarden_heartwood": Heartwood(),
    "t2_greenwarden_constrict": Constrict(),
    "bristle": SharpThorns(),
    "pack_hold": PackHold(),
    "circling_pack": CirclingPack(),
    "t2_wildkin_harry": RippingBite(),
    "t2_wildkin_hackles": Hackles(),
    "t2_skinchanger_tusk": Tusk(),
    "t2_skinchanger_worry": MaulTheFallen(),
    "t2_skinchanger_ninth_life": NinthLife(),
    "taste_of_it": RecklessBite(),
    "sanctuary": Sanctuary(),
    "t2_votary_last_breath": LastBreath(),
    "back_on_your_feet": FastRecovery(),
    "hands_of_the_dead": HandsOfTheDead(),
    "barrow_wall": BarrowWall(),
    "t2_gravewalker_cerements": GraveWrappings(),
    "rattle": ThrowBones(),
    "searing_truth": Judgement(),
    "t2_inquisitor_accusation": Accusation(),
    "t2_inquisitor_conviction": Conviction(),
    "t2_oathknight_censure": Censure(),
    "t2_oathknight_unbowed": Unbowed(),
}
