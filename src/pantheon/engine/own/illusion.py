"""Illusion (MF15.S6, D-247; docs/specs/affinity-illusion.md). Its rows are in
`world/data/affinities/illusion.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own (D-251;
docs/specs/varied-skills/s5.md). A foe that can't see is not fooled by a double or by a false attack. What
lasts is kept as the last exchange it works in, the one now played too. A foe that an illusion makes hit
another one costs it the HP at the turn's end (`end`), where what falls is counted.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.own.joined import Mine
from pantheon.engine.own.parts import (
    Blow,
    Path,
    Turn,
    chosen,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    may_stop,
    met,
    move_stock,
    note,
    running,
    stop,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import astray, gives_in, misses, set_next
from pantheon.engine.own.space import put_far
from pantheon.engine.state import FAR, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

ILLUSION, DOUBLES, REAL = "illusion", "doubles", "real_or_false"
BLINDED, BLOCKS, HEAVY, STRIKE = "blinded", "guard", "heavy", "strike"
KNOWS = "knows_you"  # On a foe: it saw which one is real.
MADE = "doubles_made"  # The turn they were made in: they stand from its end.
FOOLED = "fooled"  # On a foe: how many false attacks it has fallen for.
WAITS = "false_blade"  # On a foe: the turn it blocks in for this skill.
BACK, TOWARD = "back", "toward you"  # What False Pit asks.
JUMPED, NEAR = "false_pit_back", "false_pit_near"  # On a foe: the turn it is away in; the one it is open in.
SEES = "sees_you"  # On a foe: it sees through the shimmer.
RISES = "play_dead"  # The next hit does more.
DUCKS, FACE, CROWD = "false_arrows", "wrong_face", "false_crowd"
UNREAL, WOUND, BENT, BURNS = "nothing_is_real", "false_wound", "bend_the_light", "false_fire"
ELSEWHERE = "hits_another"  # On a foe: the turn its attack hits another foe in.
BURSTING = "bursting_double"  # The turn from which doubles burst (`joined_new.BurstingDouble`).
BURST_ON = "burst_a_double"  # On a foe: the turn it struck such a double in.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _row(data: GameData, path_id: str) -> OwnThing:
    return next(t for t in data.own_things if t.id == path_id)


def _blind(foe: Foe) -> bool:
    return foe.conditions.get(BLINDED, 0) > 0


def _others(state: GameState, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(state).reachable if f.id != foe.id]


# Which One Is You -------------------------------------------------------------------------------------------


def doubles_up(state: GameState) -> int:
    return fight_of(state).counts.get("double", 0)


def stand_up(sim: Simulation, n: int | None = None) -> None:
    """Every double stands again, or `n` of them, and nobody knows any more which one is the character."""
    row = _row(sim.rules.data, DOUBLES)
    move_stock(sim, row, sim.rules.data.counts[str(row.stock)].max if n is None else n)
    for foe in fight_of(sim.state).foes:
        note(sim, KNOWS, None, foe)


def _make(sim: Simulation) -> list[str]:
    """They step out once this turn's attacks are over, so that these meet the block alone."""
    mark(sim, MADE)
    return ["Doubles of the character take shape."]


class WhichOneIsYou(Path):
    """Doubles that foes strike at, until a hit shows which one is real."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return (
            "a double still stands beside you" if skill.id == "make_doubles" and doubles_up(state) else None
        )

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
        return _make(sim) if doing(acts, "doubles") is not None else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, MADE) and not doubles_up(sim.state):  # While one stands, no others come.
            stand_up(sim)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        together, held = doing(acts, "together"), doubles_up(state)
        if together is None or not held:
            return []
        return [Spend(together.effect.name, str(row.stock), held, held)]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp or not doubles_up(sim.state) or blow.foe.own.get(KNOWS):
            return []
        note(sim, KNOWS, 1, blow.foe)
        return [f"{blow.foe.name} has seen which one is the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        held = doubles_up(sim.state)
        if foe.own.get(KNOWS):
            note(sim, KNOWS, None, foe)
            return None
        if not held or _blind(foe) or sim.rng.roll("world", held + 1) == 1:
            return None
        move_stock(sim, row, held - 1)
        if fight_of(sim.state).own.get(BURSTING):
            note(sim, BURST_ON, _now(sim.state), foe)
        if met(sim.state, sim.rules.data, ILLUSION):
            _fool(sim, foe)
        return astray(sim, foe, f"{foe.name} strikes a double, and it is gone")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"knows which one is you": 1} if foe.own.get(KNOWS) and doubles_up(state) else {}


# Real or False ----------------------------------------------------------------------------------------------


def _fool(sim: Simulation, foe: Foe) -> None:
    most = _row(sim.rules.data, REAL).params["most"]
    note(sim, FOOLED, min(most, foe.own.get(FOOLED, 0) + 1), foe)


class RealOrFalse(Path):
    """Attacks that aren't there, so that the real one lands harder."""

    def skill_not_on(
        self, state: GameState, data: GameData, row: OwnThing, skill: Skill, foe: Foe
    ) -> str | None:
        if _blind(foe):
            return f"{foe.name} can't see, so a false attack doesn't fool it"
        if foe.own.get(FOOLED, 0) >= row.params["most"]:
            return f"{foe.name} has been fooled {row.params['most']} times: hit it for real first"
        return None

    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "attack" and skill is not None and skill.lower() in row.skills

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        fooled = foe.own.get(FOOLED, 0)
        if not fooled:
            return []
        return [Spend(row.name, "", 0, row.params["second" if fooled >= row.params["most"] else "first"])]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        false = doing(blow.acts, "fools")
        if false is None:
            if blow.hits:
                note(sim, FOOLED, None, blow.foe)
            return []
        fooled = [blow.foe, *(_others(sim.state, blow.foe) if false.params.get("all") else ())]
        for foe in fooled:
            if not _blind(foe):
                _fool(sim, foe)
        return [f"{blow.foe.name} wastes its turn on an attack that isn't there."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"fooled": foe.own[FOOLED]} if foe.own.get(FOOLED) else {}


