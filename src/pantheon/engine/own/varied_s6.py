"""The Common skills of Flame, Frost, Water, Storm and Wind that were copies (MF16.S6b, D-251;
docs/specs/varied-skills/s6.md). Their numbers are in `world/data/adapted/mf16_s6.yaml`.

Spark Dodge belongs to a path, so its rule is with the path's, in `storm.py`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A foe that a rule here makes
hurt itself or another loses its HP at the turn's end (`end`), where what falls is counted."""

from __future__ import annotations

from pantheon.engine import effects
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD, guarding
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.joined import SUNDERED, Joined, on_ground
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Turn,
    burn,
    can_stop,
    fight_of,
    heal,
    lose,
    mark,
    marked,
    note,
    put,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import can_give_in, gives_in, named, naming, set_next, spoken
from pantheon.engine.state import Foe, GameState, Ground
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BURNING, CHILLED, PRONE, BLINDED = "burning", "chilled", "prone", "blinded"
FLAME, ICY = "flame", "icy"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _others(state: GameState, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(state).reachable if f is not foe]


def _more(row: OwnThing, skill: Skill | None, hits: int) -> list[Spend]:
    """More hits for an attack with the row's own skill."""
    return [Spend(row.name, "", 0, hits)] if skill is not None and skill.id == row.id and hits else []


# Flame ------------------------------------------------------------------------------------------------------

BRAND = "brand"  # On a foe: the exchange it was branded in.
WAKE = "wake the brand"
MANTLE, HEAT = "ember_mantle", "mantle_heat"  # Marked by the block; the hits that it has saved up.
LIT, SPREADS = "lit", "fire_spreads"  # On a foe that this fire has had; on the fight, while it goes on.


