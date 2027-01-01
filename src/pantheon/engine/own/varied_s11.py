"""The rarer skills of Flame, Storm, Wind and Iron that were copies (MF16.S11b, D-251;
docs/specs/varied-skills/s11.md). Their numbers are in `world/data/adapted/mf16_s11.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A foe that a rule here keeps
from attacking is noted as stopped (`stop_until`), so no rule can stop it again too soon. An attack that
misses the character, or that something takes for them, is no stop."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import takewhile
from typing import Any

from pantheon.engine import equipment, foe_hp, prices
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import FIGHT, Active, Spend
from pantheon.engine.magic import CLEAN, guarding
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.joined import SUNDERED, Joined, Mine
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    burn,
    fight_of,
    lose,
    mark,
    marked,
    may_stop,
    note,
    put,
    share_of,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import named, naming, stop_until
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

FLAME, STORM = "flame", "storm"
BURNING, DISARMED, PRONE = "burning", "disarmed", "prone"
STRIKE, GUARD = "strike", "guard"  # A foe's plain attack and its block, as `combat.yaml` calls them.
ELITE = "elite"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _foe(state: GameState, foe_id: str | None) -> Foe | None:
    return next((f for f in fight_of(state).standing if f.id == foe_id), None)


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    """The other foes within reach, those that the player named first (D-240)."""
    return fight_of(sim.state).others(foe.id, sim.also)


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _off(sim: Simulation, foe: Foe, condition: str) -> None:
    if foe.conditions.get(condition):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})


def _too_soon(foe: Foe) -> str:
    return f"{foe.name} can't be stopped again so soon."


def _more(row: OwnThing, hits: int) -> list[Spend]:
    return [Spend(row.name, "", 0, hits)] if hits else []


def _with_weapon(skill: Skill | None) -> bool:
    """A plain attack or a Strike: the character comes close for it."""
    return skill is None or skill.form == "strike"


def _this_turn(sim: Simulation) -> Iterator[tuple[str, dict[str, Any]]]:
    """What has happened in this turn, both its moves, the newest first."""
    return takewhile(lambda e: e[0] != "exchange_ended", reversed(sim.events))


# Flame ------------------------------------------------------------------------------------------------------

LIT, UNLIT = "lit", "unlit"


class FlameCurtain(Lasting):
    """On a foe that does not dare to cross: the last turn it is kept off."""

    stretches = False

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["A curtain of fire hangs between the character and the foes."]

    def _weak(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> bool:
        return foe.threat != ELITE and foe_hp.needs(foe, foe_hp.hit(state, data)) <= row.params["left"]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if not self.left(state, row) or not self._weak(state, data, row, foe):
            return percent
        return 0 if turns_left(state, foe.own.get(row.id)) or may_stop(state, data, foe) else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        state = sim.state
        last = fight_of(state).own.get(row.id, 0)
        if not act.last or not self.left(state, row):
            return []
        words = []
        for foe in fight_of(state).reachable:
            comes = foe.intent != GUARD and not turns_left(state, foe.own.get(row.id))
            if comes and self._weak(state, sim.rules.data, row, foe) and stop_until(sim, foe, row.id, last):
                words.append(f"{foe.name} doesn't dare to cross the fire.")
        return words

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if self.left(sim.state, row) else ():
            if foe.hp:
                _put(sim, row, foe, BURNING, 1)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"kept off by your fire": left} if left else {}


class Firepot(Mine):
    OIL = "oil"  # On a foe, for the fight.

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (LIT, UNLIT)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == LIT:
            return ["You light it before you throw."]
        return ["You throw it unlit: if it works, oil covers every foe."]

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return 1 if self.is_mine(skill, row) else 0

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        mine, words = self.is_mine(blow.skill, row), []
        fight, turns = fight_of(sim.state), row.params["turns"]
        if mine and sim.choice == UNLIT:
            for foe in fight.reachable:
                note(sim, self.OIL, 1, foe)
            return ["Oil covers every foe."]
        if mine:
            both = [blow.foe, *_others(sim, blow.foe)[:1]]
            words += [_put(sim, row, f, BURNING, turns) for f in both if f.hp]
        if blow.feeds(row) and blow.foe.own.get(self.OIL):
            words.append("The oil catches fire.")
            for foe in [f for f in fight.foes if f.own.get(self.OIL)]:
                note(sim, self.OIL, None, foe)
                words += [_put(sim, row, foe, BURNING, turns)] if foe.hp else []
        return words

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"covered in oil": 1} if foe.own.get(self.OIL) else {}


class Mirage(Lasting):
    stretches = False

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        p = row.params
        fires = sum(f.conditions.get(BURNING, 0) > 0 for f in fight_of(sim.state).standing)
        self.lasts_to(sim, row, p["turns"] + min(p["most"], p["each"] * fires))
        return ["The hot air shows the character where they are not."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if self.left(state, row) else None


class LeatherApron(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return ["The character ties the apron on."]

    def _on(self, state: GameState, row: OwnThing) -> bool:
        return state.fight is not None and bool(state.fight.own.get(row.id))

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._on(state, row) else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        half = self._on(state, row) and foe.affinity == FLAME
        return percent * row.params["flame_percent"] // 100 if half else percent

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"For a minute, the character can hold this in their bare hands, however hot it is: {target}."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: less damage from attacks"] if self._on(state, row) else []


class MeltArmour(Mine):
    """On the foe: the turn in which the metal is soft and waits for what the character does; the turn it was
    last attacked in; the turn in which the set metal holds it."""

    ATTACKED, SETS = "soft_attacked", "metal_sets"

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, row.params["hits"]) if foe.own.get(row.id) == _now(state) else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, row.id, _now(sim.state) + 1, blow.foe)
        return [_put(sim, row, blow.foe, SUNDERED, row.params["turns"])]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = _foe(sim.state, act.target) if act.kind == "attack" else None
        if foe is not None and foe.own.get(row.id):
            note(sim, self.ATTACKED, _now(sim.state), foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        now = _now(sim.state)
        for foe in fight_of(sim.state).standing:
            if foe.own.get(row.id) == now and foe.own.get(self.ATTACKED) != now:
                stop_until(sim, foe, self.SETS, now + row.params["sets"])

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(self.SETS)) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        if left := turns_left(state, foe.own.get(self.SETS)):
            return {"stuck in its set armour": left}
        return {"soft metal": 1} if foe.own.get(row.id) == _now(state) else {}


class RingOfFire(Lasting):
    FED = "ring_fed"  # A foe fell to the first of two moves in this turn.
    stretches = False

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["Fire burns round the foes."]

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if found.fell and self.left(sim.state, row):
            mark(sim, self.FED)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fed = found.fell or marked(sim.state, self.FED)
        if not fed or not self.left(sim.state, row):
            return []
        turns = row.params["burns"]
        tag = f"{row.name}: {BURNING} ({turns})"
        return [Later(f, BURNING, turns, tag) for f in fight_of(sim.state).reachable]


# Storm ------------------------------------------------------------------------------------------------------

FENCE = "fence"  # The order that names the foes whose attacks Stormfence stops; on a foe, the turn it did.
WIRE = "wire"


class ChainLightning(Mine):
    def _blocks(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        """This turn counts too, and in it the block is spent."""
        return [
            f"{foe.name}'s block stops the lightning.",
            _put(sim, row, foe, SUNDERED, row.params["turns"] + 1),
        ]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.seen.guarding and not blow.hits:
            return self._blocks(sim, row, blow.foe)
        ids = [f.id for f in fight_of(sim.state).foes]
        at = ids.index(blow.foe.id)
        line = sorted(_others(sim, blow.foe), key=lambda f: (ids.index(f.id) - at) % len(ids))
        for foe in line[: row.params["jumps"]]:
            if guarding(sim.rules.data, foe):
                return self._blocks(sim, row, foe)
            lose(sim, foe, 1, row.name)
        return []


class Stormfence(Joined):
    """What is kept is the last turn it stands. It does its work from the turn after the one it is made in."""

    MADE = "fence_made"

    def _left(self, state: GameState, row: OwnThing) -> int:
        return 0 if marked(state, self.MADE) else turns_left(state, fight_of(state).own.get(row.id))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        mark(sim, self.MADE)
        return ["A fence of lightning stands around the character."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        if not self._left(state, row):
            return ()
        coming = [f for f in fight_of(state).reachable if f.intent != GUARD]
        return naming(FENCE, coming, len(coming))

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        foes = named(state, choice, FENCE)
        return "mana", sum(
            prices.now(state, row.params["heavy" if f.intent == HEAVY else "mana"]) for f in foes
        )

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        foes = " and ".join(f.name for f in named(state, choice, FENCE))
        return [f"The fence stops the attack of {foes} this turn."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        foes = named(sim.state, choice, FENCE)
        for foe in foes:
            note(sim, FENCE, _now(sim.state), foe)
        return [f"The fence stops {f.name}'s attack." for f in foes]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(FENCE) == _now(state) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: {turns_word(left)}, pay mana to stop an attack"] if left else []


class LiveWire(Lasting):
    """On each foe that is wired: the last turn. `FOES` is how many the wire joined."""

    FOES = "wired"
    stretches = False
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        two = naming(WIRE, fight_of(state).reachable, 2)
        return tuple(o for o in two if len(o.split()) == 3)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"The wire joins {' and '.join(f.name for f in named(state, choice, WIRE))}."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self._down(sim, row)
        pair = named(sim.state, sim.choice, WIRE) or fight_of(sim.state).reachable[:2]
        if not pair:
            return []
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, self.FOES, len(pair))
        for foe in pair:
            note(sim, row.id, fight_of(sim.state).own[row.id], foe)
        return [f"A live wire runs to {' and '.join(f.name for f in pair)}."]

    def _down(self, sim: Simulation, row: OwnThing) -> None:
        note(sim, row.id, None)
        for foe in fight_of(sim.state).foes:
            note(sim, row.id, None, foe)

    def _wired(self, state: GameState, row: OwnThing) -> list[Foe]:
        """Those it joins, or none once one of them has fallen."""
        fight = fight_of(state)
        up = [f for f in fight.standing if turns_left(state, f.own.get(row.id))]
        return up if len(up) == fight.own.get(self.FOES) and self.left(state, row) else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        up = self._wired(sim.state, row)
        by = next((f for f in turn.hitters if f in up), None)
        if by is None:
            return
        pays = next((f for f in up if f is not by), by)
        lose(sim, pays, row.params["hits"], row.name)
        if pays is by or not pays.hp:
            self._down(sim, row)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return super().tags(state, data, row) if self._wired(state, row) else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        up = self._wired(state, row)
        return {"on your live wire": self.left(state, row)} if foe in up else {}


class Lockbolt(Mine):
    """On the foe: the last turn it carries the current. The Bind itself holds it."""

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
        foe = _foe(sim.state, target)
        if not self.is_mine(skill, row) or outcome not in CLEAN or foe is None:
            return []
        if not foe.conditions.get("held"):
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"] - 1, foe)
        return [f"The current runs through {foe.name}."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        if not blow.hits or not others or not turns_left(sim.state, blow.foe.own.get(row.id)):
            return []
        lose(sim, others[0], row.params["hits"], row.name)
        return [f"The current jumps to {others[0].name}."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"carries your current": left} if left else {}


class Skyfall(Mine):
    BOLTS = ("1 bolt", "2 bolts", "3 bolts")

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return self.BOLTS

    def _bolts(self, choice: str | None) -> int:
        return self.BOLTS.index(choice) + 1 if choice in self.BOLTS else 0

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        price = share_of(state.max_hp, row.params["hp_percent"] * self._bolts(choice))
        return [f"You pay about {price} HP for it, whatever you roll."]

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        burn(sim, row.params["hp_percent"] * self._bolts(choice), row.name, price=True)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words = []
        for _ in range(self._bolts(sim.choice)):
            up = fight_of(sim.state).reachable
            if not up:
                break
            tallest = max(up, key=lambda f: f.hp)
            lose(sim, tallest, 1, row.name)
            words.append(f"A bolt comes down on {tallest.name}.")
        return words


class Stormcrown(Joined):
    """What is kept is the last turn it is on; the one it is put on in is not one of them."""

    MADE = "crown_made"

    def _left(self, state: GameState, row: OwnThing) -> int:
        return 0 if marked(state, self.MADE) else turns_left(state, fight_of(state).own.get(row.id))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        mark(sim, self.MADE)
        return ["A storm gathers over the character's head."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, row.params["hits"]) if self._left(state, row) else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        hurt = any(t == "foe_hit" and p["damage"] > 0 for t, p in _this_turn(sim))
        if self._left(sim.state, row) and not hurt:
            burn(sim, row.params["hp_percent"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: {turns_word(left)}, hit a foe or lose HP"] if left else []


class BallLightning(Lasting):
    stretches = False

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["A ball of lightning floats between the character and the foes."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A foe that attacked and has fallen since still moved last: the ball finds nobody."""
        if not self.left(sim.state, row):
            return
        if turn.hitters:
            lose(sim, turn.hitters[-1], row.params["hits"], row.name)
        else:
            burn(sim, row.params["hp_percent"], row.name)


