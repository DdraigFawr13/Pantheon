"""Joined skills, the other 21 (MF7.S7, D-216; docs/specs/pathfinder.md).

A key that ends a span holds the last exchange it covers (`parts.turns_left`). On a success the foe that was
attacked makes no attack that turn, so what waits for one of its attacks counts from the next turn."""

from __future__ import annotations

from pantheon.engine import skill_growth
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD, guarding
from pantheon.engine.own.frost import is_cold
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
    note,
    put,
    remember,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shadow import HIDDEN
from pantheon.engine.state import Foe, GameState, Shell
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BLEEDING, PRONE, BLINDED, ENCHANTED, FORGETFUL = "bleeding", "prone", "blinded", "enchanted", "forgetful"
HEAVY, STRIKE = "heavy", "strike"
FORGOT = "dream_pollen"  # On a foe: the exchange in which it forgot.
RINGS, RUNG = "ringing_steel", "ringing_left"  # The exchange in which a hit does more, and how often it may.
STALKS = "night_hunter"  # On the fight: hidden by Night Hunter.
FLOWERED = "grown_from"  # On a foe that has fallen: it has been counted.
ARMOURED = "iron_heart_fed"  # The HP healed so far that Iron Heart has made armour of.
WARNED = "ghost_told"  # On a foe that is weak to nothing: the next hit does more.
WEAKNESS = "ghost_says"  # What the ghost told, in words.
LION = "lion_takes"  # How many more attacks the Sun Lion takes.
STEPS = {"step": 1, "attack": 2, "guard": 4}  # The parts of the Fire Dance, as bits of what is done.
DANCED = "dance_done"


class Lasting(Joined):
    """A skill whose span on the fight is kept under its own id."""

    stretches = True  # Whether Anchored gives it 1 more turn; not where its rule counts its turns.

    def lasts_to(self, sim: Simulation, row: OwnThing, turns: int) -> None:
        note(sim, row.id, fight_of(sim.state).exchange + turns - 1)

    def left(self, state: GameState, row: OwnThing) -> int:
        return turns_left(state, fight_of(state).own.get(row.id))

    def longer(self, sim: Simulation, row: OwnThing) -> bool:
        last, stretched = fight_of(sim.state).own.get(row.id, 0), f"{row.id}_longer"
        once = fight_of(sim.state).own.get(stretched) == last  # A fresh use ends later, so it may be again.
        if not self.stretches or once or not self.left(sim.state, row):
            return False
        note(sim, row.id, last + 1)
        note(sim, stretched, last + 1)
        return True

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state, row)
        return [f"{row.name}: {turns_word(left)}"] if left else []


class OnOneFoe(Joined):
    """A skill whose span is kept on the foe it was used on."""

    def ties(self, sim: Simulation, row: OwnThing, foe: Foe, last: int) -> None:
        note(sim, row.id, last, foe)

    def marked(self, state: GameState, row: OwnThing) -> list[Foe]:
        return [f for f in fight_of(state).standing if turns_left(state, f.own.get(row.id))]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {row.name.lower(): left} if left else {}


