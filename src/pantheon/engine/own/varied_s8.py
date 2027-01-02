"""The Common skills of Life, Death, Blood, Light and Spirit that were copies (MF16.S8b, D-251;
docs/specs/varied-skills/s8.md). Their numbers are in `world/data/adapted/mf16_s8.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A block's rule works whatever
the roll; a Mend's does nothing on a Failure (`Mending`)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pantheon.engine import foe_hp
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import (
    HP_SPARED,
    Active,
    Spend,
    blood_price,
    cancel_harm,
    hp_spared,
)
from pantheon.engine.magic import CLEAN, guarding
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.joined import BLEEDING, SUNDERED, WITHERED, Joined, on_ground
from pantheon.engine.own.parts import (
    SOURCE,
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
    mark,
    marked,
    note,
    put,
    stops,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import named, naming
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BLINDED, LULLED = "blinded", "lulled"
HURTS = ("burning", BLEEDING, "drowning")  # What costs a foe a hit each turn.
ICY, WET = "icy", "wet"
FOE = "foe"  # Before a foe's id, in a choice that names one.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _more(row: OwnThing, skill: Skill | None, hits: int) -> list[Spend]:
    """More hits for an attack with the row's own skill."""
    return [Spend(row.name, "", 0, hits)] if skill is not None and skill.id == row.id and hits else []


def _ends(sim: Simulation, foe: Foe, condition: str) -> int:
    """A condition is taken off a foe. Returns the turns it had left."""
    left = foe.conditions.get(condition, 0)
    if left > 0:
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})
    return max(0, left)


def _aimed(state: GameState, check: Check, move: str) -> Foe | None:
    """The foe that this roll of a fight is aimed at, if it is such a move."""
    if state.fight is None or check.move != move:
        return None
    return next((f for f in state.fight.standing if f.id == check.target), None)


def _down(state: GameState) -> int:
    return sum(f.hp <= 0 for f in fight_of(state).foes)


def _this_move(sim: Simulation) -> list[tuple[str, dict[str, Any]]]:
    """The events of the move being played, from where its skill was paid for."""
    began = max((n for n, (t, _) in enumerate(sim.events) if t == "skill_spent"), default=0)
    return sim.events[began:]


def _give_back(sim: Simulation, amount: int, name: str) -> int:
    """HP that a skill had cost is given back: no healing, so nothing that stops or changes one counts."""
    amount = min(amount, sim.state.wounds) if sim.state.hp > 0 else 0
    if amount > 0:
        sim.emit("effect_applied", {"kind": "heal", "amount": amount, "source": SOURCE, "reason": name})
    return max(0, amount)


def _paid_in_hp(sim: Simulation, skill_id: str) -> int:
    """The HP this move's skill took as its price."""
    paid, sources = 0, ("blood_price", "overdrive")
    for type_, p in reversed(sim.events):
        if type_ in ("exchange_ended", "extra_move_granted"):
            break
        if type_ == "effect_applied" and p.get("source") in sources and p.get("reason") == skill_id:
            paid += int(p["amount"])
    return paid


class Mending(Joined):
    """A Mend whose own rule does nothing on a Failure."""

    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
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
        mine = skill.id == row.id and outcome is not Outcome.FAILURE
        return self.mends(sim, row, acts, choice) if mine else []

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id


# Life -------------------------------------------------------------------------------------------------------

WARMTH = "hearthward"  # The turn the warmth was put on in.
HELD_BACK = "hearthward_held"  # Marked by a way it has grown: the warmth does not heal in this turn.
MORE_WARMTH = "hearthward_most"  # By the same way: what the warmth may heal at most now, in percent.
TOUCHED = "touched"  # On a foe that was given HP back by a hand laid on it.
KINDS = {"attacks": "attack", "blocks": "guard", "words": "settle"}  # What Blessing blesses, and its move.
FREE = "y_vigour"  # How many more stamina skills cost nothing.
PAIN = "own_take_their_pain"  # The effect that holds the harm.