class Discharge(Mine):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, row.params["hits"]) if self.is_mine(skill, row) else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if not self.is_mine(act.skill, row) or act.kind != "attack":
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        return ["There is no lightning left in the character."]

    def _left(self, state: GameState, row: OwnThing) -> int:
        return turns_left(state, state.fight.own.get(row.id)) if state.fight is not None else 0

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        if STORM not in skill.affinities or not self._left(state, row):
            return None
        return f"{row.name}: you have no lightning left for {turns_word(self._left(state, row))}"

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: no Storm skill for {turns_word(left)}"] if left else []


class Bolas(Mine):
    ONE, TWO, THREE = WAYS = ("all three on one", "two and one", "one each")
    TANGLED = "tangled"  # On a foe: the last turn its attacks do a quarter less in.
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return self.WAYS[: max(1, len(fight_of(state).reachable))]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            self.ONE: "All three weights go at one foe.",
            self.TWO: "Two weights go at the foe, and one at the next.",
            self.THREE: "One weight goes at each of three foes.",
        }
        return [does[choice]]

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return 2 if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = row.params["turns"]
        last, others, foe = _now(sim.state) + turns - 1, _others(sim, blow.foe), blow.foe
        less: list[Foe] = []
        words = []
        if sim.choice == self.THREE:
            less = [foe, *others[:2]]
        elif sim.choice == self.TWO:
            less = others[:1]
            words += [_put(sim, row, foe, PRONE, turns)] if foe.hp else []
        elif foe.hp:
            held = stop_until(sim, foe, row.id, last)
            words.append(f"The cord winds round {foe.name}." if held else _too_soon(foe))
        for f in less:
            note(sim, self.TANGLED, last, f)
        return [*words, *(f"A weight catches {f.name}." for f in less if f.hp)]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if turns_left(state, foe.own.get(row.id)):
            return 0
        tangled = turns_left(state, foe.own.get(self.TANGLED))
        return percent * (100 - row.params["percent"]) // 100 if tangled else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        wound, caught = (turns_left(state, foe.own.get(k)) for k in (row.id, self.TANGLED))
        found = {"wound in your cord": wound, "caught by a weight": caught}
        return {k: n for k, n in found.items() if n}


