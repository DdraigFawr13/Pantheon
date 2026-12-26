"""Force (MF15.S2, D-247; docs/specs/affinity-force.md). Its rows are in `world/data/affinities/force.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own (D-251;
docs/specs/varied-skills/s5.md). What lasts is kept as the last exchange it works in, the one now played too.
"""

from __future__ import annotations

from pantheon.engine import foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import HIT_FORMS, Active, Spend
from pantheon.engine.magic import guarding
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    CHOSEN,
    LOCK,
    Act,
    Blow,
    Found,
    Later,
    Path,
    Turn,
    chosen,
    doing,
    fight_of,
    lose,
    lose_hp,
    mark,
    marked,
    mend,
    met,
    move_stock,
    note,
    put,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

FORCE, STORED = "force", "stored_force"
PRONE, HELD, HEAVY, BLOCKS = "prone", "held", "heavy", "guard"
WALL, WALL_LAST = "force_wall", "force_wall_last"  # On the fight: the percent the wall takes, and to when.
OUT, OPEN = "force_all_out", "force_open"  # All out this turn; the last turn attacks do more.
RIDE = "force_ride"  # The turn Ride the Recoil was used in.
ALL_OUT, HOLD_ON, CRUSH = "all_out", "hold_on", "crush"  # What may be chosen with a move.
INTO, OFF_BALANCE = "into", "off balance"  # What Force Bolt asks.
BUMPED, TILTED = "bumped", "off_balance"  # On a foe: the turn its attack does less in.
CUSHION, FULL = "cushion", "cushion_full"  # It waits, or holds the force for the next hit.
WEIGHT, FELL = "weight", "weight_fell"  # On a foe: the last turn it is heavy; it fell since the last count.
GRIP, GRIPPED, HOLDS = "grip", "gripped", "grip_holds"  # On a foe: since when, held in, holds left.
CRUSHED = "crushed"  # On a foe: the turn it is crushed in.
BURST, THROWS = "burst_forward", "throw_back"
HURT, BEFORE = "force_hurt", "force_hurt_before"  # The HP attacks took last turn, and the turn before.
STILL = "force_still"  # The last turn nobody attacks in.
MENDS, STRUCK, BLOWN = "healing_force", "thunder_struck", "blown_away"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _stored(state: GameState, row: OwnThing) -> int:
    return fight_of(state).counts.get(row.stock or "", 0)


def _is_force(skill: Skill | None) -> bool:
    return skill is not None and FORCE in skill.affinities


def _comes(foe: Foe) -> bool:
    """Whether the foe shows an attack for this turn."""
    return foe.intent != BLOCKS


# The paths --------------------------------------------------------------------------------------------------


