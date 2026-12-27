"""The rarer skills of Blood, Mind, Song, Shadow, Binding, Space and Spirit that were copies, and the two
molten ones (MF16.S13b, D-251; docs/specs/varied-skills/s13.md). Their numbers are in
`world/data/adapted/mf16_s13.yaml`.

Spans are kept as in `adapted_s7.py`: a key holds the last exchange it covers. A foe that a rule here keeps
from attacking is noted as stopped (`stop_until`, `stop`), so no rule can stop it again too soon. An attack
that misses the character is no stop."""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD, apply_condition
from pantheon.engine.own.adapted_s7 import HEAVY, Lasting
from pantheon.engine.own.binding import PULLED
from pantheon.engine.own.joined import BLEEDING, CONFUSED, SUNDERED, Joined, Mine
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    can_stop,
    chosen,
    doing,
    fight_of,
    lose,
    mark,
    marked,
    note,
    put,
    stop,
    turns_left,
)
from pantheon.engine.own.shared import naming, stop_until
from pantheon.engine.state import AWAY, Foe, GameState, Tie
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

ALWAYS = 99  # Turns that stand for the rest of the fight.
BURNING, DISARMED, PRONE = "burning", "disarmed", "prone"
ELITE = "elite"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _others(sim: Simulation, foe: Foe) -> list[Foe]:
    """The other foes within reach, those that the player named first (D-240)."""
    return fight_of(sim.state).others(foe.id, sim.also)


def _off(sim: Simulation, foe: Foe, condition: str) -> None:
    if foe.conditions.get(condition):
        sim.emit("condition_ended", {"foe": foe.id, "name": foe.name, "condition": condition})


def _put(sim: Simulation, row: OwnThing, foe: Foe, condition: str, turns: int) -> str:
    return put(sim, foe, condition, turns, f"{row.name}: {condition} ({turns})")


def _too_soon(foe: Foe) -> str:
    return f"{foe.name} can't be stopped again so soon."


# Blood ------------------------------------------------------------------------------------------------------

WIDE, DEEP = "tear it wide", "cut it deep"


class TearTheWound(Mine):
    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return (WIDE, DEEP)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not self.is_mine(skill, row) or chosen(state, row.id) == DEEP:
            return []
        return [Spend(row.name, "", 0, row.params["open" if foe.conditions.get(BLEEDING) else "wide"])]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        if chosen(sim.state, row.id) == DEEP:
            return [_put(sim, row, blow.foe, BLEEDING, row.params["deep"])]
        _off(sim, blow.foe, BLEEDING)
        return []


# Mind -------------------------------------------------------------------------------------------------------

SIDESTEP, IMAGE = "sidestep", "send an image"