class LightningSpeed(Joined):
    """Its second move is that of its other effect; what is marked is the turn."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def ready(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id != row.id and fight_of(state).extra_move and marked(state, row.id)


# Wind -------------------------------------------------------------------------------------------------------

THROW_BACK = "throw back"


class Rebound(Joined):
    """What is kept is the hits of the attack that is held. It is for later turns."""

    OPEN, CAUGHT = "rebound_open", "rebound_caught"

    def _holds(self, state: GameState, row: OwnThing) -> int:
        return fight_of(state).own.get(row.id, 0)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        held = skill.id == row.id and self._holds(state, row)
        return f"{row.name}: you still hold an attack, so throw it back first" if held else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, self.OPEN)
        return ["The wind waits for the first attack."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not marked(sim.state, self.OPEN) or self._holds(sim.state, row):
            return None
        note(sim, row.id, row.params["heavy" if foe.intent == HEAVY else "hits"])
        mark(sim, self.CAUGHT)
        return f"The wind catches {foe.name}'s attack and holds it."

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        ready = self._holds(state, row) and not marked(state, self.CAUGHT)
        return naming(THROW_BACK, fight_of(state).reachable) if ready else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        foes, hits = named(sim.state, choice, THROW_BACK), self._holds(sim.state, row)
        for foe in foes:
            note(sim, row.id, None)
            lose(sim, foe, hits, row.name)
        return [f"The attack that the wind held goes at {f.name}." for f in foes]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You throw the attack you hold at {f.name}." for f in named(state, choice, THROW_BACK)]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        kind = {row.params["heavy"]: "a heavy attack", row.params["hits"]: "an attack"}
        held = self._holds(state, row)
        return [f"{row.name}: you hold {kind[held]}"] if held else []


# Iron -------------------------------------------------------------------------------------------------------

PUSH = "push the wall on"
ATTACK, BLOCK, HEAVY_ONES = "attack", "block", "heavy attacks"


class IronBulwark(Joined):
    """What is kept is the attacks the wall can still take. It is there from the turn after."""

    MADE, TOOK = "bulwark_made", "bulwark_took"

    def _left(self, state: GameState, row: OwnThing) -> int:
        return fight_of(state).own.get(row.id, 0)

    def _stands(self, state: GameState, row: OwnThing) -> bool:
        return self._left(state, row) > 0 and not marked(state, self.MADE)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["attacks"])
        mark(sim, self.MADE)
        return ["A wall of iron stands in front of the character."]

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        over = foe.intent == HEAVY  # With these stopped too, its holder never lost to one elite.
        if over or not self._stands(sim.state, row) or marked(sim.state, self.TOOK):
            return None
        mark(sim, self.TOOK)
        left = self._left(sim.state, row) - 1
        note(sim, row.id, left or None)
        return f"The iron wall takes {foe.name}'s attack" + ("." if left else ", and falls apart.")

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return naming(PUSH, fight_of(state).reachable) if self._stands(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return None if move == "guard" else "you can push the wall over only on a turn in which you block"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You push the iron wall over on {f.name}." for f in named(state, choice, PUSH)]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        foes, hits = named(sim.state, choice, PUSH), self._left(sim.state, row)
        for foe in foes:
            note(sim, row.id, None)
            lose(sim, foe, hits, row.name)
        return [f"The iron wall comes down on {f.name}." for f in foes]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: it can take {left} more attack{'s' if left > 1 else ''}"] if left else []


class IronFetters(Mine):
    """On the foe: the last turn it is chained in, and the turn the character came close in."""

    CLOSE = "came_close"

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        return False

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
        foe = _foe(sim.state, target)
        if not self.is_mine(skill, row) or outcome not in CLEAN or foe is None:
            return []
        turns = row.params["elite" if foe.threat == ELITE else "turns"]
        chained = stop_until(sim, foe, row.id, _now(sim.state) + turns - 1)
        return [f"{foe.name} is chained to the spot." if chained else _too_soon(foe)]

    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = _foe(sim.state, act.target)
        near = act.kind == "attack" and _with_weapon(act.skill)
        if not near or foe is None or not self._left(sim.state, row, foe):
            return []
        note(sim, self.CLOSE, _now(sim.state), foe)
        return [f"The character is within reach of {foe.name}'s chain."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        close = foe.own.get(self.CLOSE) == _now(state)
        return 0 if self._left(state, row, foe) and not close else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"chained to the spot": left} if left else {}


class PinningRune(Mine):
    """On the foe: the last turn it can't attack in; that its block is taken by the rune; that it can't make a
    heavy attack."""

    NO_BLOCK, NO_HEAVY = "rune_no_block", "rune_no_heavy"

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (ATTACK, BLOCK, HEAVY_ONES)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            ATTACK: "If it works, the foe can't attack.",
            BLOCK: "If it works, the foe can't block.",
            HEAVY_ONES: "If it works, the foe makes plain attacks in place of its heavy ones.",
        }
        return [does[choice]]

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        return False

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
        foe, p = _foe(sim.state, target), row.params
        if not self.is_mine(skill, row) or outcome not in CLEAN or foe is None:
            return []
        now = _now(sim.state)
        last = now + p["elite" if foe.threat == ELITE else "attack"] - 1
        if choice == ATTACK and not may_stop(sim.state, sim.rules.data, foe):
            return [_too_soon(foe)]
        self._wipe(sim, row, foe)
        if choice == ATTACK:
            stop_until(sim, foe, row.id, last)
            return [f"The rune forbids {foe.name} to attack."]
        if choice == BLOCK:
            note(sim, self.NO_BLOCK, now + p["block"] - 1, foe)
            return [_put(sim, row, foe, SUNDERED, p["block"])]
        note(sim, self.NO_HEAVY, 1, foe)
        return [f"The rune forbids {foe.name} its heavy attacks."]

    def _wipe(self, sim: Simulation, row: OwnThing, foe: Foe) -> None:
        """A new rune takes the place of the one the foe has."""
        if turns_left(sim.state, foe.own.get(self.NO_BLOCK)):
            _off(sim, foe, SUNDERED)
        for key in (row.id, self.NO_BLOCK, self.NO_HEAVY):
            note(sim, key, None, foe)

    def means(self, state: GameState, row: OwnThing, foe: Foe, intent: str) -> str:
        return STRIKE if intent == HEAVY and foe.own.get(self.NO_HEAVY) else intent

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        """The heavy attack it shows on the turn the rune is drawn is a plain one too."""
        if turns_left(state, foe.own.get(row.id)):
            return 0
        if foe.intent != HEAVY or not foe.own.get(self.NO_HEAVY):
            return percent
        size = {i.id: i.damage_percent for i in data.combat.intents}
        return percent * size[STRIKE] // size[HEAVY]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        found = {"forbidden to attack": turns_left(state, foe.own.get(row.id))}
        found["forbidden heavy attacks"] = foe.own.get(self.NO_HEAVY, 0)
        return {k: n for k, n in found.items() if n}


class BindTheBlade(Mine):
    """On the foe: the last turn the lock held in, and how many turns it has."""

    HOLDS = "blade_turns"

    def grips(self, row: OwnThing, choice: str | None) -> bool:
        return False

    def _most(self, row: OwnThing, foe: Foe) -> int:
        return row.params["elite" if foe.threat == ELITE else "turns"]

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
        foe = _foe(sim.state, target)
        if not self.is_mine(skill, row) or outcome not in CLEAN or foe is None:
            return []
        if not self._hold(sim, row, foe, 1):  # It was stopped a short while ago: the twist comes at once.
            return [_put(sim, row, foe, DISARMED, row.params["each"])]
        return [f"The character's weapon and {foe.name}'s are locked."]

    def _hold(self, sim: Simulation, row: OwnThing, foe: Foe, turns: int) -> bool:
        now = _now(sim.state)
        if turns == 1 and not stop_until(sim, foe, row.id, now):
            return False
        note(sim, row.id, now, foe)
        note(sim, "stopped", now, foe)
        note(sim, self.HOLDS, turns, foe)
        return True

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        words = []
        locked = [f for f in fight_of(sim.state).standing if f.own.get(row.id) == _now(sim.state) - 1]
        for foe in locked if act.last else ():
            turns = foe.own[self.HOLDS]
            if act.guarded and act.skill is None:
                self._hold(sim, row, foe, turns + 1)
                words.append(f"The character holds {foe.name}'s weapon fast.")
            else:
                self._open(sim, row, foe)
                words.append(_put(sim, row, foe, DISARMED, turns * row.params["each"]))
        return words

    def _open(self, sim: Simulation, row: OwnThing, foe: Foe) -> None:
        note(sim, row.id, None, foe)
        note(sim, self.HOLDS, None, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """The longest hold ends by itself, and the twist counts from the next turn."""
        full = [
            f for f in fight_of(sim.state).standing if f.own.get(self.HOLDS, 0) >= self._most(row, f) and f.hp
        ]
        later = []
        for foe in full:
            turns = foe.own[self.HOLDS] * row.params["each"]
            self._open(sim, row, foe)
            later.append(Later(foe, DISARMED, turns, f"{row.name}: {DISARMED} ({turns})"))
        return later

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(row.id) == _now(state) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        locked = foe.own.get(row.id, -1) >= _now(state) - 1
        return {"weapon locked with yours": foe.own[self.HOLDS]} if locked else {}


class Wrench(Joined):
    """What is kept is that the character has a guard torn from a foe, for one attack."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.seen.guarding:
            return []
        note(sim, row.id, row.params["attacks"])
        words = [f"The character tears the guard out of {blow.foe.name}'s hands and keeps it."]
        return words + ([_put(sim, row, blow.foe, SUNDERED, FIGHT)] if blow.foe.hp else [])

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        left = fight_of(sim.state).own.get(row.id, 0)
        if not left:
            return None
        note(sim, row.id, left - 1 or None)
        return f"The guard the character took stops {foe.name}'s attack."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = fight_of(state).own.get(row.id)
        return [f"{row.name}: what you took stops the next attack on you"] if held else []