class StoredForce(Path):
    """What strikes you is kept, up to 3, and given back."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        held = _stored(state, row)
        if skill.id == "force_wall" and not held:
            return "you have no stored force"
        if skill.id == "shockwave" and held < row.params["wave"]:
            return f"Shockwave needs {row.params['wave']} stored force"
        return None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        wave = doing(blow.acts, "shockwave")
        if wave is None or not blow.hits:
            return []
        held, words = _stored(sim.state, row), []
        move_stock(sim, row, 0)
        for foe in [f for f in fight_of(sim.state).reachable if f is not blow.foe]:
            lose(sim, foe, int(wave.params["others"]), wave.effect.name)
            if held >= row.params["falls"] and foe.hp:
                turns = int(wave.params["exchanges"])
                words.append(put(sim, foe, PRONE, turns, f"{wave.effect.name}: {PRONE} ({turns})"))
        return words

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
        wall = doing(acts, "force_wall")
        if wall is None:
            return []
        less = int(wall.params["each"]) * _stored(sim.state, row)
        move_stock(sim, row, 0)
        note(sim, WALL, less)
        note(sim, WALL_LAST, _now(sim.state) + int(wall.params["turns"]))
        return [f"A wall of force stands: attacks do {less} % less damage from next turn."]

    def _wall(self, state: GameState) -> int:
        """The turns the wall still works, 0 in the one it is made in."""
        own = fight_of(state).own
        return turns_left(state, own.get(WALL_LAST)) if own.get(WALL) else 0

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not 0 < self._wall(state) <= _wall_turns(data):
            return percent, ""
        return percent * (100 - fight_of(state).own[WALL]) // 100, "The wall of force takes a part of it."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.hitters:
            more = len(turn.hitters) if turn.guarded else row.params["gain"]
            move_stock(sim, row, _stored(sim.state, row) + more)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = min(self._wall(state), _wall_turns(data))
        return [f"Force Wall -{fight_of(state).own[WALL]} %: {turns_word(left)}"] if left else []


def _wall_turns(data: GameData) -> int:
    wall = data.effect_of("own_force_wall")
    return int(str(wall.params["turns"])) if wall is not None else 0


class Recoil(Path):
    """All out: a harder hit, and attacks that do double damage to you that turn."""

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (ALL_OUT,)

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        if move != "attack" or skill is None or not _is_force(skill):
            return "only an attack with a Force skill can go all out"
        if any(e.id == "own_full_swing" for i in skill.effects if (e := data.effect_of(i)) is not None):
            return f"{skill.name} already goes all out"
        return None

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice == ALL_OUT:
            mark(sim, OUT)
        elif not any(k.startswith(CHOSEN) for k in fight_of(sim.state).own_words):  # A move of its own.
            note(sim, OUT, None)
        return []

    def _covered(self, state: GameState) -> bool:
        """Whether Ride the Recoil, used last turn, makes going all out free."""
        return fight_of(state).own.get(RIDE) == _now(state) - 1

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        all_out = _is_force(skill) and marked(state, OUT)
        found = [Spend("All out", "", 0, row.params["hits"])] if all_out else []
        if (swing := doing(acts, "full_swing")) is not None:
            found.append(Spend(swing.effect.name, "", 0, int(swing.params["hits"])))
        return found

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss, it leaves you open."""
        if act.kind != "attack" or not _is_force(act.skill):
            return []
        assert act.skill is not None
        swing, state = act.skill.id == "full_swing", sim.state
        if not (swing or marked(state, OUT)):
            return []
        note(sim, OPEN, max(fight_of(state).own.get(OPEN, 0), _now(state) + swing))
        if met(state, sim.rules.data, row.affinity):
            stock = running(state, sim.rules.data)[STORED]
            move_stock(sim, stock, _stored(state, stock) + row.params["stores"])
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
        if doing(acts, "ride") is not None:
            mark(sim, RIDE)
        return []

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return "Ride the Recoil" if marked(state, RIDE) else None

    def is_open(self, state: GameState) -> bool:
        return turns_left(state, fight_of(state).own.get(OPEN)) > 0 and not self._covered(state)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * row.params["cost"] // 100 if self.is_open(state) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        more = row.params["cost"] // 100
        paid = f"attacks on you then do {more} times the damage"
        price = "free this turn" if self._covered(state) else paid
        said = f"With an attack of a Force skill, choice {ALL_OUT}: {row.params['hits']} more hit, {price}"
        return [*(["Open: attacks on you do double damage this turn"] if self.is_open(state) else []), said]


# Skills with a rule of their own ----------------------------------------------------------------------------


class _Mine(Joined):
    def is_mine(self, skill: Skill | None, row: OwnThing) -> bool:
        return skill is not None and skill.id == row.id


class _Next(_Mine):
    """One more hit with the next attack that hits, once `key` is on the fight."""

    key = ""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(self.key) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and any(s.by == row.name and s.hits for s in blow.spends):
            note(sim, self.key, None)
        return super().after_hit(sim, row, blow)