class SidestepFate(Joined):
    """What is kept is the steps left, and the exchange they were seen in: they are for later ones."""

    SEEN = "sidestep_seen"

    def _left(self, state: GameState, row: OwnThing) -> int:
        return fight_of(state).own.get(row.id, 0)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        left = skill.id == row.id and self._left(state, row)
        return f"{row.name}: you still have a sidestep to use" if left else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["steps"])
        mark(sim, self.SEEN)
        return []

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (SIDESTEP,) if self._left(state, row) and not marked(state, self.SEEN) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["No attack reaches you this turn."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != SIDESTEP:
            return []
        note(sim, row.id, self._left(sim.state, row) - 1 or None)
        mark(sim, SIDESTEP)
        return ["The character is not where fate had put them."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, SIDESTEP) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: {left} sidestep{'s' if left > 1 else ''} left"] if left else []


class IllPortent(Joined):
    """On the foe: the turn that was named, how far off it was, and the same turn if it can't attack then."""

    DAY, WAIT, STILL = "omen", "omen_wait", "omen_still"
    WAITS = ("next turn", "in 2 turns", "in 3 turns")

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return self.WAITS

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        foe, wait = blow.foe, self.WAITS.index(chosen(sim.state, row.id) or self.WAITS[0]) + 1
        day = _now(sim.state) + wait
        note(sim, self.DAY, day, foe)
        note(sim, self.WAIT, wait, foe)
        if not stop_until(sim, foe, self.STILL, day):
            return [f"{foe.name} knows which turn to fear, but has too much fight in it now to stand still."]
        return [f"{foe.name} knows which turn to fear."]

    def _today(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(self.DAY) == _now(state)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(self.STILL) == _now(state) else percent

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        more = foe.own.get(self.WAIT, 0) if self._today(state, foe) else 0
        return [Spend(row.name, "", 0, more)] if more else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(self.DAY))
        return {"fears a turn, turns to its end": left} if left else {}


class MirrorImages(Joined):
    SENT = "image_sent"

    def _left(self, state: GameState, row: OwnThing) -> int:
        return fight_of(state).own.get(row.id, 0)

    def _one_less(self, sim: Simulation, row: OwnThing) -> None:
        note(sim, row.id, self._left(sim.state, row) - 1 or None)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        left = skill.id == row.id and self._left(state, row)
        return f"{row.name}: an image is still beside you" if left else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, row.params["images"])
        return ["Images of the character stand beside them."]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (IMAGE,) if self._left(state, row) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        return None if move == "attack" else "an image goes only with an attack"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["An image goes with your attack and is gone: a block doesn't stop that attack."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != IMAGE:
            return []
        self._one_less(sim, row)
        mark(sim, self.SENT)
        return ["An image attacks first."]

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return marked(state, self.SENT)

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        """An image takes the attack. A heavy one takes them all with it."""
        left = self._left(sim.state, row)
        if not left:
            return None
        if foe.intent == HEAVY and left > 1:
            note(sim, row.id, None)
            return f"{foe.name}'s heavy attack goes through the images, and they are gone."
        self._one_less(sim, row)
        return f"{foe.name} attacks an image, and it is gone."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state, row)
        return [f"{row.name}: {left} beside you"] if left else []


# Song -------------------------------------------------------------------------------------------------------

SONG = "song"


class StillingDirge(Joined):
    """On the foe: the last exchange it is stilled in, and the one it began in. The dirge is a song too, so it
    reaches into the next turn by itself."""

    BEGUN = "dirge_begun"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        if not stop_until(sim, blow.foe, row.id, _now(sim.state)):
            return [_too_soon(blow.foe)]
        note(sim, self.BEGUN, _now(sim.state), blow.foe)
        return [f"{blow.foe.name} forgets to move while the singing goes on."]

    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._left(state, row, foe) else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        songs = {s.id for s in sim.rules.data.skills_on(True) if SONG in s.affinities}
        if songs.isdisjoint(turn.found.used):
            return
        after = _now(sim.state) + 1
        for foe in [f for f in fight_of(sim.state).standing if self._left(sim.state, row, f)]:
            if after < foe.own[self.BEGUN] + row.params["elite" if foe.threat == ELITE else "turns"]:
                note(sim, row.id, after, foe)
                note(sim, "stopped", after, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"stilled by your song": left} if left else {}


class Discord(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        others = _others(sim, blow.foe)
        if blow.felled:
            return []
        if not others:
            return [_put(sim, row, blow.foe, CONFUSED, row.params["alone"])]
        pair = (blow.foe, others[0])
        for foe in pair:
            if not can_stop(sim, foe):
                return [_too_soon(foe)]
        for foe in fight_of(sim.state).foes:
            note(sim, row.id, _now(sim.state) + row.params["turns"] - 1 if foe in pair else None, foe)
        return [f"{pair[0].name} and {pair[1].name} get in each other's way."]

    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def dodges(self, sim: Simulation, row: OwnThing, coming: list[Foe]) -> list[Foe]:
        from pantheon.engine import combat  # It is built on this package.

        pair = [f for f in coming if self._left(sim.state, row, f)]
        if len(pair) < 2:
            return []
        weaker = min(reversed(pair), key=lambda f: combat.blow_percent(sim.state, sim.rules.data, f))
        note(sim, "stopped", _now(sim.state), weaker)
        return [weaker]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"in another foe's way": left} if left else {}


# Shadow -----------------------------------------------------------------------------------------------------

