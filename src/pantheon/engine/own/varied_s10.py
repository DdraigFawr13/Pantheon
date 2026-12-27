"""The weapon moves that were copies, and Quick Fix, Rally Cry and Taunt (MF16.S10b, D-251;
docs/specs/varied-skills/s10.md). Their numbers are in `world/data/adapted/mf16_s10.yaml`.

A block is full when its roll is a Triumph or a Success and no attack costs HP (`Blocking`). What a rule keeps
for one turn is marked with the exchange, so it goes stale by itself."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import takewhile
from typing import Any

from pantheon.engine import comeback, effects, limits, loot, prices
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import CLEAN, guarding
from pantheon.engine.own.adapted_s7 import HEAVY
from pantheon.engine.own.joined import Joined, Mine
from pantheon.engine.own.parts import (
    OUT,
    RUNS,
    STAYS,
    TRIES,
    Act,
    Blow,
    Found,
    Later,
    Turn,
    fight_of,
    gain_mana,
    heal,
    lose,
    mark,
    marked,
    may_stop,
    note,
    put,
    remember,
    stop,
)
from pantheon.engine.own.shared import may_set_next, named, naming, set_next
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import skill_cost, skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

PRONE = "prone"
GUARD = "guard"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _foe(state: GameState, foe_id: str | None) -> Foe | None:
    return next((f for f in fight_of(state).standing if f.id == foe_id), None)


def _turn_events(sim: Simulation) -> Iterator[tuple[str, dict[str, Any]]]:
    """What has happened since the last move or turn, the newest first."""
    ended = ("exchange_ended", "extra_move_granted")
    return takewhile(lambda e: e[0] not in ended, reversed(sim.events))


def _more(row: OwnThing, skill: Skill | None, hits: int) -> list[Spend]:
    """More hits for an attack with the row's own skill."""
    return [Spend(row.name, "", 0, hits)] if skill is not None and skill.id == row.id and hits else []


# Blocks -----------------------------------------------------------------------------------------------------


class Blocking(Mine):
    """A block whose rule works once it has stopped everything (`fully`)."""

    chooses = False  # It is used on one foe.

    def aims(self, skill: Skill) -> bool:
        return self.chooses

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
        if self.is_mine(skill, row) and outcome in CLEAN:
            mark(sim, row.id)
            note(sim, f"{row.id}_on", target if self.chooses else None)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, row.id) and turn.hitters and not turn.damage:
            self.fully(sim, row, turn, _foe(sim.state, fight_of(sim.state).own_words.get(f"{row.id}_on")))

    def fully(self, sim: Simulation, row: OwnThing, turn: Turn, foe: Foe | None) -> None:
        """`foe` is the one it was used on, if it still stands."""


class IronGuard(Mine):
    FAILED = "iron_guard_failed"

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
        if self.is_mine(skill, row) and outcome is Outcome.FAILURE:
            mark(sim, self.FAILED)
        return []

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        if not marked(sim.state, self.FAILED):
            return 0, ""
        return row.params["least"], f"{row.name} still stops part of it."


class DuckAndWeave(Blocking):
    chooses = True

    def fully(self, sim: Simulation, row: OwnThing, turn: Turn, foe: Foe | None) -> None:
        if foe is not None and len(turn.hitters) >= row.params["attackers"]:
            lose(sim, foe, row.params["hits"], row.name)


class Brace(Blocking):
    THROWN = "braced"  # On a foe: the turn its heavy attack met the brace in.

    def fully(self, sim: Simulation, row: OwnThing, turn: Turn, foe: Foe | None) -> None:
        for hitter in [f for f in turn.hitters if f.intent == HEAVY and f.hp]:
            note(sim, self.THROWN, _now(sim.state), hitter)
            lose(sim, hitter, row.params["hits"], row.name)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        turns, now = row.params["exchanges"], _now(sim.state)
        down = [f for f in fight_of(sim.state).standing if f.own.get(self.THROWN) == now]
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in down]


class TakeCover(Mine):
    BEHIND, STAYED, MOVED = "cover_taken", "cover_kept", "cover_asked"
    CALM = ("item", "study", "settle")  # The moves that keep the character behind it, with no skill.
    CARE = ("mend", "sense")  # The forms that do.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.BEHIND, _now(sim.state))
        return ["The character is behind cover."]

    def _behind(self, state: GameState) -> bool:
        return fight_of(state).own.get(self.BEHIND) == _now(state) - 1

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The turn's first move decides, as only that one is asked."""
        if not self._behind(sim.state) or marked(sim.state, self.MOVED):
            return []
        mark(sim, self.MOVED)
        cares = act.skill is not None and act.skill.form in self.CARE and act.kind == "still"
        if act.move in self.CALM or (cares and act.move == "cast"):
            mark(sim, self.STAYED)
            return ["The character stays behind cover."]
        return []

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, self.STAYED) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        waits = self._behind(state) and not marked(state, self.MOVED)
        return [f"{row.name}: behind cover, if you heal, use an item, look or talk"] if waits else []