class Again(Joined):
    """A hit that comes at the end of the turn after, on the foe the player names in that turn, with any move;
    with none named, or once it is out of reach, on the first."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, row.id, fight_of(sim.state).exchange + 1)
        return []

    def due(self, state: GameState, row: OwnThing) -> bool:
        return fight_of(state).own.get(row.id) == fight_of(state).exchange

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self.due(sim.state, row) and act.target is not None:
            aim(sim, row, act.target)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self.due(sim.state, row):
            return
        foe = aimed(sim.state, row)
        if foe is None:  # With every foe out of reach it waits.
            note(sim, row.id, fight_of(sim.state).exchange + 1)
            return
        note(sim, row.id, None)
        note(sim, aim_key(row), None)
        lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not self.due(state, row):
            return []
        return [f"{row.name}: 1 hit at the end of this turn, on the foe you choose with any move"]


def aim_key(row: OwnThing) -> str:
    return f"{row.id}_at"


def aim(sim: Simulation, row: OwnThing, target: str) -> None:
    note(sim, aim_key(row), target)


def aimed(state: GameState, row: OwnThing) -> Foe | None:
    """The foe last named for this skill; without one within reach, the first."""
    foes = fight_of(state).reachable
    named = fight_of(state).own_words.get(aim_key(row))
    return next((f for f in foes if f.id == named), next(iter(foes), None))


def beside(state: GameState) -> str:
    """Who fights beside the character for a skill that calls a wolf when nobody does."""
    ally = fight_of(state).ally
    return ally.name if ally is not None and ally.hits_left else "a wolf"


def _less(percent: int, part: int) -> int:
    return percent * (100 - part) // 100


class SpreadTheBleeding(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if BLEEDING not in blow.seen.conditions:
            return []
        p, foes = row.params, fight_of(sim.state).reachable
        tag = f"{row.name}: {BLEEDING} ({p['bleeds']})"
        words = [put(sim, f, BLEEDING, p["bleeds"], tag) for f in foes]
        healed = heal(sim, p["heal"] * len(foes), row.name, skill=True)
        return [*words, f"{row.name} heals {healed} HP."] if healed else words


class TieItsShadow(OnOneFoe):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.ties(sim, row, blow.foe, fight_of(sim.state).exchange + row.params["turns"])
        return [f"{blow.foe.name}'s shadow is tied to the character's."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in self.marked(sim.state, row) if turn.damage else ():
            if foe in turn.hitters:
                lose(sim, foe, row.params["hits"], row.name)


class IronHeart(Lasting):
    """What was healed is read from the turn's events twice: before the foes attack, so that the armour is
    there for it, and once the end of the turn has done its own healing."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["The character's heart turns to iron."]

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return self.left(state, row) > 0

    def healed(self, sim: Simulation, row: OwnThing, skill: Skill | None, asked: int, given: int) -> None:
        if self.left(sim.state, row):
            self._armour(sim, row, asked - given)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        self._gather(sim, row)
        return []

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._gather(sim, row)
        return []

    def _gather(self, sim: Simulation, row: OwnThing) -> None:
        if not self.left(sim.state, row):
            return
        fresh = 0
        for type_, p in reversed(sim.events):
            if type_ in ("exchange_ended", "fight_started"):
                break
            if type_ == "own_changed" and p["key"] in (ARMOURED, row.id):
                break
            if type_ == "effect_applied" and p["kind"] == "heal":
                fresh += p["amount"]
        if fresh:
            note(sim, ARMOURED, fight_of(sim.state).own.get(ARMOURED, 0) + fresh)
            self._armour(sim, row, fresh)

    def _armour(self, sim: Simulation, row: OwnThing, gain: int) -> None:
        """Added to a shell that is up already, whichever skill's, and never past this one's most."""
        up, most = fight_of(sim.state).shell, -(-sim.state.max_hp * row.params["most"] // 100)
        had = up.hp if up is not None else 0
        to = min(most, had + gain)
        if to <= had:
            return
        if up is None:
            up = Shell(effect=f"own_mf7_{row.id}", name=row.name, hp=to, max=most, params={}, felled=0)
        else:
            up = up.model_copy(update={"hp": to, "max": max(up.max, to)})
        sim.emit("shell_changed", {"shell": up.model_dump(), "tag": f"{row.name}: {to} HP of armour"})


class RingingSteel(Joined):
    def _rings(self, state: GameState) -> bool:
        return fight_of(state).own.get(RINGS) == fight_of(state).exchange

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._rings(state) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        fight = fight_of(sim.state)
        mine = blow.skill is not None and blow.skill.id == row.id
        if not blow.hits or not (mine or self._rings(sim.state)):
            return super().after_hit(sim, row, blow)
        left = row.params["turns"] if mine else fight.own.get(RUNG, 0) - 1
        note(sim, RUNG, left or None)
        note(sim, RINGS, fight.exchange + 1 if left else None)
        return [*super().after_hit(sim, row, blow), *(["The blade rings."] if left else [])]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: a hit this turn does 1 more"] if self._rings(state) else []


class ReturningBlade(Again):
    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        if state.fight is None:  # Asked outside a fight too (D-218).
            return None
        if self.due(state, row) and skill.form == "strike":
            return "your weapon is still in the air: you can't use a strike this turn"
        return None


class HeavyWorld(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["Everything weighs twice as much."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.intent == HEAVY and self.left(state, row) else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        up = fight_of(sim.state).reachable if self.left(sim.state, row) else ()
        return [f"{f.name} can't lift its weapon for a heavy attack." for f in up if f.intent == HEAVY]

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        heavy = move == "flee" and self.left(state, row)
        return "everything is too heavy: you can't run or use a move" if heavy else None


class ThunderUnderground(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, row.id, fight_of(sim.state).exchange + 1)
        return ["The thunder goes into the ground."]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """The foes still have the turn's conditions and moves: `exchange_ended` changes them."""
        fight, turns = fight_of(sim.state), row.params["prone"]
        if fight.own.get(row.id) != fight.exchange:
            return []
        note(sim, row.id, None, tag="The ground jumps")
        up = [f for f in fight.reachable if not guarding(sim.rules.data, f)]
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in up]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        due = fight_of(state).own.get(row.id) == fight_of(state).exchange
        return [f"{row.name}: at the end of this turn"] if due else []


class GrowFromTheDead(Joined):
    def _fresh(self, state: GameState) -> list[Foe]:
        foes = fight_of(state).foes
        return [f for f in foes if f.hp <= 0 and not f.settled and not f.own.get(FLOWERED)]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return (
            None if self._fresh(state) else f"{row.name} needs a foe that has fallen since you last used it"
        )

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        fallen = self._fresh(sim.state)
        for foe in fallen:
            note(sim, FLOWERED, 1, foe)
        healed = heal(sim, row.params["heal"] * len(fallen), row.name, skill=True)
        return ["Flowers grow where the foes fell.", *([f"{row.name} heals {healed} HP."] if healed else [])]


class BloodRose(OnOneFoe):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.ties(sim, row, blow.foe, fight_of(sim.state).exchange + row.params["turns"])
        return [f"A flower takes root in {blow.foe.name}."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in self.marked(sim.state, row):
            if foe in turn.hitters:
                lose(sim, foe, row.params["hits"], row.name)
                heal(sim, row.params["heal"], row.name, skill=True)


class DreamPollen(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        fight, turns, words = fight_of(sim.state), row.params["exchanges"], []
        for foe in fight.reachable:
            words.append(put(sim, foe, FORGETFUL, turns, f"{row.name}: {FORGETFUL} ({turns})"))
            note(sim, FORGOT, fight.exchange, foe)
        return words

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """What each foe that forgot shows next is no heavy blow, whatever it was working up to."""
        fight = fight_of(sim.state)
        lost = [f for f in fight.standing if f.own.get(FORGOT) == fight.exchange - 1 and f.intent == HEAVY]
        if lost:
            sim.emit(
                "foes_turned",
                {
                    "intents": {f.id: STRIKE for f in lost},
                    "tag": "The heavy attack they had in mind is forgotten",
                },
            )


class NightHunter(Joined):
    """While Shadow's own Hidden path is carried it does the hiding; without it, this does the same."""

    def _alone(self, state: GameState, data: GameData) -> bool:
        return bool(fight_of(state).own.get(STALKS)) and HIDDEN not in running(state, data)

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._alone(state, data) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        up = self._alone(state, data) and not skill_growth.quiet(state, data, skill)
        return [Spend(row.name, "", 0, row.params["hits"])] if up else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and not skill_growth.quiet(sim.state, sim.rules.data, blow.skill):
            note(sim, STALKS, None)
        return super().after_hit(sim, row, blow)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.felled:
            return []
        path = HIDDEN in running(sim.state, sim.rules.data)
        note(sim, HIDDEN if path else STALKS, 1, tag="You are hidden")
        return ["The character is gone from sight as the foe falls."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["Hidden: your next hit does 1 more"] if self._alone(state, data) else []


class SunLion(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, LION, row.params["attacks"])
        return ["A lion of light stands in the middle of the fight."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self.left(sim.state, row):
            return None
        more = fight_of(sim.state).own.get(LION, 1) - 1
        note(sim, LION, more or None)
        note(sim, row.id, fight_of(sim.state).exchange, foe)
        if more:
            return f"{foe.name} attacks the lion."
        note(sim, row.id, None)
        return f"{foe.name} attacks the lion, and it is gone."

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight, turns = fight_of(sim.state), row.params["blind"]
        lit = [f for f in fight.standing if f.own.get(row.id) == fight.exchange]
        return [Later(f, BLINDED, turns, f"{row.name}: {BLINDED} ({turns})") for f in lit]


class PackFromEverywhere(Lasting):
    stretches = False

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        turns = row.params["turns"]
        self.lasts_to(sim, row, turns)
        for foe in fight_of(sim.state).reachable:
            put(sim, foe, SUNDERED, turns, f"{row.name}: {SUNDERED} ({turns})")
        by = beside(sim.state)
        return [f"{by[0].upper()}{by[1:]} comes at the foes from behind: none can guard."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self.left(sim.state, row) and act.target is not None:
            aim(sim, row, act.target)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """It comes from the turn after the one it was called in."""
        waits = self.left(sim.state, row) == row.params["turns"]
        foe = aimed(sim.state, row) if self.left(sim.state, row) and not waits else None
        if foe is not None:
            lose(sim, foe, row.params["hits"], f"{beside(sim.state)} from behind")


class SirenSong(Joined):
    def _unhurt(self, state: GameState) -> list[Foe]:
        return [f for f in fight_of(state).reachable if f.hp == f.max_hp]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if self._unhurt(state) else "every foe has been hurt, and none would listen"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = row.params["exchanges"]
        tag = f"{row.name}: {ENCHANTED} ({turns})"
        return [put(sim, f, ENCHANTED, turns, tag) for f in self._unhurt(sim.state)]


class FrozenBlood(Joined):
    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if foe.conditions.get(BLEEDING) else f"{row.name} needs a bleeding foe; {foe.name} isn't"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        if not can_stop(sim, foe):  # It keeps its bleeding: nothing was given for it.
            return [f"{foe.name} can't be stopped again so soon."]
        turns = 1 + min(row.params["most"], foe.conditions.get(BLEEDING, 0))
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": BLEEDING})
        return [f"{foe.name}'s blood freezes.", put(sim, foe, HELD, turns, f"{row.name}: {HELD} ({turns})")]


class BreakTheColdBlade(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        cold = {HELD, "chilled"} & set(blow.seen.conditions) or is_cold(blow.foe)
        if blow.felled or not cold or blow.foe.own.get(row.id):
            return []
        note(sim, row.id, 1, blow.foe)
        return [f"{blow.foe.name}'s weapon breaks."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, row.params["part"]) if foe.own.get(row.id) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"broken weapon": 1} if foe.own.get(row.id) else {}


class FamilyGhost(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "your ghost is standing beside you already" if fight_of(state).own.get(row.id) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return ["One of the character's own dead stands beside them."]

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not fight_of(sim.state).own.get(row.id):
            return None
        note(sim, row.id, None)
        data = sim.rules.data
        kin = data.elements.affinities.get(foe.affinity or "") if data.elements else None
        took = f"The ghost takes {foe.name}'s attack and is gone"
        if kin is None or not kin.weak_to:
            note(sim, WARNED, 1, foe)
            return f"{took}. It has shown where {foe.name} is open: the next hit there does more."
        weak = f"{foe.name} is weak to {' and '.join(data.affinities.label(a) for a in kin.weak_to)}"
        note(sim, WEAKNESS, weak)
        return f"{took}. It says that {weak}."

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if foe.own.get(WARNED) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, WARNED, None, blow.foe)
        return super().after_hit(sim, row, blow)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        stands = [f"{row.name}: takes the next attack"] if fight.own.get(row.id) else []
        return stands + ([fight.own_words[WEAKNESS]] if WEAKNESS in fight.own_words else [])

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"open to your next hit": 1} if foe.own.get(WARNED) else {}


class Haunt(OnOneFoe):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.ties(sim, row, blow.foe, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return [f"{blow.foe.name} hears voices."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in self.marked(sim.state, row):
            if foe not in turn.hitters:
                lose(sim, foe, row.params["hits"], row.name)


class FireDance(Lasting):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you are dancing already" if self.left(state, row) else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, DANCED, None)
        return ["The character dances, and sparks follow every step."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self.left(sim.state, row):
            return
        done = fight_of(sim.state).own.get(DANCED, 0)
        fresh = [bit for act, bit in STEPS.items() if act in turn.acts and not done & bit]
        if not fresh:
            return
        done += fresh[0]  # One part a turn, also when the turn had two moves.
        if done < sum(STEPS.values()):
            note(sim, DANCED, done)
            return
        note(sim, DANCED, None)
        note(sim, row.id, None)
        for foe in fight_of(sim.state).reachable:
            lose(sim, foe, row.params["hits"], row.name)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return round(percent * (100 + row.params["open"]) / 100) if self.left(state, row) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left, done = self.left(state, row), fight_of(state).own.get(DANCED, 0)
        names = {"step": "move", "attack": "attack", "guard": "guard"}
        todo = [names[act] for act, bit in STEPS.items() if not done & bit]
        return [f"{row.name}: {turns_word(left)}, still to do: {' and '.join(todo)}"] if left else []


class VoicesInTheWind(Lasting):
    """What each foe will do is shown by a plain `foresee`."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return _less(percent, row.params["part"]) if self.left(state, row) else percent

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        used = state.skill_notes.get(row.id, {}).get("day")
        return f"{row.name} works once a day outside a fight" if used == state.day else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: heard what was said here", day=sim.state.day)
        return f"The wind gives back what was said here in the last day: {target}."


RULES: dict[str, Joined] = {  # By skill id.
    "spread_the_bleeding": SpreadTheBleeding(),
    "tie_its_shadow": TieItsShadow(),
    "iron_heart": IronHeart(),
    "ringing_steel": RingingSteel(),
    "returning_blade": ReturningBlade(),
    "heavy_world": HeavyWorld(),
    "thunder_underground": ThunderUnderground(),
    "grow_from_the_dead": GrowFromTheDead(),
    "blood_rose": BloodRose(),
    "dream_pollen": DreamPollen(),
    "night_hunter": NightHunter(),
    "sun_lion": SunLion(),
    "pack_from_everywhere": PackFromEverywhere(),
    "siren_song": SirenSong(),
    "frozen_blood": FrozenBlood(),
    "break_the_cold_blade": BreakTheColdBlade(),
    "strike_twice": Again(),
    "family_ghost": FamilyGhost(),
    "haunt": Haunt(),
    "fire_dance": FireDance(),
    "voices_in_the_wind": VoicesInTheWind(),
}
