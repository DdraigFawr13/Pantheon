"""Weapon moves that differ (MF7.S4, D-216; docs/specs/pathfinder.md). Take the High Ground needs only its
effect row."""

from __future__ import annotations

import re

from pantheon.engine.effects import AIMED, Active, Spend, helpers
from pantheon.engine.magic import HELD
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Turn,
    fight_of,
    lose,
    mark,
    marked,
    note,
    put,
    remember,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

# On the fight, each the exchange it happened in, so it goes stale by itself.
ATTACKED = "aimed_shot"  # The last attack.
OPEN = "wide_open"  # The character left themselves open.
RUSH = "headlong_rush"  # The rush that the next exchange's attack gets its hit from.
BACK = "give_ground"
ROLLED = "rolling_fall"
# On a foe.
BASHED = "bashed"  # The exchange its blow is cut in.
SIDESTEPPED = "sidestepped"  # The exchange its blow misses in.
OVERREACHED = "overreached"  # The exchange it struck in while the character gave ground.
KNOCKED_OUT = "knocked_out"
A_FALL = re.compile(  # What a hazard is called when it is a fall of the character's own, not falling rocks.
    r"(?:(?:a|the|long|short|high|hard|bad) )*fall(?:ing)?(?: (?:from|off|down|into|onto|through|to)\b.*)?"
)
HELPLESS = ("blinded", "prone", "held", "lulled", "confused")  # What Quick Knife looks for.


def _now(state: GameState, foe: Foe, key: str) -> bool:
    return state.fight is not None and foe.own.get(key) == state.fight.exchange


def _named(sim: Simulation, target: str | None) -> Foe | None:
    return next((f for f in fight_of(sim.state).standing if f.id == target), None)