class ForceBolt(_Mine):
    """Pushes the foe into another one, or off balance."""

    def asks_of(self, state: GameState, skill: Skill, foe: Foe) -> tuple[str, ...]:
        others = [f for f in fight_of(state).reachable if f.id != foe.id and _comes(f)]
        return (*(f"{INTO} {f.id}" for f in others), OFF_BALANCE) if others else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        where, _, at = (chosen(sim.state, row.id) or OFF_BALANCE).partition(" ")
        other = next((f for f in fight_of(sim.state).reachable if f.id == at), None)
        if where == INTO and other is not None:
            note(sim, BUMPED, _now(sim.state), other)
            return [f"{blow.foe.name} is thrown into {other.name}, whose attack this turn does less damage."]
        if not blow.foe.hp:
            return []
        note(sim, TILTED, _now(sim.state) + 1, blow.foe)
        return [f"{blow.foe.name} is off balance."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if foe.own.get(BUMPED) == _now(state):
            percent = percent * (100 - row.params["cut"]) // 100
        if foe.own.get(TILTED) == _now(state):
            percent = percent * (100 - row.params["less"]) // 100
        return percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(TILTED))
        return {"off balance": left} if left else {}


class SoftenTheBlow(_Next):
    """A cushion that waits for damage, takes a part of it and gives it back with a hit."""

    key = FULL

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, CUSHION, 1)
        return ["A cushion of force waits around the character."]

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not fight_of(state).own.get(CUSHION):
            return percent, ""
        return percent - percent * row.params["cut"] // 100, "The cushion takes a part of it."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if (turn.damage or _soaked(sim)) and fight_of(sim.state).own.get(CUSHION):
            note(sim, CUSHION, None)
            note(sim, FULL, 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        own = fight_of(state).own
        waits = [f"{row.name}: the cushion waits"] if own.get(CUSHION) else []
        return [*waits, *([f"{row.name}: your next hit does more"] if own.get(FULL) else [])]


def _soaked(sim: Simulation) -> bool:
    """Whether a shell took damage this turn."""
    for type_, p in reversed(sim.events):
        if type_ == "exchange_ended":
            break
        if type_ == "shell_changed" and "the shell takes" in str(p.get("tag", "")):
            return True
    return False


class FlooringPunch(_Mine):
    """A foe about to attack is thrown by its own swing."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, turns = blow.foe, row.params["exchanges"]
        if not foe.hp or not _comes(foe):
            return []
        words = [put(sim, foe, PRONE, turns, f"{row.name}: {PRONE} ({turns})")]
        if foe.intent == HEAVY:
            words.append(put(sim, foe, HELD, turns, f"{row.name}: {HELD} ({turns})"))
        return words


class PressDown(_Mine):
    """The foe is heavy; its first fall costs it hits, whatever made it fall."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp:
            return []
        note(sim, FELL, None, blow.foe)
        note(sim, WEIGHT, None, blow.foe)  # Falls are counted from here, also if it was heavy already.
        note(sim, WEIGHT, _now(sim.state) + row.params["exchanges"] - 1, blow.foe)
        return [f"{blow.foe.name} is heavy."]

    def _fallen(self, sim: Simulation) -> list[Foe]:
        """The heavy foes that fell since they were made heavy, as this exchange's events tell it."""
        heavy = {f.id: f for f in fight_of(sim.state).standing if turns_left(sim.state, f.own.get(WEIGHT))}
        found = [f for f in heavy.values() if f.own.get(FELL)]
        for type_, p in reversed(sim.events):
            if type_ == "exchange_ended":
                break
            foe = heavy.get(str(p.get("foe")))
            if foe is None or foe in found:
                continue
            if type_ == "own_changed" and p["key"] == WEIGHT:
                del heavy[foe.id]  # What came before it doesn't count.
            elif type_ == "condition_applied" and p["condition"] == PRONE:
                found.append(foe)
        return found

    def _count(self, sim: Simulation, row: OwnThing) -> None:
        for foe in self._fallen(sim):
            note(sim, WEIGHT, None, foe)
            note(sim, FELL, None, foe)
            lose(sim, foe, row.params["hits"], row.name)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._count(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._count(sim, row)  # What fell at the turn's very end.
        return []

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        for foe in self._fallen(sim):
            note(sim, FELL, 1, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(WEIGHT))
        return {"heavy, a fall hurts it": left} if left else {}


class CrushingGrip(_Mine):
    """From the turn after the hit, with any move: hold the foe for mana, or crush it."""

    def _in_grip(self, state: GameState) -> list[Foe]:
        return [f for f in fight_of(state).standing if f.own.get(GRIP) and f.own[GRIP] < _now(state)]

    def _told(self, state: GameState, foe: Foe) -> bool:
        """Whether this turn's order has been given already: an answer or a second move brings none."""
        return _now(state) in (foe.own.get(GRIPPED), foe.own.get(CRUSHED))

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (HOLD_ON, CRUSH) if any(not self._told(state, f) for f in self._in_grip(state)) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        if choice != HOLD_ON:
            return None
        foe = next((f for f in self._in_grip(state) if not self._told(state, f)), None)
        if foe is not None and not self._may_hold(state, row, foe):
            return f"{foe.name} can't be stopped again so soon; you can only crush it"
        return None

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        return ("mana", row.params["mana"]) if choice == HOLD_ON and self.orders(state, row) else None

    def _may_hold(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        """The rule against locking a foe; the second hold in a row goes on with the first."""
        last = foe.own.get("stopped")
        return foe.own.get(GRIPPED) == _now(state) - 1 or last is None or _now(state) > last + LOCK

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp:
            return []
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(GRIP)]:
            self._open(sim, foe)
        note(sim, GRIP, _now(sim.state), blow.foe)
        note(sim, HOLDS, row.params["exchanges"], blow.foe)
        return [f"Force closes around {blow.foe.name}."]

    def _open(self, sim: Simulation, foe: Foe) -> None:
        note(sim, GRIP, None, foe)
        note(sim, HOLDS, None, foe)

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        words, state = [], sim.state
        for foe in self._in_grip(state):
            if self._told(state, foe):
                continue
            left = foe.own.get(HOLDS, 0)
            holds = choice == HOLD_ON and self._may_hold(state, row, foe)
            if holds and left:
                note(sim, GRIPPED, _now(state), foe)
                note(sim, "stopped", _now(state), foe)
                note(sim, HOLDS, left - 1, foe)
                words.append(f"The grip holds: {foe.name} can't attack this turn.")
                if left > 1:
                    continue
            elif choice == CRUSH:
                note(sim, CRUSHED, _now(state), foe)
                words.append(f"The grip starts to crush {foe.name}.")
            else:
                words.append(f"The grip lets go of {foe.name}.")
            self._open(sim, foe)
        return words

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(GRIPPED) == _now(state) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in fight_of(sim.state).standing if f.own.get(CRUSHED) == _now(sim.state)]:
            lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"in your grip": foe.own.get(HOLDS, 0)} if foe.own.get(GRIP) else {}

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = [f.name for f in self._in_grip(state) if not self._told(state, f)]
        if not up:
            return []
        price = f"{HOLD_ON} ({row.params['mana']} mana)"
        return [f"{row.name} on {up[0]}: choose with any move, {price} or {CRUSH}"]


