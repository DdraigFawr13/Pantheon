"""The Common skills of Stone, Iron, Growth and Beast that were copies (MF16.S7b, D-251;
docs/specs/varied-skills/s7.md). Their numbers are in `world/data/adapted/mf16_s7.yaml`.

Push Away belongs to a path, so its rule is with the path's, in `iron.py`. A skill here keeps what it holds
under its own id, on the fight or on a foe; a second key begins with the id. Anchored's id is also that of
Stone's path Rooted: that path's rule is in `stone.py`, and the two share no key."""

from __future__ import annotations

from pantheon.engine import foe_hp, prices
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import FIGHT, Active, Spend
from pantheon.engine.magic import guarding
from pantheon.engine.own.adapted_s7 import HEAVY
from pantheon.engine.own.joined import BLEEDING, SUNDERED, Joined, Mine, NextHit, on_ground
from pantheon.engine.own.parts import (
    OUT,
    RUNS,
    STAYS,
    Act,
    Blow,
    Check,
    Turn,
    fight_of,
    lengthen,
    lose,
    lose_hp,
    mark,
    marked,
    mend,
    note,
    pay,
    put,
    share_of,
    stop,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import named, naming, set_next, stop_until
from pantheon.engine.state import Foe, GameState, Ground, Shell
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

GROWTH, TIDE = "growth", "tide"
WET, BROKEN, OVERGROWN = "wet", "broken", "overgrown"
POISONED, STRIKE, ELITE = "poisoned", "strike", "elite"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _with_weapon(skill: Skill | None) -> bool:
    """A plain attack or a Strike: the weapon or the hands, not something thrown or cast."""
    return skill is None or skill.form == "strike"


class _OnFight(Joined):
    """A skill that is at work from its use to the fight's end, or until its rule ends it."""

    def up(self, state: GameState, row: OwnThing) -> int:
        return fight_of(state).own.get(row.id, 0) if state.fight is not None else 0

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return []


# Stone ------------------------------------------------------------------------------------------------------

STRETCHED = "anchored"  # In the params of an effect on the character that Anchored has made longer.
TIMED = ("bonus", "field", "regrow", "retaliate", "summon", "trigger")  # The effects it can.


class GraniteHide(_OnFight):
    """The layer is there from the turn after the one it is made in."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, f"{row.id}_made")
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        on = self.up(state, row) and foe.intent == HEAVY
        return percent * (100 - row.params["part"]) // 100 if on else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """The turn that breaks one layer may be the one that makes the next."""
        if self.up(sim.state, row) and any(f.intent == HEAVY for f in turn.hitters):
            note(sim, row.id, None, tag=f"{row.name}: a heavy attack breaks the layer of stone")
        if marked(sim.state, f"{row.id}_made"):
            note(sim, row.id, 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        less = f"{row.params['part']} % less damage"
        return [f"{row.name}: the next heavy attack does {less}"] if self.up(state, row) else []


class Anchored(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        from pantheon.engine import own  # It is built on this module.

        fight, stretched = fight_of(sim.state), own.longer(sim)
        for e in list(fight.self_effects):
            if e.kind not in TIMED or not 0 < e.left <= FIGHT // 2 or e.params.get(STRETCHED):
                continue
            up = e.model_copy(update={"left": e.left + 1, "params": {**e.params, STRETCHED: 1}})
            with sim.done_by(fight.left_by.get(e.effect)):  # It stays the doing of the skill that made it.
                tag = f"{e.name}: 1 turn longer"
                sim.emit("self_effect_applied", {**up.model_dump(), "skill": row.id, "tag": tag})
            stretched = True
        return ["What helps the character lasts 1 turn longer."] if stretched else []


class Bulwark(_OnFight):
    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self.up(state, row) else 0

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "attack" or not _with_weapon(act.skill) or not self.up(sim.state, row):
            return []
        note(sim, row.id, None)
        return ["The character steps out from behind the wall, and it falls."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: less damage until you attack with your weapon"] if self.up(state, row) else []


class PebbleShot(Mine):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] if self.is_mine(skill, row) and on_ground(state, BROKEN) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = fight_of(sim.state).others(blow.foe.id, sim.also)[: row.params["foes"]]
        if not on_ground(sim.state, BROKEN) or not others:
            return []
        for foe in others:
            lose(sim, foe, row.params["hits"], row.name)
        gone = sim.rules.data.grounds[BROKEN].gone
        sim.emit("ground_changed", {"ground": None, "tag": gone})
        return [f"{gone}."]


class SureFooting(_OnFight):
    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return STAYS

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, f"{row.id}_now")
        return super().cast(sim, row, acts, target)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * row.params["percent"] // 100 if marked(state, f"{row.id}_now") else percent

    def _helps(self, state: GameState, row: OwnThing) -> bool:
        return bool(self.up(state, row)) and fight_of(state).ground is not None

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] if self._helps(state, row) else 0

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._helps(state, row) else 0

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not self.up(state, row):
            return []
        now = "helps you on this ground" if self._helps(state, row) else "waits for bad ground"
        return [f"{row.name}: {now}"]


class StoneFeet(Joined):
    """On the foe: the last exchange it is slow in, and the one it was hit in, from which every second turn is
    lost."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, now = blow.foe, _now(sim.state)
        if not foe.hp:
            return []
        turns = row.params["elite" if foe.threat == ELITE else "turns"]
        if not stop_until(sim, foe, row.id, now + turns):
            return [f"{foe.name} can't be stopped again so soon."]
        note(sim, "stopped", now + turns - 1, foe)  # The last turn it loses.
        note(sim, f"{row.id}_from", now, foe)
        return [f"{foe.name}'s feet turn to stone."]

    def _slow(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        steps = (_now(state) - foe.own.get(f"{row.id}_from", 0)) % 2
        return 0 if steps and self._slow(state, row, foe) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._slow(state, row, foe)
        return {"stone feet": left} if left else {}


class Rockslide(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"])
        return ["The rocks above start to move."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not marked(sim.state, row.id):
            return
        for foe in turn.hitters:
            if foe.hp:
                lose(sim, foe, row.params["hits"] + turn.guarded * row.params["guarded"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(row.id))
        when = "this turn" if left == 1 else "next turn" if left == 2 else f"in {left - 1} turns"
        return [f"{row.name}: the rocks fall {when}, on each foe that attacks you then"] if left else []


# Iron -------------------------------------------------------------------------------------------------------

WIDE, TOGETHER = "wide", "together"
THROW = "throw weapon"


class TemperedEdge(Mine):
    """What is kept is how many more hits the edge is good for."""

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
        keen = _with_weapon(skill) and fight_of(state).own.get(row.id)
        return [Spend(row.name, "", 0, row.params["hits"])] if keen else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if any(s.by == row.name and s.hits for s in blow.spends):
            note(sim, row.id, fight_of(sim.state).own.get(row.id, 1) - 1 or None)
        return super().after_hit(sim, row, blow)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.seen.guarding:
            return []
        note(sim, row.id, row.params["attacks"])
        return ["The character's weapon comes off the block harder than before."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(row.id, 0)
        return [f"{row.name}: 1 more hit with your weapon, {left} more time{'s' * (left > 1)}"] * bool(left)


class IronSkin(Joined):
    """What is kept is the turn it was put on in."""

    def _on(self, state: GameState, row: OwnThing) -> bool:
        return state.fight is not None and row.id in state.fight.own

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if self._on(sim.state, row):
            note(sim, row.id, None)
            return ["The iron goes out of the character's skin."]
        note(sim, row.id, _now(sim.state))
        return ["The character's skin turns to iron."]

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if self._on(state, row) else 0

    def bars_flight(self, state: GameState, row: OwnThing) -> str | None:
        heavy = f"{row.name}: your skin is iron, too heavy to run in; use {row.name} again to end it"
        return heavy if self._on(state, row) else None

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self._on(sim.state, row) or marked(sim.state, row.id):
            return
        if not pay(sim, "mana", prices.now(sim.state, row.params["mana"]), row.name):
            note(sim, row.id, None, tag=f"{row.name} ends: there is no mana left for it")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: less damage, {prices.now(state, row.params['mana'])} mana a turn"] * self._on(
            state, row
        )


class IronHail(Mine):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (WIDE, TOGETHER) if len(fight_of(state).reachable) > 1 else (TOGETHER,)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == WIDE:
            return [f"It also hits up to {row.params['foes']} other foes that don't block."]
        return [f"On a Triumph or a Success, the foe can't block for {row.params['turns']} turns."]

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = fight_of(sim.state).others(blow.foe.id, sim.also)
        if sim.choice == TOGETHER or not others:
            return [_put(sim, row, blow.foe, SUNDERED, row.params["turns"])] if blow.foe.hp else []
        for foe in others[: row.params["foes"]]:
            if not guarding(sim.rules.data, foe):
                lose(sim, foe, 1, row.name)
        return []


class Rust(Joined):
    """What is kept on the foe is the exchange from which the rust bites."""

    def _bites(self, state: GameState, row: OwnThing, foe: Foe) -> bool:
        return state.fight is not None and foe.own.get(row.id, FIGHT) <= _now(state)

    def _soak(self, sim: Simulation, row: OwnThing, foes: list[Foe]) -> list[str]:
        dry = [f for f in foes if f.hp and row.id in f.own and not self._bites(sim.state, row, f)]
        for foe in dry:
            note(sim, row.id, _now(sim.state), foe)
        return [f"{f.name}'s weapon and armour rust through." for f in dry]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        note(sim, row.id, _now(sim.state) + row.params["turns"] + 1, blow.foe)
        return [f"Rust starts to eat what {blow.foe.name} fights with."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        own = (*(blow.skill.affinities if blow.skill is not None else ()), *blow.also)
        words = super().after_hit(sim, row, blow)
        return words + (self._soak(sim, row, [blow.foe]) if blow.hits and TIDE in own else [])

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        return self._soak(sim, row, fight_of(sim.state).standing) if on_ground(sim.state, WET) else []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["part"]) // 100 if self._bites(state, row, foe) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._bites(state, row, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        if row.id not in foe.own:
            return {}
        left = foe.own[row.id] - _now(state)
        return {"rusted through": 1} if left <= 0 else {"rusting": left}


class IronhandWrench(Joined):
    """On the foe: the last exchange in which the character holds its weapon."""

    def _robbed(self, state: GameState, row: OwnThing) -> Foe | None:
        up = fight_of(state).standing
        return next((f for f in up if turns_left(state, f.own.get(row.id))), None)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, had = blow.foe, self._robbed(sim.state, row)
        if not foe.hp:
            return []
        if had is not None and had is not foe:
            note(sim, row.id, None, had)
        turns = row.params["elite" if foe.threat == ELITE else "turns"]
        note(sim, row.id, _now(sim.state) + turns, foe)
        return [f"The character holds {foe.name}'s weapon."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent // 2 if turns_left(state, foe.own.get(row.id)) else percent

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (THROW,) if self._robbed(state, row) is not None else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return "you throw the weapon together with an attack" if move not in ("", "attack") else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        foe = self._robbed(state, row)
        whose = foe.name if foe is not None else "the foe"
        return [f"If your attack hits, it does 1 more hit. {whose} has its weapon back, hit or miss."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        foe = self._robbed(sim.state, row)
        if choice != THROW or foe is None:
            return []
        note(sim, row.id, None, foe)
        mark(sim, f"{row.id}_thrown")
        return [f"The character throws {foe.name}'s weapon."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if marked(state, f"{row.id}_thrown") else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"you hold its weapon": left} if left else {}

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        foe = self._robbed(state, row)
        return [f"{row.name}: you can throw {foe.name}'s weapon with an attack"] if foe is not None else []


class BreakGuard(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        if not foe.hp or not blow.seen.guarding or not set_next(sim, foe, STRIKE, row.name):
            return []
        return [f"{foe.name} was getting ready for a heavy attack, and now it can't."]


class MagnetPull(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Added to a shell that is up already, whichever skill's, and never past this one's most."""
        whole, up = sim.state.max_hp, fight_of(sim.state).shell
        gain = share_of(whole, row.params["guarded" if blow.seen.guarding else "percent"])
        had = up.hp if up is not None else 0
        to = min(share_of(whole, row.params["to"]), had + gain)
        if to <= had:
            return []
        if up is None:
            most = share_of(whole, row.params["to"])
            up = Shell(effect=f"own_mf7_{row.id}", name=row.name, hp=to, max=most, felled=_down(sim.state))
        else:
            up = up.model_copy(update={"hp": to, "max": max(up.max, to)})
        said = f"{row.name}: the shell has {to} HP"
        sim.emit("shell_changed", {"shell": up.model_dump(), "tag": said})
        return [f"{said}."]


def _down(state: GameState) -> int:
    """The foes that have fallen so far, as a shell counts them (`effects.tend_shell`)."""
    return sum(not f.hp and not f.settled for f in fight_of(state).foes)


# Growth -----------------------------------------------------------------------------------------------------

STAY, RUN = "stay", "run"


class ThornSpray(Mine):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = fight_of(sim.state).others(blow.foe.id, sim.also)[: row.params["foes"]]
        for foe in others:
            if not guarding(sim.rules.data, foe):
                lose(sim, foe, 1, row.name)
        stuck = [f for f in (blow.foe, *others) if f.hp]
        for foe in stuck:
            note(sim, row.id, 1, foe)
        return [f"Thorns stay in {' and '.join(f.name for f in stuck)}."] if stuck else []

    def _thorned(self, state: GameState, row: OwnThing) -> list[Foe]:
        return [f for f in fight_of(state).standing if f.own.get(row.id)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words = super().after_hit(sim, row, blow)
        if blow.skill is None or self.is_mine(blow.skill, row) or not blow.feeds(row):
            return words
        stuck = self._thorned(sim.state, row)
        for foe in stuck:
            note(sim, row.id, None, foe)
            lose(sim, foe, row.params["hits"], "the thorns")
        return [*words, "The thorns sprout."] if stuck else words

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """A foe that was stopped a short while ago keeps its thorns for later."""
        if act.kind == "attack" or act.skill is None or row.affinity not in act.skill.affinities:
            return []
        held = [f for f in self._thorned(sim.state, row) if stop(sim, f)]
        for foe in held:
            note(sim, row.id, None, foe)
            note(sim, f"{row.id}_held", _now(sim.state), foe)
        return [f"The thorns sprout and hold {f.name}: it can't attack this turn." for f in held]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(f"{row.id}_held") == _now(state) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"thorns in it": 1} if foe.own.get(row.id) else {}


class Barkskin(_OnFight):
    """What is kept is how many layers there are."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, max(1, self.up(sim.state, row)))
        return []

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return min(row.params["most"], row.params["step"] * self.up(state, row))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        layers, most = self.up(sim.state, row), row.params["most"] // row.params["step"]
        if layers:
            note(sim, row.id, 1 if turn.damage else min(most, layers + 1))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        layers = self.up(state, row)
        return [f"{row.name}: {layers} layer{'s' * (layers > 1)} of bark"] if layers else []


class ThornbarkGuard(NextHit):
    key = "thornbark_sharp"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, f"{row.id}_up")
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, f"{row.id}_up") and not turn.hitters:
            note(sim, self.key, 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        sharp = fight_of(state).own.get(self.key)
        return [f"{row.name}: your next attack that hits does 1 more hit"] if sharp else []


class ThroughTheThicket(Joined):
    """With a try to run it is asked only if that failed, and works all the same."""

    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (STAY, RUN)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == STAY:
            return ["You stay in the fight, with no roll."]
        return ["You also try to run away. If you don't get away, no foe attacks you this turn all the same."]

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return RUNS if choice == RUN else STAYS

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        if not on_ground(sim.state, OVERGROWN):
            # As a trick's ground, it holds an elite only once: with more, 99 in 100 beat one (D-251).
            up = Ground(id=OVERGROWN, since=_now(sim.state), trick=True)
            said = f"{row.name}: the ground is {OVERGROWN}"
            sim.emit("ground_changed", {"ground": up.model_dump(), "tag": said})
        return ["Plants close between the character and the foes."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """What it says has the fight ask again who attacks."""
        if not marked(sim.state, row.id):
            return []
        for foe in fight_of(sim.state).standing:
            stop(sim, foe)  # So that no other rule stops it again too soon.
        return ["No foe gets through this turn."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if marked(state, row.id) else percent


class BarkShell(Mine):
    def _up(self, state: GameState, row: OwnThing) -> Shell | None:
        up = state.fight.shell if state.fight is not None else None
        mine = (f"own_mf7_{row.id}", f"own_{row.id}")  # The second in a fight saved before MF16.S7b.
        return up if up is not None and up.effect in mine else None

    def ready(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row) and self._up(state, row) is not None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        up, most = self._up(sim.state, row), share_of(sim.state.max_hp, row.params["percent"])
        if up is not None:
            sim.emit("shell_changed", {"shell": None, "tag": f"The {up.name} shell is gone"})
            healed = mend(sim, up.hp, row.name, skill=True)
            return [f"The character takes the bark back in and heals {healed} HP."]
        if (other := fight_of(sim.state).shell) is not None:
            sim.emit("shell_changed", {"shell": None, "tag": f"The {other.name} shell is gone"})
        back = {"regrow": row.params["regrow"]}
        effect, felled = f"own_mf7_{row.id}", _down(sim.state)
        up = Shell(effect=effect, name=row.name, hp=most, max=most, params=back, felled=felled)
        said = f"{row.name}: the shell has {most} HP"
        sim.emit("shell_changed", {"shell": up.model_dump(), "tag": said})
        return [f"{said}."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = self._up(state, row)
        return [f"{row.name}: use it again to heal up to {up.hp} HP"] if up is not None else []


# Beast ------------------------------------------------------------------------------------------------------

BITE = "bite"
CLAWS, JAWS, LEGS, NOSE = PARTS = ("claws", "jaws", "legs", "nose")


class ViperSpit(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.foe.hp:
            note(sim, row.id, 1, blow.foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            if foe.hp and foe.own.get(row.id):
                lengthen(sim, foe, POISONED, row.params["longer"], row.params["most"], row.name)


class ThickHide(_OnFight):
    def weak(self, state: GameState, row: OwnThing) -> int:
        return row.params["weak"] if self.up(state, row) else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        hurt = turn.damage and not turn.guarded and any(f.intent == HEAVY for f in turn.hitters)
        if self.up(sim.state, row) and hurt:
            note(sim, row.id, None, tag=f"{row.name}: a heavy attack splits the hide")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: weak attacks do nothing"] if self.up(state, row) else []


class RunningWolf(Joined):
    may_leave_out = True

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return naming(BITE, fight_of(state).reachable)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"You bite {f.name} on your way out." for f in named(state, choice, BITE)]

    def goes(self, state: GameState, data: GameData, row: OwnThing, choice: str | None) -> str:
        return OUT

    def on_the_way_out(self, sim: Simulation, row: OwnThing) -> list[str]:
        """An elite is never brought down by it."""
        up = named(sim.state, sim.choice, BITE) or fight_of(sim.state).reachable
        if not up:
            return []
        foe, hit = up[0], foe_hp.hit(sim.state, sim.rules.data)
        had = foe.hp
        if foe.threat == ELITE:
            lose_hp(sim, foe, min(hit, foe.hp - 1), row.name)
        else:
            lose(sim, foe, row.params["hits"], row.name)
        left = f"loses {had - foe.hp} HP" if foe.hp else "is down"
        return [f"The character bites {foe.name} on the way out, which {left}."]


class BeastsMending(Mine):
    """What is kept is how many turns with wounds have not been licked yet."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        fresh = state.fight is None or fight_of(state).own.get(row.id)
        none = "no attack has cost you HP since you last used it in this fight"
        return none if self.is_mine(skill, row) and not fresh else None

    def mend_percent(self, state: GameState, row: OwnThing, percent: int) -> int:
        """What it gains with tiers and levels, over a Common heal's size, stays."""
        more = max(0, percent - row.params["instead"])
        return more + row.params["heal"] * fight_of(state).own.get(row.id, 0)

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
            note(sim, row.id, None)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.damage:
            turns = fight_of(sim.state).own.get(row.id, 0) + 1
            note(sim, row.id, min(row.params["most"], turns))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        turns = fight_of(state).own.get(row.id, 0)
        return [f"{row.name}: {turns_word(turns)} of wounds to heal"] if turns else []


class HalfChange(Mine):
    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(p for p in PARTS if f"{row.id}_{p}" not in fight_of(state).own)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        done = self.is_mine(skill, row) and state.fight is not None
        done = done and not self.options(state, data, row, skill)
        return "each part of you has changed once in this fight" if done else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            CLAWS: "the foe loses 1 more hit",
            JAWS: f"the foe can't block for {row.params['held']} turns, this one included",
            LEGS: "the other foes' attacks this turn do half damage",
            NOSE: f"you see the next {row.params['moves']} moves of every foe",
        }
        return [f"On a Triumph or a Success, {does[choice]}."] if choice in does else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """A part is used up hit or miss."""
        if self.is_mine(act.skill, row) and act.choice in PARTS:
            note(sim, f"{row.id}_{act.choice}", 1)
        return []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        from pantheon.engine import combat  # It is built on this package.

        foe, part, p = blow.foe, sim.choice, row.params
        if part == CLAWS and blow.hits and foe.hp:
            lose(sim, foe, p["hits"], "the claws")
        elif part == JAWS and foe.hp:
            return [_put(sim, row, foe, SUNDERED, p["held"])]
        elif part == LEGS:
            mark(sim, row.id)
            return ["The character leaps clear of the other foes."]
        elif part == NOSE:
            up = fight_of(sim.state).reachable
            return [w for f in up for w in combat.show_moves(sim, f, p["moves"], row.name)]
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * row.params["part"] // 100 if marked(state, row.id) else percent


class BloodScent(Mine):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def ready(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> bool:
        return self.is_mine(skill, row) and marked(state, f"{row.id}_ready")

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None or check.move != "attack" or not marked(state, row.id):
            return 0
        hurt = any(f.id == check.target and f.hp < f.max_hp for f in state.fight.standing)
        return row.params["bonus"] if hurt else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, row.id) and turn.found.fell:
            note(sim, f"{row.id}_ready", _now(sim.state) + 1)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if marked(state, f"{row.id}_ready"):
            return [f"{row.name}: you can use it again this turn"]
        return [f"{row.name}: surer attacks on a foe that has lost HP"] * marked(state, row.id)


class HuntTheWounded(Mine):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return int(self.is_mine(skill, row))

    def brought_down(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        others = fight_of(sim.state).others(foe.id, sim.also)
        if not others:
            return []
        chosen = others[0] if others[0].id in sim.also else min(others, key=lambda f: f.hp)
        return [_put(sim, row, chosen, BLEEDING, row.params["exchanges"])]


RULES: dict[str, Joined] = {
    "granite_hide": GraniteHide(),
    "rooted": Anchored(),
    "x_warden_bulwark": Bulwark(),
    "y_pebble_shot": PebbleShot(),
    "y_sure_footing": SureFooting(),
    "heavy_feet": StoneFeet(),
    "start_a_rockslide": Rockslide(),
    "tempered_edge": TemperedEdge(),
    "iron_skin": IronSkin(),
    "iron_hail": IronHail(),
    "y_rust": Rust(),
    "ironhand_wrench": IronhandWrench(),
    "shear_the_rivets": BreakGuard(),
    "drag_by_the_mail": MagnetPull(),
    "thorn_spray": ThornSpray(),
    "barkskin": Barkskin(),
    "thornbark_guard": ThornbarkGuard(),
    "through_the_thicket": ThroughTheThicket(),
    "new_bark": BarkShell(),
    "viper_spit": ViperSpit(),
    "thick_hide": ThickHide(),
    "running_wolf": RunningWolf(),
    "lick_the_wound": BeastsMending(),
    "x_skinchanger_half_change": HalfChange(),
    "blood_scent": BloodScent(),
    "run_it_down": HuntTheWounded(),
}