OPEN = "open the cut"


class ShadowSnare(Mine):
    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] - 1 if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words, last = [], _now(sim.state) + row.params["turns"] - 1
        for foe in [blow.foe, *_others(sim, blow.foe)][: row.params["foes"]]:
            held = stop_until(sim, foe, row.id, last)
            words.append(f"{foe.name}'s shadow holds it where it stands." if held else _too_soon(foe))
        return words

    def _left(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        return turns_left(state, foe.own.get(row.id))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._left(state, row, foe) else percent

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._left(state, row, foe) > 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        held = self._left(state, row, foe) and not self.is_mine(skill, row)
        return [Spend(row.name, "", 0, row.params["hits"])] if held else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss. What the snare held until now counts as stopped until now."""
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if act.kind != "attack" or self.is_mine(act.skill, row) or foe is None:
            return []
        if not self._left(sim.state, row, foe):
            return []
        note(sim, row.id, None, foe)
        note(sim, "stopped", _now(sim.state), foe)
        return [f"{foe.name} is free of its shadow."]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._left(state, row, foe)
        return {"held by its own shadow": left} if left else {}


class CleanCut(Joined):
    """On the foe: the last exchange in which the cut can open. It can't in the one it is made in."""

    MADE = "clean_cut_made"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, row.id, _now(sim.state) + row.params["turns"], blow.foe)
        note(sim, self.MADE, _now(sim.state), blow.foe)
        return [f"{blow.foe.name} hasn't noticed the cut."]

    def _cut(self, state: GameState, row: OwnThing) -> list[Foe]:
        up = [f for f in fight_of(state).reachable if turns_left(state, f.own.get(row.id))]
        return [f for f in up if f.own.get(self.MADE) != _now(state)]

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (OPEN,) if self._cut(state, row) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        cut = " and ".join(f.name for f in self._cut(state, row))
        return [f"Right after your move, the cut in {cut} opens."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice == OPEN:
            mark(sim, OPEN)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """After the move: a foe that fell to the cut before it could not be its target."""
        cut = self._cut(sim.state, row) if marked(sim.state, OPEN) and act.last else []
        for foe in cut:
            note(sim, row.id, None, foe)
            lose(sim, foe, row.params["hits"], row.name)
        return [f"The cut in {foe.name} opens." for foe in cut]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(row.id))
        return {"your cut, not open yet": left} if left else {}


# Binding ----------------------------------------------------------------------------------------------------

FALLS = "falls"  # What the tie of Tie Them All passes on (`Tie.shares`).


class WitchsKnot(Joined):
    """On the foe: 1, and 1 more for each attack it has made since; and the last turn it is shut."""

    SHUT = "knot_shut"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for foe in fight_of(sim.state).standing:
            note(sim, row.id, 1 if foe is blow.foe else None, foe)
        return [f"The knot sits loose on {blow.foe.name}, and every pull tightens it."] if blow.foe.hp else []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if turns_left(state, foe.own.get(self.SHUT)):
            return 0
        return percent * (100 - row.params["less"] * foe.own.get(row.id, 0)) // 100

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """A knot that can't shut yet, as the foe was stopped a short while ago, stays as tight as it is."""
        for foe in [f for f in turn.hitters if f.own.get(row.id)]:
            pulls = foe.own[row.id]
            if pulls < row.params["pulls"]:
                note(sim, row.id, pulls + 1, foe)
            elif stop_until(sim, foe, self.SHUT, _now(sim.state) + row.params["shut"]):
                note(sim, row.id, None, foe)

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        pulls, shut = foe.own.get(row.id, 0), turns_left(state, foe.own.get(self.SHUT))
        loose = {"your knot, % less damage": row.params["less"] * pulls} if pulls else {}
        return loose | ({"tied up by your knot": shut} if shut else {})