class Hearthward(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if fight_of(sim.state).own.get(WARMTH) is None:
            note(sim, WARMTH, _now(sim.state))
        return []

    def _heals(self, state: GameState, row: OwnThing) -> int:
        """What it would heal, in percent, if attacks cost HP this turn; 0 in the turn it is put on."""
        own, p = fight_of(state).own, row.params
        since = own.get(WARMTH)
        if since is None or _now(state) <= since:
            return 0
        most = max(p["most"], own.get(MORE_WARMTH, 0))
        return int(min(most, p["heal"] + p["more"] * (_now(state) - since - 1)))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        percent = self._heals(sim.state, row)
        if turn.damage and percent and fight_of(sim.state).own.get(HELD_BACK) != _now(sim.state):
            note(sim, WARMTH, None)
            heal(sim, percent, row.name, skill=True)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if fight_of(state).own.get(WARMTH) is None:
            return []
        percent = self._heals(state, row)
        return [f"{row.name}: heals {percent} % once attacks hurt you" if percent else f"{row.name} waits"]


class Calm(Joined):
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
        foe = next((f for f in fight_of(sim.state).standing if f.id == target), None)
        if skill.id != row.id or outcome not in CLEAN or foe is None or not foe.conditions.get(LULLED):
            return []
        back = foe_hp.mend(sim, foe, row.params["mends"], row.name)
        return [f"{foe.name} gets {back} HP back."] if back else []


class LayOnHands(Mending):
    YOU = "you"

    def _low(self, state: GameState, row: OwnThing) -> list[Foe]:
        return [f for f in fight_of(state).reachable if f.hp * 100 <= f.max_hp * row.params["below"]]

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (self.YOU, *naming(FOE, self._low(state, row)))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if foe := named(state, choice, FOE):
            return [f"The rest of the healing goes to {foe[0].name}, which is then readier to give in."]
        return ["The rest of the healing goes to you."]

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id and bool(self._low(state, row))

    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
        p = row.params
        if not (foes := named(sim.state, choice, FOE)):
            healed = heal(sim, p["self"], row.name, skill=True)
            return [f"{row.name} heals {healed} HP more."] if healed else []
        foe = foes[0]
        back = foe_hp.mend(sim, foe, p["foe"], row.name)
        note(sim, TOUCHED, 1, foe)
        return [f"{foe.name} gets {back} HP back, and listens."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _aimed(state, check, "settle")
        return int(row.params["settle"]) if foe is not None and foe.own.get(TOUCHED) else 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"touched by your hand": 1} if foe.own.get(TOUCHED) else {}


class Blessing(Joined):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(KINDS)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        what = {"attacks": "attacks", "blocks": "blocks", "words": "tries to make a foe give in"}[choice]
        return [f"You bless your {what}."]

    def _on(self, state: GameState, row: OwnThing, kind: str) -> int:
        return turns_left(state, fight_of(state).own.get(f"{row.id}_{kind}"))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        for kind in KINDS:
            last = _now(sim.state) + row.params["turns"] if kind == sim.choice else None
            note(sim, f"{row.id}_{kind}", last)
        return []

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None:
            return 0
        blessed = any(check.move == move and self._on(state, row, kind) for kind, move in KINDS.items())
        return int(row.params["bonus"]) if blessed else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        on = [(kind, n) for kind in KINDS if (n := self._on(state, row, kind))]
        return [f"{row.name} on {kind}: {turns_word(n)}" for kind, n in on]


class Soothe(Joined):
    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id


class StopBleeding(Mending, Lasting):
    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "attack" and self.left(sim.state, row):
            note(sim, row.id, None, tag=f"{row.name}: the bandage tears")
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state, row):
            heal(sim, row.params["heal"], row.name, skill=True)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{said}, until you attack" for said in super().tags(state, data, row)]