class BatteringRam(_Mine):
    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.is_mine(skill, row)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        shut = self.is_mine(skill, row) and guarding(data, foe)
        return [Spend(row.name, "", 0, row.params["hits"])] if shut else []


class ThrowBack(_Mine):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, THROWS)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, THROWS):
            for foe in [f for f in turn.hitters if f.hp][:1]:
                put(sim, foe, PRONE, row.params["exchanges"], f"{row.name}: {PRONE}")


class BurstForward(_Next):
    key = BURST

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, BURST, 1)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: your next hit does more"] if fight_of(state).own.get(BURST) else []


class GiveItAllBack(_Mine):
    """What attacks took in the last two turns, out of one foe."""

    def _owed(self, state: GameState) -> int:
        return fight_of(state).own.get(HURT, 0) + fight_of(state).own.get(BEFORE, 0)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if self._owed(state) else "no attack has cost you HP in the last 2 turns"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        most = row.params["hits"] * foe_hp.hit(sim.state, sim.rules.data, sim.rolled)
        lose_hp(sim, blow.foe, min(most, self._owed(sim.state)), row.name)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        note(sim, BEFORE, fight_of(sim.state).own.get(HURT, 0))
        note(sim, HURT, turn.damage)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        owed = self._owed(state)
        return [f"{row.name}: {owed} HP lost in the last 2 turns"] if owed else []