class TurnTheBlade(Blocking):
    chooses = True

    def fully(self, sim: Simulation, row: OwnThing, turn: Turn, foe: Foe | None) -> None:
        if foe is not None and foe in turn.hitters:
            set_next(sim, foe, GUARD, row.name)


class SpellParry(Blocking):
    def fully(self, sim: Simulation, row: OwnThing, turn: Turn, foe: Foe | None) -> None:
        spells = sum(f.affinity is not None for f in turn.hitters)
        gain_mana(sim, prices.now(sim.state, min(row.params["most"], spells * row.params["mana"])), row.name)


# Moves ------------------------------------------------------------------------------------------------------


class LightFoot(Mine):
    CHASES = "chases"  # On a foe: the turn it runs after the character in.
    FELL = "chased_down"  # The turn it slips in.

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return STAYS

    def aims(self, skill: Skill) -> bool:
        return True

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        foe = _foe(sim.state, target)
        if foe is None:
            return []
        note(sim, self.CHASES, _now(sim.state), foe)
        return [f"{foe.name} runs after the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if (
            foe.own.get(self.CHASES) != _now(sim.state)
            or sim.rng.roll("world", row.params["miss_one_in"]) > 1
        ):
            return None
        if fight_of(sim.state).ground is None:
            return f"{foe.name} runs after the character and misses."
        note(sim, self.FELL, _now(sim.state), foe)
        return f"{foe.name} runs after the character, slips and misses."

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """The ground may have made it miss before this rule was asked (`ground.strays`); it falls all the
        same."""
        turns, now, fight = row.params["exchanges"], _now(sim.state), fight_of(sim.state)
        chasing = [f for f in fight.standing if f.own.get(self.CHASES) == now]
        slid = {p["foe"] for t, p in _turn_events(sim) if t == "blow_strayed" and fight.ground is not None}
        down = [f for f in chasing if f.own.get(self.FELL) == now or f.id in slid]
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in down]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"chases you": 1} if foe.own.get(self.CHASES) == _now(state) else {}


class Runs(Mine):
    """A flight like any other; its bonus is `run` in its row (`own_paths.run_bonus`)."""

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return RUNS


class Disengage(Runs):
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
        if self.is_mine(skill, row) and outcome is Outcome.FAILURE:
            mark(sim, row.id)
        return []

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, row.id) else None


class BackWay(Runs):
    """What comes after is `engine/comeback.py`."""

    def got_away(self, sim: Simulation, row: OwnThing) -> None:
        mark(sim, comeback.WAY)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        return comeback.says(state)


class GrappleLine(Mine):
    UP, TRIP, AWAY = "up", "trip", "away"

    def _used(self, state: GameState, row: OwnThing, way: str) -> bool:
        return bool(fight_of(state).own.get(f"{row.id}_{way}"))

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        fight = fight_of(state)
        up = () if self._used(state, row, self.UP) else (self.UP,)
        trip = () if self._used(state, row, self.TRIP) else naming(self.TRIP, fight.reachable)
        down = any(f.conditions.get(PRONE, 0) > 0 for f in fight.standing)
        return (*up, *trip, *((self.AWAY,) if down and not fight.trial else ()))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if self.options(state, data, row, skill):
            return None
        return "up and trip have been used in this fight, and away needs a foe on the ground"

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return {self.AWAY: OUT, self.UP: STAYS, None: STAYS}.get(choice, TRIES)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if foes := named(state, choice, self.TRIP):
            return [f"On a Triumph or a Success, you trip {foes[0].name}."]
        if choice == self.UP:
            return ["You go up the line, where no attack does damage to you this turn."]
        return ["You swing away and out of the fight."]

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
        if not self.is_mine(skill, row):
            return []
        if choice == self.UP:
            mark(sim, f"{row.id}_{self.UP}")
            return []
        mark(sim, f"{row.id}_{self.TRIP}")  # A miss uses it up too.
        turns = row.params["exchanges"]
        foes = named(sim.state, choice, self.TRIP) if outcome in CLEAN else []
        return [put(sim, f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in foes]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, f"{row.id}_{self.UP}") else None


# Attacks ----------------------------------------------------------------------------------------------------