class Reversal(Lasting):
    TURNED = "reversed"  # On a foe: the exchange in which it fails.

    def quick(self, row: OwnThing, skill: Skill) -> bool:
        return skill.id == row.id

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["The character's next attack that fails will fail for its foe."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        failed = act.kind == "attack" and act.outcome is Outcome.FAILURE
        if not failed or foe is None or not self.left(sim.state, row) or not stop(sim, foe):
            return []
        note(sim, row.id, None)
        note(sim, self.TURNED, _now(sim.state), foe)
        return [f"The failure is {foe.name}'s now."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(self.TURNED) == _now(state) else percent


class TrippingRope(Joined):
    """It trips whoever charges in the one turn it is needed in, and is gone after that."""

    TRIPPED = "tripped"

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        laid = skill.id == row.id and fight_of(state).own.get(row.id)
        return f"{row.name}: the rope is laid already" if laid else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, 1)
        return ["A rope lies ready for whoever charges in."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.intent != HEAVY or not fight_of(sim.state).own.get(row.id):
            return None
        mark(sim, self.TRIPPED)
        return f"{foe.name} charges into the rope and stumbles past."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, self.TRIPPED):
            note(sim, row.id, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        laid = fight_of(state).own.get(row.id)
        return [f"{row.name}: a heavy attack on you trips"] if laid else []


class TieThemAll(Mine):
    """A tie as the others are, so whatever asks for one finds it; what passes through it is a fall."""

    before = "knot"  # A fall that pulls tightens it.
    DOWN = "pulled_down"  # On a foe that fell: it has pulled at the rest.

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> int:
        return row.params["foes"] - 1 if self.is_mine(skill, row) else 0

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foes = [blow.foe, *_others(sim, blow.foe)][: row.params["foes"]]
        rule = doing(blow.acts, "rule")
        if len(foes) < 2 or rule is None:
            return []
        tie = Tie(effect=rule.effect.id, name=row.name, shares=FALLS, foes=[f.id for f in foes])
        names = " and ".join(f.name for f in foes)
        sim.emit("tie_changed", {"tie": tie.model_dump(), "tag": f"{row.name}: {names}"})
        return [f"{names} are tied: when one falls, it pulls at the rest."]

    def _fell(self, foe: Foe) -> bool:
        """Whether it was brought down, not talked down, and has not pulled yet."""
        return not foe.hp and not foe.settled and not foe.own.get(self.DOWN)

    def _pull(self, sim: Simulation, row: OwnThing) -> None:
        fight = fight_of(sim.state)
        if fight.tie is None or fight.tie.shares != FALLS:
            return
        tied = [f for f in fight.foes if f.id in fight.tie.foes]
        while fallen := next((f for f in tied if self._fell(f)), None):
            note(sim, self.DOWN, 1, fallen)
            for other in [f for f in tied if f.hp and not f.away]:
                lose(sim, other, row.params["hits"], f"{fallen.name}'s fall")
                mark(sim, PULLED)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        self._pull(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._pull(sim, row)  # One may have burned to the ground.
        return []


# Space ------------------------------------------------------------------------------------------------------

ONTO = "onto"


class PocketPrison(Joined):
    IN, UNDER = "pocketed", "under_the_pocket"

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        others = naming(ONTO, [f for f in fight_of(state).reachable if f is not foe])
        return others if len(others) > 1 else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, others = blow.foe, _others(sim, blow.foe)
        if not can_stop(sim, foe):
            return [_too_soon(foe)]
        said = apply_condition(sim, foe, AWAY, row.params["exchanges"]) or ""
        if not foe.away:
            return [said]
        at = (chosen(sim.state, row.id) or "").removeprefix(f"{ONTO} ")
        below = next((f for f in others if f.id == at), others[0] if others else None)
        note(sim, self.IN, 1, foe)
        if below is not None:
            note(sim, self.UNDER, 1, below)
        return [said]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        """The one that comes back is on the ground by itself, as whoever returns to the world is."""
        out = [f for f, c in found.ended if c == AWAY and f.own.get(self.IN)]
        if not out:
            return []
        below = [f for f in fight_of(sim.state).foes if f.own.get(self.UNDER)]
        for foe in [*out, *below]:
            note(sim, self.IN, None, foe)
            note(sim, self.UNDER, None, foe)
            if foe.hp and not foe.away:
                lose(sim, foe, row.params["hits"], row.name)
        turns = row.params["prone"]
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in below if f.hp]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"a foe will fall on it": 1} if foe.own.get(self.UNDER) else {}


class FoldedWall(Lasting):
    TURNED = "turned_back"  # On a foe: the exchange in which the fold turned it back.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        for foe in fight_of(sim.state).foes:
            note(sim, self.TURNED, None, foe)
        return ["The air folds in front of the character."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self.left(sim.state, row) or foe.own.get(self.TURNED):
            return None
        note(sim, self.TURNED, _now(sim.state), foe)
        return f"{foe.name} walks into the fold and comes out where it started, facing away."

    def _back(self, state: GameState, foe: Foe) -> bool:
        return foe.own.get(self.TURNED) == _now(state) - 1

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._back(state, foe)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._back(state, foe) else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"has its back to you": 1} if self._back(state, foe) else {}


class Ripple(Joined):
    """What is kept is the exchange it began in."""

    IN = 4  # Its chances are quarters: 2 of them, then 3, then all.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state))
        return ["The air around the character begins to ripple."]

    def _quarters(self, state: GameState, row: OwnThing) -> int:
        begun = fight_of(state).own.get(row.id)
        return min(self.IN, _now(state) - begun + 2) if begun is not None else 0

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        chances = self._quarters(sim.state, row)
        if not chances or (chances < self.IN and sim.rng.roll("world", self.IN) > chances):
            return None
        return f"{foe.name}'s attack passes through a ripple."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        begun = fight_of(sim.state).own.get(row.id)
        if begun is not None and (turn.damage or _now(sim.state) - begun >= row.params["turns"] - 1):
            note(sim, row.id, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        chances = self._quarters(state, row)
        often = "always" if chances == self.IN else f"{chances} times in {self.IN}"
        return [f"{row.name}: an attack on you misses {often}"] if chances else []


class StrikeFromBehind(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for foe in fight_of(sim.state).foes:
            note(sim, row.id, 1 if foe is blow.foe and foe.hp else None, foe)
        return [f"The character stays behind {blow.foe.name}."] if blow.foe.hp else []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * row.params["percent"] // 100 if foe.own.get(row.id) else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any move but an attack on that foe, hit or miss, ends it."""
        held = [f for f in fight_of(sim.state).foes if f.own.get(row.id)]
        lost = [f for f in held if act.kind != "attack" or act.target != f.id or not f.hp]
        for foe in lost:
            note(sim, row.id, None, foe)
        return [f"{f.name} turns round to face the character." for f in lost if f.hp]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"you stay behind it": 1} if foe.own.get(row.id) else {}


class MazeOfDoors(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        """Whoever comes back to the world is on the ground: that is the condition's own rule."""
        data, foes = sim.rules.data, fight_of(sim.state).reachable
        weakest = sorted(foes, key=lambda f: data.combat.shown_blow(f.intent, f.threat, f.tier))
        words = [_too_soon(f) for f in weakest if not can_stop(sim, f)]
        for n, foe in enumerate([f for f in weakest if can_stop(sim, f)], start=1):
            words.append(apply_condition(sim, foe, AWAY, min(n, row.params["turns"])) or "")
        return words


# Spirit -----------------------------------------------------------------------------------------------------


class GhostForm(Joined):
    STRENGTH, GUARD, PLAN = TAKES = ("its strength", "its block", "its plan")
    THROUGH = "ghost"  # Marked: nothing reaches the character.
    STRONG = "taken_strength"  # On the fight, until the next hit.

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return self.TAKES

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            self.STRENGTH: "Its attacks do half damage for some turns, and your next hit does more.",
            self.GUARD: "It can't block for some turns.",
            self.PLAN: "You see its next moves, and your attacks on it are surer for the rest of the fight.",
        }
        return [does[choice]]

    def aims(self, skill: Skill) -> bool:
        return True

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        from pantheon.engine import combat  # It draws the foes' moves, and is built on this package.

        mark(sim, self.THROUGH)
        foe = next((f for f in fight_of(sim.state).standing if f.id == target), None)
        if foe is None:  # Loose Magic has just beaten it.
            return []
        if sim.choice == self.PLAN:
            note(sim, row.id, 1, foe)
            return combat.show_moves(sim, foe, row.params["moves"], row.name)
        if sim.choice == self.STRENGTH:
            note(sim, self.STRONG, 1)
        taken = DISARMED if sim.choice == self.STRENGTH else SUNDERED
        return [_put(sim, row, foe, taken, row.params["exchanges"])]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(self.STRONG) else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits:
            note(sim, self.STRONG, None)
        return []

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None or check.move != "attack":
            return 0
        known = any(f.id == check.target and f.own.get(row.id) for f in state.fight.standing)
        return row.params["bonus"] if known else 0

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, self.THROUGH) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        strong = fight_of(state).own.get(self.STRONG)
        return [f"{row.name}: your next hit does more"] if strong else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"you know its plan": 1} if foe.own.get(row.id) else {}