class BattleRhythm(Joined):
    """On the fight: the last skill used, the turn it was used in, and how many turns in a row that makes."""

    LAST, WHEN, ROW = "rhythm_skill", "rhythm_turn", "rhythm_row"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return ["The character finds the beat."]

    def _row(self, state: GameState, row: OwnThing, skill: str | None) -> int:
        """The turns in a row, up to the last one, that this skill was used in."""
        fight = state.fight
        if fight is None or skill is None or not fight.own.get(row.id):
            return 0
        fresh = fight.own.get(self.WHEN, 0) >= fight.exchange - 1
        return fight.own.get(self.ROW, 0) if fresh and fight.own_words.get(self.LAST) == skill else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is None:
            return []
        now, before = _now(sim.state), self._row(sim.state, row, act.skill.id)
        again = before and fight_of(sim.state).own.get(self.WHEN) == now  # Twice in one turn is one turn.
        note(sim, self.ROW, before if again else before + 1)
        note(sim, self.WHEN, now)
        note(sim, self.LAST, act.skill.id)
        return []

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        cut = row.params["half"] if self._row(state, row, skill.id) else 0
        return cost * (100 - cut) // 100

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        turns = self._row(state, row, check.skill)
        return (0, row.params["bonus"], row.params["most"])[min(turns, 2)]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        last = fight_of(state).own_words.get(self.LAST)
        if not fight_of(state).own.get(row.id):
            return []
        name = next((s.name for s in data.skills if s.id == last), "")
        beat = f"{name} again is cheaper and surer" if self._row(state, row, last) else "no beat yet"
        return [f"{row.name}: {beat}"]