class Vigour(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, FREE, row.params["skills"])
        return []

    def _helps(self, state: GameState, data: GameData, skill: Skill) -> bool:
        return skill.pool == "stamina" and blood_price(state, data, skill) is None

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        free = state.fight is not None and state.fight.own.get(FREE) and self._helps(state, data, skill)
        return 0 if free else cost

    def _count(self, sim: Simulation, found: Found) -> None:
        state, data = sim.state, sim.rules.data
        known = {s.id: s for s in data.skills if s.id in found.used}
        used = [i for i in found.used if i in known and known[i].cost and self._helps(state, data, known[i])]
        left = fight_of(state).own.get(FREE, 0)
        if left and used:
            note(sim, FREE, max(0, left - len(used)) or None)

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._count(sim, found)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._count(sim, turn.found)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(FREE, 0)
        return [f"{row.name}: {left} stamina skill{'s' if left > 1 else ''} for free"] if left else []


class HealingStrike(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        fell = {p["foe"] for t, p in _this_move(sim) if t == "foe_hit" and p["left"] <= 0}
        stood = len(fight_of(sim.state).standing) + len(fell)
        healed = heal(sim, row.params["heal"] * stood, row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []


class RefuseToFall(Joined):
    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        mine = move == "guard" and skill is not None and skill.lower() == row.id
        return mine and state.hp * 100 < state.max_hp * row.params["below"]


class TakeTheirPain(Joined):
    def _due(self, state: GameState) -> bool:
        held = state.fight.harm_by.get(PAIN, []) if state.fight is not None else []
        return bool(held and held[0])

    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        """A Mend with no wounds still takes this turn's part away."""
        return self._due(state)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is None or not self._due(sim.state) or not self._heals(sim, act.skill, act.outcome):
            return []
        gone = cancel_harm(sim, PAIN, row.name)
        return [f"The healing takes {gone} HP of the pain away."] if gone else []

    def _heals(self, sim: Simulation, skill: Skill, outcome: Outcome | None) -> bool:
        if outcome is Outcome.FAILURE:
            return False
        rows = [e for i in skill.effects if (e := sim.rules.data.effect_of(i)) is not None]
        over_time = any(e.kind == "regrow" for e in rows)
        did = any(t == "effect_applied" and p["kind"] == "heal" for t, p in _this_move(sim))
        return skill.form == "mend" or over_time or did


# Death ------------------------------------------------------------------------------------------------------

COLD, ALONE = "grave_cold", "chill_hit"  # On a foe: percent off its attacks; the turn you last attacked it.
FOR_GOOD = "withered_for_good"  # On a foe.
DUST, DUST_FELL, SHROUD = "grave_dust", "dust_fell", "grave_shroud"  # On a foe; how many were down by then.
LOAN = "breath_due"  # On a foe: the turn at whose end the HP is due.
ARMOUR, WOUNDS = "armour", "wounds"
BOND = "grave_bond"  # On a foe: the turn it was tied in.
BONES, THICK = "own_gather_bones", "bones_thick"  # The shell's effect; marked while it is thick enough.


class GraveChill(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep the cold out."""
        if not blow.foe.hp or blow.foe.own.get(COLD):
            return []
        note(sim, COLD, row.params["cut"], blow.foe)
        note(sim, ALONE, _now(sim.state), blow.foe)
        return [f"The cold of the grave settles in {blow.foe.name}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if act.kind == "attack" and foe is not None and foe.own.get(COLD):
            note(sim, ALONE, _now(sim.state), foe)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - foe.own.get(COLD, 0)) // 100

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            cold = foe.own.get(COLD, 0)
            if cold and foe.own.get(ALONE) != _now(sim.state):
                most = row.params["elite" if foe.threat == "elite" else "most"]
                note(sim, COLD, min(most, cold + row.params["cut"]), foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"grave cold, % less damage": foe.own[COLD]} if foe.own.get(COLD) else {}


class WitherhandBlow(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        said = _put(sim, row, blow.foe, WITHERED, row.params["turns"])
        if WITHERED not in blow.seen.conditions:
            return [said]
        note(sim, FOR_GOOD, 1, blow.foe)
        return [said, f"{blow.foe.name} will not get its strength back."]

    def counts_down(self, state: GameState, row: OwnThing, foe: Foe, condition: str) -> bool:
        return not (condition == WITHERED and foe.own.get(FOR_GOOD))

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        for_good = foe.own.get(FOR_GOOD) and foe.conditions.get(WITHERED)
        return {"withered for good": 1} if for_good else {}


class GraveShroud(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, SHROUD)
        return []

    def _falls(self, sim: Simulation, row: OwnThing) -> None:
        """A foe that fell since the dust was laid sets it off, on every foe that has some."""
        fight = fight_of(sim.state)
        dusty = [f for f in fight.standing if f.own.get(DUST)]
        if not dusty or _down(sim.state) <= fight.own.get(DUST_FELL, 0):
            return
        for foe in fight.foes:
            note(sim, DUST, None, foe)
        for foe in dusty:
            lose(sim, foe, row.params["hits"], row.name)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._falls(sim, row)
        hitters = [f for f in turn.hitters if f.hp] if marked(sim.state, SHROUD) else []
        for foe in hitters:
            note(sim, DUST, 1, foe)
        if hitters:
            note(sim, DUST_FELL, _down(sim.state))

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._falls(sim, row)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"grave dust": 1} if foe.own.get(DUST) else {}


class BorrowedBreath(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        if not blow.felled:
            note(sim, LOAN, _now(sim.state) + row.params["turns"], blow.foe)
        healed = heal(sim, row.params["heal"], row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(LOAN) == _now(sim.state):
                note(sim, LOAN, None, foe)
                burn(sim, row.params["heal"], row.name)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(LOAN))
        return {"holds your borrowed breath": left} if left else {}


class GraveStep(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not marked(sim.state, row.id):
            return
        size = foe_hp.hit(sim.state, sim.rules.data)
        up = [f for f in turn.hitters if f.hp and f.threat != "elite"]
        weak = next((f for f in up if foe_hp.needs(f, size) <= row.params["hits"]), None)
        if weak is not None:
            foe_hp.fell(sim, weak, source=SOURCE, tag=f"{row.name}: it falls into the grave")


class HastenRot(Joined):
    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        """With no wounds to rot, it is the armour."""
        return (ARMOUR, WOUNDS) if any(foe.conditions.get(c, 0) > 0 for c in HURTS) else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep the rot out."""
        foe, p = blow.foe, row.params
        if not foe.hp:
            return []
        if chosen(sim.state, row.id) != WOUNDS:
            return [_put(sim, row, foe, SUNDERED, p["turns"])]
        due = sum(_ends(sim, foe, c) for c in HURTS)
        lose(sim, foe, min(p["most"], due), row.name)
        return [f"All the wounds of {foe.name} rot at once."]


class GraveBond(Mending):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return naming(FOE, fight_of(state).reachable)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You tie yourself to {f.name}." for f in named(state, choice, FOE)]

    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
        tied = named(sim.state, choice, FOE)
        for foe in fight_of(sim.state).foes:
            note(sim, BOND, _now(sim.state) if foe in tied else None, foe)
        return [f"The character is tied to {f.name}." for f in tied]

    def _heals(self, turns: int, row: OwnThing) -> int:
        return int(min(row.params["most"], row.params["heal"] * turns))

    def _pays(self, sim: Simulation, row: OwnThing, last: int) -> None:
        """`last` is the turn the foe fell in; that one and the one of the tie both count."""
        for foe in fight_of(sim.state).foes:
            since = foe.own.get(BOND)
            if since is not None and foe.hp <= 0:
                note(sim, BOND, None, foe)
                heal(sim, self._heals(last - since + 1, row), row.name, skill=True)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._pays(sim, row, _now(sim.state))
        return []

    def won(self, sim: Simulation, row: OwnThing) -> None:
        self._pays(sim, row, _now(sim.state) - 1)  # The turn is closed already.

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        since = foe.own.get(BOND)
        return {"bond, % healed when it falls": self._heals(_now(state) - since + 1, row)} if since else {}


class GatherBones(Joined):
    def _thick(self, state: GameState, row: OwnThing) -> bool:
        up = fight_of(state).shell
        return up is not None and up.effect == BONES and up.hp * 100 >= row.params["least"] * state.max_hp

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.last and self._thick(sim.state, row):
            mark(sim, THICK)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        hitters = [f for f in turn.hitters if f.hp]
        if hitters and fight_of(sim.state).shell is None and marked(sim.state, THICK):
            lose(sim, hitters[-1], row.params["hits"], row.name)


# Blood ------------------------------------------------------------------------------------------------------

CUT = "cut_open"  # On a foe: the turn it was cut in.
FIRST_BLOW = "first_blow"  # The turn and the foe whose attack came first in it, in words.
PAY = 8  # Percent of full HP for each hit more: the row's `price`, which `asks_of` can't read.
NOTHING = "nothing"


class BloodlettingCut(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        note(sim, CUT, _now(sim.state), blow.foe)
        return [_put(sim, row, blow.foe, BLEEDING, row.params["turns"])]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            since = foe.own.get(CUT)
            if since is None or since == _now(sim.state) or not guarding(sim.rules.data, foe):
                continue
            note(sim, CUT, None, foe)
            _ends(sim, foe, BLEEDING)


def bleeds(state: GameState, p: Mapping[str, Any]) -> int:
    """The turns a foe bleeds from Blood Lash at the HP the character has now."""
    missing = 4 * (state.max_hp - state.hp) // state.max_hp
    return int(min(p["most"], p["turns"] + p["quarter"] * missing))


class BloodLash(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A block does not keep the blood off."""
        return [_put(sim, row, blow.foe, BLEEDING, bleeds(sim.state, row.params))] if blow.foe.hp else []


class Clot(Mending):
    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
        note(sim, HP_SPARED, row.params["times"])
        return []

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        """So that the price shown is the one taken."""
        return 0 if hp_spared(state) and blood_price(state, data, skill) is not None else cost

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = hp_spared(state)
        return [f"{row.name}: {left} price{'s' if left > 1 else ''} in HP you don't pay"] if left else []


class TasteOfBlood(Mending):
    def heals_past_full(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return False  # It would only take the bleeding off.

    def mends(self, sim: Simulation, row: OwnThing, acts: list[Active], choice: str | None) -> list[str]:
        turns = sum(_ends(sim, f, BLEEDING) for f in fight_of(sim.state).standing)
        if not turns:
            return []
        healed = heal(sim, min(row.params["most"], row.params["heal"] * turns), row.name, skill=True)
        return [f"All bleeding on the foes ends, and {row.name} heals {healed} HP more."]


class ThickBlood(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return []

    def _first(self, state: GameState, data: GameData) -> str | None:
        """The foe whose attack comes first this turn; before the attacks, the first that is about to."""
        fight = fight_of(state)
        turn, _, foe = fight.own_words.get(FIRST_BLOW, "").partition(" ")
        if turn == str(fight.exchange):
            return foe
        idle = {i.id for i in data.combat.intents if not i.damage_percent}
        for f in fight.reachable:
            stopped = f.foiled or any(n > 0 and stops(data, c) for c, n in f.conditions.items())
            if f.intent not in idle and not stopped:
                return f.id
        return None

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        fight = fight_of(sim.state)
        if not fight.own_words.get(FIRST_BLOW, "").startswith(f"{fight.exchange} "):
            note(sim, FIRST_BLOW, f"{fight.exchange} {foe.id}")
        return None

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if not fight_of(state).own.get(row.id) or self._first(state, data) in (None, foe.id):
            return percent
        return percent * (100 - row.params["less"]) // 100

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: only the first attack each turn does full damage"] * bool(
            fight_of(state).own.get(row.id)
        )


class WarmBlood(Lasting):
    """It is used in one turn and works in those after it."""

    HEALED = "warm_healed"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        mark(sim, self.HEALED)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "attack" or not self.left(sim.state, row) or marked(sim.state, self.HEALED):
            return []
        mark(sim, self.HEALED)
        healed = heal(sim, row.params["heal"], row.name, skill=True)
        return [f"{row.name} heals {healed} HP."] if healed else []


def more_hits(choice: str | None) -> int:
    """The hits that an answer to Pain to Power pays for."""
    return int(choice.split()[0]) if choice and choice != NOTHING else 0


class PainToPower(Joined):
    MOST = 3  # The row's `most`.

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        can = [
            n
            for n in range(1, self.MOST + 1)
            if hp_spared(state) or state.hp > -(-state.max_hp * PAY * n // 100)
        ]
        return (NOTHING, *(f"{n} more hit{'s' if n > 1 else ''}" for n in can)) if can else ()

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, skill, more_hits(chosen(state, row.id)))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Only the hits that came through are paid for."""
        got = sum(s.hits for s in blow.spends if s.by == row.name)
        if not got:
            return []
        return [f"It costs the character {burn(sim, got * row.params['price'], row.name, price=True)} HP."]


class CostlyStrike(Joined):
    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        back = _give_back(sim, _paid_in_hp(sim, row.id), row.name)
        return [f"The character gets the {back} HP back."] if back else []


# Light ------------------------------------------------------------------------------------------------------

LIGHT = "light"
DUEL = "duel"  # On a foe: the last turn of it.


class Glare(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not any(on_ground(sim.state, g) for g in (ICY, WET)):
            return []
        others = [f for f in fight_of(sim.state).reachable if f is not blow.foe]
        return [_put(sim, row, f, BLINDED, row.params["exchanges"]) for f in others]


class RadiantEdge(Lasting):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        return ["Light runs along everything the character strikes with."]

    def counts_as(self, state: GameState, row: OwnThing, skill: Skill | None) -> tuple[str, ...]:
        return (LIGHT,) if self.left(state, row) else ()

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{said}, your attacks are Light too" for said in super().tags(state, data, row)]


class OathboundStrike(Joined):
    def _left(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(DUEL))

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        turns = row.params["turns"]
        for foe in fight_of(sim.state).foes:
            note(sim, DUEL, _now(sim.state) + turns - 1 if foe is blow.foe else None, foe)
        return [
            f"The character and {blow.foe.name} fight a fair duel.",
            _put(sim, row, blow.foe, SUNDERED, turns),
        ]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.intent == HEAVY and self._left(state, foe) else percent

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        if (
            move != "guard"
            or state.fight is None
            or not any(self._left(state, f) for f in state.fight.standing)
        ):
            return None
        return f"{row.name}: in a fair duel you can't block"

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, foe)
        return {"fair duel, no blocks": left} if left else {}


# Spirit -----------------------------------------------------------------------------------------------------

PALMED = "palmed"  # On a foe: what a roll to make it give in gains.
WARNED, WARNED_FOR, IGNORED = (
    "warned",
    "warned_for",
    "warning_ignored",
)  # How often; for which turn; once it was.
WARNINGS = ("attack", "spend mana", "block")


class GhostHand(Joined):
    through_walls = True

    def reaches(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None) -> bool:
        return skill is not None and skill.id == row.id

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return _more(row, skill, row.params["hits"]) if foe.far or foe.walled or foe.under else []


class GhostpalmStrike(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.foe.hp:
            more = blow.foe.own.get(PALMED, 0) + row.params["bonus"]
            note(sim, PALMED, min(row.params["most"], more), blow.foe)
        return []

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        foe = _aimed(state, check, "settle")
        return foe.own.get(PALMED, 0) if foe is not None else 0

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"shaken spirit, readier to give in": foe.own[PALMED]} if foe.own.get(PALMED) else {}


class SpiritGuide(Lasting):
    CAME = "guide_came"  # Marked in the turn it is called in.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"] + 1)
        mark(sim, self.CAME)
        return []

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        up = self.left(state, row) and not marked(state, self.CAME)
        failed = act.outcome is Outcome.FAILURE and act.skill is not None
        return f"{row.name}: you make another move" if up and failed else None

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.again != row.id or act.skill is None:
            return []
        note(sim, row.id, None)
        skill, spent = act.skill, next((p for t, p in reversed(sim.events) if t == "skill_spent"), None)
        if spent is not None and spent["skill"] == skill.id and spent["pool"] and spent["cost"]:
            paid = {"skill": skill.id, "pool": spent["pool"], "amount": spent["cost"], "name": row.name}
            sim.emit("skill_refunded", paid)
        _give_back(sim, _paid_in_hp(sim, skill.id), row.name)
        return [f"The spirit gives back what {skill.name} cost."]


def next_warning(state: GameState) -> str:
    """What the spirit will forbid if it is called now."""
    times = state.fight.own.get(WARNED, 0) if state.fight is not None else 0
    return WARNINGS[times % len(WARNINGS)]


class SpiritsWarning(Joined):
    def _forbids(self, state: GameState) -> str:
        return WARNINGS[(fight_of(state).own.get(WARNED, 1) - 1) % len(WARNINGS)]

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        gone = skill.id == row.id and state.fight is not None and state.fight.own.get(IGNORED)
        return "you did what the spirit warned you of, so it won't come again in this fight" if gone else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, WARNED, fight_of(sim.state).own.get(WARNED, 0) + 1)
        note(sim, WARNED_FOR, _now(sim.state) + 1)
        return [f"The spirit says: next turn, don't {self._forbids(sim.state)}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        own = fight_of(sim.state).own
        if own.get(WARNED_FOR) != _now(sim.state) or own.get(IGNORED):
            return []
        did = {"attack": act.kind == "attack", "block": act.kind == "guard", "spend mana": _spent_mana(sim)}
        if not did[self._forbids(sim.state)]:
            return []
        note(sim, IGNORED, 1, tag=f"{row.name}: you did it anyway, and the spirit is gone")
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        own = fight_of(state).own
        due = own.get(WARNED_FOR) == _now(state) and not own.get(IGNORED)
        return [f"{row.name}: don't {self._forbids(state)} this turn"] if due else []


def _spent_mana(sim: Simulation) -> bool:
    """Whether the move being played cost mana, as a skill's price or a rule's."""
    for type_, p in reversed(sim.events):
        if type_ in ("exchange_ended", "extra_move_granted"):
            break
        amount = {"skill_spent": "cost", "pool_paid": "amount"}.get(type_)
        if amount is not None and p["pool"] == "mana" and p[amount]:
            return True
    return False


RULES: dict[str, Joined] = {
    "hearthward": Hearthward(),
    "bid_stillness": Calm(),
    "x_oathknight_lay_on_hands": LayOnHands(),
    "x_votary_blessing": Blessing(),
    "y_soothe": Soothe(),
    "y_stop_bleeding": StopBleeding(),
    "y_vigour": Vigour(),
    "give_and_take": HealingStrike(),
    "one_more": RefuseToFall(),
    "take_their_pain": TakeTheirPain(),
    "grave_chill": GraveChill(),
    "witherhand_blow": WitherhandBlow(),
    "grave_shroud": GraveShroud(),
    "borrowed_breath": BorrowedBreath(),
    "grave_step": GraveStep(),
    "hasten_rot": HastenRot(),
    "x_gravewalker_grave_bond": GraveBond(),
    "gather_bones": GatherBones(),
    "bloodletting_cut": BloodlettingCut(),
    "blood_lash": BloodLash(),
    "scab_over": Clot(),
    "x_reaver_taste_of_blood": TasteOfBlood(),
    "thick_blood": ThickBlood(),
    "y_warm_blood": WarmBlood(),
    "y_pain_to_power": PainToPower(),
    "pay_up_front": CostlyStrike(),
    "glare": Glare(),
    "radiant_edge": RadiantEdge(),
    "x_oathknight_oathbound_strike": OathboundStrike(),
    "cold_hand": GhostHand(),
    "ghostpalm_strike": GhostpalmStrike(),
    "y_lend_a_spirit": SpiritGuide(),
    "aunts_warning": SpiritsWarning(),
}