class HoldEverythingStill(_Mine):
    """Nobody attacks, neither side."""

    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(STILL))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        last = _now(sim.state) + row.params["turns"] - 1
        note(sim, STILL, last)
        for foe in fight_of(sim.state).standing:
            note(sim, "stopped", last, foe)
        return ["Everything stands still: nobody can attack."]

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        still = move == "attack" and self._left(state)
        return "everything is held still, so you can't attack" if still else None

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        if state.fight is None or skill.form not in HIT_FORMS:
            return None
        return self.bars(state, row, "attack")

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._left(state) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: nobody can attack for {turns_word(left)}"] if left else []


# Joined skills ----------------------------------------------------------------------------------------------


class ThrowABoulder(_Mine):
    def goes_on(self, row: OwnThing, skill: Skill, acts: list[Active]) -> bool:
        return self.is_mine(skill, row)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for other in fight_of(sim.state).others(blow.foe.id, sim.also)[:1]:
            lose(sim, other, row.params["hits"], row.name)
        return []


class HealingForce(_Mine):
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
        if self.is_mine(skill, row) and outcome is not Outcome.FAILURE:
            mark(sim, MENDS)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, MENDS) and turn.hitters:
            each = -(-sim.state.max_hp * row.params["heal"] // 100)
            mend(sim, each * len(turn.hitters), row.name, skill=True)


class ThunderPunch(_Mine):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        struck = self.is_mine(skill, row) and fight_of(state).own.get(STRUCK) == _now(state) - 1
        return [Spend(row.name, "", 0, row.params["hits"])] if struck else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.hitters:
            mark(sim, STRUCK)


class BlowThemAway(_Mine):
    """Each foe's next attack after this turn does less, whenever it comes."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        for foe in fight_of(sim.state).reachable:
            note(sim, BLOWN, _now(sim.state), foe)
        return ["Every foe is pushed back."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["cut"]) // 100 if self._pushed(state, foe) else percent

    def _pushed(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(BLOWN, _now(state)) < _now(state)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in turn.hitters if self._pushed(sim.state, f)]:
            note(sim, BLOWN, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"pushed back, weaker next attack": 1} if foe.own.get(BLOWN) else {}


RULES: dict[str, Path] = {STORED: StoredForce(), "recoil": Recoil()}
SKILLS: dict[str, Path] = {
    "force_bolt": ForceBolt(),
    "soften_the_blow": SoftenTheBlow(),
    "flooring_punch": FlooringPunch(),
    "press_down": PressDown(),
    "crushing_grip": CrushingGrip(),
    "battering_ram": BatteringRam(),
    "throw_back": ThrowBack(),
    "burst_forward": BurstForward(),
    "give_it_all_back": GiveItAllBack(),
    "hold_everything_still": HoldEverythingStill(),
    "throw_a_boulder": ThrowABoulder(),
    "healing_force": HealingForce(),
    "thunder_punch": ThunderPunch(),
    "blow_them_away": BlowThemAway(),
}