# Joined -----------------------------------------------------------------------------------------------------


class MoltenBlade(Mine):
    """On the foe: there is molten metal on it, which sets once it no longer burns."""

    COLD = ("frost", "tide")

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, turns = blow.foe, row.params["exchanges"]
        if blow.felled:
            return []
        if self.is_mine(blow.skill, row):
            note(sim, row.id, 1, foe)
            return [_put(sim, row, foe, BURNING, turns)]
        of = {*(blow.skill.affinities if blow.skill is not None else ()), *blow.also}
        if not foe.own.get(row.id) or of.isdisjoint(self.COLD):
            return []
        note(sim, row.id, None, foe)
        _off(sim, foe, BURNING)
        set_hard = apply_condition(sim, foe, SUNDERED, ALWAYS, tag=f"{row.name}: the metal sets") or ""
        return [set_hard, _put(sim, row, foe, HELD, turns)]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        standing = fight_of(sim.state).standing
        cooled = [f for f in standing if f.own.get(row.id) and not f.conditions.get(BURNING)]
        for foe in cooled:
            note(sim, row.id, None, foe)
        return [Later(f, SUNDERED, ALWAYS, f"{row.name}: the metal sets") for f in cooled]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"molten metal on it": 1} if foe.own.get(row.id) else {}


