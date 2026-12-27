"""The rarer weapon moves that were copies (MF16.S14b, D-251; docs/specs/varied-skills/s14.md). Their
numbers are in `world/data/adapted/mf16_s14.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A foe that a rule here keeps
from attacking is noted as stopped (`stop_until`, `stop`), so no rule can stop it again too soon. A clean
attack stops its own target's attack that turn by itself, and Low Blow needs no more than that."""

from __future__ import annotations

from itertools import takewhile

from pantheon.engine import foe_hp, prices, settle
from pantheon.engine.checks import adds
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import guarding
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.joined import SUNDERED, Mine
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Turn,
    chosen,
    fight_of,
    gain_stamina,
    lose,
    mark,
    marked,
    may_stop,
    note,
    put,
    share_of,
    stop,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import astray, named, naming, stop_until
from pantheon.engine.state import UNHEALED, Foe, GameState, Ground
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

PRONE, BROKEN = "prone", "broken"
ELITE = "elite"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _foe(state: GameState, foe_id: str | None) -> Foe | None:
    return next((f for f in fight_of(state).standing if f.id == foe_id), None)


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    """The other foes within reach, those that the player named first (D-240)."""
    return fight_of(sim.state).others(foe.id, sim.also)


def _attackers(sim: Simulation, turn: Turn) -> list[Foe]:
    """Who attacked the character this turn, those whose attack missed too, and still stands."""
    ended = ("exchange_ended", "extra_move_granted")
    since = takewhile(lambda e: e[0] not in ended, reversed(sim.events))
    ids = {p["foe"] for kind, p in since if kind == "blow_strayed"} | {f.id for f in turn.hitters}
    return [f for f in fight_of(sim.state).standing if f.id in ids]


def _too_soon(foe: Foe) -> str:
    return f"{foe.name} can't be stopped again so soon."


class More(Mine):
    """A rule that adds hits to an attack: `more` says how many."""

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        return 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        hits = self.more(state, row, foe, skill)
        return [Spend(row.name, "", 0, hits)] if hits else []

    def gave(self, row: OwnThing, blow: Blow) -> bool:
        """Whether this attack did the hits that the rule added."""
        return blow.hits > 0 and any(s.by == row.name for s in blow.spends)


# Attacks ----------------------------------------------------------------------------------------------------