class EmberBrand(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or blow.felled:
            return []
        for foe in fight_of(sim.state).foes:
            note(sim, BRAND, None, foe)
        note(sim, BRAND, _now(sim.state), blow.foe)
        return [f"A brand glows on {blow.foe.name}."]

    def _ready(self, state: GameState) -> Foe | None:
        """The foe whose brand can be woken: not in the turn it was put there."""
        up = fight_of(state).reachable
        return next((f for f in up if 0 < f.own.get(BRAND, 0) < _now(state)), None)

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (WAKE,) if self._ready(state) is not None else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        foe = self._ready(sim.state)
        if choice != WAKE or foe is None:
            return []
        note(sim, BRAND, None, foe)
        lose(sim, foe, row.params["hits"], row.name)
        if not foe.hp:
            return [f"The brand flares up, and {foe.name} falls."]
        return [f"The brand on {foe.name} flares up.", _put(sim, row, foe, SUNDERED, row.params["exchanges"])]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        foe = self._ready(state)
        return [f"First you wake the brand on {foe.name}."] if foe is not None else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: you can wake it with any move"] if self._ready(state) is not None else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"branded": 1} if foe.own.get(BRAND) else {}


class EmberMantle(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, MANTLE)
        return []

    def _heat(self, state: GameState) -> int:
        return fight_of(state).own.get(HEAT, 0)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, MANTLE) and turn.hitters:
            note(sim, HEAT, min(row.params["most"], self._heat(sim.state) + len(turn.hitters)))

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        heat = self._heat(state) if skill is not None and FLAME in skill.affinities else 0
        return [Spend(row.name, "", 0, heat)] if heat else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.skill is not None and FLAME in blow.skill.affinities:
            note(sim, HEAT, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        heat = self._heat(state)
        return [f"{row.name}: heat for {heat} more hit{'s' if heat > 1 else ''}"] if heat else []


class SpreadingFlame(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        for foe in fight_of(sim.state).foes:
            note(sim, LIT, None, foe)
        note(sim, LIT, 1, blow.foe)
        note(sim, SPREADS, 1)
        return [_put(sim, row, blow.foe, BURNING, row.params["exchanges"])] if blow.foe.hp else []

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight, turns = fight_of(sim.state), row.params["exchanges"]
        if not fight.own.get(SPREADS):
            return []
        fresh = [f for f in fight.standing if not f.own.get(LIT)]
        if not fresh:
            note(sim, SPREADS, None)
        near = [f for f in fresh if f in fight.reachable][:1]
        for foe in near:
            note(sim, LIT, 1, foe)
        return [Later(f, BURNING, turns, f"{row.name}: {BURNING} ({turns})") for f in near]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        left = [f for f in fight.standing if not f.own.get(LIT)] if fight.own.get(SPREADS) else []
        return [f"{row.name}: it jumps to {left[0].name} next"] if left else []


class RedHotHilt(Joined):
    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep the heat out, so it works though the hit does nothing."""
        if not blow.foe.hp:
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"] - 1, blow.foe)
        return [f"What {blow.foe.name} holds glows red."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        soft = foe.intent == HEAVY and self._left(state, row, foe)
        return percent * (100 - row.params["less"]) // 100 if soft else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).reachable:
            if self._left(sim.state, row, foe) and guarding(sim.rules.data, foe):
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"red-hot weapon": left} if left else {}


class DelayedBlast(Joined):
    """The fire itself is a `later` effect, so that Detonate can set it off at once: then it burns nobody but
    the foes. This is only what it does to a character who attacks as it blows up."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + 1)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        up = [e for e in effects.waiting(fight_of(sim.state)) if e.name == row.name]
        if not up:
            note(sim, row.id, None)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if fight_of(sim.state).own.get(row.id) == _now(sim.state) and "attack" in turn.acts:
            burn(sim, row.params["hp_percent"], row.name)


# Frost ------------------------------------------------------------------------------------------------------

BITE = "frostbite"  # On a foe: 1, and 1 more for each hit that it has grown by.
ATTACKED = "attacked"  # On a foe: the last exchange in which the character attacked it.


class IceSkates(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if not marked(state, row.id):
            return percent
        return 0 if on_ground(state, ICY) else percent * (100 - row.params["less"]) // 100


class FrostbiteCut(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, foe.own[BITE] - 1)] if foe.own.get(BITE, 0) > 1 else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, BITE, None, blow.foe)
        return super().after_hit(sim, row, blow)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or blow.felled:
            return []
        note(sim, BITE, 1, blow.foe)
        note(sim, ATTACKED, _now(sim.state), blow.foe)
        return [f"Frostbite sets in where the blade touched {blow.foe.name}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).foes if f.id == act.target), None)
        if act.kind == "attack" and foe is not None and BITE in foe.own:
            note(sim, ATTACKED, _now(sim.state), foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            bite = foe.own.get(BITE)
            if bite is not None and foe.own.get(ATTACKED) != _now(sim.state):
                note(sim, BITE, min(1 + row.params["most"], bite + row.params["each"]), foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"frostbite, extra hits": foe.own[BITE] - 1} if BITE in foe.own else {}


class CrackTheIce(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        icy = any(foe.conditions.get(c, 0) > 0 for c in (CHILLED, HELD))
        return _more(row, skill, row.params["hits"]) if icy else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        ice = [c for c in (CHILLED, HELD) if c in blow.seen.conditions]
        if not blow.hits or not ice:
            return []
        for name in ice:
            if blow.foe.conditions.get(name, 0) > 0:
                sim.emit("condition_ended", {"foe": blow.foe.id, "name": blow.foe.name, "condition": name})
        if not on_ground(sim.state, ICY):
            up = Ground(id=ICY, since=_now(sim.state))
            sim.emit("ground_changed", {"ground": up.model_dump(), "tag": f"{row.name}: the ground is icy"})
        return ["The ice breaks off and covers the ground."]


# Water ------------------------------------------------------------------------------------------------------

FEET, FRONT = "feet", "front"  # What Water Lash pulls: the foe's feet away, or the foe in front of you.
IN_FRONT, INSTEAD = "in_front", "hit_instead"  # On the foe pulled there; the ids of it and of who hit it.
STARTED = "wave_started"


class Ebb(Lasting):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(str(n) for n in range(1, row.params["most"] + 1))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        long = "this turn" if choice == "1" else f"for {turns_word(int(choice))}, this one included"
        return [f"No attack reaches you {long}, and you can't attack in that time."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, int(sim.choice or 1))
        return []

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        out = move == "attack" and self.left(state, row)
        return f"{row.name}: you are out of reach, so you can't attack" if out else None

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if self.left(state, row) else None


class WaterLash(Joined):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (FEET, FRONT) if len(fight_of(state).reachable) > 1 else (FEET,)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == FEET:
            return ["On a Triumph or a Success, you pull its feet away."]
        return ["On a Triumph or a Success, the next attack that another foe makes on you this turn hits it."]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep it from being pulled."""
        if not blow.foe.hp:
            return []
        if sim.choice != FRONT:
            return [_put(sim, row, blow.foe, PRONE, row.params["exchanges"])]
        note(sim, IN_FRONT, _now(sim.state), blow.foe)
        return [f"{blow.foe.name} is dragged in front of the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        fight = fight_of(sim.state)
        there = next((f for f in fight.standing if f.own.get(IN_FRONT) == fight.exchange), None)
        if there is None or there is foe:
            return None
        note(sim, IN_FRONT, None, there)
        note(sim, INSTEAD, f"{there.id} {foe.id}")
        return f"{foe.name}'s attack hits {there.name} instead."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        if (pair := fight.own_words.get(INSTEAD)) is None:
            return
        note(sim, INSTEAD, None)
        there, by = (next(f for f in fight.foes if f.id == i) for i in pair.split())
        if there.hp:
            lose(sim, there, row.params["hits"], f"{by.name}'s own attack", by.hit_hp)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"in front of you": 1} if foe.own.get(IN_FRONT) == _now(state) else {}


class HealingSpring(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self.left(sim.state, row):
            return
        if turn.damage:
            note(sim, row.id, None, tag=f"{row.name} turns to mud")
        else:
            heal(sim, row.params["heal"], row.name, skill=True)


class ReturningWave(Joined):
    """What is kept is the hits it still has to do."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["times"])
        mark(sim, STARTED)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        left = fight.own.get(row.id, 0)
        if not left or marked(sim.state, STARTED):
            return
        if "guard" not in turn.acts:
            note(sim, row.id, None, tag=f"{row.name} runs out")
        elif fight.reachable:
            lose(sim, fight.reachable[0], row.params["hits"], row.name)
            note(sim, row.id, left - 1 or None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(row.id, 0)
        return [f"{row.name}: {left} hit{'s' if left > 1 else ''} left, while you block"] if left else []


# Storm ------------------------------------------------------------------------------------------------------

THUNDERED = "thundered"  # On a foe whose heavy attack met nothing but the thunder.
SHOCK_FROM, SHOCKED_BY = "shock_from", "shock_foe"  # When the shock is ready; the foe that hurt you.
STRONG, WIDE, SHOCK, KIND = SURGES = ("strong", "wide", "shock", "kind")
SURGE = "surge"
JUMPED = "jumped"  # On a foe: the exchange in which a bang made it lose its attack.
RAN = "ran"  # The last exchange with a Move skill in it.


class FlashStep(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.intent != HEAVY or not marked(sim.state, row.id):
            return None
        note(sim, THUNDERED, 1, foe)
        return f"{foe.name} strikes where the character stood, and the thunder catches it."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(THUNDERED)]:
            note(sim, THUNDERED, None, foe)
            if foe.hp:
                lose(sim, foe, row.params["hits"], row.name)


class StaticSkin(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        """It holds from next turn on, for its turns."""
        self.lasts_to(sim, row, row.params["turns"] + 1)
        note(sim, SHOCK_FROM, _now(sim.state) + 1)
        return []

    def _ready(self, state: GameState, row: OwnThing) -> bool:
        return self.left(state, row) > 0 and fight_of(state).own.get(SHOCK_FROM, 0) <= _now(state)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        close = blow.skill is None or blow.skill.form == "strike"
        if not close or not blow.hits or blow.felled or not self._ready(sim.state, row):
            return []
        if not can_stop(sim, blow.foe):  # The shock stays for the next one.
            return []
        note(sim, row.id, None)
        return [_put(sim, row, blow.foe, HELD, row.params["exchanges"])]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.damage and turn.hitters and self._ready(sim.state, row):
            note(sim, SHOCKED_BY, turn.hitters[0].id)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight = fight_of(sim.state)
        foe = next((f for f in fight.standing if f.id == fight.own_words.get(SHOCKED_BY)), None)
        note(sim, SHOCKED_BY, None)
        if foe is None or not can_stop(sim, foe):
            return []
        note(sim, row.id, None)
        turns = row.params["exchanges"] - 1
        return [Later(foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]


class WildSurge(Joined):
    def _draw(self, sim: Simulation) -> None:
        was = fight_of(sim.state).own.get(SURGE)
        left = [n for n in range(len(SURGES)) if n != was]
        note(sim, SURGE, left[sim.rng.roll("world", len(left)) - 1])

    def started(self, sim: Simulation, row: OwnThing) -> None:
        self._draw(sim)

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        self._draw(sim)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, skill, row.params["hits"]) if surge(state) == STRONG else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        kind = surge(sim.state)
        if kind == WIDE:
            for foe in _others(sim.state, blow.foe):
                lose(sim, foe, row.params["hits"], row.name)
        elif kind == SHOCK and blow.foe.hp:
            return [_put(sim, row, blow.foe, HELD, row.params["exchanges"])]
        elif kind == KIND:
            healed = heal(sim, row.params["heal"], row.name, skill=True)
            return [f"{row.name} heals {healed} HP."] if healed else []
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: {surge(state)} this turn"]


def surge(state: GameState) -> str:
    """What Wild Surge adds this turn."""
    return SURGES[fight_of(state).own.get(SURGE, 0)]


class Bang(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words = []
        for foe in fight_of(sim.state).reachable:
            fresh = foe.intent == HEAVY and foe.own.get(JUMPED) is None
            if fresh and set_next(sim, foe, HEAVY, row.name, first=True):
                note(sim, JUMPED, _now(sim.state), foe)
                words.append(f"{foe.name} jumps, and holds its heavy attack back a turn.")
        return words

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(JUMPED) == _now(state) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"heavy attack next turn": 1} if foe.own.get(JUMPED) == _now(state) else {}


class ThunderclapKick(Joined):
    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is not None and act.skill.form == "move":
            note(sim, RAN, _now(sim.state))
        return []

    def _running(self, state: GameState) -> bool:
        """A Move skill was used last turn, or earlier this turn."""
        return fight_of(state).own.get(RAN, -1) >= _now(state) - 1

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, skill, row.params["hits"]) if self._running(state) else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp or not self._running(sim.state):
            return []
        return [_put(sim, row, blow.foe, PRONE, row.params["exchanges"])]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: you are running"] if self._running(state) else []


class PiercingBolt(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words, foe = [], blow.foe
        while not foe.hp and (near := fight_of(sim.state).reachable):
            foe = near[0]
            lose(sim, foe, row.params["hits"], row.name)
            words.append(f"The bolt flies on into {foe.name}.")
        return words


# Wind -------------------------------------------------------------------------------------------------------

NOTHING, INTO, WALL, DROP = "nothing", "into", "wall", "drop"  # What is behind the foe that is shoved.
SHOVED = "shoved"  # Once a wall or a drop has been used in the fight.
WHIRL_FROM = "whirl_from"  # The first exchange in which the dust can be thrown.
THROW = "throw the dust"


class Shove(Joined):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        near = fight_of(state).reachable
        into = naming(INTO, near) if len(near) > 1 else ()
        place = () if fight_of(state).own.get(SHOVED) else (WALL, DROP)
        return (NOTHING, *into, *place)

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        same = choice == f"{INTO} {target}"
        return "a foe can't be shoved into itself: name another one after into" if same else None

    def scene(self, choice: str) -> str:
        return {WALL: "a wall or the like close behind the foe", DROP: "a drop close behind the foe"}.get(
            choice, ""
        )

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            NOTHING: "There is nothing behind it to stop it, so it falls.",
            WALL: "There is a wall behind it, which does damage too.",
            DROP: "There is a drop behind it. An elite only falls down.",
        }
        return [does.get(choice, f"It falls {spoken(state, choice)}, and both are down for this turn.")]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep it from being pushed."""
        choice, foe = sim.choice or NOTHING, blow.foe
        if not foe.hp:
            return []
        if choice in (WALL, DROP):
            note(sim, SHOVED, 1)
        if into := named(sim.state, choice, INTO):
            return [_put(sim, row, f, PRONE, row.params["both"]) for f in (foe, *into)]
        if choice == WALL:
            lose(sim, foe, row.params["hits"], f"{row.name}: the wall")
            return [f"{foe.name} is thrown against the wall."]
        if choice == DROP and can_give_in(sim.state, sim.rules.data, foe):
            gives_in(sim, foe)
            return [f"{foe.name} goes over the edge and is out of the fight."]
        return [_put(sim, row, foe, PRONE, row.params["exchanges"])]


class Tailwind(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["less"]) // 100 if marked(state, row.id) else percent

    def _second(self, state: GameState, row: OwnThing) -> bool:
        return fight_of(state).own.get(row.id) == _now(state) - 1

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        return f"{row.name}: you make a second move" if self._second(state, row) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        two = self._second(state, row) and not fight_of(state).extra_move
        return [f"{row.name}: two moves this turn"] if two else []


class TurningWind(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.intent != HEAVY and self.left(state, row) else percent


class DustDevil(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, WHIRL_FROM, _now(sim.state) + 1)
        return []

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        ready = self.left(state, row) and fight_of(state).own.get(WHIRL_FROM, 0) <= _now(state)
        return (THROW,) if ready else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != THROW:
            return []
        note(sim, row.id, None)
        turns = row.params["exchanges"]
        return [
            "The whirl of dust bursts over the foes.",
            *(_put(sim, row, f, BLINDED, turns) for f in fight_of(sim.state).reachable),
        ]

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["First you throw the dust, and the whirl is gone."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["less"]) // 100 if self.left(state, row) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        throw = ", or throw it with any move" if self.orders(state, row) else ""
        return [f"{said}{throw}" for said in super().tags(state, data, row)]


RULES: dict[str, Joined] = {
    "ember_brand": EmberBrand(),
    "ember_mantle": EmberMantle(),
    "tinderline": SpreadingFlame(),
    "glowing_hilt": RedHotHilt(),
    "delayed_blast": DelayedBlast(),
    "y_ice_skates": IceSkates(),
    "frostbite_cut": FrostbiteCut(),
    "hairline": CrackTheIce(),
    "tideward": Ebb(),
    "water_lash": WaterLash(),
    "clear_spring": HealingSpring(),
    "round_again": ReturningWave(),
    "thunderstep": FlashStep(),
    "static_skin": StaticSkin(),
    "x_wildblood_wild_surge": WildSurge(),
    "y_bang": Bang(),
    "thunderclap_kick": ThunderclapKick(),
    "before_the_thunder": PiercingBolt(),
    "hard_gust": Shove(),
    "tailwind": Tailwind(),
    "turning_wind": TurningWind(),
    "y_dust_devil": DustDevil(),
}