# Skills with a rule of their own ----------------------------------------------------------------------------


class _Lasts(Mine):
    """A block whose rule works for some turns, this one too. The last one is kept under its id."""

    said = ""

    def left(self, state: GameState, row: OwnThing) -> int:
        return turns_left(state, fight_of(state).own.get(row.id))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"] - 1)
        return [self.said]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state, row)
        return [f"{row.name}: {turns_word(left)}"] if left else []


class _Elsewhere(Mine):
    """An attack that misses the character and hits another foe, for its own size."""

    def sends(self, sim: Simulation, row: OwnThing, foe: Foe) -> bool:
        """Note that this attack hits another foe, if there is one."""
        if self.other(sim.state, foe) is None:
            return False
        note(sim, f"{ELSEWHERE}_{row.id}", _now(sim.state), foe)
        return True

    def other(self, state: GameState, foe: Foe) -> Foe | None:
        """The one it hits: here the first other foe."""
        return next(iter(_others(state, foe)), None)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).foes:
            if foe.own.get(f"{ELSEWHERE}_{row.id}") != _now(sim.state):
                continue
            if (other := self.other(sim.state, foe)) is not None:
                lose(sim, other, row.params["hits"], f"{foe.name}'s own attack", foe.hit_hp)


class FalseBlade(Mine):
    """The foe guards against a second blade that isn't there, and so not against the real one. It isn't
    fooled again in the turn it does so."""

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return foe.own.get(WAITS) == _now(state)

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp or blow.foe.own.get(WAITS) == _now(sim.state):
            return []
        if not set_next(sim, blow.foe, BLOCKS, row.name):
            return []
        note(sim, WAITS, _now(sim.state) + 1, blow.foe)
        return [f"{blow.foe.name} raises its guard against a second blade that isn't there."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"blocks a false blade": 1} if turns_left(state, foe.own.get(WAITS)) else {}


class FalsePit(Mine):
    """It jumps back, where nobody reaches anybody for a turn, or toward the character with its guard open."""

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        away = foe.hits_left > 1 and _others(state, foe) and may_stop(state, data, foe)
        return (BACK, TOWARD) if away else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, following = blow.foe, _now(sim.state) + 1
        if not foe.hp:
            return []
        if chosen(sim.state, row.id) == BACK:
            words = put_far(sim, foe, row.params["turns"])
            note(sim, JUMPED, following, foe)
            return words
        note(sim, NEAR, following, foe)
        return [f"{foe.name} jumps toward the character, its guard open."]

    def _open(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(NEAR) == _now(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._open(state, foe) else []

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._open(state, foe)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["cut"]) // 100 if self._open(state, foe) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """It comes back by itself, whether a path that counts such turns runs or not."""
        for foe in fight_of(sim.state).standing:
            if foe.far and foe.own.get(JUMPED) == _now(sim.state):
                note(sim, FAR, None, foe, tag=f"{foe.name} is near again")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        away = foe.far and turns_left(state, foe.own.get(JUMPED))
        return {"out of reach": 1} if away else {"guard open": 1} if self._open(state, foe) else {}


class Shimmer(_Lasts):
    """A blur, for each foe until the character hits it. It hides nobody who stands among doubles."""

    said = "The character's outline blurs."

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        for foe in fight_of(sim.state).foes:
            note(sim, SEES, None, foe)
        return super().cast(sim, row, acts, target)

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.foe.hp and self.left(sim.state, row):
            note(sim, SEES, 1, blow.foe)
        return []

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self.left(sim.state, row) or foe.own.get(SEES) or doubles_up(sim.state):
            return None
        return misses(sim, foe, row.params["one_in"], "the blur")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"sees you clearly": 1} if foe.own.get(SEES) and self.left(state, row) else {}


