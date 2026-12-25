"""Skills whose text promised what no rule did, on the affinity rules (D-218; docs/specs/ability-text.md, "The
50 promises"). Their rows are `world/data/adapted/promises.yaml`; Hasten Rot, Flare
and Flash Powder need no more."""

from __future__ import annotations

from collections.abc import Iterator
from math import ceil

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import size_of
from pantheon.engine.own.joined import CONFUSED, SUNDERED, Joined
from pantheon.engine.own.parts import (
    AGAIN,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    fight_of,
    lengthen,
    lose,
    mark,
    marked,
    note,
    put,
    remember,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

BLEEDING, BURNING, CHILLED, DISARMED = "bleeding", "burning", "chilled", "disarmed"
CLEAN = (Outcome.TRIUMPH, Outcome.SUCCESS)
LONGEST = 5  # The most turns Searing Mark makes a fire last.
ON = "on"  # In a skill's notes: it waits, or holds, until the next full rest or until it is used.


def _foe(state: GameState, foe: str | None) -> Foe | None:
    return next((f for f in state.fight.standing if f.id == foe), None) if state.fight is not None else None


def _on(state: GameState, row: OwnThing) -> bool:
    return bool(state.skill_notes.get(row.id, {}).get(ON))


def _with_weapon(skill: Skill | None) -> bool:
    """An attack made with the weapon or the bare hands: a plain one, or a Strike."""
    return skill is None or skill.form == "strike"


# Senses: what a clean one does on top of its bonus ----------------------------------------------------------


class Clean(Joined):
    """A Sense or a Bind with a rule of its own: `read` is called when it works. A `quick` one leaves the
    turn's move, whatever its roll: reading a foe while all of them strike costs far more than it gives."""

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
        return self.read(sim, row, foe) if skill.id == row.id and outcome in CLEAN and foe is not None else []

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id and row.params.get("quick", 0) > 0

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        return []


class CaseTheMark(Clean):
    CASED = "cased"  # On a foe: the next attack that hits it does more.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.CASED, 1, foe)
        return [f"The character knows where {foe.name} is weak."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        fight = fight_of(state)
        unseen = row.params["ambush"] if fight.ambush and not fight.opened else 0
        return [Spend(row.name, "", 0, row.params["hits"] + unseen)] if foe.own.get(self.CASED) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, self.CASED, None, blow.foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"weak spot known": 1} if foe.own.get(self.CASED) else {}


class ReadTheSteel(Clean):
    FLAW = "flaw"  # On a foe: the next attack that hits it breaks what it fights with.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.FLAW, 1, foe)
        return [f"The character sees the flaw in what {foe.name} fights with."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.own.get(self.FLAW):
            return []
        note(sim, self.FLAW, None, blow.foe)
        turns = row.params["turns"] + 1  # The hit's own turn, in which the foe can't attack, counts too.
        if blow.felled:
            return []
        return [
            put(sim, blow.foe, c, turns, f"{row.name}: {c} ({row.params['turns']})")
            for c in (DISARMED, SUNDERED)
        ]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"flaw found": 1} if foe.own.get(self.FLAW) else {}


class Bloodsense(Clean):
    SMELLS = "bloodsense"  # On the fight: it holds.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.SMELLS, 1)
        return ["The character smells every wound."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        smells = fight_of(state).own.get(self.SMELLS) and foe.conditions.get(BLEEDING, 0) > 0
        return [Spend(row.name, "", 0, row.params["hits"])] if smells else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if fight_of(state).own.get(self.SMELLS) else []


class FeelTheCharge(Clean):
    FELT = "felt"  # On a foe: the exchange in which its blow misses.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.FELT, fight_of(sim.state).exchange, foe)
        return [f"The character feels {foe.name} move before it does."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.own.get(self.FELT) != fight_of(sim.state).exchange:
            return None
        return f"{foe.name}'s attack misses: {row.name}."


class MeasuredSpace(Clean):
    KNOWN = "measured"  # On the fight: it holds.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.KNOWN, 1)
        return ["The character knows every distance here."]

    def _helps(self, state: GameState, data: GameData, skill: str | None) -> bool:
        used = skill_data(state, data, skill)
        holds = state.fight is not None and state.fight.own.get(self.KNOWN)
        return bool(holds and used is not None and used.form == "bolt")

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        helps = check.move == "attack" and self._helps(state, data, check.skill)
        return row.params["bonus"] if helps else 0

    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        return skill is not None and self._helps(state, data, skill.id)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if fight_of(state).own.get(self.KNOWN) else []


class QuietWord(Clean):
    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        from pantheon.engine import combat  # It draws the foes' moves, and is built on this package.

        return combat.show_moves(sim, foe, row.params["moves"], row.name)


class ReadTheOmens(Clean):
    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        size = size_of(sim.state, sim.rules.data, row.id)
        others = [f for f in fight_of(sim.state).standing if f is not foe]
        for other in others:
            reads = {"foe": other.id, "name": other.name, "sense_bonus": size["sense_bonus"]}
            sim.emit("form_applied", {"form": "sense", "skill": row.id, "size": size["rarity"], **reads})
        return [f"The omens tell of {f.name} too." for f in others]


class SearingMark(Clean):
    MARKED = "seared"  # On a foe: fire comes to it.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.MARKED, 1, foe)
        return [f"A burning mark glows on {foe.name}."]

    def _lit(self, sim: Simulation, row: OwnThing) -> Iterator[str]:
        """The foes set on fire in this exchange, by anything but the mark."""
        for kind, p in reversed(sim.events):
            if kind in ("exchange_ended", "fight_started"):
                return
            mine = str(p.get("tag", "")).startswith(row.name)
            if kind == "condition_applied" and p["condition"] == BURNING and not mine:
                yield p["foe"]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Fire put on the marked foe this turn lasts longer. It has not ticked yet."""
        lit = set(self._lit(sim, row))
        for foe in [f for f in fight_of(sim.state).reachable if f.id in lit and f.own.get(self.MARKED)]:
            lengthen(sim, foe, BURNING, row.params["longer"], LONGEST, row.name)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """Fire on another foe comes to the marked one, for the turns after this one."""
        lit, turns = set(self._lit(sim, row)), row.params["turns"]
        tag = f"{row.name}: {BURNING} ({turns})"
        return [
            Later(foe, BURNING, turns, tag)
            for foe in fight_of(sim.state).reachable
            if lit and foe.id not in lit and foe.own.get(self.MARKED)
        ]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"marked for fire": 1} if foe.own.get(self.MARKED) else {}


class TrueName(Clean):
    NAMED = "true_name"  # On a foe: its true name is known.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.NAMED, 1, foe)
        return [f"The character knows the true name of {foe.name}."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe, used = _foe(state, check.target), skill_data(state, data, check.skill)
        curse = used is not None and row.affinity in used.affinities
        return row.params["bonus"] if foe is not None and curse and foe.own.get(self.NAMED) else 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"true name known": 1} if foe.own.get(self.NAMED) else {}


class GlimpseAhead(Clean):
    SEEN = "glimpsed"  # On a foe: the next failed roll against it is rolled again.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.SEEN, 1, foe)
        return [f"The character's next failed roll against {foe.name} is rolled again."]

    def _sees(self, state: GameState, check: Check) -> Foe | None:
        foe = _foe(state, check.target)
        return foe if foe is not None and foe.own.get(self.SEEN) else None

    def luck(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> str:
        return AGAIN if self._sees(state, check) is not None or _on(state, row) else ""

    def lucky(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        if (foe := self._sees(sim.state, check)) is not None:
            note(sim, self.SEEN, None, foe)
        else:
            remember(sim, row, f"{row.name}: used up", on=None)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        spent = state.skill_notes.get(row.id, {}).get("spent")
        return f"{row.name} works once between two full rests outside a fight" if spent else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: your next failed roll is rolled again", on=1, spent=1)
        return "The character's next roll that fails is rolled again, and the new result counts."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if sim.state.skill_notes.get(row.id):
            remember(sim, row, on=None, spent=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        if not _on(state, row):
            return ""
        return "Your next roll that fails is rolled again, and the new result counts."

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"next failure rolled again": 1} if foe.own.get(self.SEEN) else {}


# Other skills for a fight -----------------------------------------------------------------------------------


class MarkOfJudgement(Clean):
    JUDGED = "judged"  # On a foe: it bears the mark.

    def read(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        note(sim, self.JUDGED, 1, foe)
        return [f"{foe.name} can't hide, run away or lie while this fight lasts."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _foe(state, check.target) if check.move == "settle" else None
        return row.params["settle"] if foe is not None and foe.own.get(self.JUDGED) else 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"judged": 1} if foe.own.get(self.JUDGED) else {}


class HighNoon(Joined):
    LAST = "high_noon"  # On the fight: the last exchange of the light.

    def _left(self, state: GameState) -> int:
        return max(0, (fight_of(state).own.get(self.LAST) or -1) - fight_of(state).exchange + 1)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, self.LAST, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return ["The light of noon stands around the character."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).reachable if self._left(sim.state) else ():
            if foe.affinity in ("shadow", "death"):
                lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: {left} turn{'s' if left > 1 else ''}"] if left else []


class IronBody(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        if not marked(sim.state, row.id) or "armour" in sim.state.equipped:
            return 0, ""
        more = row.params["percent"]
        return more, f"{row.name} takes {more} percent more off, unarmoured."


class SecondWind(Joined):
    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id and state.stamina_spent > 0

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
        state = sim.state
        back = min(max(0, state.stamina_spent), ceil(state.max_stamina * row.params["percent"] / 100))
        if skill.id != row.id or outcome is Outcome.FAILURE or not back:
            return []
        sim.emit("pools_restored", {"mana": 0, "stamina": back, "reason": row.name})
        return [f"{row.name} gives back {back} stamina."]


# Runes: drawn outside a fight, until the next full rest -----------------------------------------------------


class Rune(Joined):
    """One on the weapon and one on the armour at a time: a new one takes the old one's place."""

    ON_WEAPON = True
    SAYS = ""  # What it does, as the sheet and the narrator read it, with the row's numbers.
    COUNTS = ""  # What uses it up in a fight, for the page to count down (D-240).

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return f"{row.name} is drawn already" if _on(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        where = "weapon" if self.ON_WEAPON else "armour"
        for other in [i for i, r in RULES.items() if isinstance(r, Rune) and r.ON_WEAPON == self.ON_WEAPON]:
            if sim.state.skill_notes.get(other, {}).get(ON):
                sim.emit("skill_noted", {"skill": other, "set": {ON: None}})
        remember(sim, row, f"{row.name}: on your {where} until your next full rest", on=1)
        return f"The rune glows on the character's {where}. For the player: {self.lasts(sim.state, row)}"

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if _on(sim.state, row):
            remember(sim, row, f"{row.name} fades", on=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        said = self.SAYS.format(**row.params)
        return f"{said} It lasts until your next full rest." if _on(state, row) else ""

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not _on(state, row) or not (left := self._left(state, row)):
            return []
        if not self.COUNTS:
            return [row.name]
        counted = self.COUNTS if left == 1 else self.COUNTS.replace("attack", "attacks", 1)
        return [f"{row.name}: {left} {counted} left"]

    def _left(self, state: GameState, row: OwnThing) -> int:
        """How often it still works in this fight."""
        return max(0, int(row.params["times"]) - (fight_of(state).own.get(row.id) or 0))

    def _worked(self, sim: Simulation, row: OwnThing) -> None:
        note(sim, row.id, (fight_of(sim.state).own.get(row.id) or 0) + 1)

    def _lands(self, state: GameState, row: OwnThing, blow: Blow) -> bool:
        return _on(state, row) and blow.hits > 0 and _with_weapon(blow.skill)


class EdgeRune(Rune):
    COUNTS = "attack"
    SAYS = (
        "The first {times} attacks you make with your weapon in each fight do {hits} more hit on a Triumph "
        "or a Success."
    )

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        works = _on(state, row) and _with_weapon(skill) and self._left(state, row)
        return [Spend(row.name, "", 0, row.params["hits"])] if works else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss, the first attack uses it up."""
        if (
            act.kind == "attack"
            and _with_weapon(act.skill)
            and _on(sim.state, row)
            and self._left(sim.state, row)
        ):
            self._worked(sim, row)
        return []


class FireRune(Rune):
    SAYS = "When you roll a Triumph on an attack with your weapon, the foe burns for {turns} turns."

    def _left(self, state: GameState, row: OwnThing) -> int:
        return 1  # Every Triumph.

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or not blow.best or not self._lands(sim.state, row, blow):
            return []
        turns = row.params["turns"]
        return [put(sim, blow.foe, BURNING, turns, f"{row.name}: {BURNING} ({turns})")]


class FrostRune(Rune):
    """Once on each foe, so what it has done is kept on them."""

    SAYS = "The first attack with your weapon that hits each foe chills it for {turns} turns."

    def _left(self, state: GameState, row: OwnThing) -> int:
        return sum(not f.own.get(row.id) for f in fight_of(state).standing)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or not self._lands(sim.state, row, blow) or blow.foe.own.get(row.id):
            return []
        note(sim, row.id, 1, blow.foe)
        turns = row.params["turns"]
        return [put(sim, blow.foe, CHILLED, turns + 1, f"{row.name}: {CHILLED} ({turns})")]


class StormRune(Rune):
    SHOCKED = "storm_rune"  # On a foe: the exchange in which it touched the rune.
    ON_WEAPON = False
    COUNTS = "attack on you"
    SAYS = (
        "The first {times} attacks on you in each fight leave that foe Confused on the turn after: its "
        "attack then misses you 1 time in 2."
    )

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if _on(sim.state, row) else ():
            if foe.hp and self._left(sim.state, row):
                self._worked(sim, row)
                note(sim, self.SHOCKED, fight_of(sim.state).exchange, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """Once this turn is closed, so that it holds for the whole of the next."""
        turns, now = row.params["turns"], fight_of(sim.state).exchange
        shocked = [f for f in fight_of(sim.state).standing if f.own.get(self.SHOCKED) == now]
        return [Later(f, CONFUSED, turns, f"{row.name}: {CONFUSED} ({turns})") for f in shocked]


class WardRune(Rune):
    ON_WEAPON = False
    SAYS = "On the first turn of each fight in which you would be hurt, you take {less} % less damage."

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        if not _on(state, row) or not self._left(state, row):
            return percent, ""
        less = row.params["less"]
        return percent * (100 - less) // 100, f"{row.name} takes {less} percent off."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.damage and _on(sim.state, row) and self._left(sim.state, row):
            self._worked(sim, row)


# Rests and shapes -------------------------------------------------------------------------------------------


class GoodRest(Joined):
    """The next short rest gives more. Each skill of this kind adds its own part."""

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return f"{row.name} is ready already, for the next short rest" if _on(state, row) else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: your next short rest gives more", on=1)
        return f"It is ready. For the player: {self.lasts(sim.state, row)}"

    def short_rest(self, state: GameState, row: OwnThing) -> dict[str, int]:
        return {k: row.params[k] for k in ("hp", "stamina") if k in row.params} if _on(state, row) else {}

    def short_rested(self, sim: Simulation, row: OwnThing) -> None:
        self.rested(sim, row)

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if _on(sim.state, row):
            remember(sim, row, on=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        more = " and ".join(
            f"{n} % more of your full {'HP' if pool == 'hp' else pool}"
            for pool, n in self.short_rest(state, row).items()
        )
        return f"Your next short rest gives back {more}." if more else ""


class Freshen(Joined):
    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if state.skill_notes.get(row.id, {}).get(ON):
            return f"{row.name} works once between two full rests"
        return None if state.exhausted or state.strains else "you are not Exhausted or Strained"

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        state = sim.state
        for stat in [*([None] if state.exhausted else []), *sorted(state.strains)]:
            ended = "exhaustion" if stat is None else f"{stat} strain"
            tag = f"{row.name}: {ended} ends"
            sim.emit(
                "backlash_cleansed",
                {"effect": f"own_mf7_{row.id}", "skill": row.id, "tag": tag, "ended": ended, "stat": stat},
            )
        remember(sim, row, on=1)
        return "The character feels as if they had slept well: they are no longer Exhausted or Strained."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if _on(sim.state, row):
            remember(sim, row, on=None)


class BeastShape(Joined):
    BODY = ("athletics", "stealth", "survival", "perception")

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        if _on(sim.state, row):
            remember(sim, row, f"{row.name}: you are yourself again", on=None)
            return "The character turns back into a person."
        remember(sim, row, f"{row.name}: you are an animal until your next full rest", on=1)
        return f"The character turns into an animal. For the player: {self.lasts(sim.state, row)}"

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if not _on(state, row):
            return 0
        if check.move == "attack":
            return row.params["attack"] if _with_weapon(skill_data(state, data, check.skill)) else 0
        return row.params["bonus"] if check.category in self.BODY else 0

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        return "an animal can't talk to its foes" if move == "settle" and _on(state, row) else None

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        spell = skill.pool == "mana" and row.affinity not in skill.affinities
        return "an animal can cast no spells but those of Beast" if spell and _on(state, row) else None

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if _on(sim.state, row):
            remember(sim, row, f"{row.name}: you are yourself again", on=None)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        if not _on(state, row):
            return ""
        return (
            "You are an animal until your next full rest, or until you turn back. Athletics, Stealth, "
            f"Survival and Perception rolls have {row.params['bonus']} more chances in 100 to succeed, and "
            f"attacks with your claws and teeth {row.params['attack']} more. You can't speak or cast any "
            "spell but those of Beast."
        )

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [row.name] if _on(state, row) else []


RULES: dict[str, Joined] = {  # By skill id.
    "case_the_mark": CaseTheMark(),
    "read_the_steel": ReadTheSteel(),
    "red_mist": Bloodsense(),
    "feel_the_charge": FeelTheCharge(),
    "measured_space": MeasuredSpace(),
    "quiet_word": QuietWord(),
    "read_the_omens": ReadTheOmens(),
    "searing_mark": SearingMark(),
    "t2_hexer_true_name": TrueName(),
    "x_seer_glimpse_ahead": GlimpseAhead(),
    "x_inquisitor_mark_of_judgement": MarkOfJudgement(),
    "wall_of_noon": HighNoon(),
    "x_fistsworn_iron_body": IronBody(),
    "x_sellsword_second_wind": SecondWind(),
    "x_runesmith_rune_of_edge": EdgeRune(),
    "y_fire_rune": FireRune(),
    "y_frost_rune": FrostRune(),
    "y_storm_rune": StormRune(),
    "x_runesmith_rune_of_ward": WardRune(),
    "warm_hearth": GoodRest(),
    "y_moss_bed": GoodRest(),
    "freshen": Freshen(),
    "x_skinchanger_beast_shape": BeastShape(),
}