class Notch(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, row.id, 1, blow.foe)
        return [f"There is a notch in {blow.foe.name}'s weapon."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.intent != HEAVY or not foe.own.get(row.id):
            return None
        note(sim, row.id, None, foe)
        return f"{foe.name}'s weapon breaks at the notch. {_put(sim, row, foe, DISARMED, FIGHT)}"

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"notch in its weapon": 1} if foe.own.get(row.id) else {}


class ScrapStrike(Mine):
    NOTHING, BREAK = "break nothing", "break"
    SCRAP = "scrap"  # Marked: a piece was broken for this attack, whose hits are under the skill's id.
    may_leave_out = True

    def _spare(self, state: GameState, data: GameData) -> list[str]:
        """Weapons and armour in the pack besides what is in use, and never an Oath's or a named one."""
        worn = set(state.equipped.values())
        found = []
        for item_id, n in state.inventory.items():
            item = data.item_of(item_id)
            free = n > (item_id in worn) and item_id not in state.own_names
            if item is not None and item.kind in ("weapon", "armour") and free and not item.oath_item:
                found.append(item_id)
        return found

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (self.NOTHING, *(f"{self.BREAK} {i}" for i in self._spare(state, data)))

    def _hits(self, data: GameData, row: OwnThing, choice: str) -> tuple[str, int]:
        item = data.item_of(choice.removeprefix(f"{self.BREAK} "))
        if item is None:
            return "", 0
        return item.name, row.params["common" if item.rarity == "common" else "better"]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        name, _ = self._hits(data, row, choice)
        if not name:
            return []
        with_it = equipment.next_lost(state, data, choice.removeprefix(f"{self.BREAK} "))
        return [f"You break this and lose it for good, whatever you roll: {name}{with_it}."]

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        _, hits = self._hits(sim.rules.data, row, choice)
        if hits:
            item = choice.removeprefix(f"{self.BREAK} ")
            sim.emit("item_changed", {"item": item, "quantity": -1, "reason": row.name})
            note(sim, row.id, hits)
            mark(sim, self.SCRAP)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        broken = self.is_mine(skill, row) and marked(state, self.SCRAP)
        return _more(row, fight_of(state).own.get(row.id, 0)) if broken else []