class PlayDead(Mine):
    """No attack lands this turn (its slip), and nobody expects the next hit."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, RISES, 1)
        return ["The character lies as if dead."]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(RISES) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, RISES, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: your next hit does more"] if fight_of(state).own.get(RISES) else []


class FalseArrows(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim.state, blow.foe)
        for foe in others:
            note(sim, DUCKS, _now(sim.state), foe)
        return ["The others duck from arrows that aren't there."] if others else []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        ducks = foe.own.get(DUCKS) == _now(state)
        return percent * (100 - row.params["cut"]) // 100 if ducks else percent


class WrongFace(_Elsewhere):
    """Every other foe attacks the one that looks like the character."""

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        if any(f.intent != BLOCKS for f in _others(state, foe)):
            return None
        return "no other foe is about to attack you"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, FACE, _now(sim.state), blow.foe)
        return [f"{blow.foe.name} looks just like the character."]

    def other(self, state: GameState, foe: Foe) -> Foe | None:
        return next((f for f in fight_of(state).standing if f.own.get(FACE) == _now(state)), None)

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        faced = self.other(sim.state, foe)
        if faced is None or faced is foe or not self.sends(sim, row, foe):
            return None
        return astray(sim, foe, f"{foe.name} attacks {faced.name} instead")


class FalseCrowd(Mine):
    """Who is nearly down runs; the rest dare no heavy attack for some turns after this one."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, CROWD, _now(sim.state) + row.params["turns"])
        near = [f for f in fight_of(sim.state).reachable if f.hits_left <= row.params["left"]]
        ran = [f.name for f in near if gives_in(sim, f)]
        return ["A dozen fighters seem to run to the character's side.", *(f"{n} runs away." for n in ran)]

    def means(self, state: GameState, row: OwnThing, foe: Foe, intent: str) -> str:
        coming = turns_left(state, fight_of(state).own.get(CROWD)) > 1
        return STRIKE if coming and intent == HEAVY else intent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(CROWD))
        return [f"{row.name}: no heavy attacks, {turns_word(left)}"] if left else []


class NothingIsReal(_Lasts, _Elsewhere):
    said = "Nothing around the character looks like what it is."

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self.left(sim.state, row):
            return None
        said = misses(sim, foe, row.params["one_in"], "in a world that isn't there")
        if said is not None:
            self.sends(sim, row, foe)
        return said


# Joined skills ----------------------------------------------------------------------------------------------


class SeeAndBelieve(Mine):
    """A wound that isn't there, for the turns after this one."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp:
            return []
        note(sim, WOUND, _now(sim.state) + row.params["turns"], blow.foe)
        return [f"{blow.foe.name} sees a wound that isn't there."]

    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return min(row.params["turns"], turns_left(state, foe.own.get(WOUND)))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in list(fight_of(sim.state).standing):
            if 0 < turns_left(sim.state, foe.own.get(WOUND)) <= row.params["turns"]:
                lose(sim, foe, row.params["hits"], row.name)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"false wound": left} if left else {}


class HideAmongDoubles(Mine):
    """No attack lands (its slip), and Shadow's own path hides the character. The doubles need theirs."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        return _make(sim) if DOUBLES in running(sim.state, sim.rules.data) else []


class BendTheLight(_Elsewhere):
    """The first attack of the turn goes to another foe, or nowhere."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, BENT)
        return ["The light bends around the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not marked(sim.state, BENT):
            return None
        note(sim, BENT, None)
        other = self.other(sim.state, foe)
        if other is None or not self.sends(sim, row, foe):
            return astray(sim, foe, f"{foe.name} strikes beside the character")
        return astray(sim, foe, f"{foe.name} strikes beside the character and hits {other.name}")


class FalseFire(Mine):
    """The one it hits burns; the others see fire where there is none."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        coming = [f for f in _others(sim.state, blow.foe) if f.intent != BLOCKS]
        backs = [f for f in coming if stop(sim, f)]
        for foe in backs:
            note(sim, BURNS, _now(sim.state), foe)
        return [f"{f.name} backs away from fire that isn't there." for f in backs]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(BURNS) == _now(state) else percent


RULES: dict[str, Path] = {DOUBLES: WhichOneIsYou(), REAL: RealOrFalse()}
SKILLS: dict[str, Path] = {
    WAITS: FalseBlade(),
    "false_pit": FalsePit(),
    "shimmer": Shimmer(),
    RISES: PlayDead(),
    DUCKS: FalseArrows(),
    FACE: WrongFace(),
    CROWD: FalseCrowd(),
    UNREAL: NothingIsReal(),
    "see_and_believe": SeeAndBelieve(),
    "hide_among_doubles": HideAmongDoubles(),
    BENT: BendTheLight(),
    BURNS: FalseFire(),
}