def _harder(percent: int, to: int) -> int:
    """A share of a blow; what is over 100 rounds up, so it is never for nothing."""
    return -(-percent * to // 100) if to > 100 else percent * to // 100


class _More(Joined):
    """An attack that does more hits `when` something holds."""

    def when(self, state: GameState, foe: Foe) -> bool:
        return True

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = skill is not None and skill.id == row.id and self.when(state, foe)
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []


class HeavyCut(_More):
    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return -row.params["less"] if check.move == "attack" and check.skill == row.id else 0


class Cleave(Joined):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> bool:
        return skill.id == row.id

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = fight_of(sim.state).others(blow.foe.id, sim.also)
        if blow.felled and others:
            lose(sim, others[0], row.params["hits"], row.name)
        return []


class AimedShot(_More):
    def when(self, state: GameState, foe: Foe) -> bool:
        """A turn of this fight has gone by without an attack: the first turn has none before it."""
        now = fight_of(state).exchange
        return now > 1 and fight_of(state).own.get(ATTACKED) not in (now - 1, now)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "attack":
            mark(sim, ATTACKED)
        return []


class ShieldBash(Joined):
    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss. After a clean hit the foe has no blow left this exchange."""
        foe = _named(sim, act.target) if act.skill is not None and act.skill.id == row.id else None
        if foe is None:
            return []
        note(sim, BASHED, fight_of(sim.state).exchange, foe)
        return [f"{row.name} spoils {foe.name}'s attack: any it makes this turn does a third less damage."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _harder(percent, row.params["percent"]) if _now(state, foe, BASHED) else percent


class _LeftOpen(_More):
    """Blows hurt more in the exchange it is used in, hit or miss."""

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is None or act.skill.id != row.id:
            return []
        note(sim, self.key(row), fight_of(sim.state).exchange)
        return [f"{row.name} leaves the character open: attacks do a quarter more damage this turn."]

    def key(self, row: OwnThing) -> str:
        return OPEN

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _harder(percent, row.params["percent"]) if marked(state, self.key(row)) else percent


class PommelStrike(Joined):
    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, KNOCKED_OUT, 1, foe)
        return [f"{foe.name} is knocked out, not dead, and can be questioned, tied up or let go."]

    def won(self, sim: Simulation, row: OwnThing) -> None:
        out = [f.name for f in fight_of(sim.state).foes if f.own.get(KNOCKED_OUT)]
        if out:
            remember(sim, row, f"Knocked out, not dead: {', '.join(out)}")


class PalmStrike(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or not blow.best:
            return []
        turns = row.params["exchanges"]
        return [put(sim, blow.foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]


class OpeningBlow(_More):
    def when(self, state: GameState, foe: Foe) -> bool:
        return fight_of(state).exchange == 1


class SideBySide(Joined):
    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        mine = check.move == "attack" and check.skill == row.id and state.fight is not None
        return row.params["bonus"] if mine and helpers(fight_of(state)) else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Whoever helps strikes at the foe the character went for, if it still stands."""
        foe = _named(sim, act.target)
        mine = act.skill is not None and act.skill.id == row.id
        if mine and foe is not None and helpers(fight_of(sim.state)):
            note(sim, AIMED, fight_of(sim.state).exchange, foe)
        return []


class QuickKnife(_More):
    def when(self, state: GameState, foe: Foe) -> bool:
        return any(foe.conditions.get(c, 0) > 0 for c in HELPLESS)


class Sidestep(Joined):
    def aims(self, skill: Skill) -> bool:
        return True

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = _named(sim, act.target) if act.skill is not None and act.skill.id == row.id else None
        if foe is None:
            return []
        note(sim, SIDESTEPPED, fight_of(sim.state).exchange, foe)
        return [f"The character steps out of the way: any attack {foe.name} makes this turn misses."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if _now(state, foe, SIDESTEPPED) else percent


class GiveGround(Joined):
    """Its other effect row leaves the foes that strike unable to guard; the rest is here."""

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is None or act.skill.id != row.id:
            return []
        mark(sim, BACK)
        return [f"{row.name}: attacks do half damage this turn, and whoever makes one overreaches."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _harder(percent, row.params["percent"]) if marked(state, BACK) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if marked(sim.state, BACK) else ():
            if foe.hp > 0:
                note(sim, OVERREACHED, fight_of(sim.state).exchange, foe)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        """Any attack on it in the next exchange, a plain one too."""
        return [Spend(row.name, "", 0, row.params["hits"])] if self._due(state, foe) else []

    def _due(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(OVERREACHED) == fight_of(state).exchange - 1

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"overreached": 1} if self._due(state, foe) else {}


class HeadlongRush(_LeftOpen):
    def key(self, row: OwnThing) -> str:
        return RUSH

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        """Any attack of the next exchange, a plain one too."""
        due = fight_of(state).own.get(RUSH) == fight_of(state).exchange - 1
        return [Spend(row.name, "", 0, row.params["hits"])] if due else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The first attack after the rush uses it up, hit or miss."""
        if act.kind == "attack" and fight_of(sim.state).own.get(RUSH) == fight_of(sim.state).exchange - 1:
            note(sim, RUSH, None)
        return super().acted(sim, row, act)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        due = fight_of(state).own.get(RUSH) == fight_of(state).exchange - 1
        return [f"{row.name}: more hits on your attack this turn"] if due else []


class RollingFall(Joined):
    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is None or act.skill.id != row.id:
            return []
        mark(sim, ROLLED)
        return [f"{row.name}: attacks do a quarter of their damage this turn."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _harder(percent, row.params["percent"]) if marked(state, ROLLED) else percent

    def keeps_off(self, row: OwnThing, hazard: str) -> bool:
        return A_FALL.fullmatch(hazard.strip().lower()) is not None


RULES: dict[str, Joined] = {  # By skill id.
    "heavy_cut": HeavyCut(),
    "cleave": Cleave(),
    "aimed_shot": AimedShot(),
    "shield_bash": ShieldBash(),
    "wild_swing": _LeftOpen(),
    "pommel_strike": PommelStrike(),
    "palm_strike": PalmStrike(),
    "opening_blow": OpeningBlow(),
    "side_by_side": SideBySide(),
    "quick_knife": QuickKnife(),
    "sidestep": Sidestep(),
    "give_ground": GiveGround(),
    "headlong_rush": HeadlongRush(),
    "rolling_fall": RollingFall(),
}