class BurstArmour(Mine):
    SHELL, ARMOUR = "your shell", "your armour"

    def unarmoured(self, state: GameState, row: OwnThing) -> bool:
        return state.fight is not None and bool(state.fight.own.get(row.id))

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        shell = (self.SHELL,) if fight_of(state).shell is not None else ()
        worn = "armour" in state.equipped and not self.unarmoured(state, row)
        return (*shell, *((self.ARMOUR,) if worn else ()))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        ready = skill.id != row.id or self.options(state, data, row, skill)
        return None if ready else f"{row.name} needs a shell around you, or armour that you wear"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == self.SHELL:
            return ["If it works, your shell bursts over every other foe."]
        return ["If the foe loses HP, your armour is off and doesn't protect you until the fight ends."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        """A card asks with the choice already made (`picked`)."""
        off = self.is_mine(skill, row) and marked(state, self.ARMOUR)
        return _more(row, row.params["hits"]) if off else []

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        if choice == self.ARMOUR:
            mark(sim, self.ARMOUR)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        shell = fight_of(sim.state).shell
        if sim.choice == self.ARMOUR and blow.hits:
            note(sim, row.id, 1)
            return ["The character's armour flies off in pieces, to be put back on after the fight."]
        if sim.choice != self.SHELL or shell is None:
            return []
        sim.emit("shell_changed", {"shell": None, "tag": f"{row.name}: the {shell.name} shell bursts"})
        for foe in _others(sim, blow.foe):
            lose(sim, foe, row.params["others"], row.name)
        return ["The shell bursts over the other foes."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: your armour is off"] if self.unarmoured(state, row) else []


RULES: dict[str, Joined] = {
    "flame_curtain": FlameCurtain(),
    "firepot": Firepot(),
    "t2_spellblade_heat_shimmer": Mirage(),
    "t2_hearthwright_leather_apron": LeatherApron(),
    "slagged_plate": MeltArmour(),
    "gutter": RingOfFire(),
    "chain_lightning": ChainLightning(),
    "cordon": Stormfence(),
    "tripwire_arc": LiveWire(),
    "seizing_arc": Lockbolt(),
    "t2_elementalist_skyfall": Skyfall(),
    "t2_wildblood_stormcrown": Stormcrown(),
    "t2_wildblood_ball_lightning": BallLightning(),
    "t2_wildblood_discharge": Discharge(),
    "t2_gearwright_bolas": Bolas(),
    "eyeblink": LightningSpeed(),
    "return_post": Rebound(),
    "iron_bulwark": IronBulwark(),
    "iron_fetters": IronFetters(),
    "nail_rune": PinningRune(),
    "t2_sellsword_bind_the_blade": BindTheBlade(),
    "t2_marshal_wrench": Wrench(),
    "t2_marshal_cadence": BattleRhythm(),
    "t2_runesmith_notch": Notch(),
    "finders_keepers": ScrapStrike(),
    "burst_the_buckles": BurstArmour(),
}