class ShoulderIn(Mine):
    """On the foe that was shoved into: the exchange in which it can't attack."""

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["other"] if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        if not others:
            turns = row.params["turns"]
            return (
                [put(sim, blow.foe, SUNDERED, turns, f"{row.name}: sundered ({turns})")]
                if blow.foe.hp
                else []
            )
        by_weight = {i.id: i.damage_percent for i in sim.rules.data.combat.intents}
        free = [f for f in others if may_stop(sim.state, sim.rules.data, f)]
        into = (
            others[0]
            if others[0].id in sim.also
            else max(free, key=lambda f: by_weight[f.intent], default=None)
        )
        if into is None or not stop_until(sim, into, row.id, _now(sim.state)):
            return [_too_soon(into or others[0])]
        return [f"{blow.foe.name} is thrown against {into.name}, which can't attack this turn."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(row.id) == _now(state) else percent


class Hamstring(Mine):
    """On the foe: how often it still falls, and the exchange in which it lies there."""

    DOWN = "hamstrung"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or row.id in blow.foe.own:
            return []
        note(sim, row.id, row.params["elite" if blow.foe.threat == ELITE else "falls"], blow.foe)
        return [f"{blow.foe.name} is lame."]

    def _lies(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(self.DOWN) == _now(state)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in _attackers(sim, turn):
            left = foe.own.get(row.id, 0)
            if foe.intent == HEAVY and left and stop_until(sim, foe, self.DOWN, _now(sim.state) + 1):
                note(sim, row.id, left - 1, foe, tag=f"{row.name}: {foe.name} falls after its heavy attack")

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._lies(state, foe) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._lies(state, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        if self._lies(state, foe):
            return {"fallen, can't attack or block": 1}
        return {"lame": 1} if foe.own.get(row.id) else {}


class Hew(More):
    """On the foe: how deep the cut is, in hits."""

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        return foe.own.get(row.id, 0) if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            deep = blow.foe.own.get(row.id, 0) + row.params["more"]
            note(sim, row.id, min(row.params["most"], deep), blow.foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        deep = foe.own.get(row.id)
        return {"cut by your Hew": deep} if deep else {}


SHOOT = "shoot"


class TwinShafts(Lasting):
    """The arrow on the string is for the turns after the one it was put there in."""

    MADE = "twin_shafts_made"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        mark(sim, self.MADE)
        return ["The second arrow stays on the string."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        if not self.left(state, row) or marked(state, self.MADE):
            return ()
        return naming(SHOOT, fight_of(state).reachable)

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        if any(guarding(data, f) for f in named(state, choice, SHOOT)):
            return "that foe is blocking, so the arrow would do nothing"
        steps = move == "flee" and skill is not None and skill.form == "move"
        return None if move == "guard" or steps else "the arrow goes only with a block or a Move"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["You shoot the arrow you kept, with no roll."] if named(state, choice, SHOOT) else []

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        for foe in named(sim.state, choice, SHOOT):
            note(sim, row.id, None)
            lose(sim, foe, row.params["hits"], row.name)
            return [f"The second arrow hits {foe.name}."]
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state, row)
        return [f"{row.name}: an arrow is on the string, {turns_word(left)}"] if left else []


BACK, ON = "pull back", "drive on"


class Lunge(More):
    """On the fight: the exchange in which the other foes do less, and whom they are other than; and the one
    in which the character can't block."""

    SAFE, FROM, OVER = "lunge_safe", "lunge_from", "lunge_over"

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return (BACK, ON)

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        return row.params["hits"] if self.is_mine(skill, row) and chosen(state, row.id) == ON else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if chosen(sim.state, row.id) == ON:
            note(sim, self.OVER, _now(sim.state) + 1)
            return ["The character has reached too far to block next turn."]
        mark(sim, self.SAFE)
        note(sim, self.FROM, blow.foe.id)
        return ["The character is out of reach again before the others are there."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        other = marked(state, self.SAFE) and fight_of(state).own_words.get(self.FROM) != foe.id
        return percent * (100 - row.params["part"]) // 100 if other else percent

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        return (
            f"you can't block this turn, after {row.name}"
            if move == "guard" and marked(state, self.OVER)
            else None
        )

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: you can't block this turn"] if marked(state, self.OVER) else []


TWO, THREE, FOUR = "twice", "three times", "four times"


class Flurry(More):
    """On the fight: what was chosen, and the exchange it was chosen in."""

    CHOSE = "flurry_chose"
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (TWO, THREE, FOUR)

    def choice_bonus(self, state: GameState, row: OwnThing, choice: str) -> int:
        return -{THREE: row.params["three"], FOUR: row.params["four"]}.get(choice, 0)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice not in (TWO, THREE, FOUR):
            return []
        worse = -self.choice_bonus(state, row, choice)
        odds = f", with {adds(-worse)} to hit" if worse else ""
        return [f"You attack this foe {choice}{odds}."]

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        mark(sim, row.id)
        note(sim, self.CHOSE, choice)

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        if not self.is_mine(skill, row) or not marked(state, row.id):
            return 0
        return {THREE: 1, FOUR: 2}.get(fight_of(state).own_words.get(self.CHOSE, TWO), 0)


class LastWarning(Mine):
    """On a foe that was warned: 1."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        state, data, foe = sim.state, sim.rules.data, blow.foe
        left = foe_hp.needs(foe, foe_hp.hit(state, data, sim.rolled))
        if left <= row.params["elite" if foe.threat == ELITE else "left"] and not settle.last_guardian(
            state, data
        ):
            settle.give_in(sim, foe)
            return [f"{foe.name} gives up."]
        note(sim, row.id, 1, foe)
        return [f"{foe.name} is warned."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in [f for f in _attackers(sim, turn) if f.own.get(row.id)]:
            note(sim, row.id, None, foe)
            lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"warned": 1} if foe.own.get(row.id) else {}


class Maul(Mine):
    """On the foe: the last exchange it can be held down in. An attack on it, hit or miss, keeps it there."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        if blow.felled or self._held(sim.state, row, foe):
            return []
        if not stop(sim, foe):
            return [_too_soon(foe)]
        for other in fight_of(sim.state).foes:  # Two can't be held at once.
            note(sim, row.id, None, other)
        turns = row.params["elite" if foe.threat == ELITE else "turns"]
        note(sim, row.id, _now(sim.state) + turns - 1, foe)
        return [f"The character holds {foe.name} down."]

    def _held(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return turns_left(state, foe.own.get(row.id)) > 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        words = []
        for foe in [f for f in fight_of(sim.state).standing if self._held(sim.state, row, f)]:
            if act.kind == "attack" and act.target == foe.id:
                note(sim, "stopped", _now(sim.state), foe)
            else:
                note(sim, row.id, None, foe)
                words.append(f"{foe.name} gets up.")
        return words

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if self._held(state, row, foe):
            return 0
        busy = any(self._held(state, row, f) for f in fight_of(state).standing)
        return percent * (100 + row.params["more"]) // 100 if busy else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._held(state, row, foe)

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        held = next((f for f in fight_of(state).standing if self._held(state, row, f)), None)
        if held is None or (act.kind == "attack" and act.target == held.id):
            return ""
        return f"{held.name} gets up: you hold it only while you attack it."

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"pinned under you": left} if left else {}


class HammerBlow(More):
    """On the foe: 1 for the dent, and 1 more for each skill that has used it; and each such skill's own."""

    def _by(self, skill: Skill) -> str:
        return f"dent_{skill.id}"

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        dent = foe.own.get(row.id, 0)
        if skill is None or self.is_mine(skill, row) or not 0 < dent <= row.params["most"]:
            return 0
        return 0 if foe.own.get(self._by(skill)) else row.params["hits"]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, skill = blow.foe, blow.skill
        if skill is not None and not blow.felled and self.gave(row, blow):
            note(sim, self._by(skill), 1, foe)
            note(sim, row.id, foe.own[row.id] + 1, foe)
        return super().after_hit(sim, row, blow)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled or row.id in blow.foe.own:
            return []
        note(sim, row.id, 1, blow.foe)
        return [f"{blow.foe.name} has a dent in it."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = row.params["most"] + 1 - foe.own.get(row.id, row.params["most"] + 1)
        return {"dented, skills it still helps": left} if left > 0 else {}


class PommelBlow(Mine):
    """On the fight: the exchange in which another Strike is free."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        return []

    def _free(self, state: GameState, row: OwnThing, skill: Skill | None) -> bool:
        strike = skill is not None and skill.form == "strike" and skill.pool == "stamina"
        return strike and marked(state, row.id) and not self.is_mine(skill, row)

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        return 0 if self._free(state, row, skill) else cost

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self._free(sim.state, row, act.skill):
            note(sim, row.id, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: another Strike costs no stamina this turn"] if marked(state, row.id) else []


class LowBlow(Mine):
    """On the foe: 1, once it has met this."""

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return f"{foe.name} won't fall for {row.name} again" if foe.own.get(row.id) else None

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return skill is not None and skill.lower() == row.id

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, row.id, 1, blow.foe)
        return []


class GutHook(Mine):
    """On the foe: the last exchange the hook is in it, and the last one it was attacked in."""

    LEFT = "hook_busy"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        for foe in fight_of(sim.state).foes:
            note(sim, row.id, _now(sim.state) + row.params["turns"] if foe is blow.foe else None, foe)
        return [f"The hook stays in {blow.foe.name}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = _foe(sim.state, act.target) if act.kind == "attack" else None
        if foe is not None and turns_left(sim.state, foe.own.get(row.id)):
            note(sim, self.LEFT, _now(sim.state), foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        now = _now(sim.state)
        for foe in list(fight_of(sim.state).reachable):
            if turns_left(sim.state, foe.own.get(row.id)) and foe.own.get(self.LEFT) != now:
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"your hook in it": left} if left else {}


class LegShot(Mine):
    """On the foe: the last exchange the arrow is in its leg."""

    MOVED = "leg_shot_moved"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"], blow.foe)
        return [f"{blow.foe.name} has an arrow in the leg."]

    def _slow(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return turns_left(state, foe.own.get(row.id)) > 0

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        up = fight_of(state).standing
        return move == "flee" and not skill and bool(up) and all(self._slow(state, row, f) for f in up)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "step":
            mark(sim, self.MOVED)
        return []

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not marked(sim.state, self.MOVED) or not self._slow(sim.state, row, foe):
            return None
        return astray(sim, foe, f"{foe.name} can't keep up on one good leg, and misses")

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        slow = [f.name for f in fight_of(state).standing if self._slow(state, row, f)]
        return (
            f"{' and '.join(slow)} can't keep up: any attack misses you."
            if slow and act.kind == "step"
            else ""
        )

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"arrow in the leg": left} if left else {}


LOW, WIDE = "low", "wide"


class LegSweep(Mine):
    """On the fight: the exchange in which it is swept wide."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (LOW, WIDE)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        words = {LOW: "The foe you choose loses HP and falls.", WIDE: "Every foe that isn't blocking falls."}
        return [words[choice]] if choice in words else []

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        note(sim, row.id, _now(sim.state) if choice == WIDE else None)

    def most_hits(self, state: GameState, row: OwnThing, skill: Skill | None) -> int | None:
        return 0 if self.is_mine(skill, row) and marked(state, row.id) else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foes = [blow.foe]
        if marked(sim.state, row.id):
            foes = [f for f in fight_of(sim.state).reachable if not guarding(sim.rules.data, f)]
        turns = row.params["turns"]
        return [put(sim, f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in foes if f.hp]


class Groundfall(More):
    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        return row.params["hits"] if self.is_mine(skill, row) and foe.conditions.get(PRONE, 0) > 0 else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        ground = fight_of(sim.state).ground
        if PRONE not in blow.seen.conditions or (ground is not None and ground.id == BROKEN):
            return []
        up = Ground(id=BROKEN, since=_now(sim.state))
        sim.emit("ground_changed", {"ground": up.model_dump(), "tag": f"{row.name}: the ground breaks"})
        return ["The ground breaks."]


class Arrowrain(Mine):
    """On the fight: the last exchange it was used in, hit or miss, and the one it is kept up in."""

    KEPT = "arrowrain_kept"

    def _again(self, state: GameState, row: OwnThing) -> bool:
        return fight_of(state).own.get(row.id) == _now(state) - 1

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = [f for f in _others(sim, blow.foe) if not guarding(sim.rules.data, f)]
        for foe in others:
            lose(sim, foe, row.params["hits"], row.name)
        return []

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        return (
            min(cost, prices.now(state, row.params["again"]))
            if self.is_mine(skill, row) and self._again(state, row)
            else cost
        )

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if not self.is_mine(act.skill, row):
            return []
        if self._again(sim.state, row):
            mark(sim, self.KEPT)
        mark(sim, row.id)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 + row.params["more"]) // 100 if marked(state, self.KEPT) else percent

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not self.is_mine(act.skill, row) or not self._again(state, row):
            return ""
        return f"You keep shooting: attacks on you do {row.params['more']} % more damage this turn."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        cost = prices.now(state, row.params["again"])
        return [f"{row.name}: it costs {cost} stamina this turn"] if self._again(state, row) else []


class HollowStrike(Mine):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        spare, words = blow.spare, []
        size = foe_hp.hit(sim.state, sim.rules.data, sim.rolled)
        for foe in _others(sim, blow.foe)[: row.params["foes"]]:
            hits = min(spare, foe_hp.needs(foe, size))
            if hits > 0:
                lose(sim, foe, hits, row.name)
                words.append(f"The blow goes on into {foe.name}.")
            spare -= hits
        return words


# Blocks -----------------------------------------------------------------------------------------------------

SHORT, LONG, ANSWER = "2 turns", "3 turns", "answer"


class HoldTheLine(Lasting):
    """On the fight: the last turn, how many were chosen, and the foe that is to pay. On a foe: that it has
    attacked in that time."""

    CHOSE, PAYS, CAME = "line_turns", "line_pays", "line_came"
    stretches = False  # Its turns are what is promised.

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (SHORT, LONG)

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        note(sim, self.CHOSE, row.params["long" if choice == LONG else "short"])

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        for foe in fight_of(sim.state).foes:
            note(sim, self.CAME, None, foe)
        note(sim, self.PAYS, None)
        self.lasts_to(sim, row, fight_of(sim.state).own.get(self.CHOSE, row.params["short"]))
        return []

    def _one(self, state: GameState, row: OwnThing) -> bool:
        """Whether this is the last turn, and one foe is to pay."""
        return self.left(state, row) == 1 and fight_of(state).own.get(self.CHOSE) == row.params["short"]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return naming(ANSWER, fight_of(state).reachable) if self._one(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return None if move == "guard" else "this goes only with a block"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice in (SHORT, LONG):
            return [f"You hold the line for {choice}, this one included."]
        for foe in named(state, choice, ANSWER):
            if foe.own.get(self.CAME):
                return [f"{foe.name} pays for its attacks at the end of this turn."]
            return [f"{foe.name} pays at the end of this turn, if it attacks you now."]
        return []

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        for foe in named(sim.state, choice, ANSWER):
            note(sim, self.PAYS, foe.id)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if not self.left(sim.state, row) or act.kind == "guard":
            return []
        note(sim, row.id, None)
        return ["The character gives up the line."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        left = self.left(sim.state, row)
        if not left:
            return
        for foe in _attackers(sim, turn):
            note(sim, self.CAME, 1, foe)
        if left > 1:
            return
        one, pays = self._one(sim.state, row), fight_of(sim.state).own_words.get(self.PAYS)
        came = [f for f in fight_of(sim.state).reachable if f.own.get(self.CAME)]
        first = [f for f in came if f.id == pays] or came
        for foe in first[:1] if one else came:
            lose(sim, foe, row.params["one" if one else "each"], row.name)
        note(sim, row.id, None)

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not self.left(state, row) or act.kind == "guard":
            return ""
        return f"This ends {row.name}: no foe pays for its attacks."

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"attacked your line": 1} if self.left(state, row) and foe.own.get(self.CAME) else {}


class Shieldwall(Lasting):
    """The shield is up on the turns after the one it was used in."""

    MADE = "shieldwall_made"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        mark(sim, self.MADE)
        return []

    def _up(self, state: GameState, row: OwnThing) -> bool:
        return self.left(state, row) > 0 and not marked(state, self.MADE)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["part"]) // 100 if self._up(state, row) else percent

    def most_hits(self, state: GameState, row: OwnThing, skill: Skill | None) -> int | None:
        return row.params["most"] if self._up(state, row) else None

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if not self.left(sim.state, row) or act.kind not in ("step", "run"):
            return []
        note(sim, row.id, None)
        return ["The character steps out from behind the shield."]

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        ends = self.left(state, row) and act.kind in ("step", "run")
        return f"This ends {row.name}." if ends else ""


ATTACKED = "unmoving_attacked"


def still(state: GameState) -> bool:
    """Whether the character made no attack this turn or the last."""
    last = fight_of(state).own.get(ATTACKED)
    return last is None or last < _now(state) - 1


class Unmoving(Mine):
    """On the fight: the last exchange with an attack in it, and the one spent as a stone."""

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "guard" and skill is not None and skill.lower() == row.id and still(state)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if not still(sim.state):
            return []
        mark(sim, row.id)
        return ["Nothing moves the character."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "attack":
            mark(sim, ATTACKED)
        return []

    def cap(self, state: GameState, data: GameData, row: OwnThing, amount: int) -> int:
        return 0 if marked(state, row.id) else amount


class Unbroken(More, Lasting):
    """On the fight: the last turn, and how angry the character is, in hits."""

    ANGER = "unbroken_anger"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        note(sim, UNHEALED, fight_of(sim.state).own[row.id])
        return []

    def longer(self, sim: Simulation, row: OwnThing) -> bool:
        if not super().longer(sim, row):
            return False
        note(sim, UNHEALED, fight_of(sim.state).own[row.id])  # One goes with the other.
        return True

    def _anger(self, state: GameState) -> int:
        return fight_of(state).own.get(self.ANGER, 0)

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        if not self.left(sim.state, row):
            return None
        angrier = min(row.params["most"], self._anger(sim.state) + row.params["hits"])
        note(sim, self.ANGER, angrier, tag=f"{row.name}: the next hit does {angrier} more")
        return int(row.params["left"])

    def more(self, state: GameState, row: OwnThing, foe: Foe, skill: Skill | None) -> int:
        return self._anger(state)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if self.gave(row, blow):
            note(sim, self.ANGER, None)
        return super().after_hit(sim, row, blow)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left, anger = self.left(state, row), self._anger(state)
        up = [f"{row.name}: attacks can't take you below 1 HP and nothing heals you, {turns_word(left)}"]
        angry = [f"{row.name}: your next hit does {anger} more"]
        return [*(up if left else []), *(angry if anger else [])]


class SetYourFeet(Mine):
    """On the fight: 1 while it lasts, and the foe the character is turned to."""

    TO = "feet_turned_to"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        note(sim, self.TO, None)
        return []

    def _on(self, state: GameState, row: OwnThing) -> bool:
        return bool(fight_of(state).own.get(row.id))

    def _to(self, state: GameState) -> Foe | None:
        return _foe(state, fight_of(state).own_words.get(self.TO))

    def _ends(self, state: GameState, row: OwnThing, act: Act) -> bool:
        to = self._to(state)
        turns = act.kind == "attack" and to is not None and act.target != to.id
        return self._on(state, row) and (turns or act.kind in ("step", "run"))

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._on(state, row) else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self._ends(sim.state, row, act):
            note(sim, row.id, None)
            note(sim, self.TO, None)
            return ["The character's feet are no longer set."]
        if self._on(sim.state, row) and act.kind == "attack" and _foe(sim.state, act.target) is not None:
            note(sim, self.TO, act.target)
        return []

    def warns(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str:
        if not self._ends(state, row, act):
            return ""
        return f"This ends {row.name}: attacks on you do their full damage again."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not self._on(state, row):
            return []
        to = self._to(state)
        return [
            f"{row.name}: turned to {to.name}" if to else f"{row.name}: turned to the next foe you attack"
        ]


class HorseStance(Lasting):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return []

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self.left(state, row) else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        came = min(row.params["most"], len(_attackers(sim, turn)))
        if self.left(sim.state, row) and came:
            gain_stamina(sim, came * share_of(sim.state.max_stamina, row.params["percent"]), row.name)


RULES = {
    "shoulder_in": ShoulderIn(),
    "hold_the_line": HoldTheLine(),
    "hamstring": Hamstring(),
    "shieldwall": Shieldwall(),
    "hew": Hew(),
    "twin_shafts": TwinShafts(),
    "lunge": Lunge(),
    "flurry": Flurry(),
    "unmoving": Unmoving(),
    "last_warning": LastWarning(),
    "maul": Maul(),
    "hammer_blow": HammerBlow(),
    "t2_sellsword_unbroken": Unbroken(),
    "t2_sellsword_pommel_blow": PommelBlow(),
    "t2_cutpurse_low_blow": LowBlow(),
    "t2_warden_dig_in": SetYourFeet(),
    "t2_warden_hammerfall": Groundfall(),
    "t2_reaver_gut_hook": GutHook(),
    "t2_wayfinder_leg_shot": LegShot(),
    "t2_wayfinder_arrowrain": Arrowrain(),
    "t2_fistsworn_leg_sweep": LegSweep(),
    "t2_fistsworn_rooted_stance": HorseStance(),
    "t2_fistsworn_hollow_strike": HollowStrike(),
}