class MoltenFloor(Lasting):
    MOVED = "off_the_floor"  # On a foe: the last exchange in which it attacked, even if it missed.

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        self.lasts_to(sim, row, row.params["turns"])
        return ["The floor under the foes melts: whoever stands still sinks in."]

    def dodges(self, sim: Simulation, row: OwnThing, coming: list[Foe]) -> list[Foe]:
        """None: it only sees who comes, before any of the attacks can miss."""
        for foe in coming if self.left(sim.state, row) else ():
            note(sim, self.MOVED, _now(sim.state), foe)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not self.left(sim.state, row):
            return
        for foe in fight_of(sim.state).reachable:
            if foe.own.get(self.MOVED) != _now(sim.state):
                lose(sim, foe, row.params["hits"], row.name)


RULES: dict[str, Joined] = {
    "pull_the_thread": TearTheWound(),
    "t2_seer_not_there": SidestepFate(),
    "t2_seer_bad_omen": IllPortent(),
    "three_of_me": MirrorImages(),
    "stilling_dirge": StillingDirge(),
    "t2_cantor_sour_note": Discord(),
    "shadow_snare": ShadowSnare(),
    "one_clean_cut": CleanCut(),
    "witchs_knot": WitchsKnot(),
    "t2_hexer_turnabout": Reversal(),
    "pull_the_knot": TrippingRope(),
    "tie_them_all": TieThemAll(),
    "pocket_prison": PocketPrison(),
    "folded_wall": FoldedWall(),
    "t2_riftwalker_ripple": Ripple(),
    "behind_you": StrikeFromBehind(),
    "maze_of_doors": MazeOfDoors(),
    "thin": GhostForm(),
    "molten_blade": MoltenBlade(),
    "molten_floor": MoltenFloor(),
}