class Steal(Mine):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "there is nothing to steal in a Trial" if fight_of(state).trial else None

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if loot.has_loot(data, foe) else f"{foe.name} has nothing on it to take"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep it from being robbed."""
        found, data = loot.rob(sim, blow.foe), sim.rules.data
        things = [loot.format_cp(coin)] if (coin := sum(p["coin_cp"] for p in found)) else []
        things += [item.name if (item := data.item_of(i)) else i for p in found for i in p["items"]]
        things += [f"a shard fragment of {a}" for p in found for a in p["fragments"]]
        if not things:
            return [f"The character takes what {blow.foe.name} had."]
        return [f"The character takes from {blow.foe.name}: {', '.join(things)}."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"robbed": 1} if foe.own.get(loot.ROBBED) else {}


class PressurePoint(Mine):
    POINT, PRESSED = "pressure_point", "pressed"  # On a foe: the turn it was found in, and used in.
    PRESS = "press"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        note(sim, self.POINT, _now(sim.state), blow.foe)
        return [f"The character finds a weak nerve on {blow.foe.name}."]

    def _found(self, state: GameState) -> list[Foe]:
        """Those that can be pressed: not in the turn the point was found."""
        return [f for f in fight_of(state).reachable if 0 < f.own.get(self.POINT, 0) < _now(state)]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        if any(f.own.get(self.PRESSED) == _now(state) for f in fight_of(state).foes):
            return ()  # One foe a turn.
        return naming(self.PRESS, self._found(state))

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        for foe in named(state, choice, self.PRESS):
            if guarding(data, foe):
                return f"{foe.name} doesn't attack this turn, so there is nothing to stop"
            if not may_stop(state, data, foe):
                return f"{foe.name} can't be stopped again so soon"
        return None

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        said = []
        for foe in named(sim.state, choice, self.PRESS):
            if stop(sim, foe):
                note(sim, self.POINT, None, foe)
                note(sim, self.PRESSED, _now(sim.state), foe)
                said.append(f"The character presses the nerve on {foe.name}.")
        return said

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"{f.name}'s attack does not happen this turn." for f in named(state, choice, self.PRESS)]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        return f"{foe.name}'s arm goes numb." if foe.own.get(self.PRESSED) == _now(sim.state) else None

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"pressure point": 1} if foe.own.get(self.POINT) else {}


class WeaponMaster(Mine):
    SEEN = "master_seen"  # The attack skills that have hit since it was last used, by id.

    def _seen(self, state: GameState) -> list[str]:
        return fight_of(state).own_words.get(self.SEEN, "").split()

    def _ready(self, state: GameState, row: OwnThing) -> int:
        return int(min(row.params["most"], len(self._seen(state)) * row.params["hits"]))

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, skill, self._ready(state, row))

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.skill is not None and not self.is_mine(blow.skill, row):
            note(sim, self.SEEN, " ".join(sorted({*self._seen(sim.state), blow.skill.id})))
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self.is_mine(act.skill, row):
            note(sim, self.SEEN, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        n = self._ready(state, row)
        return [f"{row.name}: {n} more hit{'s' if n > 1 else ''} ready"] if n else []


class Edgecast(Mine):
    """The choice is a Bolt, by its name in small letters."""

    def _bolts(self, state: GameState, data: GameData) -> dict[str, Skill]:
        """Those that could be cast now and leave a condition. One with a price in HP is not among them."""
        found = {}
        for skill_id in state.usable_skills:
            bolt = skill_data(state, data, skill_id)
            if bolt is None or bolt.form != "bolt" or bolt.pool != "mana" or state.cooldowns.get(bolt.id):
                continue
            if skill_cost(state, data, bolt) > state.mana or not self._leaves(state, data, bolt):
                continue
            try:
                limits.check(state, bolt, None)
            except Rejected:
                continue
            found[bolt.name.lower()] = bolt
        return found

    def _leaves(self, state: GameState, data: GameData, bolt: Skill) -> list[Active]:
        acts = effects.active(state, data, bolt)
        paid = any(a.kind == "blood_price" for a in acts)
        return [] if paid else [a for a in acts if a.kind == "condition"]

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(self._bolts(state, data))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if self._bolts(state, data) else "you have no Bolt to cast now that leaves a condition"

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        bolt = self._bolts(state, data).get(choice)
        return ("mana", skill_cost(state, data, bolt)) if bolt is not None else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        bolt = self._bolts(state, data).get(choice)
        if bolt is None:
            return []
        return [f"On a Triumph or a Success, the foe also gets what {bolt.name} leaves on a foe."]

    def _named(self, sim: Simulation, choice: str | None) -> Skill | None:
        """The Bolt that was chosen. Its price is paid by now, so whether it could be cast is not asked."""
        known = [skill_data(sim.state, sim.rules.data, i) for i in sim.state.usable_skills]
        return next((s for s in known if s is not None and s.name.lower() == choice), None)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep them off. What makes one depend on the foe is read from before the hit."""
        bolt = self._named(sim, sim.choice)
        if bolt is None or not blow.foe.hp:
            return []
        said = []
        for a in self._leaves(sim.state, sim.rules.data, bolt):
            if effects.holds(a.params, blow.seen):
                name, turns = str(a.params["condition"]), int(a.params["exchanges"])
                said.append(put(sim, blow.foe, name, turns, f"{row.name}: {a.tag}"))
        return said

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss, the Bolt has been used: its wait starts, and its limit counts."""
        bolt = self._named(sim, act.choice) if self.is_mine(act.skill, row) else None
        if bolt is not None and bolt.cooldown:
            spent = {"skill": bolt.id, "pool": bolt.pool, "cost": 0, "cooldown": bolt.cooldown + 1}
            sim.emit("skill_spent", spent)
        if bolt is not None:
            limits.use(sim, bolt, act.target)
        return []


class FirstShot(Mine):
    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        if not self.is_mine(act.skill, row) or act.outcome is None:
            return None
        down = any(f.id == act.target and not f.hp for f in fight_of(state).foes)
        return f"{row.name}: you make another move" if down else None


# Without an affinity ----------------------------------------------------------------------------------------


class QuickFix(Mine):
    ITEM, ARMOUR = "item", "armour"
    LAST = "last_item"  # The last item used up in this fight, by id.
    FIXED = "fixed"  # Kept from fight to fight: an item was made whole since the last full rest.

    def _item(self, state: GameState, data: GameData) -> str | None:
        item = data.item_of(fight_of(state).own_words.get(self.LAST, ""))
        return item.id if item is not None and item.kind == "consumable" else None

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        done = state.skill_notes.get(row.id, {}).get(self.FIXED)
        return (self.ARMOUR,) if done or self._item(state, data) is None else (self.ITEM, self.ARMOUR)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        item = data.item_of(self._item(state, data) or "")
        if choice == self.ITEM and item is not None:
            return [f"You get your {item.name} back, whole."]
        return [f"The next time attacks would cost you HP, they do {row.params['less']} % less damage."]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        item = sim.rules.data.item_of(self._item(sim.state, sim.rules.data) or "")
        if sim.choice != self.ITEM or item is None:
            note(sim, row.id, 1)
            return ["The armour is patched."]
        sim.emit("item_changed", {"item": item.id, "quantity": 1, "reason": row.name})
        note(sim, self.LAST, None)
        remember(sim, row, f"{row.name}: used on an item until your next full rest", fixed=1)
        return [f"The {item.name} is whole again."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """What this move used up, whether the move was the item or a trick with it."""
        for type_, p in _turn_events(sim):
            if type_ == "item_changed" and p["quantity"] < 0 and p.get("reason") == "used":
                note(sim, self.LAST, p["item"])
                break
        return []

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not percent or not fight_of(state).own.get(row.id):
            return percent, ""
        return percent * (100 - row.params["less"]) // 100, f"{row.name}: the armour takes part of it."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.damage:
            note(sim, row.id, None)

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if sim.state.skill_notes.get(row.id, {}).get(self.FIXED):
            remember(sim, row, fixed=None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        less = row.params["less"]
        return [f"{row.name}: {less} % less from the next attacks"] if fight_of(state).own.get(row.id) else []


class RallyCry(Mine):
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
        more = len(fight_of(sim.state).standing) - 1
        if not self.is_mine(skill, row) or outcome is Outcome.FAILURE or more < 1:
            return []
        healed = heal(sim, row.params["heal"] * more, row.name, skill=True)
        return [f"{row.name} heals {healed} HP more."] if healed else []


class Taunt(Mine):
    TAUNTED = "taunted"  # On a foe: the turn it was taunted in.

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row)

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if may_set_next(state, foe) else f"what {foe.name} does next is set already"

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
        if not set_next(sim, foe, HEAVY, row.name):
            return []
        note(sim, self.TAUNTED, _now(sim.state), foe)
        return [f"{foe.name} loses its temper."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"heavy attack next turn": 1} if foe.own.get(self.TAUNTED) == _now(state) else {}


RULES: dict[str, Joined] = {
    "iron_guard": IronGuard(),
    "duck_and_weave": DuckAndWeave(),
    "brace": Brace(),
    "take_cover": TakeCover(),
    "turn_the_blade": TurnTheBlade(),
    "x_spellblade_spell_parry": SpellParry(),
    "light_foot": LightFoot(),
    "disengage": Disengage(),
    "bound_away": Runs(),
    "x_cutpurse_back_way": BackWay(),
    "grapple_line": GrappleLine(),
    "x_cutpurse_lift": Steal(),
    "x_fistsworn_pressure_point": PressurePoint(),
    "x_sellsword_weapon_master": WeaponMaster(),
    "x_spellblade_edgecast": Edgecast(),
    "x_wayfinder_first_shot": FirstShot(),
    "x_hearthwright_quick_fix": QuickFix(),
    "x_marshal_rally_cry": RallyCry(),
    "x_warden_taunt": Taunt(),
}
